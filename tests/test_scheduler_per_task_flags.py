"""Scheduler wiring tests for SYNC-51's per-task .env flags.

Light-touch, matching test_scheduler_bio_sync.py's own established convention for this
module (no other broad coverage exists) -- these pin that each flag actually gates its own
job(s), that unrelated jobs are untouched by one flag, and that a flag with an existing
(shared, checked-in) YAML gate ANDs with it rather than replacing it.
"""

from __future__ import annotations

import tempfile
import textwrap
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ddp_sync.scheduler import UpdateScheduler


def _settings(**overrides) -> MagicMock:
    """A settings MagicMock with every SYNC-51 flag explicitly True (the documented
    default), overridden per-test. Explicit rather than relying on MagicMock's own
    attribute-access-returns-truthy behavior -- these tests are exactly the ones that
    need to tell True apart from False, not just "truthy"."""
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    settings.bill_sync_enabled = True
    settings.legislator_sync_enabled = True
    settings.legislator_bio_sync_enabled = True
    settings.organization_sync_enabled = True
    settings.voatz_sync_enabled = True
    settings.webflow_batch_enabled = True
    settings.votebot_eval_enabled = True
    settings.api_health_check_enabled = True
    settings.openstates_scrape_enabled = True
    settings.openstates_archive_enabled = True
    settings.openstates_patch_refresh_enabled = True
    settings.mi_cookie_publish_enabled = True
    for key, value in overrides.items():
        setattr(settings, key, value)
    return settings


def _scheduler_with_yaml(yaml_text: str, **settings_overrides) -> UpdateScheduler:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(textwrap.dedent(yaml_text))
        path = Path(f.name)
    return UpdateScheduler(settings=_settings(**settings_overrides), config_path=path)


