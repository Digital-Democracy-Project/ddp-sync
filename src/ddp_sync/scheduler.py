"""Scheduler for OpenStates bill sync and data pipeline jobs."""

import asyncio
import os
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any, Callable

import structlog
import yaml
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from ddp_sync.config import Settings, get_settings
from ddp_sync.services.legislative_calendar import StateLegislativeCalendar

logger = structlog.get_logger()

# The schedule config uses `sync_time_utc` fields, so triggers must fire in UTC. NOTE:
# APScheduler applies the scheduler's tz only to triggers IT builds (the add_job(..., "cron",
# **kw) form); a pre-built CronTrigger(...) object keeps its construction-default LOCAL tz. So
# each CronTrigger below must also pass timezone=_UTC explicitly, not just the scheduler tz.
_UTC = ZoneInfo("UTC")

# SYNC-232: the reload job's id and period, and the only top-level blocks a reload applies (the scrape jobs are the only
# ones registered from them again; every other block is read at start-up).
SCHEDULE_RELOAD_JOB_ID = "sync_schedule_reload"
SCHEDULE_RELOAD_INTERVAL_S = 60
_RELOADED_BLOCKS = ("openstates_scrape", "openstates_archive")

# Default config path — try package-relative first (editable install),
# then CWD-relative (non-editable install / systemd WorkingDirectory)
_pkg_config = Path(__file__).parent.parent.parent / "config" / "sync_schedule.yaml"
_cwd_config = Path.cwd() / "config" / "sync_schedule.yaml"
DEFAULT_CONFIG_PATH = _pkg_config if _pkg_config.exists() else _cwd_config



# SYNC-152: the scrape job ids of the retired primary/secondary layout. Removed on every registration, BEFORE the
# per-state jobs are added, so a live scheduler that re-registers (the cadence review) never runs old and new side by side.
_OLD_SCRAPE_JOB_PREFIXES = (
    "openstates_secondary_scrape",   # the Sunday batch and the escalated openstates_secondary_scrape_<state> jobs
    "openstates_primary_scrape_",
    "openstates_fl_scrape",
    "openstates_wa_scrape",
    "openstates_usa_scrape",
)
SCRAPE_JOB_PREFIX = "openstates_scrape_"
# OPEN-1789: NOT under SCRAPE_JOB_PREFIX: the cadence review and the SYNC-232 reload remove every `openstates_scrape_*` job that is
# not a wanted state job, so a retry named that way would be deleted by the next reload.
SCRAPE_RETRY_JOB_PREFIX = "scrape_retry_"
SCRAPE_RETRY_RESTORE_DELAY_S = 120

_DAY_ABBR = {
    "monday": "mon", "tuesday": "tue", "wednesday": "wed",
    "thursday": "thu", "friday": "fri", "saturday": "sat", "sunday": "sun",
}


def _cadence_excluded(scrape_config: dict | None) -> set[str]:
    """Scraped states that must never be escalated to nightly (SYNC-157: the manifest's `scrape.cadence_escalation`
    false; it was the yaml's `dynamic_cadence.jurisdictions_excluded`). Empty when the manifest cannot say (logged
    once), which is what the empty yaml list meant: today no state is excluded."""
    from ddp_sync.pipelines.openstates_scrape import _get_root
    from ddp_sync.services.jurisdiction_enrollment import manifest_codes

    root = _get_root(scrape_config)
    scraped, escalating = manifest_codes("scrape", root), manifest_codes("cadence_escalation", root)
    if scraped is None or escalating is None:
        return set()
    return set(scraped) - set(escalating)


async def _cookie_last_run(now: datetime, state: str | None = None) -> datetime | None:
    """SYNC-262: when the cookie publish last succeeded = the published file's age (SYNC-261's read_cookie_age, unrounded).
    `state` defaults to Michigan (the start-up catch-up); OPEN-188's daily retry passes each manifest state in turn.
    None (with the reason in one INFO line) when there is no usable record; an exception propagates to monthly_catch_up, which
    logs it and keeps start-up alive."""
    from ddp_sync.pipelines.cookie_age_alert import read_cookie_age
    from ddp_sync.pipelines.mi_cookie_publish import DEFAULT_SCRAPER_MEMORY_S3_BUCKET, JURISDICTION

    prefix = os.environ.get("SCRAPER_MEMORY_PREFIX")
    if not prefix:
        logger.info("monthly catch-up: no last-run record: SCRAPER_MEMORY_PREFIX is not set", job="mi_cookie_publish")
        return None
    bucket = os.environ.get("SCRAPER_MEMORY_S3_BUCKET", DEFAULT_SCRAPER_MEMORY_S3_BUCKET)
    entry = await asyncio.to_thread(read_cookie_age, state or JURISDICTION, bucket, prefix, now)
    if entry["status"] != "read":
        logger.info(f"monthly catch-up: no last-run record: the published cookie is {entry['status']}", job="mi_cookie_publish", status=entry["status"])
        return None
    return now - timedelta(days=entry["age_days"])