@pytest.mark.asyncio
async def test_bill_sync_enabled_false_skips_the_job_that_had_no_yaml_gate_at_all():
    """daily_bill_sync had zero gate before SYNC-51 -- the env flag is the only thing
    that can ever skip it."""
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        """,
        bill_sync_enabled=False,
    )
    sched.start()
    try:
        ids = {j.id for j in sched.scheduler.get_jobs()}
        assert "daily_bill_sync" not in ids
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_bill_sync_enabled_default_true_registers_the_job():
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        """
    )
    sched.start()
    try:
        ids = {j.id for j in sched.scheduler.get_jobs()}
        assert "daily_bill_sync" in ids
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_voatz_sync_enabled_false_skips_only_voatz_jobs_not_webflow():
    """The two flags inside _register_ddp_api_jobs() must be independent -- a host
    opting out of Voatz must not lose Webflow, and vice versa."""
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        """,
        voatz_sync_enabled=False,
    )
    sched.start()
    try:
        ids = {j.id for j in sched.scheduler.get_jobs()}
        assert "voatz_user_sync" not in ids
        assert "voatz_full_sync" not in ids
        assert "webflow_fill_session_code" in ids
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_webflow_batch_enabled_false_skips_only_webflow_jobs_not_voatz():
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        """,
        webflow_batch_enabled=False,
    )
    sched.start()
    try:
        ids = {j.id for j in sched.scheduler.get_jobs()}
        assert "webflow_fill_session_code" not in ids
        assert "webflow_bill_org_sync" not in ids
        assert "voatz_user_sync" in ids
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_mi_cookie_publish_enabled_false_overrides_yaml_enabled_true():
    """The env flag must AND with the existing YAML gate, not be ignored in its
    presence -- this is the actual SYNC-51 scenario: a shared, checked-in
    sync_schedule.yaml says enabled: true for every deployment, but one host's own
    .env opts out."""
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        openstates_scrape:
          enabled: true
          mi_cookie_publish:
            enabled: true
            interval_hours: 6
        """,
        mi_cookie_publish_enabled=False,
    )
    sched.start()
    try:
        ids = {j.id for j in sched.scheduler.get_jobs()}
        assert not any("mi_cookie" in job_id for job_id in ids)
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_mi_cookie_publish_enabled_true_still_requires_yaml_enabled_true():
    """The reverse direction of the AND: the env flag defaulting True must not make
    mi_cookie_publish run when the shared YAML itself has it disabled (the documented
    default, OPEN-188 -- disabled until explicitly turned on)."""
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        openstates_scrape:
          enabled: true
          mi_cookie_publish:
            enabled: false
        """
    )
    sched.start()
    try:
        ids = {j.id for j in sched.scheduler.get_jobs()}
        assert not any("mi_cookie" in job_id for job_id in ids)
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_a_leftover_session_pipeline_batch_block_registers_nothing():
    """SYNC-135: the weekly session_pipeline_batch job is removed. A host whose YAML still has
    an enabled block for it must not register a job."""
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        session_pipeline_batch:
          enabled: true
          jurisdiction_iso2: "FL"
          session_code: "2026F"
          artifact_types: ["bill_summary"]
          limit: 10
        """
    )
    sched.start()
    try:
        ids = {j.id for j in sched.scheduler.get_jobs()}
        assert "session_pipeline_batch" not in ids
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_patch_refresh_enabled_false_skips_only_the_patch_job(tmp_path, monkeypatch):
    """OPEN-320: the EC2 host scrapes through Fargate, has no live editable checkouts to
    refresh, and the shared YAML says patch_refresh.enabled: true for every host -- so the
    env flag is the only way to opt that one job out without also dropping the scrapes."""
    from ddp_sync.services import jurisdiction_enrollment as je

    je._cache.clear()
    (tmp_path / "jurisdictions.yaml").write_text("wa: {status: live}\n")
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))  # SYNC-152: who is scraped is the manifest
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        openstates_scrape:
          enabled: true
          patch_refresh:
            enabled: true
            sync_time_utc: "01:00"
          timing:
            wa: {floor: nightly, start_utc: "02:30"}
        """,
        openstates_patch_refresh_enabled=False,
    )
    sched.start()
    try:
        ids = {j.id for j in sched.scheduler.get_jobs()}
        assert "openstates_patch_refresh" not in ids
        assert "openstates_scrape_wa" in ids
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_patch_refresh_enabled_true_still_registers_the_job():
    """The default (every existing host, the Mac included) is unchanged."""
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        openstates_scrape:
          enabled: true
          patch_refresh:
            enabled: true
            sync_time_utc: "01:00"
        """
    )
    sched.start()
    try:
        ids = {j.id for j in sched.scheduler.get_jobs()}
        assert "openstates_patch_refresh" in ids
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_mi_cookie_publish_day_of_month_schedules_a_monthly_utc_cron():
    """A real Michigan cookie lasts about a year, so the publish is monthly on a calendar day.
    An interval timer restarts with the service, so it cannot express "monthly" safely."""
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        openstates_scrape:
          enabled: true
          mi_cookie_publish:
            enabled: true
            day_of_month: 1
            sync_time_utc: "08:00"
        """
    )
    sched.start()
    try:
        job = sched.scheduler.get_job("mi_cookie_publish")
        assert job is not None
        fields = {f.name: str(f) for f in job.trigger.fields}
        assert fields["day"] == "1"
        assert fields["hour"] == "8"
        assert fields["minute"] == "0"
        assert str(job.trigger.timezone) == "UTC"
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_mi_cookie_publish_without_day_of_month_keeps_the_interval_schedule():
    """An older config that only sets interval_hours must keep working unchanged."""
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        openstates_scrape:
          enabled: true
          mi_cookie_publish:
            enabled: true
            interval_hours: 6
        """
    )
    sched.start()
    try:
        job = sched.scheduler.get_job("mi_cookie_publish")
        assert job is not None
        assert job.trigger.interval.total_seconds() == 6 * 3600
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_webflow_batch_never_registers_the_org_merge():
    """SYNC-113: the Webflow organization merge (which deleted organizations in Webflow) is
    retired; organization de-duplication belongs to ddp-broker-py. With the Webflow batch on,
    the other batch jobs still register and no merge job does."""
    sched = _scheduler_with_yaml(
        """
        bill_sync:
          sync_time_utc: "04:00"
        """,
    )
    sched.start()
    try:
        webflow_ids = {j.id for j in sched.scheduler.get_jobs() if j.id.startswith("webflow_")}
        assert webflow_ids == {
            "webflow_fill_session_code",
            "webflow_fill_map_url",
            "webflow_bill_org_sync",
            "webflow_org_about_parse",
            "webflow_check_org_missing",
            "webflow_find_duplicates",
        }
    finally:
        sched.stop()


# --- SYNC-261: the cookie-age alert is its own flag, default off, ANDed with its yaml gate -----------------

_AGE_YAML = """
        openstates_scrape:
          cookie_age_alert:
            enabled: true
            sync_time_utc: "09:00"
"""


@pytest.mark.asyncio
async def test_cookie_age_alert_registers_only_with_its_env_flag_and_the_yaml_gate():
    on = _scheduler_with_yaml(_AGE_YAML, cookie_age_alert_enabled=True)
    off = _scheduler_with_yaml(_AGE_YAML, cookie_age_alert_enabled=False)
    no_yaml = _scheduler_with_yaml("openstates_scrape: {}\n", cookie_age_alert_enabled=True)
    for sched, expected in ((on, True), (off, False), (no_yaml, False)):
        sched.start()
        try:
            assert ("cookie_age_alert" in {j.id for j in sched.scheduler.get_jobs()}) is expected
        finally:
            sched.stop()


def test_cookie_age_alert_flag_defaults_off_and_has_its_env_name():
    from ddp_sync import config

    assert config.SyncSettings.cookie_age_alert_enabled is False
    assert config._TASK_ENABLE_FLAG_ENV_VARS["cookie_age_alert_enabled"] == "COOKIE_AGE_ALERT_ENABLED"
    assert "cookie_age_alert_enabled" in config._TASK_FLAGS_DEFAULT_OFF