class UpdateScheduler:
    """
    Scheduler for periodic content updates.

    Handles:
    - Daily OpenStates bill sync (based on legislative calendar)
    - Legislator and organization syncs
    - Voatz/Brevo user syncs
    - Webflow CMS batch jobs
    - Graceful shutdown
    """

    def __init__(
        self,
        settings: Settings | None = None,
        config_path: Path | None = None,
    ):
        """
        Initialize the update scheduler.

        Args:
            settings: Application settings
            config_path: Path to sync_schedule.yaml config file
        """
        self.settings = settings or get_settings()
        self.config_path = config_path or DEFAULT_CONFIG_PATH
        self.scheduler = AsyncIOScheduler(timezone=_UTC)
        # SYNC-178: every scheduled job is visible to `ddp-sync status` while it runs.
        from apscheduler.events import (
            EVENT_JOB_ERROR,
            EVENT_JOB_EXECUTED,
            EVENT_JOB_SUBMITTED,
        )

        from ddp_sync.services import activity
        self.scheduler.add_listener(activity.scheduler_listener, EVENT_JOB_SUBMITTED | EVENT_JOB_EXECUTED | EVENT_JOB_ERROR)
        self.calendar = StateLegislativeCalendar()
        self._is_running = False
        self._update_callbacks: list[Callable] = []
        self._sync_config = self._load_sync_config()
        self._config_stamp_loaded = self._config_stamp()  # SYNC-232: what the reload job compares against
        self._reload_pending = False  # SYNC-232: blocks swapped in but the jobs not yet re-registered (retried each tick)
        self._jobs_sync_failed = False
        # OPEN-140: the effective scrape cadence per jurisdiction as last registered.
        # Populated by _register_openstates_scrape_jobs and surfaced on /schedule,
        # because the floor rule puts the live cadence in Redis and so takes it out of
        # any git diff — leaving no other way to see it without a redis-cli.
        self._openstates_cadence: dict[str, str] = {}
        # states whose scheduled run a `timing.<state>.scheduled_skip` holds on purpose, as last registered (shown on /schedule)
        self._scheduled_skipped: dict[str, str] = {}

    def _load_sync_config(self) -> dict[str, Any]:
        """Load sync schedule configuration from YAML file."""
        if not self.config_path.exists():
            logger.warning(f"Sync config not found at {self.config_path}, using defaults")
            return {
                "sync_time_utc": "04:00",
                "US": {
                    "enabled": True,
                    "frequency": "daily",
                    "congress_number": 119,
                },
            }

        try:
            with open(self.config_path) as f:
                config = yaml.safe_load(f)
                logger.info(f"Loaded sync config from {self.config_path}")
        except Exception as e:
            logger.error(f"Failed to load sync config: {e}")
            return {}
        # SYNC-157: outside the try on purpose. A config that still carries a per-state list moved to the manifest is
        # refused (the scheduler does not start), instead of being read as an empty config.
        from ddp_sync.services.jurisdiction_enrollment import check_removed_keys

        check_removed_keys(config or {})
        return config or {}

    def _log_manifest_disagreements(self) -> None:
        """OPEN-328: dual-read. Compare every jurisdiction list in sync_schedule.yaml with ddp-open-states'
        jurisdictions.yaml and log each difference (jurisdiction_manifest_disagrees). Never raises, never
        changes what the scheduler does: the yaml stays authoritative until a host opts in."""
        from ddp_sync.pipelines.openstates_scrape import _get_root
        from ddp_sync.services.jurisdiction_enrollment import log_config_disagreements

        log_config_disagreements(self._sync_config, _get_root(self._sync_config.get("openstates_scrape")))

    def _warn_if_alerting_unconfigured(self) -> None:
        """OPEN-286: when neither alert channel is configured, _alert_scrape_failure's
        own fallback is just a `warning` buried deep inside a scrape/load failure path
        -- easy to miss for weeks (MA's real 2026-09-06 load failure went unnoticed
        until an unrelated freshness audit found it). Logging this loudly once at
        startup, in production, means the gap is visible in ordinary boot logs even if
        nobody is watching scrape-failure paths specifically.

        Checks BOTH channels _alert_scrape_failure itself checks (SLACK_BOT_TOKEN;
        CAMS_API_TOKEN -- CAMS_BASE_URL always has a working default and is never
        itself a gate, matching _alert_scrape_failure's own `if cams_token:` check) and
        only fires when NEITHER is usable -- pm-review round 1 correctly flagged that
        gating on Slack alone while claiming "nobody (Slack or CAMS)" would be
        misleading the moment CAMS alone was configured. If exactly one channel is
        configured, alerting still works end to end, so this deliberately stays quiet
        rather than adding a second, lesser-severity warning tier for partial
        redundancy loss -- not this ticket's scope.

        Not a fix for the missing credential itself -- that has to be provisioned on
        the host -- just a floor so total silence can't happen again unnoticed.
        """
        if self.settings.environment != "production":
            return
        slack_ok = bool(os.getenv("SLACK_BOT_TOKEN"))
        cams_ok = bool(os.getenv("CAMS_API_TOKEN"))
        if not slack_ok and not cams_ok:
            logger.critical(
                "ddp-sync startup: neither SLACK_BOT_TOKEN nor CAMS_API_TOKEN is set "
                "in a production environment -- scrape/load failures will log a "
                "warning but alert nobody. See OPEN-286."
            )

    def start(self) -> None:
        """Start the scheduler."""
        if self._is_running:
            logger.warning("Scheduler already running")
            return

        self._warn_if_alerting_unconfigured()
        self._log_manifest_disagreements()

        # Parse sync time — prefer new bill_sync block, fall back to top-level
        bill_sync_config = self._sync_config.get("bill_sync", {})
        sync_time_str = bill_sync_config.get("sync_time_utc") or self._sync_config.get("sync_time_utc", "04:00")
        hour, minute = map(int, sync_time_str.split(":"))

        # Add daily bill sync job (shared fetch, independent write paths). SYNC-51: this had
        # no gate of any kind before -- bill_sync_enabled is a per-host .env opt-out, default
        # True (preserves every existing host's current behavior with no config change).
        if self.settings.bill_sync_enabled:
            self.scheduler.add_job(
                self._run_daily_bill_sync,
                trigger=CronTrigger(hour=hour, minute=minute),
                id="daily_bill_sync",
                name="Daily Bill Sync",
                replace_existing=True,
            )
        else:
            logger.info("bill_sync_enabled=false — skipping daily bill sync job")

        # Add legislator sync job (daily or weekly based on config)
        # Prefer new legislator_sync config, fall back to legacy legislator_bills
        leg_config = self._sync_config.get("legislator_sync", {})
        if not leg_config:
            leg_config = self._sync_config.get("legislator_bills", {})

        # SYNC-51: env flag ANDs with the existing (shared, checked-in) YAML gate -- a host
        # can opt out even while sync_schedule.yaml says enabled: true for every deployment.
        if self.settings.legislator_sync_enabled and leg_config.get("enabled", False):
            leg_sync_time = leg_config.get("sync_time_utc", "06:00")
            leg_hour, leg_minute = map(int, leg_sync_time.split(":"))
            frequency = leg_config.get("frequency", "weekly")

            # Map day name to cron day_of_week (0=Monday, 6=Sunday)
            day_map = {
                "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
                "friday": 4, "saturday": 5, "sunday": 6
            }

            if frequency == "daily":
                self.scheduler.add_job(
                    self._run_legislator_bills_sync,
                    trigger=CronTrigger(hour=leg_hour, minute=leg_minute),
                    id="daily_legislator_sync",
                    name="Daily Legislator Sync",
                    replace_existing=True,
                )
                logger.info(
                    "Legislator sync scheduled (daily)",
                    sync_time=leg_sync_time,
                )
            else:
                sync_day = leg_config.get("sync_day", "sunday")
                day_of_week = day_map.get(sync_day.lower(), 6)
                self.scheduler.add_job(
                    self._run_legislator_bills_sync,
                    trigger=CronTrigger(
                        day_of_week=day_of_week,
                        hour=leg_hour,
                        minute=leg_minute,
                    ),
                    id="weekly_legislator_sync",
                    name="Weekly Legislator Sync",
                    replace_existing=True,
                )
                logger.info(
                    "Legislator sync scheduled (weekly)",
                    sync_time=leg_sync_time,
                    sync_day=sync_day,
                )

        # Add legislator bio sync job (weekly or daily based on config)
        # Independent of legislator_sync — different pipeline, different
        # source data. See plans/PLAN-legislator-bio-sync.md.
        bio_config = self._sync_config.get("legislator_bio_sync", {})

        # Round-17 fix: clean up the OTHER frequency's job id before
        # registering this run's job. Without this, toggling frequency
        # daily↔weekly and reloading config would leave the previous
        # frequency's cron registered alongside the new one.
        for stale_id in (
            "daily_legislator_bio_sync", "weekly_legislator_bio_sync",
        ):
            try:
                self.scheduler.remove_job(stale_id)
            except Exception:  # noqa: BLE001 — JobLookupError variant
                pass

        # SYNC-51: env flag ANDs with the existing (shared, checked-in) YAML gate.
        if self.settings.legislator_bio_sync_enabled and bio_config.get("enabled", False):
            # Phase-4 startup-time scope validation. If upload_photos is
            # set true in YAML but webflow_assets_read_write_key isn't
            # configured, the orchestrator's per-run fail-fast would
            # disable photo uploads with an error logged once per run —
            # but only after the cron fires. Surfacing it at startup
            # gives the operator a clear signal hours/days before the
            # first scheduled run rather than after-the-fact.
            if bio_config.get("upload_photos", False) and not (
                self.settings.webflow_assets_read_write_key
            ):
                logger.error(
                    "legislator_bio_sync.upload_photos: true but "
                    "webflow_assets_read_write_key is NOT configured. "
                    "The scheduled run will skip photo uploads with a "
                    "per-run error. Add a Webflow API token with "
                    "assets:read + assets:write scopes to the secret "
                    "as `webflow_assets_read_write_key`, or set "
                    "upload_photos: false until the key is configured.",
                    metric="legislator_bio_sync.startup_misconfig",
                )

            bio_sync_time = bio_config.get("sync_time_utc", "07:00")
            bio_hour, bio_minute = map(int, bio_sync_time.split(":"))
            bio_frequency = bio_config.get("frequency", "weekly")

            day_map = {
                "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
                "friday": 4, "saturday": 5, "sunday": 6,
            }

            if bio_frequency == "daily":
                self.scheduler.add_job(
                    self._run_legislator_bio_sync,
                    trigger=CronTrigger(hour=bio_hour, minute=bio_minute),
                    id="daily_legislator_bio_sync",
                    name="Daily Legislator Bio Sync",
                    replace_existing=True,
                )
                logger.info(
                    "Legislator bio sync scheduled (daily)",
                    sync_time=bio_sync_time,
                )
            else:
                bio_sync_day = bio_config.get("sync_day", "sunday")
                bio_day_of_week = day_map.get(bio_sync_day.lower(), 6)
                self.scheduler.add_job(
                    self._run_legislator_bio_sync,
                    trigger=CronTrigger(
                        day_of_week=bio_day_of_week,
                        hour=bio_hour,
                        minute=bio_minute,
                    ),
                    id="weekly_legislator_bio_sync",
                    name="Weekly Legislator Bio Sync",
                    replace_existing=True,
                )
                logger.info(
                    "Legislator bio sync scheduled (weekly)",
                    sync_time=bio_sync_time,
                    sync_day=bio_sync_day,
                )

        # Add organization sync job (monthly based on config)
        org_config = self._sync_config.get("organization_sync", {})
        # SYNC-51: env flag ANDs with the existing (shared, checked-in) YAML gate.
        if self.settings.organization_sync_enabled and org_config.get("enabled", False):
            org_sync_time = org_config.get("sync_time_utc", "08:00")
            org_hour, org_minute = map(int, org_sync_time.split(":"))
            org_day_of_month = org_config.get("day_of_month", 1)

            self.scheduler.add_job(
                self._run_organization_sync,
                trigger=CronTrigger(
                    day=org_day_of_month,
                    hour=org_hour,
                    minute=org_minute,
                ),
                id="monthly_organization_sync",
                name="Monthly Organization Sync",
                replace_existing=True,
            )
            logger.info(
                "Organization sync scheduled (monthly)",
                sync_time=org_sync_time,
                day_of_month=org_day_of_month,
            )

        # --- DDP-API jobs (Voatz/Brevo + Webflow CMS) ---
        self._register_ddp_api_jobs()

        # --- VoteBot eval cron (plan §3) ---
        self._register_votebot_eval_job()

        # --- API health check ---
        self._register_api_health_check_job()

        # --- OpenStates jurisdiction scrapes ---
        self._register_openstates_scrape_jobs()
        self._register_sync_schedule_reload_job()

        # --- Fork upstream check (independent of whether this host runs scrapes) ---
        self._register_people_pull_job()
        self._register_fork_upstream_check_job()
        self._register_session_date_check_job()
        self._register_session_list_preflight_job()
        self._register_jurisdiction_drift_check_job()

        # SYNC-153: no recurring archive job. A state is archived right after its own scrape (inside its
        # openstates_scrape_<state> pipeline job) or by POST /trigger/openstates-archive/<state>.

        # --- Michigan WAF cookie publish (OPEN-188, independent of scrape schedule) ---
        self._register_mi_cookie_publish_job()
        self._register_cookie_age_alert_job()

        # Two scheduled LegBot batch jobs are retired: concept-statement dispatch (SYNC-32) and the
        # session-targeted BillArtifact batch (SYNC-135). New bills get LegBot after archiving.

        # --- GrantBot funder scrape + Kindora enrichment (SYNC-36/AGENTS-54) ---
        self._register_grantbot_scrape_job()
        # --- GrantBot twice-yearly grantee-similarity refresh (AGENTS-128) ---
        self._register_grantbot_similarity_refresh_job()
        # --- Slack #legislation citation pull (SYNC-127) ---
        self._register_slack_citations_job()
        # --- Monthly Wikipedia paragraph for each sitting legislator (SYNC-144) ---
        self._register_wikipedia_descriptions_job()
        # --- Nightly Docker cleanup on the Mac (SYNC-119) ---
        self._register_docker_cleanup_job()
        # --- Weekly organization logo catch-up on the Mac (SYNC-170) ---
        self._register_organization_logo_catch_up_job()

        self.scheduler.start()
        self._is_running = True

        logger.info(
            "Update scheduler started",
            openstates_sync_time=sync_time_str,
        )

    def _register_ddp_api_jobs(self) -> None:
        """Register jobs moved from DDP-API (Voatz/Brevo sync + Webflow CMS batch).

        SYNC-51: neither half had any gate at all before -- voatz_sync_enabled and
        webflow_batch_enabled are independent per-host .env opt-outs (default True,
        preserving every existing host's current behavior with no config change), gated
        separately since a host may need one without the other.
        """
        if self.settings.voatz_sync_enabled:
            from ddp_sync.pipelines.voatz_brevo import run_sync_job, run_full_sync_job

            # Voatz -> Brevo user sync — every N minutes (default 30)
            interval = self.settings.sync_interval_minutes
            self.scheduler.add_job(
                run_sync_job,
                trigger=IntervalTrigger(minutes=interval),
                id="voatz_user_sync",
                name="Voatz -> Brevo user sync",
                replace_existing=True,
            )
            logger.info("Voatz user sync scheduled", interval_minutes=interval)

            # Voatz -> Brevo full-attribute sync — monthly 1st at 02:00 UTC
            self.scheduler.add_job(
                run_full_sync_job,
                trigger=CronTrigger(day=1, hour=2),
                id="voatz_full_sync",
                name="Voatz -> Brevo full-attribute sync",
                replace_existing=True,
            )
            logger.info("Voatz full-attribute sync scheduled (monthly, 1st at 02:00 UTC)")
        else:
            logger.info("voatz_sync_enabled=false — skipping Voatz -> Brevo sync jobs")

        if self.settings.webflow_batch_enabled:
            from ddp_sync.pipelines.webflow_batch import (
                run_webflow_bill_org_sync,
                run_webflow_check_org_missing,
                run_webflow_fill_map_url,
                run_webflow_fill_session_code,
                run_webflow_find_duplicates,
                run_webflow_org_about_parse,
            )

            # Webflow CMS batch jobs — weekly Monday at 03:00 UTC
            webflow_trigger = CronTrigger(day_of_week="mon", hour=3)
            webflow_jobs = [
                ("webflow_fill_session_code", "Webflow: fill session-code", run_webflow_fill_session_code),
                ("webflow_fill_map_url", "Webflow: fill map-url", run_webflow_fill_map_url),
                ("webflow_bill_org_sync", "Webflow: bill-org reference sync", run_webflow_bill_org_sync),
                ("webflow_org_about_parse", "Webflow: org about-field parse", run_webflow_org_about_parse),
                ("webflow_check_org_missing", "Webflow: check org missing fields", run_webflow_check_org_missing),
                ("webflow_find_duplicates", "Webflow: find duplicate bills", run_webflow_find_duplicates),
            ]

            for job_id, name, func in webflow_jobs:
                self.scheduler.add_job(
                    func,
                    trigger=webflow_trigger,
                    id=job_id,
                    name=name,
                    replace_existing=True,
                )
            logger.info("Webflow CMS batch jobs scheduled (weekly, Mon 03:00 UTC)", count=len(webflow_jobs))
        else:
            logger.info("webflow_batch_enabled=false — skipping Webflow CMS batch jobs")

    def _register_votebot_eval_job(self) -> None:
        """Register the weekly votebot eval cron (plan §3.3).

        - Reads YAML block ``votebot_eval`` from sync_schedule.yaml.
        - Validates required keys + types via ``validate_yaml_config``.
        - Validates the votebot path (env > YAML > default; loud-fail).
        - Skips registration on any validation failure (no silent no-op).
        - Job parameters: ``max_instances=1`` + ``coalesce=True`` +
          ``misfire_grace_time=3600`` for concurrency safety.

        SYNC-51: votebot_eval_enabled is a per-host .env opt-out, ANDed with the existing
        (shared, checked-in) YAML gate below -- default True, preserves every existing host's
        current behavior with no config change.
        """
        if not self.settings.votebot_eval_enabled:
            logger.info("votebot_eval_enabled=false — skipping")
            return

        from ddp_sync.pipelines.votebot_eval import (
            resolve_votebot_path,
            validate_votebot_path,
            validate_yaml_config,
            run_votebot_eval,
        )

        config = self._sync_config.get("votebot_eval")
        if not config:
            logger.info("votebot_eval: not configured in sync_schedule.yaml — skipping")
            return

        validated, errors = validate_yaml_config(config)
        if errors:
            for err in errors:
                logger.error("votebot_eval: YAML validation failed", error=err)
            logger.error("votebot_eval: skipping registration due to config errors")
            return

        if not validated.get("enabled", False):
            logger.info("votebot_eval: disabled in config — skipping")
            return

        votebot_path = resolve_votebot_path(validated)
        is_valid, err, _ = validate_votebot_path(votebot_path)
        if not is_valid:
            logger.error(
                "votebot_eval: path validation failed at registration",
                error=err,
                votebot_path=votebot_path,
            )
            return

        # Build the trigger.
        sync_time_str = validated.get("sync_time_utc", "12:00")
        hour, minute = map(int, sync_time_str.split(":"))
        frequency = validated.get("frequency", "weekly")

        if frequency == "daily":
            trigger = CronTrigger(hour=hour, minute=minute)
            cadence_str = f"daily at {sync_time_str} UTC"
        else:
            day_map = {
                "monday": "mon", "tuesday": "tue", "wednesday": "wed",
                "thursday": "thu", "friday": "fri", "saturday": "sat",
                "sunday": "sun",
            }
            sync_day = validated.get("sync_day", "sunday").lower()
            trigger = CronTrigger(
                day_of_week=day_map.get(sync_day, "sun"),
                hour=hour, minute=minute,
            )
            cadence_str = f"weekly {sync_day} {sync_time_str} UTC"

        days = validated.get("days", 7)
        # Closure binds `days` + `validated` so the wrapper has everything it needs.
        async def _votebot_eval_wrapper():
            return await run_votebot_eval(
                days=days,
                settings=self.settings,
                yaml_config=validated,
                trigger="scheduled",
            )

        self.scheduler.add_job(
            _votebot_eval_wrapper,
            trigger=trigger,
            id="weekly_votebot_eval",
            name="Weekly VoteBot eval",
            replace_existing=True,
            max_instances=1,            # primary mutex is the Redis lock; this is belt+suspenders
            coalesce=True,              # if multiple fires queue up, run once
            misfire_grace_time=3600,    # 1h grace if scheduler was paused
        )
        logger.info(
            "votebot_eval: registered",
            cadence=cadence_str,
            days=days,
            votebot_path=votebot_path,
        )

    def _register_openstates_scrape_jobs(self, cadences: dict[str, str] | None = None) -> None:
        """Register one APScheduler job per scraped state, plus the patch refresh and people refresh.

        SYNC-152: WHO is scraped is the manifest (`enrolled_scrape_states`: status not paused or
        probing); WHEN is `openstates_scrape.timing.<state>` (or `defaults`). Each state gets
        `openstates_scrape_<state>`, running `run_state_pipeline` (scrape, then archive, then LegBot).
        No primary/secondary split, no batch: the old job ids are removed first. The patch_refresh
        job runs at 01:00 UTC before all scrapes.

        OPEN-140: `cadences` is a per-jurisdiction effective cadence resolved from
        Redis and floored at the YAML value. Passing None -- which is what start()
        does -- registers from the YAML floors alone. That is deliberate and is
        what makes "Redis is down" structurally safe rather than merely handled:
        boot never consults Redis, so it cannot leave a jurisdiction unscheduled.
        Overrides arrive later, by the cadence-review job calling this again.

        Calling this repeatedly is the supported way to change cadence without a
        restart. Each state's job keeps its id whatever its tempo, and add_job passes
        replace_existing=True, so a tempo change replaces that job's trigger in place.
        A state that leaves the manifest's scrape list loses its job here.
        """
        # None means "startup" -- see the docstring. Captured before defaulting, because
        # only the startup pass schedules the catch-up review; re-registration triggered
        # BY a review must not schedule another one.
        is_startup = cadences is None
        cadences = dict(cadences or {})

        # What each jurisdiction actually ended up on, recorded for /schedule.
        # AC: the effective cadence has to be observable without reading Redis by
        # hand -- which matters more here than usual, because the floor rule takes
        # cadence out of git and a reader can no longer see it in a diff.
        effective: dict[str, str] = {}
        from ddp_sync.pipelines.openstates_scrape import (
            run_patch_refresh_job,
            run_people_refresh_job,
        )

        config = self._sync_config.get("openstates_scrape", {})
        # SYNC-51: env flag ANDs with the existing (shared, checked-in) YAML gate -- applies
        # to every caller of this method (startup and cadence-review re-registration alike).
        if not (self.settings.openstates_scrape_enabled and config.get("enabled", False)):
            logger.info("openstates_scrape: disabled — skipping")
            return

        # An excluded jurisdiction can never be escalated here, whatever the caller
        # says. cadence_review() already enforces this at the decision point, but that
        # only covers decisions this process made -- a value hand-written into Redis, or
        # a future caller passing a map straight to this method, would otherwise reach
        # APScheduler unchecked. This is why the check is asserted twice, not just once at
        # the decision point. MI was the original reason this list existed at all (OPEN-53:
        # more traffic against a WAF worsens a block) until Ramon's direct 2026-09-14
        # decision to make MI eligible for escalation instead -- the list itself, and this
        # belt-and-suspenders enforcement, stay in place for whichever jurisdiction is
        # actually configured as excluded at any given time.
        excluded_juris = _cadence_excluded(config)  # SYNC-157: the manifest's scrape.cadence_escalation
        for j in [j for j in cadences if j in excluded_juris and cadences[j] == "nightly"]:
            logger.error(
                "openstates_scrape: refusing to escalate an excluded jurisdiction "
                "— falling back to its configured cadence",
                jurisdiction=j,
            )
            cadences.pop(j)

        day_map = _DAY_ABBR

        # --- patch refresh ---
        # OPEN-320: env flag ANDs with the shared YAML gate, same pattern as the scrape/archive
        # flags above -- the YAML is identical on every host, so it cannot opt one host out.
        patch_cfg = config.get("patch_refresh", {})
        if self.settings.openstates_patch_refresh_enabled and patch_cfg.get("enabled", True):
            ph, pm = map(int, patch_cfg.get("sync_time_utc", "01:00").split(":"))

            async def _patch_refresh_wrapper():
                return await run_patch_refresh_job(config)

            self._add_job_replacing(
                _patch_refresh_wrapper,
                trigger=CronTrigger(hour=ph, minute=pm, timezone=_UTC),
                id="openstates_patch_refresh",
                name="OpenStates: apply local patches",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=3600,
            )
            logger.info(
                "openstates_patch_refresh: registered",
                sync_time=patch_cfg.get("sync_time_utc", "01:00"),
            )

        # --- one pipeline job per scraped state (SYNC-152) ---
        self._register_state_pipeline_jobs(config, cadences, effective)
        if is_startup:
            self._register_scrape_retry_restore()  # OPEN-1789

        # --- people refresh (weekly) ---
        people_cfg = config.get("people_refresh", {})
        if people_cfg.get("enabled", True):
            p_day = people_cfg.get("sync_day", "sunday")
            p_time = people_cfg.get("sync_time_utc", "10:00")
            pph, ppm = map(int, p_time.split(":"))

            async def _people_wrapper():
                return await run_people_refresh_job(config)

            self._add_job_replacing(
                _people_wrapper,
                trigger=CronTrigger(
                    day_of_week=day_map.get(p_day.lower(), "sun"),
                    hour=pph,
                    minute=ppm,
                    timezone=_UTC,
                ),
                id="openstates_people_refresh",
                name="OpenStates: people refresh",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=3600,
            )
            logger.info(
                "openstates_people_refresh: registered",
                sync_day=p_day,
                sync_time=p_time,
            )

        self._openstates_cadence = effective

        # --- cadence review (OPEN-140) ---
        self._register_cadence_review_job(config, startup=is_startup)

    def _remove_job_if_present(self, job_id: str) -> None:
        try:
            self.scheduler.remove_job(job_id)
        except Exception:  # noqa: BLE001 — JobLookupError variant
            pass

    def _job_ids_with_prefix(self, prefixes: tuple[str, ...]) -> list[str]:
        """Ids of registered jobs (started or still pending) that start with any of `prefixes`."""
        return [job.id for job in self.scheduler.get_jobs() if job.id.startswith(prefixes)]

    def _register_state_pipeline_jobs(self, config: dict, cadences: dict[str, str], effective: dict[str, str]) -> None:
        """SYNC-152: `openstates_scrape_<state>` for every state the manifest says we scrape, and nothing else.

        Order matters: the manifest and every state's timing are read first, then the retired layout's ids are
        removed, then the per-state jobs are added, so old and new never both fire. A manifest that cannot
        be read leaves the per-state jobs already registered as they are (logged; the daily drift check alerts on
        an unreadable manifest): dropping every scrape because a file was briefly unreadable would be worse.
        """
        from ddp_sync.pipelines.openstates_scrape import (
            enrolled_scrape_states,
            run_state_pipeline,
            scheduled_skip_reason,
            scheduled_start_refusal,
            state_timing,
        )
        from ddp_sync.services.scrape_cadence import resolve_cadence

        states = enrolled_scrape_states(config)
        if states is None:
            logger.error("openstates_scrape: the manifest cannot say which states to scrape; leaving the scrape jobs "
                         "as they are (none are registered at startup)")
            return
        # SYNC-223: a state at `scraping` with no explicit timing entry is not scheduled (and a job it already had is removed
        # below, as for a state that left the list). One warning each time the jobs are registered says why.
        # A `scheduled_skip` hold is a person's on-purpose choice, logged by its own name every time the jobs are registered
        # (start-up, the reload, a cadence change); /schedule and scheduled_state_jobs.py show it too. One that names a state
        # the manifest does not scrape is ignored with one warning (nothing to skip).
        skipped = {j: why for j in states if (why := scheduled_skip_reason(config, j))}
        self._log_scheduled_skips(config, states, skipped)
        self._scheduled_skipped = skipped
        held = {j: why for j in states if j not in skipped and (why := scheduled_start_refusal(config, j))}
        for j, why in held.items():
            logger.warning("openstates_scrape: not scheduled, first run not approved", jurisdiction=j, reason=why)
        states = [j for j in states if j not in held and j not in skipped]
        # Every state's timing is read before any job is touched: a malformed entry raises here, with the schedule
        # still whole, rather than half-way through replacing it (pm-review).
        timings = {j: state_timing(config, j) for j in states}

        for old in self._job_ids_with_prefix(_OLD_SCRAPE_JOB_PREFIXES):
            self._remove_job_if_present(old)

        wanted = {f"{SCRAPE_JOB_PREFIX}{j}" for j in states}
        for stale in self._job_ids_with_prefix((SCRAPE_JOB_PREFIX,)):
            if stale not in wanted:  # a state that left the scrape list (paused, or back to probing)
                self._remove_job_if_present(stale)
                logger.info("openstates_scrape: removed the job of a state no longer scraped", job_id=stale)

        archive_config = self._sync_config.get("openstates_archive", {})
        for j in states:
            t = timings[j]
            tempo = resolve_cadence(t["floor"], cadences.get(j))
            effective[j] = tempo
            trigger_kwargs: dict[str, Any] = {"hour": t["hour"], "minute": t["minute"], "timezone": _UTC}
            if tempo == "weekly":
                trigger_kwargs["day_of_week"] = _DAY_ABBR.get(t["day"], "sun")

            async def _pipeline_wrapper(_j: str = j):
                from ddp_sync.pipelines.openstates_scrape import PipelineFailed

                day = datetime.now(_UTC).date().isoformat()  # OPEN-1789: the scheduled day this run belongs to
                try:
                    return await run_state_pipeline(_j, config, archive_config)
                except PipelineFailed as failed:
                    await self._maybe_schedule_scrape_retry(_j, day, failed, config)
                    raise

            self._add_job_replacing(
                _pipeline_wrapper,
                trigger=CronTrigger(**trigger_kwargs),
                id=f"{SCRAPE_JOB_PREFIX}{j}",
                name=f"OpenStates: {j} (scrape, archive, LegBot)",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=3600,
            )
            logger.info(
                "openstates_scrape: registered",
                jurisdiction=j,
                floor=t["floor"],
                effective_cadence=tempo,
                day=t["day"] if tempo == "weekly" else "daily",
                start_utc=f"{t['hour']:02d}:{t['minute']:02d}",
            )

    # --- OPEN-1789: one more attempt for a scheduled scrape that never reached its source (rule and signature: pipelines/scrape_retry.py) ---

    async def _maybe_schedule_scrape_retry(self, state: str, day: str, failed: Exception, config: dict | None) -> None:
        """Called by a scheduled state job whose run just failed. Schedules the ONE retry (a one-shot `scrape_retry_<state>` job)
        when the failure is a connection failure and nothing forbids it; otherwise logs `scrape_retry_skipped` with the reason.
        Never raises: the run's own failure is re-raised by the caller either way."""
        from ddp_sync.pipelines import scrape_retry
        from ddp_sync.slack_alerts import post_alert

        try:
            if not scrape_retry.is_connection_failure_run(failed.results, failed.archived):
                logger.info("scrape_retry_skipped", state=state, reason="not_a_connection_failure")
                return
            enabled, delay = scrape_retry.retry_settings(config)
            now = datetime.now(_UTC)
            due = now + timedelta(minutes=delay)
            job = self.scheduler.get_job(f"{SCRAPE_JOB_PREFIX}{state}")
            reason = None
            if not enabled:
                reason = "disabled"
            elif job is None or state in self._scheduled_skipped:
                reason = "state_not_scheduled"
            else:
                next_run = job.trigger.get_next_fire_time(None, now)
                if next_run is not None and next_run <= due:
                    reason = "next_run_sooner"
            if reason is None:
                claimed = await scrape_retry.claim(state, day, due, now)
                reason = {False: "already_attempted", None: "redis_unavailable"}.get(claimed)
            if reason:
                logger.warning("scrape_retry_skipped", state=state, reason=reason)
                return
            self._add_scrape_retry_job(state, day, due)
            logger.warning("scrape_retry_scheduled", state=state, day=day, due_at=due.isoformat(), delay_minutes=delay)
            await asyncio.to_thread(  # post_alert blocks (SYNC-137)
                post_alert,
                f":hourglass: *OpenStates scrape of {state} could not reach the source site* (connection failure: nothing was "
                f"collected or loaded). It will be tried once more at {due:%H:%M} UTC ({delay} min from now); a second failure "
                f"alerts again and is final for {day}.", source="openstates_scrape.retry")
        except Exception as e:  # noqa: BLE001 -- bookkeeping must never replace the run's real outcome
            logger.error("scrape_retry_schedule_failed", state=state, error=str(e))

    def _add_scrape_retry_job(self, state: str, day: str, due: datetime) -> None:
        self._add_job_replacing(
            self._run_scrape_retry,
            trigger=DateTrigger(run_date=due, timezone=_UTC),
            id=f"{SCRAPE_RETRY_JOB_PREFIX}{state}",
            name=f"OpenStates: {state} (retry after a connection failure, {day})",
            kwargs={"state": state, "day": day},
            replace_existing=True,
            max_instances=1,
            misfire_grace_time=3600,
        )

    async def _run_scrape_retry(self, state: str, day: str) -> None:
        """The one-shot retry: the same `run_state_pipeline` a scheduled run calls, so the state lock, the pause gate and the
        archive behave exactly as at the scheduled time. A state held by `scheduled_skip` (or gone from the schedule) since is
        not run. This run never schedules another (the record for `day` is used up)."""
        from ddp_sync.pipelines import scrape_retry
        from ddp_sync.pipelines.openstates_scrape import (
            PipelineBusy,
            PipelineFailed,
            run_state_pipeline,
        )
        from ddp_sync.slack_alerts import post_alert

        record = await scrape_retry.begin(state, day)  # pending -> started, once: a second firing or a record we cannot confirm does not run
        if record is None:
            logger.warning("scrape_retry_skipped", state=state, reason="not_pending")
            return
        job = self.scheduler.get_job(f"{SCRAPE_JOB_PREFIX}{state}")
        reason = None
        if job is None or state in self._scheduled_skipped:
            reason = "state_not_scheduled"
        else:  # a regular run came due since this retry was scheduled (a reload or a cadence change can add one): it supersedes the retry
            regular = job.trigger.get_next_fire_time(None, datetime.fromisoformat(record["scheduled_at"]))
            if regular is not None and regular <= datetime.now(_UTC):
                reason = "superseded_by_scheduled_run"
        if reason:
            logger.warning("scrape_retry_skipped", state=state, reason=reason)
            await scrape_retry.update(state, day, status="skipped", reason=reason)
            return
        config = self._sync_config.get("openstates_scrape", {})
        archive_config = self._sync_config.get("openstates_archive", {})
        logger.warning("scrape_retry_started", state=state, day=day)
        try:
            result = await run_state_pipeline(state, config, archive_config)
        except PipelineBusy:
            logger.warning("scrape_retry_skipped", state=state, reason="state_lock_held")
            await scrape_retry.update(state, day, status="skipped", reason="state_lock_held")
        except PipelineFailed as failed:
            logger.error("scrape_retry_failed_again", state=state, day=day, error=str(failed))
            await scrape_retry.update(state, day, status="failed")
            await asyncio.to_thread(
                post_alert, f":red_circle: *OpenStates scrape of {state}: the retry failed too* ({failed}). No further attempt for {day}.",
                source="openstates_scrape.retry")
        else:
            ok = result.get("success") is not False
            logger.warning("scrape_retry_finished", state=state, day=day, outcome="done" if ok else "cancelled")
            await scrape_retry.update(state, day, status="done" if ok else "cancelled")

    def _register_scrape_retry_restore(self) -> None:
        """Start-up only: shortly after boot, put back the retries a restart dropped from this process's memory."""
        self._add_job_replacing(
            self._restore_scrape_retries,
            trigger=DateTrigger(run_date=datetime.now(_UTC) + timedelta(seconds=SCRAPE_RETRY_RESTORE_DELAY_S), timezone=_UTC),
            id="scrape_retries_restore",
            name="OpenStates: restore pending scrape retries",
            replace_existing=True,
        )

    async def _restore_scrape_retries(self) -> None:
        """Re-register every Redis record still `pending`, due at its own time (or in a minute when that has passed). The job id
        is the state's, so a retry already registered is replaced, never doubled; a `started` one is not touched (its run is
        resumed by the Fargate resume, never re-fired)."""
        from ddp_sync.pipelines import scrape_retry

        for rec in await scrape_retry.pending():
            try:
                state, day = str(rec["state"]), str(rec["day"])
                due = max(datetime.fromisoformat(rec["due_at"]), datetime.now(_UTC) + timedelta(seconds=60))
                self._add_scrape_retry_job(state, day, due)
                logger.warning("scrape_retry_restored", state=state, day=day, due_at=due.isoformat())
            except Exception as e:  # noqa: BLE001 -- one bad record must not hide the others
                logger.error("scrape_retry_restore_failed", record=rec, error=str(e))

    def pending_scrape_retries(self) -> list[dict[str, Any]]:
        """The retries waiting to run (state, due time, attempt used), for `GET /ddp-sync/v1/schedule` and `ddp-sync status`."""
        out = []
        for job in self.scheduler.get_jobs():
            if job.id.startswith(SCRAPE_RETRY_JOB_PREFIX):
                due = getattr(job, "next_run_time", None) or getattr(job.trigger, "run_date", None)
                out.append({"state": job.kwargs.get("state"), "day": job.kwargs.get("day"),
                            "due_at": due.isoformat() if due else None, "attempt": 1, "max_attempts": 1})
        return sorted(out, key=lambda r: str(r["due_at"]))

    @staticmethod
    def _log_scheduled_skips(config: dict, states: list[str], skipped: dict[str, str]) -> None:
        """One WARNING per state whose scheduled run is held by `timing.<state>.scheduled_skip`, and one per such entry for a
        state that is not scraped (not in the manifest, paused or probing): ignored, never a crash."""
        from ddp_sync.pipelines.openstates_scrape import scheduled_skip_reason

        for j, why in skipped.items():
            logger.warning("scheduled_scrape_skipped_by_config", state=j, reason="scheduled_skip", detail=why)
        for j in (config.get("timing") or {}):
            if j not in states and scheduled_skip_reason(config, j):
                logger.warning("scheduled_skip_ignored_state_not_scraped", state=j, reason="scheduled_skip")

    def _register_people_pull_job(self) -> None:
        """Daily fast-forward of the people checkout (SYNC-102). Deliberately NOT inside
        _register_openstates_scrape_jobs: that method returns early when this host's scrapes are
        off (OPENSTATES_SCRAPE_ENABLED=false, as on the Mac), which meant this job never
        registered there (SYNC-108)."""
        from ddp_sync.pipelines.openstates_scrape import run_people_pull_job

        # Default-off per-host flag, ANDed with the shared YAML gate (same pattern as the patch
        # refresh above). Keeps the people checkout current between weekly refreshes.
        config = self._sync_config.get("openstates_scrape", {})
        pull_cfg = config.get("people_pull", {})
        if self.settings.openstates_people_pull_enabled and pull_cfg.get("enabled", True):
            pull_time = pull_cfg.get("sync_time_utc", "03:00")
            pullh, pullm = map(int, pull_time.split(":"))

            async def _people_pull_wrapper():
                return await run_people_pull_job(config)

            self._add_job_replacing(
                _people_pull_wrapper,
                trigger=CronTrigger(hour=pullh, minute=pullm, timezone=_UTC),
                id="openstates_people_pull",
                name="OpenStates: people pull",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=3600,
            )
            logger.info("openstates_people_pull: registered", sync_time=pull_time)

    def _register_fork_upstream_check_job(self) -> None:
        """Daily fork-vs-upstream gap check. Deliberately NOT inside
        _register_openstates_scrape_jobs: that method returns early when this host's scrapes are
        off (OPENSTATES_SCRAPE_ENABLED=false, as on the Mac now that scraping runs in the cloud),
        and the check must still be switchable on there."""
        from ddp_sync.pipelines.fork_upstream_check import run_fork_upstream_check_job

        # Default-off per-host flag ANDed with the shared YAML gate, like the people pull above.
        # Runs well before the 03:00 people pull and the 04:00 chain; it only measures and alerts.
        config = self._sync_config.get("openstates_scrape", {})
        fork_cfg = config.get("fork_upstream_check", {})
        if self.settings.fork_upstream_check_enabled and fork_cfg.get("enabled", True):
            fork_time = fork_cfg.get("sync_time_utc", "01:30")
            forkh, forkm = map(int, fork_time.split(":"))

            async def _fork_upstream_check_wrapper():
                return await run_fork_upstream_check_job(config)

            self._add_job_replacing(
                _fork_upstream_check_wrapper,
                trigger=CronTrigger(hour=forkh, minute=forkm, timezone=_UTC),
                id="fork_upstream_check",
                name="OpenStates: fork upstream check",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=3600,
            )
            logger.info("fork_upstream_check: registered", sync_time=fork_time)

    def _register_session_date_check_job(self) -> None:
        """OPEN-1265: daily upstream-vs-fork session-date check (read-only; alerts only). Like the fork check it is NOT inside
        `_register_openstates_scrape_jobs` (that returns early where scrapes are off), but the SYNC-232 reload calls this too, so the
        yaml row's `enabled` and time apply to a running ddp-sync. Off unless this host sets SESSION_DATE_CHECK_ENABLED=true AND the
        shared yaml row is enabled; when either is off a job registered earlier is removed."""
        from ddp_sync.pipelines.session_date_check import run_session_date_check_job

        config = self._sync_config.get("openstates_scrape", {})
        cfg = config.get("session_date_check", {}) or {}
        if not (self.settings.session_date_check_enabled and cfg.get("enabled", False)):
            self._remove_job_if_present("session_date_check")
            return
        sdh, sdm = map(int, cfg.get("sync_time_utc", "13:30").split(":"))

        async def _session_date_check_wrapper():
            return await run_session_date_check_job(config)

        self._add_job_replacing(
            _session_date_check_wrapper,
            trigger=CronTrigger(hour=sdh, minute=sdm, timezone=_UTC),
            id="session_date_check",
            name="OpenStates: session dates, upstream vs our fork",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info("session_date_check: registered", sync_time=f"{sdh:02d}:{sdm:02d}")

    def _register_session_list_preflight_job(self) -> None:
        """OPEN-1475: weekly read-only pre-flight of the scrapers' session lists, the day before the Sunday scrape window (Saturday
        13:00 UTC by default: US morning, 13 hours to fix a list before 02:00 UTC Sunday). Off unless this host sets
        SESSION_LIST_PREFLIGHT_ENABLED=true AND the shared yaml row is enabled; the SYNC-232 reload calls this too."""
        from ddp_sync.pipelines.session_list_preflight import run_session_list_preflight_job

        config = self._sync_config.get("openstates_scrape", {})
        cfg = config.get("session_list_preflight", {}) or {}
        if not (self.settings.session_list_preflight_enabled and cfg.get("enabled", False)):
            self._remove_job_if_present("session_list_preflight")
            return
        slh, slm = map(int, cfg.get("sync_time_utc", "13:00").split(":"))

        async def _session_list_preflight_wrapper():
            return await run_session_list_preflight_job(config)

        self._add_job_replacing(
            _session_list_preflight_wrapper,
            trigger=CronTrigger(day_of_week=cfg.get("day_of_week", "sat"), hour=slh, minute=slm, timezone=_UTC),
            id="session_list_preflight",
            name="OpenStates: session lists, read-only pre-flight before the Sunday scrape",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info("session_list_preflight: registered", sync_time=f"{slh:02d}:{slm:02d}")

    def _register_jurisdiction_drift_check_job(self) -> None:
        """OPEN-330: daily check that this host's jurisdiction lists agree with jurisdictions.yaml. Registered
        outside _register_openstates_scrape_jobs for the same reason as the fork check: that method returns early
        on a host whose scrapes are off, and this must still be switchable there. Default-off per-host env flag
        ANDed with the shared yaml gate."""
        from ddp_sync.pipelines.jurisdiction_drift_check import run_jurisdiction_drift_check

        config = self._sync_config.get("openstates_scrape", {})
        drift_cfg = config.get("jurisdiction_drift_check", {})
        if self.settings.jurisdiction_drift_check_enabled and drift_cfg.get("enabled", True):
            drift_time = drift_cfg.get("sync_time_utc", "06:20")
            driftth, driftm = map(int, drift_time.split(":"))

            async def _jurisdiction_drift_check_wrapper():
                return await run_jurisdiction_drift_check(config)

            self._add_job_replacing(
                _jurisdiction_drift_check_wrapper,
                trigger=CronTrigger(hour=driftth, minute=driftm, timezone=_UTC),
                id="jurisdiction_drift_check",
                name="OpenStates: jurisdiction list drift check",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=3600,
            )
            logger.info("jurisdiction_drift_check: registered", sync_time=drift_time)

    def _add_job_replacing(self, func, **kwargs) -> None:
        """add_job that is idempotent whether or not the scheduler has started.

        `replace_existing=True` only replaces jobs in the JOBSTORE. Before start()
        APScheduler holds everything in `_pending_jobs`, and add_job appends there
        without consulting the flag -- so registering twice before start leaves two
        crons for the same id.

        Production does not hit that today (start() registers once, and the cadence
        review re-registers only while running), but "exactly one cron per job" has to
        hold in both states or it is a trap set for whoever calls this next.

        The remove is deliberately confined to the not-yet-started case. On a RUNNING
        scheduler, replace_existing=True already swaps the job in the jobstore in one
        step, and removing first would open a window where the job does not exist --
        so a failure between the two would leave a live jurisdiction unscheduled. There
        is no live schedule to damage before start(), which is the only place the
        remove is needed at all.
        """
        if not self.scheduler.running:
            self._remove_job_if_present(kwargs["id"])
        self.scheduler.add_job(func, **kwargs)

    def _register_cadence_review_job(self, config: dict, startup: bool = False) -> None:
        """Register the daily job that re-decides cadence and applies it live.

        Kept out of _register_openstates_scrape_jobs' body only because that method
        is what this job calls -- re-registering the review job from inside its own
        re-registration is legal here (replace_existing=True) but reads as a loop.
        """
        cadence_cfg = config.get("dynamic_cadence", {})
        if not cadence_cfg.get("enabled", False):
            # Ships dark. The decision logic needs OPEN-139's bills_new figures in the
            # run history before it can decide anything, and on weekly jobs that is
            # weeks of accumulation. Nothing is registered, so nothing can fire.
            logger.info("openstates_cadence_review: disabled in config — skipping")
            self._remove_job_if_present("openstates_cadence_review")
            return

        # 00:30 UTC: after the previous night's runs have recorded their history and
        # before the day's first scrape at 01:00 (patch refresh) / 02:00 (the earliest state),
        # so a cadence decided today takes effect today rather than a day late.
        rh, rm = map(int, cadence_cfg.get("review_time_utc", "00:30").split(":"))

        job_kwargs: dict[str, Any] = {}
        if startup:
            # Catch-up review shortly after boot, then the normal daily cron.
            #
            # Startup registers from the YAML floors and never reads Redis, which is
            # what keeps a Redis outage from leaving anything unscheduled. The cost is
            # that a restart drops any stored escalation back to its floor -- and
            # pm-review was right that on a 00:30 cron, a 03:00 restart would leave a
            # jurisdiction under-scraped for nearly 24 hours. ddp-sync is deployed by a
            # launchctl kickstart, so restarts are routine, not rare.
            #
            # A few minutes of delay rather than immediately: the scheduler has to be
            # running and Redis reachable before the review can do anything useful, and
            # a review that fires into a half-warm process just fails and logs.
            delay = int(cadence_cfg.get("startup_review_delay_s", 300))
            job_kwargs["next_run_time"] = datetime.now(_UTC) + timedelta(seconds=delay)
        else:
            # SYNC-266: a re-registration that is not the startup one (a manifest rollout or a sync_schedule.yaml edit within the
            # first minutes after a restart) must not discard a catch-up review that is still waiting: replacing the job
            # with the bare cron moves its next run to the next 00:30. Keep the pending run when it is sooner than the cron's.
            existing = self.scheduler.get_job("openstates_cadence_review") if self.scheduler.running else None
            pending = getattr(existing, "next_run_time", None)
            cron_next = CronTrigger(hour=rh, minute=rm, timezone=_UTC).get_next_fire_time(None, datetime.now(_UTC))
            if pending is not None and cron_next is not None and pending < cron_next:
                job_kwargs["next_run_time"] = pending

        self._add_job_replacing(
            self._run_cadence_review,
            trigger=CronTrigger(hour=rh, minute=rm, timezone=_UTC),
            id="openstates_cadence_review",
            name="OpenStates: scrape cadence review",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
            **job_kwargs,
        )
        logger.info(
            "openstates_cadence_review: registered",
            review_time=cadence_cfg.get("review_time_utc", "00:30"),
            startup_catch_up=startup,
            escalate_window=cadence_cfg.get("escalate_window", 2),
            quiet_window=cadence_cfg.get("quiet_window", 4),
            excluded=sorted(_cadence_excluded(config)),
        )

    async def _run_cadence_review(self) -> dict[str, Any]:
        """Re-decide every jurisdiction's cadence, persist escalations, apply them live.

        This is the actuation half of OPEN-140. The decision half already exists and is
        pure (services/scrape_cadence.py); this reads the inputs, writes the one output
        that persists, and then re-registers the scrape jobs so the change takes effect
        without a restart -- which was the ticket's only genuine gap, since scheduler.py
        loads its YAML once in __init__ and builds CronTriggers at start().

        Never raises. A review that cannot run must leave the existing schedule exactly
        as it is; the jobs registered from the YAML floors are always a safe state to
        stay in, and refusing to reschedule is strictly better than rescheduling from a
        half-read view of Redis.
        """
        from ddp_sync.pipelines.openstates_scrape import (
            LEGACY_SCRAPE_HISTORY_FLOW,
            SCRAPE_HISTORY_FLOW,
            enrolled_scrape_states,
            state_timing,
        )
        from ddp_sync.services.redis_store import get_redis_store
        from ddp_sync.services.scrape_cadence import cadence_review

        config = self._sync_config.get("openstates_scrape", {})
        cadence_cfg = config.get("dynamic_cadence", {})
        if not cadence_cfg.get("enabled", False):
            return {"success": True, "skipped": "disabled"}

        # SYNC-156: a state the manifest newly scrapes (or pauses) gets (or loses) its job here, without a restart.
        # Before the Redis reads on purpose, so a Redis outage cannot hold it back.
        jobs_synced = self._sync_state_jobs_with_manifest(config)
        for j, why in self._scheduled_skipped.items():  # still held at this review (a skip leaves a state out of the job set, so no re-registration logs it)
            logger.warning("scheduled_scrape_skipped_by_config", state=j, reason="scheduled_skip", detail=why, at="cadence_review")

        excluded = sorted(_cadence_excluded(config))
        escalate_window = cadence_cfg.get("escalate_window", 2)
        quiet_window = cadence_cfg.get("quiet_window", 4)

        # Floors for EVERY scraped state (SYNC-152): who from the manifest, the floor from
        # `openstates_scrape.timing` / `defaults`. A nightly floor cannot be raised, but it is
        # still reviewed, so its history is read and demotion advice is logged like any other.
        states = enrolled_scrape_states(config)
        if states is None:
            logger.error("openstates_cadence_review: the manifest cannot say which states are scraped; "
                         "leaving the current schedule alone")
            return {"success": False, "error": "manifest unreadable"}
        floors: dict[str, str] = {j: state_timing(config, j)["floor"] for j in states}

        # Read and decide for EVERY jurisdiction before writing anything. pm-review
        # found the ordering that matters: with read-decide-write interleaved per
        # jurisdiction, a read that throws on the fourth jurisdiction happens after the
        # first three escalations are already stored, leaving Redis saying nightly while
        # the live schedule stays weekly. Doing all the reads first means a read failure
        # aborts before any write exists to disagree with.
        try:
            redis_store = get_redis_store()
            cadences: dict[str, str] = {}
            verdicts: list[dict[str, Any]] = []

            for jurisdiction, floor in floors.items():
                override = await redis_store.get_scrape_cadence(jurisdiction)
                # SYNC-152: every state's pipeline writes `openstates_scrape:<state>`, whatever
                # its tempo. Until a state has a record there, read its pre-SYNC-152 secondary
                # history instead (that key is no longer written and expires within 30 days).
                history = await redis_store.get_run_history(SCRAPE_HISTORY_FLOW, jurisdiction)
                if not history:
                    history = await redis_store.get_run_history(LEGACY_SCRAPE_HISTORY_FLOW, jurisdiction)

                verdict = cadence_review(
                    jurisdiction=jurisdiction,
                    floor=floor,
                    current_override=override,
                    history=history,
                    escalate_window=escalate_window,
                    quiet_window=quiet_window,
                    excluded=excluded,
                )
                verdicts.append(verdict)
                cadences[jurisdiction] = verdict["effective"]
        except Exception as e:  # noqa: BLE001 — a failed review must not touch the schedule
            logger.error(
                "openstates_cadence_review: could not read — leaving the current "
                "schedule alone",
                error=str(e),
            )
            return {"success": False, "error": str(e)}

        for verdict in verdicts:
            if verdict["action"] != "escalate":
                continue
            jurisdiction = verdict["jurisdiction"]
            try:
                stored = await redis_store.set_scrape_cadence(
                    jurisdiction, verdict["effective"],
                )
            except Exception as e:  # noqa: BLE001
                logger.error(
                    "openstates_cadence_review: escalation write failed",
                    jurisdiction=jurisdiction,
                    error=str(e),
                )
                stored = False
            if not stored:
                # Do not schedule from a decision we could not record: a nightly job
                # with no override behind it would silently revert at the next restart,
                # and a schedule that disagrees with its own stored state is worse than
                # not escalating, because nothing would ever say so. Tomorrow's review
                # makes the same decision again.
                logger.error(
                    "openstates_cadence_review: could not persist an escalation "
                    "— leaving this jurisdiction on its floor",
                    jurisdiction=jurisdiction,
                    cadence=verdict["effective"],
                )
                cadences[jurisdiction] = verdict["previous"]
                verdict["action"] = "none"
                continue
            logger.info(
                "openstates_cadence_review: cadence changed",
                jurisdiction=jurisdiction,
                previous=verdict["previous"],
                effective=verdict["effective"],
                floor=verdict["floor"],
                reason="observed filing activity",
            )

        changed = [v for v in verdicts if v["action"] != "none"]
        # SYNC-266: what the jobs were last registered with, read BEFORE it is overwritten below. After a restart the
        # jobs hold the yaml floors, and a stored override that is already nightly gives a verdict of action "none",
        # so `changed` alone would leave the live job on its floor while memory said nightly. A state the registration
        # did not schedule (held for want of a timing entry) has no entry in `before` and is not drift, and an excluded
        # state is skipped: the registration refuses its nightly, so a hand-written one would differ every day.
        before = dict(self._openstates_cadence)
        drifted = any(before.get(j, c) != c for j, c in cadences.items() if j not in excluded)
        reregister = bool(changed) or drifted
        if not reregister:
            # Record what was resolved, even when nothing changed, so /schedule reports live values.
            self._openstates_cadence = cadences
        else:
            # On success the registration records what it applied; on failure memory keeps `before`, so the next
            # review sees the same difference and tries again.
            # The whole point: re-register so the new cadence is in force now, rather
            # than at the next process restart.
            try:
                self._register_openstates_scrape_jobs(cadences)
            except Exception as e:  # noqa: BLE001 — the docstring's promise, kept
                # Redis now says nightly while the schedule still says weekly. That is
                # the safe direction -- under-scraping, not scraping a WAF-guarded site
                # twice a day -- and it self-heals: the next review, and any restart,
                # re-read the stored override and apply it.
                logger.error(
                    "openstates_cadence_review: could not apply the new schedule; "
                    "the stored cadence will be re-applied at the next review",
                    error=str(e),
                    cadences=cadences,
                )
                return {"success": False, "error": str(e), "cadences": cadences}

        logger.info(
            "openstates_cadence_review: completed",
            reviewed=len(verdicts),
            changed=len(changed),
            rescheduled=reregister,
            cadences=cadences,
            demotion_advice=[v["jurisdiction"] for v in verdicts if v["demotion_advice"]],
        )
        return {
            "success": True,
            "cadences": cadences,
            "changed": [v["jurisdiction"] for v in changed],
            "verdicts": verdicts,
            "jobs_synced": jobs_synced,
        }

    def _config_stamp(self) -> tuple[int, int] | None:
        """SYNC-232: (mtime in ns, size) of sync_schedule.yaml, None when it cannot be read."""
        try:
            st = self.config_path.stat()
        except OSError:
            return None
        return (st.st_mtime_ns, st.st_size)

    def _register_sync_schedule_reload_job(self) -> None:
        """SYNC-232: the one job that keeps the scrape schedule current without a restart: every minute it re-reads
        sync_schedule.yaml when the file changed, and re-runs the scrape registration when its scrape or archive block
        did or when the manifest's scheduled set no longer matches the jobs (`_sync_state_jobs_with_manifest`)."""
        self._add_job_replacing(
            self._reload_sync_schedule,
            trigger=IntervalTrigger(seconds=SCHEDULE_RELOAD_INTERVAL_S),
            id=SCHEDULE_RELOAD_JOB_ID,
            name="OpenStates: reload sync_schedule.yaml and the scraped set",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=SCHEDULE_RELOAD_INTERVAL_S,
        )

    def _read_reloadable_blocks(self, stamp: tuple[int, int]) -> dict[str, Any] | None | bool:
        """The file as it is now; None (logged once per change) when it must not be applied (unreadable or not a mapping,
        a per-state list SYNC-157 moved to the manifest, no `openstates_scrape` block); False when the file changed while
        it was being read (a rewrite in progress: try again at the next tick, nothing is logged or committed)."""
        from ddp_sync.services.jurisdiction_enrollment import check_removed_keys

        try:
            with open(self.config_path) as f:
                new = yaml.safe_load(f)
            if self._config_stamp() != stamp:
                return False
            if not isinstance(new, dict):
                raise TypeError("the file is not a YAML mapping")
            check_removed_keys(new)
            if not isinstance(new.get("openstates_scrape"), dict) or not new["openstates_scrape"]:
                raise ValueError("no openstates_scrape block")
        except Exception as e:  # noqa: BLE001 -- any bad edit means "keep the schedule as it is"
            if self._config_stamp() != stamp:
                return False  # a half-written file fails to parse too: not an error yet
            logger.error("sync_schedule_reload: the changed file was not applied; the schedule is unchanged",
                         path=str(self.config_path), error=str(e))
            return None
        return new

    def _apply_reloaded_config(self, stamp: tuple[int, int]) -> bool:
        """Swap the scrape and archive blocks for the file's current ones. Returns True when this version of the file is
        settled (applied, or refused for good) and False when it must be read again at the next tick. A change to any other
        top-level block is only logged: those jobs were built from the old values at start-up."""
        new = self._read_reloadable_blocks(stamp)
        if new is False:
            return False
        if new is None:
            return True  # refused: not re-read (or re-logged) until the file changes again
        for key in _RELOADED_BLOCKS:
            if new.get(key) != self._sync_config.get(key):
                self._sync_config[key] = new.get(key, {})
                self._reload_pending = True  # cleared only when the jobs were re-registered from them
        others = sorted(k for k in set(new) | set(self._sync_config)
                        if k not in _RELOADED_BLOCKS and new.get(k) != self._sync_config.get(k))
        if others:
            logger.warning("sync_schedule_reload: these blocks changed and need a ddp-sync restart to apply", blocks=others)
        return True

    async def _reload_sync_schedule(self) -> list[str]:
        """SYNC-232: one tick of the reload job. Never raises; a failure leaves the schedule as it was. Re-registration
        replaces jobs in place by id (APScheduler counts running instances per job id, so `max_instances=1` still holds)
        and never touches a pipeline that is running, so it is safe during a load. The file's stamp is committed only when
        its content was settled, and `_reload_pending` stays set until the jobs were re-registered, so a failed
        registration is retried at the next tick rather than lost."""
        try:
            stamp = self._config_stamp()
            if stamp is not None and stamp != self._config_stamp_loaded and self._apply_reloaded_config(stamp):
                self._config_stamp_loaded = stamp
            self._jobs_sync_failed = False
            changed = self._sync_state_jobs_with_manifest(
                self._sync_config.get("openstates_scrape", {}), force=self._reload_pending
            )
            if self._reload_pending and not self._jobs_sync_failed:
                self._register_session_list_preflight_job()  # OPEN-1475: same block, same reload
                self._register_session_date_check_job()  # OPEN-1265: its yaml row lives in the same block; a raise leaves the reload pending
                self._reload_pending = False
            return changed
        except Exception as e:  # noqa: BLE001 -- same promise as the cadence review
            logger.error("sync_schedule_reload: tick failed; the schedule is unchanged", error=str(e))
            return []

    def _sync_state_jobs_with_manifest(self, config: dict, force: bool = False) -> list[str]:
        """SYNC-156: re-run the scrape job registration when the manifest's scraped set no longer matches the
        `openstates_scrape_<state>` jobs, and return the job ids actually added or removed ([] for none or a failure).

        `load_manifest` already re-reads the file when its mtime changes, but registration used to run only at startup
        and on a cadence change, so a resumed state had no job (and a paused one kept its job) until a restart.
        Re-registration is the existing one (same ids, same timing, each state's current effective cadence passed
        back in), so a state already scheduled keeps its trigger. Nothing happens when the sets agree or the manifest
        cannot be read (the review below logs that). Never raises: a failure leaves the schedule as it was.
        """
        from ddp_sync.pipelines.openstates_scrape import (
            enrolled_scrape_states,
            scheduled_start_refusal,
        )

        try:
            states = enrolled_scrape_states(config)
            if states is None:
                self._jobs_sync_failed = force  # SYNC-232: an unreadable manifest cannot re-register; a forced one retries
                return []
            # SYNC-223: a state held for want of a timing entry has no job on purpose, so it is not "missing" here
            states = [j for j in states if not scheduled_start_refusal(config, j)]
            have = set(self._job_ids_with_prefix((SCRAPE_JOB_PREFIX,)))
            if not force and {f"{SCRAPE_JOB_PREFIX}{j}" for j in states} == have:
                return []
            self._register_openstates_scrape_jobs(dict(self._openstates_cadence))
            # What was applied, read back from the scheduler (registration reads the manifest again), not what was asked.
            after = set(self._job_ids_with_prefix((SCRAPE_JOB_PREFIX,)))
        except Exception as e:  # noqa: BLE001 — same promise as the review: never raise, keep the schedule
            self._jobs_sync_failed = True  # SYNC-232: the reload job retries a forced registration at its next tick
            logger.error("openstates_scrape: could not re-register after a manifest change; retried at the next review",
                         error=str(e))
            return []
        logger.info("openstates_scrape: jobs re-registered after a manifest or sync_schedule.yaml change",
                    added=sorted(after - have), removed=sorted(have - after))
        return sorted(after ^ have)

    def _register_mi_cookie_publish_job(self) -> None:
        """OPEN-188: mint Michigan's WAF cookies and publish them to the shared S3 memory
        store on an independent schedule, decoupled from whether a Michigan scrape is
        actually running right now -- see mi_cookie_publish.py's own module docstring for
        why this is a separate schedule rather than reusing the scrape's own pre-seed.

        Config lives under openstates_scrape.mi_cookie_publish, disabled by default so
        nothing mints or publishes unless explicitly turned on.
        """
        from ddp_sync.pipelines.mi_cookie_publish import run_mi_cookie_publish_job

        config = self._sync_config.get("openstates_scrape", {})
        publish_cfg = config.get("mi_cookie_publish", {})
        # SYNC-51: env flag ANDs with the existing (shared, checked-in) YAML gate.
        if not (self.settings.mi_cookie_publish_enabled and publish_cfg.get("enabled", False)):
            logger.info("mi_cookie_publish: disabled — skipping")
            return

        # SYNC-262: the scheduled fire and the start-up catch-up share one lock, so they never mint at the same time, and the
        # catch-up re-reads the file's age after getting it (a fire that just finished makes it fresh).
        publish_lock = asyncio.Lock()

        async def _mi_cookie_publish_wrapper():
            async with publish_lock:
                return await run_mi_cookie_publish_job(config)

        # A real Michigan cookie lives about a year, so this runs monthly on a fixed calendar
        # day (`day_of_month` + `sync_time_utc`), not every N hours. An IntervalTrigger counts
        # from service start and restarts with it, so a 30-day interval would never fire on a
        # host that restarts more often than monthly. `interval_hours` is still honoured when
        # `day_of_month` is absent, so an older config keeps working.
        day_of_month = publish_cfg.get("day_of_month")
        if day_of_month is not None:
            hour, minute = map(int, publish_cfg.get("sync_time_utc", "08:00").split(":"))
            trigger = CronTrigger(day=day_of_month, hour=hour, minute=minute, timezone=_UTC)
            schedule = {"day_of_month": day_of_month, "sync_time_utc": f"{hour:02d}:{minute:02d}"}
            self._schedule_monthly_catch_up(
                "mi_cookie_publish", int(day_of_month), hour, minute, publish_lock, run_mi_cookie_publish_job, config)
        else:
            interval_hours = publish_cfg.get("interval_hours", 6)
            trigger = IntervalTrigger(hours=interval_hours)
            schedule = {"interval_hours": interval_hours}

        self._add_job_replacing(
            _mi_cookie_publish_wrapper,
            trigger=trigger,
            id="mi_cookie_publish",
            name="OpenStates: publish Michigan WAF cookies",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info("mi_cookie_publish: registered", **schedule)

    def _schedule_monthly_catch_up(self, job_id: str, day_of_month: int, hour: int, minute: int, lock: asyncio.Lock, run_job, config) -> None:
        """SYNC-262: one extra run shortly after start-up that catches up a missed monthly fire of the cookie publish
        (pipelines/monthly_catch_up.py). The last successful run is the published file's age (SYNC-261's read_cookie_age).
        Same gating as the job (it is only called once the job is registered); the cron itself is not touched."""
        from ddp_sync.pipelines.monthly_catch_up import monthly_catch_up

        # Judged as of the moment the process started, not when the delayed job runs: a start-up just before a fire leaves that
        # fire to the cron (it is registered in memory right now), so the catch-up never considers it.
        started = datetime.now(_UTC)

        async def _catch_up():
            async with lock:
                return await monthly_catch_up(job_id, day_of_month, hour, minute, _cookie_last_run, lambda: run_job(config),
                                              clock=lambda: started)

        delay = int(self._sync_config.get("openstates_scrape", {}).get("mi_cookie_publish", {}).get("startup_catch_up_delay_s", 60))
        self._add_job_replacing(
            _catch_up,
            trigger=DateTrigger(run_date=datetime.now(_UTC) + timedelta(seconds=delay)),
            id=f"{job_id}_catch_up",
            name="OpenStates: monthly catch-up of the WAF cookie publish (start-up)",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )

        # OPEN-188: the same check once a day, so a failed or missed publish on the 1st is retried the next day and every day after
        # until the file is newer than that fire. Bounded by the same CATCH_UP_WINDOW_DAYS (7): after that the age alert is what
        # tells people. Optional yaml `daily_retry_utc`; absent = no daily retry (start-up catch-up only, as before).
        # Which states: the same manifest set the age alert checks (`cookie_published`, read at each run like the alert does;
        # ddp-sync names no state), so a state that joins the manifest is retried with no change here.
        retry_at = self._sync_config.get("openstates_scrape", {}).get("mi_cookie_publish", {}).get("daily_retry_utc")
        if retry_at:
            retry_hour, retry_minute = map(int, str(retry_at).split(":"))

            async def _daily_retry():
                from ddp_sync.pipelines.mi_cookie_publish import run_cookie_publish_job
                from ddp_sync.pipelines.openstates_scrape import _get_root
                from ddp_sync.services.jurisdiction_enrollment import manifest_codes

                states = manifest_codes("cookie_published", _get_root(config))
                if states is None:
                    logger.warning("cookie publish daily retry: the manifest cannot say which states publish a cookie")
                    return
                for state in states:
                    async with lock:
                        await monthly_catch_up(f"{job_id}:{state}", day_of_month, hour, minute,
                                               lambda now, _s=state: _cookie_last_run(now, _s),
                                               lambda _s=state: run_cookie_publish_job(_s, config))

            self._add_job_replacing(
                _daily_retry,
                trigger=CronTrigger(hour=retry_hour, minute=retry_minute, timezone=_UTC),
                id=f"{job_id}_daily_retry",
                name="OpenStates: daily retry of a failed or missed WAF cookie publish (bounded by the catch-up window)",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=3600,
            )

    def _register_cookie_age_alert_job(self) -> None:
        """SYNC-261: daily read-only check that every published WAF cookie is recent (cookie_age_alert.py). Registered next to the
        publish job but on its own flag: default-off env flag ANDed with the shared yaml gate. Only the host that runs the publish
        job (the Mac) sets COOKIE_AGE_ALERT_ENABLED, so one stale cookie is one alert."""
        from ddp_sync.pipelines.cookie_age_alert import run_cookie_age_alert

        config = self._sync_config.get("openstates_scrape", {})
        age_cfg = config.get("cookie_age_alert", {})
        if not (self.settings.cookie_age_alert_enabled and age_cfg.get("enabled", False)):
            publishes_here = self.settings.mi_cookie_publish_enabled and config.get("mi_cookie_publish", {}).get("enabled", False)
            if age_cfg.get("enabled", False) and publishes_here:
                # OPEN-188: this host publishes the cookie but the host gate is unset, which is how a 105-day-old cookie raised
                # nothing. Loud, once per start-up. (A publish FAILURE still alerts: that is independent of this gate.)
                logger.warning(
                    "cookie_age_alert: OFF on this host although mi_cookie_publish is on (COOKIE_AGE_ALERT_ENABLED is not true): "
                    "a stale published cookie will NOT alert. Set it on the one host that publishes; never on a second host."
                )
            else:
                logger.info("cookie_age_alert: disabled — skipping")
            return
        hour, minute = map(int, age_cfg.get("sync_time_utc", "09:00").split(":"))

        async def _cookie_age_alert_wrapper():
            return await run_cookie_age_alert(config)

        self._add_job_replacing(
            _cookie_age_alert_wrapper,
            trigger=CronTrigger(hour=hour, minute=minute, timezone=_UTC),
            id="cookie_age_alert",
            name="OpenStates: published WAF cookie age alert",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info("cookie_age_alert: registered", sync_time_utc=f"{hour:02d}:{minute:02d}")

    def _register_grantbot_similarity_refresh_job(self) -> None:
        """Register GrantBot's twice-yearly grantee-similarity refresh trigger (AGENTS-128).

        Same shape as the funder-scrape job above and the same CAMS co-location rule: it no-ops
        and logs when CAMS_API_TOKEN isn't configured. CAMS runs the refresh in the background for a
        day or more (recollect stale grant history through Kindora's rate limit, then recompute
        similarity for every funder) and answers 409 if one is already running. It is scheduled in the
        middle of March and September so it has finished before the next monthly funder scrape on the
        1st, which then scores and posts with fresh similarity.
        """
        from ddp_sync.pipelines.grantbot_scrape import run_grantbot_similarity_refresh_job

        config = self._sync_config.get("grantbot_similarity_refresh", {})
        if not (self.settings.grantbot_similarity_refresh_enabled and config.get("enabled", False)):
            logger.info("grantbot_similarity_refresh: disabled — skipping")
            return

        sync_time_str = config.get("sync_time_utc", "07:00")
        hour, minute = map(int, sync_time_str.split(":"))
        day_of_month = config.get("day_of_month", 15)
        months = ",".join(str(m) for m in config.get("months", [3, 9]))

        async def _grantbot_similarity_refresh_wrapper():
            return await run_grantbot_similarity_refresh_job(config, trigger="scheduled")

        self._add_job_replacing(
            _grantbot_similarity_refresh_wrapper,
            trigger=CronTrigger(month=months, day=day_of_month, hour=hour, minute=minute, timezone=_UTC),
            id="grantbot_similarity_refresh",
            name="GrantBot: grantee-similarity refresh (twice yearly)",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info(
            "grantbot_similarity_refresh: registered",
            months=months,
            day_of_month=day_of_month,
            sync_time=sync_time_str,
        )

    def _register_grantbot_scrape_job(self) -> None:
        """Register GrantBot's monthly funder-scrape trigger (SYNC-36).

        AGENTS-54 removes CAMS's own internal cron for this job; this is its
        replacement, following the same YAML enabled/frequency/sync_time_utc
        shape votebot_eval uses for its own
        required config. Unlike that one, every field here has a sensible
        default -- this job takes no per-run parameters at all -- so there's
        no required-key validation before registering, just the enabled gate.

        Mac-Studio-only in effect, not in code: run_grantbot_scrape_job
        itself logs and no-ops when CAMS_API_TOKEN isn't configured, so
        registering this job on a host without CAMS is harmless -- it just
        fires once a month and skips.
        """
        from ddp_sync.pipelines.grantbot_scrape import run_grantbot_scrape_job

        config = self._sync_config.get("grantbot_scrape", {})
        # SYNC-51: env flag ANDs with the existing (shared, checked-in) YAML gate.
        if not (self.settings.grantbot_scrape_enabled and config.get("enabled", False)):
            logger.info("grantbot_scrape: disabled — skipping")
            return

        sync_time_str = config.get("sync_time_utc", "07:00")
        hour, minute = map(int, sync_time_str.split(":"))
        day_of_month = config.get("day_of_month", 1)

        async def _grantbot_scrape_wrapper():
            return await run_grantbot_scrape_job(config, trigger="scheduled")

        self._add_job_replacing(
            _grantbot_scrape_wrapper,
            trigger=CronTrigger(day=day_of_month, hour=hour, minute=minute, timezone=_UTC),
            id="grantbot_scrape",
            name="GrantBot: funder scrape + Kindora enrichment (monthly)",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info(
            "grantbot_scrape: registered",
            day_of_month=day_of_month,
            sync_time=sync_time_str,
        )

    def _register_wikipedia_descriptions_job(self) -> None:
        """Register the Wikipedia paragraph job (SYNC-144, with BROKER-411).

        Two gates, both needed: the shared yaml `wikipedia_descriptions.enabled` and this host's
        WIKIPEDIA_DESCRIPTIONS_ENABLED (default off), so only the host that is told to runs it. On a fixed day
        (`day_of_month`, `sync_time_utc`), one run at a time. SYNC-305: the optional yaml `months` list (the same key
        `grantbot_similarity_refresh` already reads) limits it to those months; absent, it runs every month as before.
        """
        from ddp_sync.pipelines.wikipedia_descriptions import run_wikipedia_descriptions_job

        config = self._sync_config.get("wikipedia_descriptions", {})
        if not (self.settings.wikipedia_descriptions_enabled and config.get("enabled", False)):
            logger.info("wikipedia_descriptions: disabled — skipping")
            return

        hour, minute = map(int, config.get("sync_time_utc", "05:00").split(":"))
        day_of_month = int(config.get("day_of_month", 3))
        months = ",".join(str(m) for m in config["months"]) if config.get("months") else None  # None = every month

        async def _wikipedia_descriptions_wrapper():
            return await run_wikipedia_descriptions_job(config, trigger="scheduled")

        self._add_job_replacing(
            _wikipedia_descriptions_wrapper,
            trigger=CronTrigger(month=months, day=day_of_month, hour=hour, minute=minute, timezone=_UTC),
            id="wikipedia_descriptions",
            name="Wikipedia paragraph for each sitting legislator",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info("wikipedia_descriptions: registered", months=months or "every", day_of_month=day_of_month,
                    sync_time_utc=f"{hour:02d}:{minute:02d}")

    def _register_slack_citations_job(self) -> None:
        """Register the nightly Slack #legislation citation pull (SYNC-127).

        Two gates, both needed: the shared yaml `slack_citations.enabled` and this host's
        SLACK_CITATIONS_ENABLED (default off), so exactly one host runs it.
        """
        from ddp_sync.pipelines.slack_citations import run_slack_citations_job

        config = self._sync_config.get("slack_citations", {})
        if not (self.settings.slack_citations_enabled and config.get("enabled", False)):
            logger.info("slack_citations: disabled — skipping")
            return

        sync_time_str = config.get("sync_time_utc", "09:00")
        hour, minute = map(int, sync_time_str.split(":"))

        async def _slack_citations_wrapper():
            return await run_slack_citations_job(config, trigger="scheduled")

        self._add_job_replacing(
            _slack_citations_wrapper,
            trigger=CronTrigger(hour=hour, minute=minute, timezone=_UTC),
            id="slack_citations",
            name="Slack #legislation citation pull (nightly)",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info("slack_citations: registered", sync_time=sync_time_str, mode=config.get("mode", "report_only"))

    def _register_docker_cleanup_job(self) -> None:
        """Register the nightly Docker cleanup (SYNC-119): ddp-agents' docker-prune.sh.

        Two gates, both needed: the shared yaml `docker_cleanup.enabled` and this host's
        DOCKER_CLEANUP_ENABLED (default off), so only the Mac, the one host with Docker, runs it.
        """
        from ddp_sync.pipelines.docker_cleanup import (
            DEFAULT_TIMEOUT_SECONDS,
            run_docker_cleanup_job,
        )

        config = self._sync_config.get("docker_cleanup", {})
        if not (self.settings.docker_cleanup_enabled and config.get("enabled", False)):
            logger.info("docker_cleanup: disabled — skipping")
            return

        sync_time_str = config.get("sync_time_utc", "06:30")
        hour, minute = map(int, sync_time_str.split(":"))
        timeout_seconds = int(config.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS))
        script_path = self.settings.docker_prune_script

        async def _docker_cleanup_wrapper():
            return await run_docker_cleanup_job(script_path, timeout_seconds=timeout_seconds)

        self._add_job_replacing(
            _docker_cleanup_wrapper,
            trigger=CronTrigger(hour=hour, minute=minute, timezone=_UTC),
            id="docker_cleanup",
            name="Docker cleanup (nightly, Mac only)",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info("docker_cleanup: registered", sync_time=sync_time_str, script=script_path)

    def _register_organization_logo_catch_up_job(self) -> None:
        """Register the weekly organization logo catch-up (SYNC-170): `backfill_organization_logos` over the broker's
        due list, capped per run.

        Two gates, both needed: the shared yaml `organization_logo_catch_up.enabled` and this host's
        ORGANIZATION_LOGO_CATCH_UP_ENABLED (default off), so only the Mac, where LegBot's results and the SVG drawing are,
        runs it, and only once Ramon turns it on.
        """
        from ddp_sync.pipelines.organization_logo import (
            CATCH_UP_DEFAULT_LIMIT,
            run_organization_logo_catch_up_job,
        )

        config = self._sync_config.get("organization_logo_catch_up", {})
        if not (self.settings.organization_logo_catch_up_enabled and config.get("enabled", False)):
            logger.info("organization_logo_catch_up: disabled — skipping")
            return

        sync_time_str = config.get("sync_time_utc", "16:00")
        hour, minute = map(int, sync_time_str.split(":"))
        sync_day = str(config.get("sync_day", "saturday")).lower()
        limit = int(config.get("max_organizations_per_run", CATCH_UP_DEFAULT_LIMIT))
        if limit < 1:
            raise ValueError(f"organization_logo_catch_up.max_organizations_per_run must be 1 or more, got {limit}")

        async def _organization_logo_catch_up_wrapper():
            return await run_organization_logo_catch_up_job(limit=limit)

        self._add_job_replacing(
            _organization_logo_catch_up_wrapper,
            trigger=CronTrigger(day_of_week=sync_day[:3], hour=hour, minute=minute, timezone=_UTC),
            id="organization_logo_catch_up",
            name="Organization logo catch-up (weekly, Mac only)",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info("organization_logo_catch_up: registered", sync_day=sync_day, sync_time=sync_time_str, limit=limit)

    def stop(self) -> None:
        """Stop the scheduler."""
        if not self._is_running:
            return

        self.scheduler.shutdown(wait=True)
        self._is_running = False

        logger.info("Update scheduler stopped")

    def add_callback(self, callback: Callable) -> None:
        """
        Add a callback to be called after updates complete.

        Args:
            callback: Async function to call with update results
        """
        self._update_callbacks.append(callback)

    async def _fetch_webflow_bills(self) -> list[dict]:
        """Fetch all bill items from Webflow CMS via paginated API calls."""
        import httpx

        bills = []
        async with httpx.AsyncClient(timeout=60.0) as client:
            headers = {
                "Authorization": f"Bearer {self.settings.webflow_votebot_api_key}",
                "accept": "application/json",
            }

            offset = 0
            while True:
                response = await client.get(
                    f"https://api.webflow.com/v2/collections/{self.settings.webflow_bills_collection_id}/items",
                    headers=headers,
                    params={"limit": 100, "offset": offset},
                )

                if response.status_code != 200:
                    break

                data = response.json()
                items = data.get("items", [])

                if not items:
                    break

                bills.extend(items)
                offset += 100

                if len(items) < 100:
                    break

        logger.info(f"Fetched {len(bills)} bills from Webflow CMS")
        return bills

    async def _run_daily_bill_sync(self) -> dict[str, Any]:
        """Daily bill sync: shared OpenStates fetch, independent write paths.

        1. Fetches all current-session bills from Webflow CMS
        2. For each bill, fetches latest data from OpenStates (one API call)
        3. Routes the fetched data to enabled write paths:
           - Flow 1: Update Webflow CMS status fields
           - Flow 2: Check for new bill text version, re-ingest to Pinecone if needed
        Each write path has independent error handling — a Flow 2 failure
        does not prevent Flow 1 from succeeding for the same bill.

        Returns:
            Dict with sync results
        """
        from ddp_sync.pipelines.bill_version import BillVersionSyncService
        from ddp_sync.services.redis_store import get_redis_store

        start_time = datetime.utcnow()

        # Read flow config — prefer new bill_sync block, fall back to legacy
        bill_sync_config = self._sync_config.get("bill_sync", {})
        flow1_enabled = bill_sync_config.get("webflow_status", {}).get("enabled", True)
        flow2_enabled = bill_sync_config.get("version_check", {}).get("enabled", True)

        logger.info(
            "Starting daily bill sync",
            flow1_enabled=flow1_enabled,
            flow2_enabled=flow2_enabled,
        )

        if not flow1_enabled and not flow2_enabled:
            return {"success": True, "skipped": "all flows disabled"}

        try:
            version_sync = BillVersionSyncService(self.settings)
            bills = await self._fetch_webflow_bills()

            if flow1_enabled and flow2_enabled:
                # Both flows: shared fetch via sync_bill_versions
                # (internally calls update_bill_status + check_and_reingest_version)
                result = await version_sync.sync_bill_versions(bills)
            elif flow1_enabled:
                # Flow 1 only: lightweight status sync
                result = await version_sync.sync_bill_statuses(bills)
            else:
                # Flow 2 only: version check with Webflow writes disabled
                # Temporarily set skip_webflow_update to suppress Flow 1
                version_sync._config["skip_webflow_update"] = True
                result = await version_sync.sync_bill_versions(bills)

            duration = (datetime.utcnow() - start_time).total_seconds()

            has_problems = result.failed > 0 or result.webflow_patch_failures > 0
            log_fn = logger.warning if has_problems else logger.info
            log_fn(
                "Daily bill sync completed",
                duration_seconds=round(duration, 1),
                flow1_enabled=flow1_enabled,
                flow2_enabled=flow2_enabled,
                total_bills=result.total_bills,
                checked=result.checked,
                updated=result.updated,
                unchanged=result.unchanged,
                no_versions=result.no_versions,
                skipped=result.skipped,
                failed=result.failed,
                chunks_created=result.chunks_created,
                webflow_updates=result.webflow_updates,
                status_updates=result.status_updates,
                webflow_skipped=result.webflow_skipped,
                webflow_patch_failures=result.webflow_patch_failures,
                errors=result.errors[:10] if result.errors else [],
            )

            # Record flow status in Redis
            redis_store = get_redis_store()
            await redis_store.set_flow_status("daily_bill_sync", {
                "flow": "daily_bill_sync",
                "started_at": start_time.isoformat(),
                "completed_at": datetime.utcnow().isoformat(),
                "duration_seconds": round(duration, 1),
                "status": "completed",
                "flow1_enabled": flow1_enabled,
                "flow2_enabled": flow2_enabled,
                "bills_checked": result.checked,
                "flow1_results": {
                    "bills_updated": result.webflow_updates,
                    "bills_skipped": result.webflow_skipped,
                    "bills_failed": result.webflow_patch_failures,
                },
                "flow2_results": {
                    "versions_checked": result.checked,
                    "versions_reingested": result.updated,
                    "bills_failed": result.failed,
                    "chunks_created": result.chunks_created,
                },
                "errors": result.errors[:10] if result.errors else [],
                "trigger": "scheduled",
            })

            # Call callbacks
            for callback in self._update_callbacks:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback({"bill_version_sync": result})
                    else:
                        callback({"bill_version_sync": result})
                except Exception as e:
                    logger.error("Sync callback failed", error=str(e))

            return {
                "success": True,
                "flow1_enabled": flow1_enabled,
                "flow2_enabled": flow2_enabled,
                "duration_seconds": duration,
                "total_bills": result.total_bills,
                "checked": result.checked,
                "updated": result.updated,
                "unchanged": result.unchanged,
                "no_versions": result.no_versions,
                "skipped": result.skipped,
                "failed": result.failed,
                "chunks_created": result.chunks_created,
                "webflow_updates": result.webflow_updates,
                "status_updates": result.status_updates,
                "errors": result.errors[:10] if result.errors else [],
            }

        except Exception as e:
            logger.exception("Daily bill sync failed", error=str(e))
            # Record failure in Redis
            try:
                redis_store = get_redis_store()
                await redis_store.set_flow_status("daily_bill_sync", {
                    "flow": "daily_bill_sync",
                    "started_at": start_time.isoformat(),
                    "completed_at": datetime.utcnow().isoformat(),
                    "status": "failed",
                    "error": str(e),
                    "trigger": "scheduled",
                })
            except Exception:
                pass
            return {
                "success": False,
                "error": str(e),
            }

    async def trigger_openstates_sync(
        self,
        force_all: bool = False,
        webflow_only: bool = False,
    ) -> dict[str, Any]:
        """Manually trigger a bill sync.

        Args:
            force_all: If True, backload all bills (ignores session filtering).
            webflow_only: If True, run Flow 1 only (status sync, no Pinecone).

        Returns:
            Dict with sync results
        """
        logger.info(
            "Manual bill sync triggered",
            force_all=force_all,
            webflow_only=webflow_only,
        )

        if webflow_only:
            return await self.trigger_bill_status_sync(all_sessions=force_all)

        if force_all:
            from ddp_sync.pipelines.bill_sync import BillSyncService

            sync_service = BillSyncService(self.settings)
            bills = await self._fetch_webflow_bills()
            result = await sync_service.backload_all_bills(bills)

            return {
                "success": True,
                "mode": "backload_all",
                "total_bills": result.total_bills,
                "successful": result.successful,
                "failed": result.failed,
                "chunks_created": result.chunks_created,
                "errors": result.errors[:10] if result.errors else [],
            }

        return await self._run_daily_bill_sync()

    async def trigger_bill_status_sync(
        self,
        all_sessions: bool = False,
        jurisdiction: str | None = None,
    ) -> dict[str, Any]:
        """Manually trigger Flow 1: OpenStates → Webflow CMS status sync.

        Args:
            all_sessions: Bypass session filters for backfill
            jurisdiction: Filter to a single state code

        Returns:
            Dict with sync results
        """
        from ddp_sync.pipelines.bill_version import BillVersionSyncService
        from ddp_sync.services.redis_store import get_redis_store

        start_time = datetime.utcnow()
        logger.info(
            "Manual bill status sync triggered (Flow 1 only)",
            all_sessions=all_sessions,
            jurisdiction=jurisdiction,
        )

        try:
            version_sync = BillVersionSyncService(self.settings)
            bills = await self._fetch_webflow_bills()

            result = await version_sync.sync_bill_statuses(
                bills,
                all_sessions=all_sessions,
                jurisdiction=jurisdiction,
            )

            duration = (datetime.utcnow() - start_time).total_seconds()

            # Record flow status in Redis
            redis_store = get_redis_store()
            await redis_store.set_flow_status("webflow_status", {
                "flow": "webflow_status",
                "started_at": start_time.isoformat(),
                "completed_at": datetime.utcnow().isoformat(),
                "duration_seconds": round(duration, 1),
                "status": "completed",
                "all_sessions": all_sessions,
                "jurisdiction": jurisdiction,
                "bills_checked": result.checked,
                "bills_updated": result.webflow_updates,
                "bills_skipped": result.webflow_skipped,
                "bills_failed": result.webflow_patch_failures,
                "trigger": "manual",
            })

            return {
                "success": True,
                "mode": "webflow_status_sync",
                "all_sessions": all_sessions,
                "jurisdiction": jurisdiction,
                "duration_seconds": duration,
                "total_bills": result.total_bills,
                "checked": result.checked,
                "status_updates": result.status_updates,
                "webflow_updates": result.webflow_updates,
                "webflow_skipped": result.webflow_skipped,
                "failed": result.failed,
                "errors": result.errors[:10] if result.errors else [],
            }

        except Exception as e:
            logger.exception("Bill status sync failed", error=str(e))
            return {
                "success": False,
                "error": str(e),
            }

    async def _run_legislator_bills_sync(self) -> dict[str, Any]:
        """
        Run the legislator sync (bills and optionally votes).

        Fetches sponsored bills and voting records for each legislator
        from OpenStates and creates documents for RAG.

        Returns:
            Dict with sync results
        """
        from ddp_sync.ingestion.sources.webflow import WebflowSource
        from ddp_sync.ingestion.metadata import MetadataExtractor
        from ddp_sync.pipelines.legislator_sync import LegislatorSyncService

        start_time = datetime.utcnow()

        try:
            # Get config - prefer new legislator_sync, fall back to legacy legislator_bills
            leg_config = self._sync_config.get("legislator_sync", {})
            if not leg_config:
                leg_config = self._sync_config.get("legislator_bills", {})

            delay_ms = leg_config.get("delay_between_legislators_ms", 500)
            max_per_run = leg_config.get("max_legislators_per_run", 200)

            # Vote sync settings
            sync_votes = leg_config.get("sync_votes", False)
            max_vote_bills = leg_config.get("max_vote_bills_per_legislator", 200)
            vote_session = leg_config.get("vote_session")  # None = current session

            sync_type = "bills + votes" if sync_votes else "bills only"
            logger.info(
                "Starting legislator sync",
                sync_type=sync_type,
                max_per_run=max_per_run,
            )

            # Initialize services
            sync_service = LegislatorSyncService(self.settings)
            webflow = WebflowSource(self.settings, MetadataExtractor())

            # Fetch legislators from Webflow
            legislators = []
            async for doc in webflow.fetch_legislators(limit=0):
                extra = doc.metadata.extra
                legislator = {
                    "openstates_id": doc.metadata.legislator_id,
                    "name": doc.metadata.title,
                    "slug": extra.get("slug", ""),
                    "jurisdiction": doc.metadata.jurisdiction or "us",
                    "party": extra.get("party", ""),
                    "chamber": extra.get("chamber", ""),
                }
                if legislator["openstates_id"]:
                    legislators.append(legislator)

            logger.info(f"Fetched {len(legislators)} legislators from Webflow")

            # Limit per run to avoid timeouts
            if max_per_run > 0 and len(legislators) > max_per_run:
                # Rotate which legislators get synced by using date-based offset
                day_of_year = datetime.utcnow().timetuple().tm_yday
                offset = (day_of_year * max_per_run) % len(legislators)
                legislators = legislators[offset:offset + max_per_run]
                if len(legislators) < max_per_run:
                    # Wrap around
                    legislators.extend(legislators[:max_per_run - len(legislators)])
                logger.info(f"Processing batch of {len(legislators)} legislators (offset {offset})")

            # Override rate limit for paced sync
            sync_service.rate_limit.delay_between_requests_ms = delay_ms

            # Run sync with votes if enabled
            result = await sync_service.sync_all_legislators(
                legislators,
                include_votes=sync_votes,
                vote_session=vote_session,
                max_vote_bills=max_vote_bills,
            )

            duration = (datetime.utcnow() - start_time).total_seconds()

            logger.info(
                "Legislator sync completed",
                sync_type=sync_type,
                duration_seconds=duration,
                total_legislators=result.total_legislators,
                successful=result.successful,
                failed=result.failed,
                total_bills=result.total_bills_found,
                total_votes=result.total_votes_found,
                chunks_created=result.chunks_created,
            )

            # Call callbacks
            for callback in self._update_callbacks:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback({"legislator_sync": result})
                    else:
                        callback({"legislator_sync": result})
                except Exception as e:
                    logger.error("Sync callback failed", error=str(e))

            return {
                "success": True,
                "sync_type": sync_type,
                "duration_seconds": duration,
                "total_legislators": result.total_legislators,
                "successful": result.successful,
                "failed": result.failed,
                "total_bills": result.total_bills_found,
                "total_votes": result.total_votes_found,
                "chunks_created": result.chunks_created,
                "errors": result.errors[:10] if result.errors else [],
            }

        except Exception as e:
            logger.exception("Legislator sync failed", error=str(e))
            return {
                "success": False,
                "error": str(e),
            }

    async def _run_legislator_bio_sync(self) -> dict[str, Any]:
        """Run the scheduled legislator bio + contact sync.

        Mirrors the trigger endpoint's payload-build path: instantiates
        ``LegislatorBioPipeline`` (which lazy-creates the underlying
        services and warms the unitedstates dataset cache idempotently —
        the 24h on-disk cache makes weekly runs cheap after the first).
        Reads ``legislator_bio_sync`` block from sync_schedule.yaml for
        runtime knobs. Errors are logged + re-surfaced in the return
        dict so APScheduler's job history captures them; the orchestrator
        itself wraps per-record errors and Zapier-alerts on its own
        try/finally so this method's catch is just a defensive shell.
        """
        from datetime import date, datetime
        from ddp_sync.pipelines.legislator_bio import (
            BioSyncOptions, LegislatorBioPipeline,
        )

        bio_config = self._sync_config.get("legislator_bio_sync", {})
        start_time = datetime.utcnow()

        try:
            historical_since_str = bio_config.get(
                "historical_since", "2023-01-01"
            )
            try:
                historical_since = date.fromisoformat(historical_since_str)
            except (TypeError, ValueError):
                logger.warning(
                    "Invalid historical_since in config; using 2023-01-01",
                    raw_value=historical_since_str,
                )
                historical_since = date(2023, 1, 1)

            options = BioSyncOptions(
                target=bio_config.get("target", "all"),
                jurisdiction=bio_config.get("jurisdiction"),
                auto_create=bool(bio_config.get("auto_create", False)),
                dry_run=False,
                historical_since=historical_since,
                # Phase-4: scheduler-level wiring for the operator-driven
                # flags. Defaults preserve the "manual operator" behavior
                # (everything off) so a config without these keys keeps
                # the previous semantics. Operator flips upload_photos
                # to true once the dedicated webflow_assets_read_write_key
                # is configured AND a clean monitoring window has passed.
                upload_photos=bool(bio_config.get("upload_photos", False)),
                upload_photos_dry_run=bool(
                    bio_config.get("upload_photos_dry_run", False)
                ),
                strict_schema=bool(bio_config.get("strict_schema", False)),
            )
            logger.info(
                "Starting scheduled legislator bio sync",
                target=options.target,
                jurisdiction=options.jurisdiction,
                auto_create=options.auto_create,
                upload_photos=options.upload_photos,
                strict_schema=options.strict_schema,
            )

            pipeline = LegislatorBioPipeline()
            report = await pipeline.run(options)

            duration = (datetime.utcnow() - start_time).total_seconds()
            # Round-17 fix: explicit metric event for external monitoring
            # to scrape (separate from the orchestrator's per-record logs
            # and from the Zapier alert, which is on a different
            # routing path). success=False fires on aborted runs even
            # though the wrapper itself didn't raise.
            logger.info(
                "Scheduled legislator bio sync complete",
                metric="legislator_bio_sync.scheduled_run_completed",
                success=(not report.aborted) and len(report.errors) == 0,
                duration_seconds=duration,
                items_seen=report.cms_items_seen,
                patched=len(report.would_patch),
                created=len(report.would_create),
                errors=len(report.errors),
                aborted=report.aborted,
                # Phase-4 photo coverage metrics. Always present (zero
                # when upload_photos was disabled) for stable
                # dashboarding.
                photo_uploads_attempted=report.photo_uploads_attempted,
                photo_uploads_succeeded=report.photo_uploads_succeeded,
                photo_uploads_failed=report.photo_uploads_failed,
            )
            return {
                "success": not report.aborted,
                "items_seen": report.cms_items_seen,
                "patched": len(report.would_patch),
                "errors": len(report.errors),
                "aborted": report.aborted,
                "abort_reason": report.abort_reason,
                "duration_seconds": duration,
            }
        except Exception as e:
            logger.exception(
                "Scheduled legislator bio sync failed",
                metric="legislator_bio_sync.scheduled_run_completed",
                success=False,
            )
            return {"success": False, "error": str(e)}

    async def _run_organization_sync(self) -> dict[str, Any]:
        """
        Run the monthly organization sync.

        Fetches all organizations from Webflow CMS and re-ingests them
        into the vector store.

        Returns:
            Dict with sync results
        """
        from ddp_sync.sync.handlers.organization import OrganizationHandler
        from ddp_sync.sync.types import SyncOptions

        start_time = datetime.utcnow()
        logger.info("Starting monthly organization sync")

        try:
            handler = OrganizationHandler(self.settings)
            options = SyncOptions(include_openstates=False)
            result = await handler.sync_batch(options)

            duration = (datetime.utcnow() - start_time).total_seconds()

            logger.info(
                "Monthly organization sync completed",
                duration_seconds=duration,
                processed=result.items_processed,
                successful=result.items_successful,
                failed=result.items_failed,
                chunks_created=result.chunks_created,
            )

            # Call callbacks
            for callback in self._update_callbacks:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback({"organization_sync": result})
                    else:
                        callback({"organization_sync": result})
                except Exception as e:
                    logger.error("Sync callback failed", error=str(e))

            return {
                "success": result.success,
                "duration_seconds": duration,
                "processed": result.items_processed,
                "successful": result.items_successful,
                "failed": result.items_failed,
                "chunks_created": result.chunks_created,
                "errors": result.errors[:10] if result.errors else [],
            }

        except Exception as e:
            logger.exception("Organization sync failed", error=str(e))
            return {
                "success": False,
                "error": str(e),
            }

    async def trigger_organization_sync(self) -> dict[str, Any]:
        """Manually trigger an organization sync."""
        logger.info("Manual organization sync triggered")
        return await self._run_organization_sync()

    async def trigger_legislator_bills_sync(
        self,
        limit: int = 0,
        jurisdiction: str | None = None,
        include_votes: bool | None = None,
        vote_session: str | None = None,
        max_vote_bills: int | None = None,
    ) -> dict[str, Any]:
        """
        Manually trigger a legislator sync (bills and optionally votes).

        Args:
            limit: Maximum legislators to process (0 = use config default)
            jurisdiction: Filter by jurisdiction code (e.g., 'fl', 'us')
            include_votes: Whether to sync votes (None = use config default)
            vote_session: Session filter for votes (None = use config default)
            max_vote_bills: Max bills to check for votes per legislator

        Returns:
            Dict with sync results
        """
        from ddp_sync.ingestion.sources.webflow import WebflowSource
        from ddp_sync.ingestion.metadata import MetadataExtractor
        from ddp_sync.pipelines.legislator_sync import LegislatorSyncService

        # Get config
        leg_config = self._sync_config.get("legislator_sync", {})
        if not leg_config:
            leg_config = self._sync_config.get("legislator_bills", {})

        delay_ms = leg_config.get("delay_between_legislators_ms", 500)

        # Use config defaults if not specified
        if include_votes is None:
            include_votes = leg_config.get("sync_votes", False)
        if vote_session is None:
            vote_session = leg_config.get("vote_session")
        if max_vote_bills is None:
            max_vote_bills = leg_config.get("max_vote_bills_per_legislator", 200)

        sync_type = "bills + votes" if include_votes else "bills only"

        logger.info(
            "Manual legislator sync triggered",
            limit=limit,
            jurisdiction=jurisdiction,
            sync_type=sync_type,
        )

        start_time = datetime.utcnow()

        try:
            # Initialize services
            sync_service = LegislatorSyncService(self.settings)
            webflow = WebflowSource(self.settings, MetadataExtractor())

            # Fetch legislators from Webflow
            legislators = []
            count = 0
            async for doc in webflow.fetch_legislators(limit=0):
                extra = doc.metadata.extra
                legislator = {
                    "openstates_id": doc.metadata.legislator_id,
                    "name": doc.metadata.title,
                    "slug": extra.get("slug", ""),
                    "jurisdiction": doc.metadata.jurisdiction or "us",
                    "party": extra.get("party", ""),
                    "chamber": extra.get("chamber", ""),
                }

                if not legislator["openstates_id"]:
                    continue

                # Filter by jurisdiction if specified
                if jurisdiction:
                    if legislator["jurisdiction"].lower() != jurisdiction.lower():
                        continue

                legislators.append(legislator)
                count += 1

                if limit > 0 and count >= limit:
                    break

            logger.info(f"Processing {len(legislators)} legislators")

            # Override rate limit for paced sync
            sync_service.rate_limit.delay_between_requests_ms = delay_ms

            # Run sync with votes if enabled
            result = await sync_service.sync_all_legislators(
                legislators,
                include_votes=include_votes,
                vote_session=vote_session,
                max_vote_bills=max_vote_bills,
            )

            duration = (datetime.utcnow() - start_time).total_seconds()

            return {
                "success": True,
                "mode": "manual",
                "sync_type": sync_type,
                "duration_seconds": duration,
                "total_legislators": result.total_legislators,
                "successful": result.successful,
                "failed": result.failed,
                "total_bills": result.total_bills_found,
                "total_votes": result.total_votes_found,
                "chunks_created": result.chunks_created,
                "errors": result.errors[:10] if result.errors else [],
            }

        except Exception as e:
            logger.exception("Manual legislator sync failed", error=str(e))
            return {
                "success": False,
                "error": str(e),
            }

    def _register_api_health_check_job(self) -> None:
        """Register the nightly API health check job."""
        from ddp_sync.pipelines.api_health_check import run_api_health_check_job

        config = self._sync_config.get("api_health_check", {})
        # SYNC-51: env flag ANDs with the existing (shared, checked-in) YAML gate.
        if not (self.settings.api_health_check_enabled and config.get("enabled", False)):
            logger.info("api_health_check: disabled — skipping")
            return

        sync_time_str = config.get("sync_time_utc", "09:00")
        hour, minute = map(int, sync_time_str.split(":"))

        self.scheduler.add_job(
            run_api_health_check_job,
            trigger=CronTrigger(hour=hour, minute=minute),
            id="api_health_check",
            name="API health check",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
        logger.info("api_health_check: registered", sync_time=sync_time_str)

    @property
    def is_running(self) -> bool:
        """Check if scheduler is running."""
        return self._is_running

    def get_jobs(self) -> list[dict]:
        """Get information about scheduled jobs."""
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
            })
        return jobs


class UpdateSchedulerFactory:
    """Factory for creating update scheduler instances."""

    _instance: UpdateScheduler | None = None

    @classmethod
    def get_instance(cls, settings: Settings | None = None) -> UpdateScheduler:
        """Get or create a singleton scheduler instance."""
        if cls._instance is None:
            cls._instance = UpdateScheduler(settings)
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Reset the singleton instance."""
        if cls._instance and cls._instance.is_running:
            cls._instance.stop()
        cls._instance = None


def get_scheduler() -> UpdateScheduler | None:
    """Get the current scheduler instance, if any."""
    return UpdateSchedulerFactory._instance
