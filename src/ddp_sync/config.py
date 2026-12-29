"""
Configuration for DDP-Sync.

Priority: AWS Secrets Manager -> .env file -> defaults.
Production uses Secrets Manager. Local dev uses .env.
"""

import dataclasses
import json
import math
import os
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional


def _positive_float(raw: str | None, *, default: float, name: str) -> float:
    """Parse an operator-supplied float that must be > 0 and finite.

    Falls back to `default` on anything unusable rather than raising: a typo
    in a .env should not stop the service starting, and the log line says
    exactly what was ignored. SYNC-39 -- the value this guards is a poll
    interval, where 0 or a negative would busy-loop against CAMS rather than
    poll briskly.
    """
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw)
    except ValueError:
        logging.getLogger(__name__).warning(
            "%s=%r is not a number; using %s", name, raw, default)
        return default
    if not math.isfinite(value) or value <= 0:
        logging.getLogger(__name__).warning(
            "%s=%r must be a finite number greater than 0; using %s",
            name, raw, default)
        return default
    return value


def _positive_int(raw: str | None, *, default: int, name: str) -> int:
    """Parse an operator-supplied int that must be >= 1.

    Same fallback posture as _positive_float above, for the same reason: a
    typo in a .env should not stop the service starting. SYNC-60 -- the
    value this guards is a retry attempt count, where 0 would mean "give up
    without ever calling the retried operation" (surprising -- see the
    caller's own docstring) and a negative is nonsensical; an accidentally
    huge value also has real cost here, since each attempt is a real HTTP
    call plus a backoff sleep, so this logs loudly enough to be noticed
    rather than silently accepting whatever an operator typed.
    """
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        logging.getLogger(__name__).warning(
            "%s=%r is not an integer; using %s", name, raw, default)
        return default
    if value < 1:
        logging.getLogger(__name__).warning(
            "%s=%r must be an integer >= 1; using %s", name, raw, default)
        return default
    return value

logger = logging.getLogger(__name__)

AWS_SECRET_NAME = os.getenv("AWS_SECRET_NAME", "ddp-sync/credentials")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

# Track which source was used
_config_source = "unknown"


@dataclass
class SyncSettings:
    """Settings object for sync code. Mirrors fields from VoteBot's Settings
    that the sync/ingestion/updates code actually references."""

    # Auth
    api_key: str = ""
    ddp_api_key: str = ""  # Bearer token for outbound calls to DDP-API

    # OpenAI
    openai_api_key: str = ""
    openai_embedding_model: str = "text-embedding-3-large"

    # Pinecone
    pinecone_api_key: str = ""
    pinecone_environment: str = "us-east-1"
    pinecone_index_name: str = "votebot-large"
    pinecone_namespace: str = "default"
    # SYNC-89 (PLAN-enterprise-search.md §5.6): index for the NEW embedding path
    # (`pipelines/knowledge_base_embedding.py`), deliberately separate from
    # `pinecone_index_name` above so the legacy path keeps writing `votebot-large` untouched.
    # Empty (the default) means the new path is disabled. The namespace is shared with the
    # legacy setting: the two indexes are separate, so the same name cannot collide.
    knowledge_base_index_name: str = ""

    # External APIs
    congress_api_key: str = ""
    # SYNC-157: there is no public OpenStates API base, key or per-host routing list (OPENSTATES_API_BASE,
    # OPENSTATES_API_KEY, DDP_OPENSTATES_JURISDICTIONS): every OpenStates read goes to this host's own api-v3
    # (services/openstates_route.api_v3). A host that still sets one gets a warning at start-up (REMOVED_ENV).

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Webflow
    webflow_votebot_api_key: str = ""  # Read-only CMS key (CMS:read scope)
    webflow_scheduler_api_key: str = ""  # Write-capable CMS key (CMS:write scope)
    webflow_api_token: str = ""
    webflow_assets_read_write_key: str = ""  # Phase-3: assets:read + assets:write scopes for photo upload pipeline
    webflow_site_id: str = ""
    webflow_bills_collection_id: str = ""
    webflow_jurisdiction_collection_id: str = ""
    webflow_legislators_collection_id: str = ""
    webflow_categories_collection_id: str = ""
    webflow_organizations_collection_id: str = ""

    # Brevo / Voatz (Phase 2)
    brevo_api_key: str = ""
    brevo_rate_limit_rph: int = 36000
    blacklist: list = field(default_factory=list)
    zapier_webhook_url: str = ""
    sync_interval_minutes: int = 30
    organizations: list = field(default_factory=list)

    # Ingestion tuning
    chunk_size: int = 1000
    chunk_overlap: int = 200
    pdf_max_pages: int = 1000

    # App
    environment: str = "production"
    debug: bool = False
    log_level: str = "INFO"
    # SYNC-283: the service's own rotating log file. Empty (the default) = off: lines go to stdout/stderr as before, which on
    # the Mac is one launchd-redirected file that never rotates. Set, every line (stdlib and structlog) goes to this file,
    # rotated at midnight, keeping `log_backup_days` old files.
    log_file: str = ""
    log_backup_days: int = 14

    # SYNC-51 (found building OPEN-193): scheduler.py's start() registers every job it knows
    # about unconditionally the moment a process starts, with zero coordination against any
    # other host also running this same image -- true when ddp-sync ran on exactly one host,
    # not true the moment a second host (the EC2 instance running ddp-broker/api-v3) runs it
    # too. A single blanket on/off switch for the whole scheduler was tried first and rejected:
    # it can only ever be all-or-nothing per host, and the Mac's own start-ddp-sync.sh already
    # needs the scheduler running for real, so a blanket default-off would have required every
    # existing host's startup script to opt back in correctly -- fragile, and the wrong shape
    # regardless once a host needs SOME jobs but not others (this EC2 instance wants
    # openstates_scrape_enabled but not voatz_sync_enabled/webflow_batch_enabled/etc).
    #
    # Every flag below defaults to True -- preserving current behavior exactly, on every
    # existing host, with zero .env changes required there. A host opts a specific task OUT
    # by setting its flag to false in its own .env; sync_schedule.yaml's own per-job `enabled`
    # keys (checked-in, identical across every deployment) are untouched by this and still
    # apply underneath -- both must be true for tasks that have both.
    bill_sync_enabled: bool = True
    legislator_sync_enabled: bool = True
    legislator_bio_sync_enabled: bool = True
    organization_sync_enabled: bool = True
    voatz_sync_enabled: bool = True
    webflow_batch_enabled: bool = True
    votebot_eval_enabled: bool = True
    api_health_check_enabled: bool = True
    openstates_scrape_enabled: bool = True
    # SYNC-153: gated only the weekly archive cron, which is gone; nothing reads it now (kept so a host's env does not break).
    openstates_archive_enabled: bool = True
    # OPEN-320: apply-local-patches.sh refreshes the Mac's live editable openstates checkouts; a
    # host that scrapes through baked-in Fargate images has none, so opts out here.
    openstates_patch_refresh_enabled: bool = True
    mi_cookie_publish_enabled: bool = True
    # SYNC-102: default OFF (unlike the flags above) -- a host must opt in to pulling its checkout.
    openstates_people_pull_enabled: bool = False
    # Daily fork-vs-upstream gap check (fork_upstream_check.py). Default OFF like the people pull:
    # only the Mac Studio instance opts in, so the EC2 instances never run it.
    fork_upstream_check_enabled: bool = False
    # Daily comparison of upstream openstates' session dates with our fork's (session_date_check.py, OPEN-1265). Default OFF:
    # ONE host opts in with SESSION_DATE_CHECK_ENABLED=true (two hosts would each alert the same difference).
    session_date_check_enabled: bool = False
    # Weekly read-only pre-flight of the scrapers' session lists, Saturday (session_list_preflight.py, OPEN-1475). Default OFF:
    # ONE host opts in with SESSION_LIST_PREFLIGHT_ENABLED=true (two hosts would each launch a task and alert the same list).
    session_list_preflight_enabled: bool = False
    # Daily check that this host's jurisdiction lists agree with jurisdictions.yaml (OPEN-330). Default OFF: a host
    # opts in with JURISDICTION_DRIFT_CHECK_ENABLED=true.
    jurisdiction_drift_check_enabled: bool = False
    # SYNC-261: daily age alert for the published WAF cookies. Default OFF: ONE host (the Mac, which also runs the publish job) opts in
    # with COOKIE_AGE_ALERT_ENABLED=true; two hosts would each send the same alert.
    cookie_age_alert_enabled: bool = False
    grantbot_scrape_enabled: bool = True
    grantbot_similarity_refresh_enabled: bool = True
    # SYNC-127: default OFF like the people pull. Exactly one host reads #legislation each night (the
    # Mac, where CAMS is); two would verify every citation twice.
    slack_citations_enabled: bool = False
    # SYNC-144: default OFF. The monthly Wikipedia paragraph job runs on exactly one host (it posts to that host's broker).
    wikipedia_descriptions_enabled: bool = False
    # SYNC-144: optional contact for the Wikipedia job's user agent (Wikipedia asks for one). Set per host, never in code or the repo;
    # empty (the default) leaves the user agent with the web address only.
    wikipedia_contact: str = ""
    # SYNC-119: default OFF. Only the Mac runs Docker (Colima); the EC2 hosts must never try the cleanup.
    docker_cleanup_enabled: bool = False
    # SYNC-170: default OFF. The weekly organization logo catch-up runs only on the Mac (LegBot's results and the SVG
    # drawing are there); Ramon turns it on after the first full catch-up.
    organization_logo_catch_up_enabled: bool = False

    # CAMS (LegBot dispatch — PLAN-legbot.md Phase 3). Local Mac Studio
    # instance only, per Ramon's 2026-07-20 call to run this dispatching
    # from ddp-sync's local instance, not EC2 production — same-box call,
    # no WireGuard hop needed.
    cams_base_url: str = "http://localhost:8000"
    cams_api_token: str = ""
    # CAMS's artifacts/{task_id}/task_result.json directory — read directly
    # off the shared local filesystem rather than a new HTTP endpoint,
    # matching how Agent Smith's own get_task_artifacts tool already reads
    # this same directory in-process. No default — this is a machine-
    # specific absolute path (ddp-agents' working directory); must be set
    # via CAMS_ARTIFACTS_DIR, not guessed.
    cams_artifacts_dir: str = ""
    # SYNC-119: the ddp-agents Docker cleanup script the nightly job runs (machine-specific path).
    docker_prune_script: str = "/Users/agentsmith/Developer/repos/ddp-agents/deployment/scripts/docker-prune.sh"

    # ddp-broker-py (BillArtifact write path — ddp-infra Phase 8). Local Mac
    # Studio dev stack by default (README's port 8080); production points at
    # the real broker host/token via env.
    ddp_broker_api_base: str = "http://localhost:8080"
    ddp_broker_api_token: str = ""
    # SYNC-298: the token ONLY the after-scrape signals to the broker present (bill-event check, scorecard refresh).
    # Separate from ddp_broker_api_token so a host whose global token is a placeholder can send the signals without
    # giving every other broker caller the real key. Empty = the signals are skipped, never sent with the global token.
    ddp_broker_signal_token: str = ""

    # On-demand single-bill dispatch dev/prod broker routing (SYNC-10).
    # Distinct from ddp_broker_api_base above -- every other caller in this
    # process (SYNC-9's batch pipeline, concept-statement dispatch) targets
    # one process-wide broker via that setting. This endpoint is the one
    # call path that must pick between *two* ddp-broker-py instances per
    # request, depending on which environment the original ddp-next caller
    # belongs to (a trusted signal ddp-api stamps onto the forwarded
    # request -- see API-5 -- not something this endpoint trusts from the
    # caller's own request body). Dev defaults to the same local Mac Studio
    # broker ddp_broker_api_base already defaults to, since that's where the
    # real dev ddp-broker-py instance runs today. Prod has no default --
    # must be set explicitly once a real production ddp-broker-py exists.
    ondemand_broker_api_base_dev: str = "http://localhost:8080"
    ondemand_broker_api_token_dev: str = ""
    ondemand_broker_api_base_prod: str = ""
    ondemand_broker_api_token_prod: str = ""

    # Local api-v3 archived-text lookup (ddp-infra PLAN-bill-document-
    # provenance.md, "Real gap found 2026-07-29/30" — OPEN-13). A small,
    # dedicated read against ddp-open-states' own local api-v3 instance
    # (docker-compose.ddp.yml maps its container to host port 8002 on the
    # Mac Studio, same box ddp-sync's LegBot dispatch already runs on — see
    # cams_base_url above). Since SYNC-157 it is also every OpenStates read's
    # base on the Mac (services/openstates_route.api_v3).
    # Originally NOT the site-wide OPENSTATES_API_BASE cutover
    # PLAN-local-openstates-migration.md scopes (Pinecone re-keying,
    # VoteBot, universal ingestion) -- that migration is still out of
    # scope. SYNC-6 (2026-08-11) *does* now reuse this same base/key pair
    # for BillSyncService.fetch_bill_from_openstates(), but only for
    # jurisdictions listed in the (now deleted, SYNC-157) routing list -- a
    # narrow, jurisdiction-scoped routing decision mirroring
    # ddp-broker-py's _get_client_for_jurisdiction(), not the universal
    # cutover.
    # No default key — api-v3's apikey_auth has no dev bypass; must be set
    # (the local dev stack's seeded Profile key is the well-known
    # 00000000-0000-0000-0000-000000000001 sentinel used elsewhere in this
    # project, e.g. ddp-open-states/quality_check.py, start-os-api.sh).
    local_openstates_api_base: str = "http://localhost:8002"
    local_openstates_api_key: str = ""

    # SYNC-59: resolve_touched_sessions' read path for OPEN-193's cloud-owned scrape
    # path, which loads scraped bills into RDS -- a completely separate database from
    # the Mac Studio's local Postgres local_openstates_api_base above points at, which
    # never sees RDS-loaded data. Empty by default: until an RDS-facing api-v3 read
    # replica actually exists and is configured here, a cloud-owned jurisdiction with
    # an ambiguous (unspecified) session_arg -- VA/UT-shaped, both have had two
    # sessions simultaneously active -- safely resolves zero touched sessions (same
    # graceful-empty contract resolve_touched_sessions already documents) rather than
    # this code guessing at a mechanism that isn't deployed yet.
    rds_openstates_api_base: str = ""
    rds_openstates_api_key: str = ""

    # SYNC-59: where the EC2-broker ddp-sync instance (OPEN-193's Fargate/RDS-load
    # path) reaches the Mac Studio's own ddp-sync over the existing WireGuard mesh, to
    # trigger LegBot for a jurisdiction/session a cloud-owned scrape+RDS-load just
    # finished -- the same live pattern ddp-api's proxy already uses to reach the Mac's
    # local api-v3 (API-6, 10.0.0.8:8002). Empty by default (no target configured) --
    # the calling side treats that the same as the feature being off, not an error.
    #
    # Deployment note (/pm-review): legbot_scrape_completion_trigger_enabled below is
    # checked independently on BOTH sides of this call -- once here (this EC2 process,
    # before it ever calls out) and once more inside trigger_scraper_session_pipeline
    # on the Mac Studio's own instance, since these are two separate deployments with
    # their own independent settings/env vars. Enabling it only on the Mac (already the
    # case for the existing in-process scrape hook) does NOT also enable this cloud
    # path -- both instances need their own copy of that flag turned on for a
    # cloud-owned jurisdiction's LegBot trigger to actually fire end-to-end.
    mac_ddp_sync_base_url: str = ""
    # The Bearer token this process presents when calling the Mac's ddp-sync -- the
    # MAC's own configured DDP_SYNC_API_KEY, not this (EC2) process's own api_key
    # above (that one authenticates INCOMING calls to this instance, a different
    # value in general since these are two independent deployments).
    mac_ddp_sync_api_key: str = ""

    # How long legbot_client.py's _dispatch_and_await polls before giving up on a
    # LegBot task. Generous by design, not a tight deadline -- MLX/local-model
    # compute has no per-call cost the way cloud API tokens do, so there's no
    # cost-control reason to cut a still-running task off early. Raised from a
    # hardcoded 120s (LegBot's own latency_estimate is ~60s, so 120s looked like
    # reasonable headroom on paper) after a real 2026-08-15 dev run found 4 of 8
    # bill-artifact dispatches timing out at exactly 120s under back-to-back
    # sequential load on the same local backend -- a guardrail that cost real
    # data (four artifacts silently failed) for no actual cost savings.
    legbot_dispatch_timeout_seconds: float = 1200.0

    # AGENTS-268: how this ddp-sync names itself to CAMS, so `cams status` can say who asked for a LegBot task. A second
    # ddp-sync (a dev sample run from a Claude session) sets its own, for example "dev sample, Onboard New States".
    legbot_requester_label: str = "ddp-sync (Mac)"

    # SYNC-183: the policy_statement step's matching tool (TypeSafe's Jev, api.typesafe.ai). The key is only read where
    # the step runs (the Mac, with CAMS); empty = the step fails per bill ("TYPESAFE_API_KEY is not set") and nothing is
    # written. Never logged and sent only in the Authorization header.
    typesafe_api_key: str = ""
    typesafe_jev_model: str = "jev-latest"
    # SYNC-183: a draft Policy whose best Jev score against the broker's Policy list is at or over this is a match; under
    # it the draft becomes a new Policy under the Concept Jev picks. 0.7 is the value measured in ddp-agents AGENTS-261
    # (a 0.01 move changes about 1 in 100 decisions, so change it only with a new measurement).
    policy_statement_match_cutoff: float = 0.7
    # SYNC-196: a policy_statement run stops starting new bills after this many bills in a row failed on the same
    # dependency (Jev, the broker or LegBot), marks itself partial and alerts once. 0 turns the stop off. A re-run
    # offers exactly the statements that have no match row.
    policy_statement_stop_after_failures: int = 3
    # SYNC-211: how many times ddp-sync may start the SAME background LegBot session run again after a restart. A restart
    # used to mark every such run `lost`; now a run whose request is saved in its Redis record is started again from that
    # request (the broker's coverage and work list skip what is done). After this many restarts of one run it is marked
    # `lost` as before and one alert goes out, so a run that keeps taking ddp-sync down is not brought back forever.
    # 0 turns resuming off (every run is marked `lost` at a restart, as under SYNC-179).
    legbot_session_resume_max: int = 2
    # SYNC-281: a LegBot session run asks the broker ONE bulk question ("which bills of this session lack an artifact for their
    # latest version") instead of checking every bill; the old per-bill walk of the whole session is kept as a periodic full
    # sweep, so a bug in the bulk read can never hide a bill for long. Every this many days a run (per jurisdiction+session) is
    # a full sweep; 0 = every run is (the bulk list is off). One value for every state.
    bill_artifact_full_sweep_days: int = 7
    # SYNC-281: each bulk run re-checks this many random bills the bulk list did NOT include, with the per-bill rules, and
    # logs a WARNING `bulk_candidate_under_inclusion` if any needs work (a finding for the broker route). 0 = off.
    bill_artifact_bulk_audit_bills: int = 50
    # SYNC-281: default OFF. When on, a bulk run and a dry run also read api-v3's latest version of every bill of the session
    # (`GET /ddp/legbot/latest-versions`, OPEN-1788; the api-v3 route has been live since 2026-12-21) and add a bill whose
    # latest upstream version differs from the broker's. To turn it on: set the host environment value
    # `BILL_ARTIFACT_UPSTREAM_PAIRING_ENABLED=true` and restart, after one dry run.
    bill_artifact_upstream_pairing_enabled: bool = False
    # SYNC-199: a draft under the cutoff whose closest Policies score at least the floor goes to LegBot's resolve_policy with
    # the top `shortlist` of them (at most 5). 0 (the default) = the judge is off and the step is exactly as before: it is
    # turned on in the production .env at the SYNC-184 rollout, after AGENTS-272 (LegBot) and BROKER-610 (broker) are
    # deployed. 0.30 is the flag threshold AGENTS-269 measured.
    policy_statement_judge_shortlist: int = 0
    policy_statement_judge_floor: float = 0.30
    # SYNC-218 (AGENTS-299, PLAN-bill-concept-polling 5.4.13): how many of LegBot's `policy_concepts` Concepts Jev is limited to
    # for a draft. 0 (the default) = off: the step is exactly as before (Jev over every Policy, no `policy_concepts` call).
    policy_statement_concept_shortlist: int = 0

    # SYNC-39: how often _dispatch_and_await asks CAMS whether a task has
    # finished. It was a module constant of 5 in legbot_client.py.
    #
    # The dominant cost is latency on every call, not cache loss. Measured on
    # VA 2026S1 (2026-08-27), from CAMS's own mlx_artifact_started ->
    # mlx_artifact_complete timestamps, which are not quantised by this poll:
    #
    #     real generation, warm call   median 1.72s   p90 3.57s   (n=220)
    #     real prefill, cold           median 0.80s   p90 3.11s   (n=88)
    #     client-observed per call     median 5.10s   min 5.10s
    #
    # So roughly 3.4s of every call was this loop sleeping, on 220 calls in an
    # 830s run. That waste is unconditional -- it happens whether or not any
    # cache is ever lost.
    #
    # There is a second, weaker effect. A bill does not learn its own call
    # finished for up to one interval, then spends about another on a broker
    # write and a coverage check before dispatching again, leaving its worker
    # idle while it still needs it; a competing bill polling on the same
    # rhythm claims it, and MLXWorkerSupervisor cannot tell an idle-but-still-
    # needed worker from a free one. That accounted for 13 of 18 cold
    # concept_statements prefills.
    #
    # Do NOT over-claim that effect. Shortening the interval shortens the
    # competitor's cadence too, so the ratio may be preserved and the steal
    # rate may not improve at all. Whether it does is an open question this
    # value exists to let someone answer -- and on a corpus like VA 2026S1 a
    # lost prefill costs under a second anyway. It costs much more on a large
    # bill, where prefill is genuinely expensive, which is where cache
    # retention still matters.
    #
    # 1.0 is chosen to cut the per-call latency, which is the part that is
    # measured and certain. Configurable rather than a constant per this
    # repo's own no-hardcoded-config rule, so it can be tuned and measured
    # without a code change.
    legbot_poll_interval_seconds: float = 1.0

    # AGENTS-42 (2026-08-19): a single 45-call incident (one crashed MLX
    # request wedging LegBot's single-instance MLX pool, ddp-agents'
    # legbot/reasoning.py _MLXInstancePool) burned ~14h of wall-clock time --
    # every task queued behind the stuck request had no way to tell "waiting
    # for a turn" apart from "actively generating" (both read as CAMS task
    # status "running"), so each one burned its full
    # legbot_dispatch_timeout_seconds just sitting in queue with zero chance
    # of ever getting one. legbot_client.py's _dispatch_and_await now splits
    # its poll loop into two phases: this generous ceiling governs from
    # dispatch until ddp-agents' new mlx_generation_started_at marker
    # (cams/api/routes.py TaskResponse) is first observed non-empty --  at
    # that point legbot_dispatch_timeout_seconds takes back over, measured
    # from when generation actually began. Sized to cover a full batch's
    # worth of legitimate queueing (not a tight guardrail, matching this
    # module's existing dispatch-timeout philosophy above) without being
    # unboundable -- a task that never starts generating within this window
    # (whether genuinely still stuck in queue, a non-MLX-routed task that's
    # otherwise hung, or an older CAMS deployed without this field yet) is
    # still given up on and cancelled, not waited on forever.
    legbot_queue_wait_timeout_seconds: float = 3600.0

    # SYNC-60: _dispatch_and_await's status poll (GET /api/v1/tasks/{task_id})
    # retries a TRANSIENT failure -- CAMS unreachable at all (a brief window
    # during a `cams reload`), or CAMS answering with a 5xx (confirmed live
    # 2026-09-11: a 947-bill backfill fired near-simultaneous polls and CAMS
    # returned real 500s 618 times over ~6 minutes; two of the affected bills'
    # answers were later confirmed to have completed successfully on CAMS's
    # side, but ddp-sync had already given up and never came back to collect
    # them) -- against the SAME task_id, rather than treating either as a real
    # task failure. This does NOT retry a genuine task-level failure (CAMS
    # reachable and answering 2xx, task itself failed/timed out) or a non-5xx
    # HTTP error (e.g. a 404 -- no point retrying a task_id CAMS has no
    # record of); see legbot_client.py's _poll_task_status_for_retry.
    #
    # Bounded (not an independent timeout of its own) so a real, sustained
    # outage still falls through to the existing queue-wait/dispatch
    # deadline and its cancel-on-give-up behavior, unchanged -- it just no
    # longer takes a single unlucky poll to get there.
    legbot_poll_retry_max_attempts: int = 5

    # Fixed backoff between retries above, deliberately separate from
    # legbot_poll_interval_seconds (that cadence is tuned for throughput
    # against a healthy CAMS, per this file's own SYNC-39 comment; retrying
    # a transient failure calls for a little more breathing room, not the
    # same brisk interval that could pile onto an already-overloaded CAMS).
    legbot_poll_retry_backoff_seconds: float = 2.0

    # Cap on how many organizations bill_organization_position_research.py's
    # generate_and_store_bill_organization_positions will verify/write per
    # invocation -- a safety valve against a malformed or hallucinated
    # find_bill_positions response driving an unbounded number of
    # verify_bill_position calls, not a realistic per-bill estimate. Raised
    # from a hardcoded 20 (picked from the one real validation run to date,
    # which found 6 organizations for one bill) after a real report that some
    # bills draw hundreds of real supporting/opposing organizations -- the old
    # cap would have silently discarded the vast majority of a high-profile
    # bill's real positions with only a log warning to show for it.
    org_research_max_organizations: int = 500

    # SYNC-107: after a find_bill_positions research run confirms a position for an organization that
    # still has no description (typically a stub the run just created), ask LegBot for its "About"
    # content and save it through the broker. Off until LegBot has the `describe_organization` question
    # type (AGENTS-104); with it off, research runs behave exactly as before.
    organization_content_enabled: bool = False

    # SYNC-161: the logo step after the About step (BROKER-502 stores it, LegBot `judge_logo` AGENTS-240 checks it). A rollout
    # switch, not an approval step (Ramon, 2026-11-14: no staff approval). Off until the broker's logo routes are deployed and
    # CAMS is reloaded onto AGENTS-240; with it off, research runs behave exactly as before.
    organization_logo_enabled: bool = False

    # SYNC-97: the resolve step after verify (PLAN-notifications-alert-engine.md 6.7.4). A newly verified
    # position whose organization is a pipeline-created stub is shown to LegBot's resolve_organization
    # with a shortlist of existing organizations. `off`: nothing is asked. `suggest`: the answer is
    # recorded by the broker and nothing changes. `act`: ddp-sync also asks the broker to apply a
    # non-null answer (the broker's own act setting, off by default, decides whether it may). This only
    # says what ddp-sync ASKS for. Defaults to off (not the ticket's suggest) until the broker's resolve
    # endpoints (BROKER-191) exist; the rollout turns on suggest first.
    organization_resolution_mode: str = "off"

    # SYNC-150: the person resolver (BROKER-441 / AGENTS-220). A newly created stub organization that the broker's
    # candidate check says looks like a person goes to the person resolver instead of the organization one. Same
    # values as organization_resolution_mode, kept separate because people have their own evaluation gate before
    # act (scripts/person_resolution_gate.py) and the broker its own `PERSON_RESOLUTION_ACT_ENABLED`. `off`: nothing.
    person_resolution_mode: str = "off"

    # How many bills run_legbot_pipeline (session_pipeline_runner.py)
    # processes concurrently, instead of one at a time. Bounded, not
    # unbounded -- _process_bill() also fires several non-MLX HTTP calls per
    # bill (a broker coverage check, OpenStates version/archived-text
    # lookups, ensure_bill_exists) that would otherwise all fire at once for
    # however many bills a session has -- potentially thousands -- for no
    # real throughput benefit once only a handful of MLX-LM pool instances
    # (ddp-agents' own LEGBOT_MLX_MAX_INSTANCES) can usefully be busy at the
    # same time. Added after a real live run confirmed the pipeline was
    # strictly sequential: with AGENTS-33/34's demand-based, memory-gated
    # MLX-LM/MLX-VLM instance pool now live in ddp-agents, a caller that only
    # ever has one request in flight can never trigger that pool's scale-up
    # at all, regardless of how much memory or how many bills are queued --
    # defeating the whole point of building it for bulk session backfills.
    #
    # Default is 1 (AGENTS-37, 2026-08-18) -- NOT the 4 this setting first
    # shipped with. The very first real dispatch run under concurrency=4
    # (FL's 2026E session, 20 bills) found that value actively harmful on
    # real hardware: LEGBOT_MLX_MAX_INSTANCES was configured at 3 (one below
    # 4, so the pool was oversubscribed from the first request), and worse,
    # the 3 real MLX-LM instances that did run concurrently thrashed rather
    # than parallelized -- per-bill bill_summary generation went from a
    # 30-50s single-instance sequential baseline to 20-47+ minutes under
    # 3-way concurrent load, a 20-50x slowdown. Confirmed directly against
    # dev ddp-broker-py's own database: zero new BillArtifact rows landed
    # from that run. This matches a risk ddp-agents' own AGENTS-30/33 design
    # docs already flagged as open ("not yet live-validated against real
    # Metal/GPU hardware") -- this was that validation, and the result was
    # bad. Until real concurrent MLX-LM throughput on the target hardware is
    # actually benchmarked and shown safe, defaulting to genuinely sequential
    # behavior (1) is the only value known not to make things worse than the
    # pre-concurrency baseline. Operators may still opt into a higher value
    # via SESSION_PIPELINE_CONCURRENCY once that validation happens -- this
    # is a default change, not a removal of the configurability itself.
    #
    # Does NOT by itself resolve the still-open Phase 8 concern
    # (prioritizing this batch pipeline's own concurrency against Agent
    # Smith's interactive traffic specifically), nor the still-open question
    # of whether legbot_dispatch_timeout_seconds should change given real
    # per-instance latency can apparently exceed 20 minutes under
    # contention -- both remain open, tracked on AGENTS-37.
    session_pipeline_concurrency: int = 1

    # SYNC-209: how many bills of ALL runs together may be in their light phase at once: the coverage reads, the freshness and
    # version lookups, the status reads. Only a bill that then has real model work takes a LegBot slot
    # (`session_pipeline_concurrency`), so a bill that is already covered, and every bill of a dry run, never waits for one.
    # Small on purpose: this is what keeps the broker and api-v3 from being hit by thousands of bills at once. 4 means about
    # 4 bills' reads at a time (each bill is a handful of GETs); raise it only if a long mostly-skipping run is too slow.
    session_pipeline_check_concurrency: int = 4

    # OPEN-275: independent enable flag for the pre-dispatch replica-freshness check
    # (services/replica_freshness.py, ddp-infra PLAN-rds-local-postgres-replication.md §5/§7.7).
    # The code default stays disabled; the host environment decides. It is ON on the host that runs LegBot (the Mac) and
    # OFF on the production EC2 host. The logical-replication subscription it needed exists (OPEN-269/271/275 are Done; the
    # Mac's replica has run as a subscription since mid-December). Turning it on needs an RDS dispatch-time credential on
    # the host (plan §3.4 item 3): without one every bill dispatch fails closed. The replica health script (OPEN-274) has
    # never run live. Whether to keep the per-bill RDS check or delete it is open on SYNC-312 (default if undecided by
    # 2027-01-15: delete it).
    replica_freshness_check_enabled: bool = False

    # Follow-up of 2026-09-13 (Ramon's call, during the FL 2026E production-path
    # test): independent override for JUST the RDS content-hash round-trip inside the
    # freshness check (services/replica_freshness.py) -- deliberately NOT the same flag as
    # replica_freshness_check_enabled above, even though that field's own docstring
    # originally argued against a second flag ("there is no separate ... toggle ... to
    # decouple from"). That reasoning held until OPEN-274's replica health-check script
    # turned out to need its own live RDS credential too (RDS_MONITORING_DATABASE_URL,
    # unset, never actually run against real RDS) -- so "trust the health check instead"
    # doesn't avoid the live-RDS dependency, it just moves it. Decision: drop the live
    # content-hash verification for now and trust logical replication's own mechanics
    # (already verified working, OPEN-270-274), while leaving
    # replica_freshness_check_enabled's own allowlist gate fully intact -- a jurisdiction
    # still has to be on legbot_rds_replica_jurisdiction_allowlist to dispatch at all, this
    # only skips the per-bill RDS query on top of that. Revert (set back to True) once
    # OPEN-274 is properly built out: a real RDS_MONITORING_DATABASE_URL configured and the
    # health-check script actually running on a schedule.
    replica_freshness_content_check_enabled: bool = True

    # OPEN-276 (plan §3.6, §6 step 7): the consumption-side pilot allowlist -- the publication
    # itself (OPEN-271) replicates all 7 tables' current contents for every jurisdiction RDS holds
    # ANY data for, with no per-jurisdiction filter possible (§3.6's own correction: a jurisdiction
    # can have rows present in the local replica before OPEN-193 has actually finished migrating
    # it, e.g. a partial/in-progress load), so gating happens here instead: a bill is only
    # dispatched from the RDS-fed local replica if its jurisdiction is on this allowlist. Empty by
    # default -- deliberately not "trust everything replication has any data for," matching this
    # plan's own §3.6 default ("skip the bill for this pass," not "process bill without proof its
    # jurisdiction is genuinely, currently RDS-fed"). Only checked when
    # replica_freshness_check_enabled is also on (nested inside that same block in
    # _process_bill_inner) -- this list has no effect at all otherwise, so a set of jurisdictions
    # left in this env var doesn't accidentally start gating dispatch before the freshness
    # infrastructure is even live. Comma-separated 2-letter codes, case-insensitive
    # (normalized to uppercase at parse time).
    # SYNC-157: the old env list LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST is gone. Which states LegBot may be sent
    # from the replica is the manifest's `enrollment.legbot_replica` only (session_pipeline_runner._legbot_allowed_codes).
    # SYNC-186: that check no longer depends on replica_freshness_check_enabled (it runs on every bill), and the archive
    # hook and trigger_scraper_session_pipeline refuse a state that is off before a run starts.

    # SYNC-48: independent enable flag for an automated scraper-completion
    # caller of run_legbot_pipeline (pipelines/scraper_triggered_legbot.py).
    # Deliberately NOT the same switch as LEGBOT_ENABLED (ddp-agents/CAMS
    # side) -- that one is the last-resort "stop everything, including
    # manual Agent Smith dispatches" switch and isn't meant to be toggled
    # routinely. This flag pauses only the automated path; manual dispatches
    # via /trigger/bill-artifact-generation are unaffected either way.
    # Defaults to disabled: no automated caller exists yet (see that
    # module's own docstring for what's still a named follow-up), so there
    # is nothing for an operator to opt into today.
    legbot_scrape_completion_trigger_enabled: bool = False

    # SYNC-48/OPEN-292: TTL for the overlap-rejection lock in
    # scraper_triggered_legbot.py, keyed per (jurisdiction, session). Originally a
    # flat, never-renewed ceiling sized at 4 hours from SYNC-37/38/39's 2026-08-27
    # throughput measurements (~25s/bill on a 20-bill session) -- that assumed
    # every dispatch was a bounded batch. OPEN-292: a real full-session sweep
    # (limit=5000, no bill_candidates cap) has no such bound -- MI's real
    # 2025-2026 session took 24-30+ hours, well past the old 4h TTL, leaving the
    # run with zero overlap protection for the majority of its own runtime.
    #
    # Now a lease that gets renewed periodically (see
    # legbot_scrape_completion_trigger_lock_renewal_seconds below) for as long as
    # the pipeline is genuinely still running -- so this value no longer needs to
    # cover a run's full duration, only the gap between one renewal and the next
    # (with margin). Lowered accordingly: a hard-crashed process (no clean
    # shutdown, no more heartbeats) now loses its lock within roughly one TTL
    # window instead of the old 4 hours -- strictly better stale-lock recovery,
    # not a tradeoff against the long-run fix.
    legbot_scrape_completion_trigger_lock_ttl_seconds: int = 600

    # OPEN-292: how often the lease above is renewed while a dispatch is still
    # running (a background task alongside the actual pipeline call -- see
    # scraper_triggered_legbot.py's own docstring on the heartbeat). Comfortably
    # under the TTL (5x margin at these defaults) so one missed tick from a brief
    # Redis blip doesn't let the lock expire out from under a still-live run.
    legbot_scrape_completion_trigger_lock_renewal_seconds: int = 120

    # SYNC-212: one alert when `ddp-sync pause` has been on this many seconds (0 = never alert). Alert only: nothing is resumed.
    # Checked on the background run's 60 s heartbeat (services/run_pause.py), so it fires while a run is waiting behind the pause.
    run_pause_alert_after_seconds: int = 7200

    # SYNC-50: what a real scraper-completion trigger dispatches once it has
    # resolved which session(s) a scrape run touched. It fires for whichever
    # jurisdiction/session a real scrape just resolved, so its defaults have to
    # be jurisdiction-agnostic. Defaults
    # to every recognized artifact type (session_pipeline_runner.ALL_ARTIFACT_TYPES)
    # -- a real 24/7 pipeline has no principled reason to leave one out by default.
    legbot_scrape_completion_trigger_artifact_types: list = field(default_factory=list)

    # SYNC-50 / SYNC-103: per-trigger bill limit. None (the default) means NO limit: every bill
    # in the session is considered. It used to default to 10,000, sized for Virginia's 3,637-bill
    # session, but a cap here is a cut of the session's bill list in api-v3's default order
    # (updated_desc), so on a session larger than the cap (MA 194th: ~11.7k bills, US 119th:
    # ~18.5k) it silently left out the least recently updated bills. Set
    # LEGBOT_SCRAPE_COMPLETION_TRIGGER_LIMIT to a positive integer to cap a host again; a
    # run is then as long as that many bills (about 170 an hour per run at the measured pace).
    legbot_scrape_completion_trigger_limit: int | None = None

    # SYNC-50: concept_statements is part of the standard automated flow, so it is
    # true by default here. include_org_research has no
    # equivalent setting: ddp-infra PLAN-legbot.md §32 Gate 1 item 4 (2026-09-01)
    # decided that explicitly out of scope for automated dispatch, not a knob to
    # reintroduce here -- see _maybe_trigger_legbot_for_scrape's own call site.
    legbot_scrape_completion_trigger_include_concept_statements: bool = True

    # SYNC-50: safety bound on how many bills resolve_touched_sessions() will
    # scan (paginating the local api-v3 instance) before giving up on finding
    # every touched session for one scrape run. Not a limit on what LegBot
    # dispatches -- purely how far this one resolution step looks before
    # settling for whatever sessions it has already found, so a jurisdiction
    # with an unexpectedly enormous single-run diff can't turn session
    # resolution itself into an unbounded scan.
    legbot_scrape_completion_trigger_resolution_max_bills: int = 500

    # Fields that VoteBot code references but are not relevant to sync
    # Included as no-ops to avoid AttributeError during migration
    openai_model: str = ""
    openai_max_tokens: int = 4096
    openai_temperature: float = 0.7
    max_retrieval_chunks: int = 10
    similarity_threshold: float = 0.7
    request_timeout_seconds: int = 30
    max_concurrent_requests: int = 10
    app_name: str = "ddp-sync"
    app_version: str = "0.1.0"
    api_prefix: str = "/ddp-sync/v1"
    allowed_origins: str = "*"


# Backward-compat alias so moved code can use `from ddp_sync.config import Settings`
Settings = SyncSettings


def _load_from_secrets_manager() -> dict | None:
    global _config_source
    try:
        import boto3
        client = boto3.client("secretsmanager", region_name=AWS_REGION)
        response = client.get_secret_value(SecretId=AWS_SECRET_NAME)
        config = json.loads(response["SecretString"])
        _config_source = "secrets_manager"
        logger.info(f"Loaded config from Secrets Manager: {AWS_SECRET_NAME}")
        return config
    except Exception as e:
        logger.warning(f"Secrets Manager unavailable: {e}")
        return None


# SYNC-51: these 12 per-task scheduling flags are deliberately per-HOST -- the whole point is
# that different ddp-sync hosts enable different tasks. They are NOT part of the shared
# `ddp-sync/credentials` Secrets Manager blob every host reads identically (putting one host's
# flag values there would silently override every other host's flags too, since it's the same
# secret). A single source of truth for the env-var name per field, used both by
# _load_from_env() below and by get_settings()'s override pass, so the two can never drift.
_TASK_ENABLE_FLAG_ENV_VARS: dict[str, str] = {
    "bill_sync_enabled": "BILL_SYNC_ENABLED",
    "legislator_sync_enabled": "LEGISLATOR_SYNC_ENABLED",
    "legislator_bio_sync_enabled": "LEGISLATOR_BIO_SYNC_ENABLED",
    "organization_sync_enabled": "ORGANIZATION_SYNC_ENABLED",
    "voatz_sync_enabled": "VOATZ_SYNC_ENABLED",
    "webflow_batch_enabled": "WEBFLOW_BATCH_ENABLED",
    "votebot_eval_enabled": "VOTEBOT_EVAL_ENABLED",
    "api_health_check_enabled": "API_HEALTH_CHECK_ENABLED",
    "openstates_scrape_enabled": "OPENSTATES_SCRAPE_ENABLED",
    "openstates_archive_enabled": "OPENSTATES_ARCHIVE_ENABLED",
    "openstates_patch_refresh_enabled": "OPENSTATES_PATCH_REFRESH_ENABLED",
    "mi_cookie_publish_enabled": "MI_COOKIE_PUBLISH_ENABLED",
    "grantbot_scrape_enabled": "GRANTBOT_SCRAPE_ENABLED",
    "grantbot_similarity_refresh_enabled": "GRANTBOT_SIMILARITY_REFRESH_ENABLED",
    "openstates_people_pull_enabled": "OPENSTATES_PEOPLE_PULL_ENABLED",
    "fork_upstream_check_enabled": "FORK_UPSTREAM_CHECK_ENABLED",
    "session_date_check_enabled": "SESSION_DATE_CHECK_ENABLED",
    "session_list_preflight_enabled": "SESSION_LIST_PREFLIGHT_ENABLED",
    "jurisdiction_drift_check_enabled": "JURISDICTION_DRIFT_CHECK_ENABLED",
    "cookie_age_alert_enabled": "COOKIE_AGE_ALERT_ENABLED",
    "slack_citations_enabled": "SLACK_CITATIONS_ENABLED",
    "wikipedia_descriptions_enabled": "WIKIPEDIA_DESCRIPTIONS_ENABLED",
    "docker_cleanup_enabled": "DOCKER_CLEANUP_ENABLED",
    "organization_logo_catch_up_enabled": "ORGANIZATION_LOGO_CATCH_UP_ENABLED",
}

# SYNC-102: flags that stay off unless the host's environment says "true".
_TASK_FLAGS_DEFAULT_OFF = {"openstates_people_pull_enabled", "fork_upstream_check_enabled", "jurisdiction_drift_check_enabled",
                           "cookie_age_alert_enabled", "session_date_check_enabled", "session_list_preflight_enabled",
                           "slack_citations_enabled", "wikipedia_descriptions_enabled",
                           "docker_cleanup_enabled", "organization_logo_catch_up_enabled"}


def _unit_interval(raw: str | None, *, default: float, name: str) -> float:
    """A score cutoff (SYNC-183): unset or blank = the default, else a number from 0 to 1; anything else raises at
    startup, so a typo can never mean "match everything" (0) or "match nothing" (above 1)."""
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"{name} must be a number from 0 to 1, got {raw!r}") from None
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be a number from 0 to 1, got {raw!r}")
    return value


def _judge_shortlist(raw: str | None) -> int:
    """POLICY_STATEMENT_JUDGE_SHORTLIST (SYNC-199): 0 (the default) keeps the judge off, 1 to 5 turns it on and is how many
    candidates it sees. Unset or blank uses 0; a value that is not a whole number or is negative uses 0 with a warning (a typo
    never switches the judge on); above 5 is cut to 5 (the question takes at most 5)."""
    default, top = 0, 5
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        value = -1
    if value < 0:
        logging.getLogger(__name__).warning("POLICY_STATEMENT_JUDGE_SHORTLIST=%r is not a whole number from 0 to 5; using %s (the judge stays off)", raw, default)
        return default
    return min(value, top)


def _concept_shortlist(raw: str | None) -> int:
    """POLICY_STATEMENT_CONCEPT_SHORTLIST (SYNC-218): 0 (the default) keeps the Concept shortlist off, 1 to 8 turns it on and is how
    many of LegBot's ranked Concepts Jev is limited to (the question answers at most 8). Unset or blank uses 0; a value that is not
    a whole number or is negative uses 0 with a warning (a typo never switches it on); above 8 is cut to 8."""
    default, top = 0, 8
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        value = -1
    if value < 0:
        logging.getLogger(__name__).warning("POLICY_STATEMENT_CONCEPT_SHORTLIST=%r is not a whole number from 0 to 8; using %s (the shortlist stays off)", raw, default)
        return default
    return min(value, top)


def _stop_after_failures(raw: str | None) -> int:
    """POLICY_STATEMENT_STOP_AFTER_FAILURES (SYNC-196): fails safe. Unset, blank, not a whole number or negative uses the
    default 3 (with a warning), so a typo can neither stop the service starting nor silently switch the protection off;
    only an explicit 0 turns the stop-early rule off."""
    default = 3
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        logging.getLogger(__name__).warning("POLICY_STATEMENT_STOP_AFTER_FAILURES=%r is not a whole number; using %s", raw, default)
        return default
    if value < 0:
        logging.getLogger(__name__).warning("POLICY_STATEMENT_STOP_AFTER_FAILURES=%r is negative; using %s (0 turns it off)", raw, default)
        return default
    return value


def _resume_max(raw: str | None) -> int:
    """LEGBOT_SESSION_RESUME_MAX (SYNC-211): fails safe like POLICY_STATEMENT_STOP_AFTER_FAILURES. Unset, blank, not a whole
    number or negative uses the default 2 (with a warning); only an explicit 0 turns resuming off."""
    default = 2
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        logging.getLogger(__name__).warning("LEGBOT_SESSION_RESUME_MAX=%r is not a whole number; using %s", raw, default)
        return default
    if value < 0:
        logging.getLogger(__name__).warning("LEGBOT_SESSION_RESUME_MAX=%r is negative; using %s (0 turns it off)", raw, default)
        return default
    return value


def _non_negative_int(raw: str | None, *, default: int, name: str) -> int:
    """SYNC-281: fails safe like `_resume_max`: unset, blank, not a whole number or negative uses `default` (with a warning);
    an explicit 0 is a real value (it turns the setting off)."""
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        logging.getLogger(__name__).warning("%s=%r is not a whole number; using %s", name, raw, default)
        return default
    if value < 0:
        logging.getLogger(__name__).warning("%s=%r is negative; using %s", name, raw, default)
        return default
    return value


def _parse_trigger_limit(raw: str | None) -> int | None:
    """LEGBOT_SCRAPE_COMPLETION_TRIGGER_LIMIT (SYNC-103): unset or blank = no limit, a positive
    integer = that cap. Anything else raises, so a typo fails at startup instead of quietly
    meaning "unlimited" (or "zero bills"). Shared by _load_from_env() and get_settings()'s
    override pass so the two can never drift."""
    if raw is None or not raw.strip():
        return None
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(
            f"LEGBOT_SCRAPE_COMPLETION_TRIGGER_LIMIT must be a positive integer or empty, got {raw!r}"
        ) from None
    if value <= 0:
        raise ValueError(
            f"LEGBOT_SCRAPE_COMPLETION_TRIGGER_LIMIT must be a positive integer or empty, got {raw!r}"
        )
    return value


def _load_from_env() -> dict:
    """Fallback: build config dict from environment variables."""
    global _config_source
    from dotenv import load_dotenv
    load_dotenv()
    _config_source = "env"
    return {
        "api_key": os.getenv("DDP_SYNC_API_KEY", ""),
        "ddp_api_key": os.getenv("DDP_API_KEY", ""),
        "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
        "openai_embedding_model": os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large"),
        "pinecone_api_key": os.getenv("PINECONE_API_KEY", ""),
        "pinecone_environment": os.getenv("PINECONE_ENVIRONMENT", "us-east-1"),
        "pinecone_index_name": os.getenv("PINECONE_INDEX_NAME", "votebot-large"),
        "pinecone_namespace": os.getenv("PINECONE_NAMESPACE", "default"),
        "knowledge_base_index_name": os.getenv("KNOWLEDGE_BASE_INDEX_NAME", ""),
        "congress_api_key": os.getenv("CONGRESS_API_KEY", ""),
        "redis_url": os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        "webflow_votebot_api_key": os.getenv("WEBFLOW_VOTEBOT_API_KEY", ""),
        "webflow_scheduler_api_key": os.getenv("WEBFLOW_SCHEDULER_API_KEY", ""),
        "webflow_api_token": os.getenv("WEBFLOW_API_TOKEN", ""),
        "webflow_assets_read_write_key": os.getenv("WEBFLOW_ASSETS_READ_WRITE_KEY", ""),
        "webflow_site_id": os.getenv("WEBFLOW_SITE_ID", ""),
        "webflow_bills_collection_id": os.getenv("WEBFLOW_BILLS_COLLECTION_ID", ""),
        "webflow_jurisdiction_collection_id": os.getenv("WEBFLOW_JURISDICTION_COLLECTION_ID", ""),
        "webflow_legislators_collection_id": os.getenv("WEBFLOW_LEGISLATORS_COLLECTION_ID", ""),
        "webflow_categories_collection_id": os.getenv("WEBFLOW_CATEGORIES_COLLECTION_ID", ""),
        "webflow_organizations_collection_id": os.getenv("WEBFLOW_ORGANIZATIONS_COLLECTION_ID", ""),
        "brevo_api_key": os.getenv("BREVO_API_KEY", ""),
        "brevo_rate_limit_rph": int(os.getenv("BREVO_RATE_LIMIT_RPH", "36000")),
        "blacklist": [],
        "zapier_webhook_url": os.getenv("ZAPIER_WEBHOOK_URL", ""),
        "sync_interval_minutes": int(os.getenv("SYNC_INTERVAL_MINUTES", "30")),
        "chunk_size": int(os.getenv("CHUNK_SIZE", "1000")),
        "chunk_overlap": int(os.getenv("CHUNK_OVERLAP", "200")),
        "pdf_max_pages": int(os.getenv("PDF_MAX_PAGES", "1000")),
        "environment": os.getenv("ENVIRONMENT", "production"),
        "debug": os.getenv("DEBUG", "false").lower() == "true",
        "log_level": os.getenv("LOG_LEVEL", "INFO"),
        "log_file": os.getenv("LOG_FILE", ""),
        "log_backup_days": int(os.getenv("LOG_BACKUP_DAYS", "14")),
        **{
            field: os.getenv(
                env_var, "false" if field in _TASK_FLAGS_DEFAULT_OFF else "true"
            ).lower() == "true"
            for field, env_var in _TASK_ENABLE_FLAG_ENV_VARS.items()
        },
        "cams_base_url": os.getenv("CAMS_BASE_URL", "http://localhost:8000"),
        "cams_api_token": os.getenv("CAMS_API_TOKEN", ""),
        "cams_artifacts_dir": os.getenv("CAMS_ARTIFACTS_DIR", ""),
        "wikipedia_contact": os.getenv("WIKIPEDIA_CONTACT", ""),
        "docker_prune_script": os.getenv(
            "DOCKER_PRUNE_SCRIPT", "/Users/agentsmith/Developer/repos/ddp-agents/deployment/scripts/docker-prune.sh"
        ),
        "ddp_broker_api_base": os.getenv("DDP_BROKER_API_BASE", "http://localhost:8080"),
        "ddp_broker_api_token": os.getenv("DDP_BROKER_API_TOKEN", ""),
        "ddp_broker_signal_token": os.getenv("DDP_BROKER_SIGNAL_TOKEN", ""),  # SYNC-298
        "ondemand_broker_api_base_dev": os.getenv("ONDEMAND_BROKER_API_BASE_DEV", "http://localhost:8080"),
        "ondemand_broker_api_token_dev": os.getenv("ONDEMAND_BROKER_API_TOKEN_DEV", ""),
        "ondemand_broker_api_base_prod": os.getenv("ONDEMAND_BROKER_API_BASE_PROD", ""),
        "ondemand_broker_api_token_prod": os.getenv("ONDEMAND_BROKER_API_TOKEN_PROD", ""),
        "local_openstates_api_base": os.getenv("LOCAL_OPENSTATES_API_BASE", "http://localhost:8002"),
        "local_openstates_api_key": os.getenv("LOCAL_OPENSTATES_API_KEY", ""),
        "rds_openstates_api_base": os.getenv("RDS_OPENSTATES_API_BASE", ""),
        "rds_openstates_api_key": os.getenv("RDS_OPENSTATES_API_KEY", ""),
        "mac_ddp_sync_base_url": os.getenv("MAC_DDP_SYNC_BASE_URL", ""),
        "mac_ddp_sync_api_key": os.getenv("MAC_DDP_SYNC_API_KEY", ""),
        "legbot_dispatch_timeout_seconds": float(
            os.getenv("LEGBOT_DISPATCH_TIMEOUT_SECONDS", "1200")
        ),
        # SYNC-183: CAMS's own .env names the key LEGBOT_TYPESAFE_API_KEY; the vendor SDK's name also works.
        "typesafe_api_key": os.getenv("TYPESAFE_API_KEY") or os.getenv("LEGBOT_TYPESAFE_API_KEY", ""),
        "typesafe_jev_model": os.getenv("TYPESAFE_JEV_MODEL", "jev-latest"),
        "policy_statement_match_cutoff": _unit_interval(
            os.getenv("POLICY_STATEMENT_MATCH_CUTOFF"), default=0.7, name="POLICY_STATEMENT_MATCH_CUTOFF"
        ),
        "policy_statement_stop_after_failures": _stop_after_failures(os.getenv("POLICY_STATEMENT_STOP_AFTER_FAILURES")),
        "legbot_session_resume_max": _resume_max(os.getenv("LEGBOT_SESSION_RESUME_MAX")),
        "bill_artifact_full_sweep_days": _non_negative_int(
            os.getenv("BILL_ARTIFACT_FULL_SWEEP_DAYS"), default=7, name="BILL_ARTIFACT_FULL_SWEEP_DAYS"),
        "bill_artifact_bulk_audit_bills": _non_negative_int(
            os.getenv("BILL_ARTIFACT_BULK_AUDIT_BILLS"), default=50, name="BILL_ARTIFACT_BULK_AUDIT_BILLS"),
        "bill_artifact_upstream_pairing_enabled": (
            os.getenv("BILL_ARTIFACT_UPSTREAM_PAIRING_ENABLED", "false").lower() == "true"),
        "policy_statement_judge_shortlist": _judge_shortlist(os.getenv("POLICY_STATEMENT_JUDGE_SHORTLIST")),
        "policy_statement_concept_shortlist": _concept_shortlist(os.getenv("POLICY_STATEMENT_CONCEPT_SHORTLIST")),
        "policy_statement_judge_floor": _unit_interval(
            os.getenv("POLICY_STATEMENT_JUDGE_FLOOR"), default=0.30, name="POLICY_STATEMENT_JUDGE_FLOOR"
        ),
        "legbot_queue_wait_timeout_seconds": float(
            os.getenv("LEGBOT_QUEUE_WAIT_TIMEOUT_SECONDS", "3600")
        ),
        "legbot_poll_retry_max_attempts": _positive_int(
            os.getenv("LEGBOT_POLL_RETRY_MAX_ATTEMPTS"), default=5,
            name="LEGBOT_POLL_RETRY_MAX_ATTEMPTS",
        ),
        # Same hazard _positive_float already guards legbot_poll_interval_
        # seconds against: 0 or negative would busy-loop retries against an
        # already-struggling CAMS instead of backing off.
        "legbot_poll_retry_backoff_seconds": _positive_float(
            os.getenv("LEGBOT_POLL_RETRY_BACKOFF_SECONDS"), default=2.0,
            name="LEGBOT_POLL_RETRY_BACKOFF_SECONDS",
        ),
        # Guarded because this is operator-editable and 0 or a negative would
        # turn the poll loop into a hot loop against CAMS rather than merely
        # polling briskly. Falls back to the default rather than raising: a
        # typo in a .env should not stop the pipeline starting.
        "legbot_poll_interval_seconds": _positive_float(
            os.getenv("LEGBOT_POLL_INTERVAL_SECONDS"), default=1.0,
            name="LEGBOT_POLL_INTERVAL_SECONDS",
        ),
        "org_research_max_organizations": int(
            os.getenv("LEGBOT_ORG_RESEARCH_MAX_ORGANIZATIONS", "500")
        ),
        "organization_content_enabled": (
            os.getenv("LEGBOT_ORGANIZATION_CONTENT_ENABLED", "false").lower() == "true"
        ),
        "organization_logo_enabled": (
            os.getenv("LEGBOT_ORGANIZATION_LOGO_ENABLED", "false").lower() == "true"
        ),
        "organization_resolution_mode": (
            mode if (mode := os.getenv("LEGBOT_ORGANIZATION_RESOLUTION_MODE", "off").strip().lower())
            in ("off", "suggest", "act")
            else "off"
        ),
        "person_resolution_mode": (
            mode if (mode := os.getenv("LEGBOT_PERSON_RESOLUTION_MODE", "off").strip().lower())
            in ("off", "suggest", "act")
            else "off"
        ),
        "session_pipeline_concurrency": int(os.getenv("SESSION_PIPELINE_CONCURRENCY", "1")),
        "session_pipeline_check_concurrency": int(os.getenv("SESSION_PIPELINE_CHECK_CONCURRENCY", "4")),
        "replica_freshness_check_enabled": (
            os.getenv("REPLICA_FRESHNESS_CHECK_ENABLED", "false").lower() == "true"
        ),
        "replica_freshness_content_check_enabled": (
            os.getenv("REPLICA_FRESHNESS_CONTENT_CHECK_ENABLED", "true").lower() == "true"
        ),
        "legbot_scrape_completion_trigger_enabled": (
            os.getenv("LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED", "false").lower() == "true"
        ),
        "legbot_scrape_completion_trigger_lock_ttl_seconds": int(
            os.getenv("LEGBOT_SCRAPE_COMPLETION_TRIGGER_LOCK_TTL_SECONDS", "600")
        ),
        "legbot_scrape_completion_trigger_lock_renewal_seconds": int(
            os.getenv("LEGBOT_SCRAPE_COMPLETION_TRIGGER_LOCK_RENEWAL_SECONDS", "120")
        ),
        "run_pause_alert_after_seconds": int(os.getenv("RUN_PAUSE_ALERT_AFTER_SECONDS", "7200")),
        # SYNC-50. Default mirrors session_pipeline_runner.ALL_ARTIFACT_TYPES exactly --
        # not imported from there to avoid a pipelines-importing-into-config cycle; that
        # module's own assertion (ARTIFACT_DISPATCH_ORDER == ALL_ARTIFACT_TYPES) is what
        # keeps this literal from silently drifting unnoticed if a type is ever added.
        "legbot_scrape_completion_trigger_artifact_types": [
            t.strip()
            for t in os.getenv(
                "LEGBOT_SCRAPE_COMPLETION_TRIGGER_ARTIFACT_TYPES",
                "bill_summary,bill_pros_cons,bill_vote_yes_frame,bill_vote_no_frame,"
                "bill_supporting_orgs,bill_opposing_orgs,bill_impact_analysis,"
                "bill_topics,bill_changelog",
            ).split(",")
            if t.strip()
        ],
        "legbot_scrape_completion_trigger_limit": _parse_trigger_limit(
            os.getenv("LEGBOT_SCRAPE_COMPLETION_TRIGGER_LIMIT")
        ),
        "legbot_scrape_completion_trigger_include_concept_statements": (
            os.getenv(
                "LEGBOT_SCRAPE_COMPLETION_TRIGGER_INCLUDE_CONCEPT_STATEMENTS", "true"
            ).lower()
            == "true"
        ),
        "legbot_scrape_completion_trigger_resolution_max_bills": int(
            os.getenv("LEGBOT_SCRAPE_COMPLETION_TRIGGER_RESOLUTION_MAX_BILLS", "500")
        ),
    }


# SYNC-157: settings that no longer exist. A host that still sets one is warned at start-up (once per process) and the
# value is ignored: the release removes them from each host after the new code is running (removing them first would
# make the OLD code send every state to the public API). Not an error, so a deploy never breaks on a stale env.
REMOVED_ENV = (
    "OPENSTATES_API_BASE",
    "OPENSTATES_API_KEY",
    "DDP_OPENSTATES_JURISDICTIONS",
    "LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST",
)
_removed_env_warned = False


def _warn_removed_env() -> None:
    global _removed_env_warned
    if _removed_env_warned:
        return
    _removed_env_warned = True
    still_set = [name for name in REMOVED_ENV if os.getenv(name) is not None]
    if still_set:
        logger.warning(
            "SYNC-157: these settings no longer exist and are ignored; remove them from this host: %s",
            ", ".join(still_set),
        )


@lru_cache
def get_settings() -> SyncSettings:
    """Load config and return a SyncSettings instance.

    Named get_settings() so moved code that calls
    `from ddp_sync.config import get_settings` works with minimal changes.
    """
    _warn_removed_env()
    raw = _load_from_secrets_manager()
    if raw is None:
        raw = _load_from_env()

    # Build SyncSettings from dict, ignoring unknown keys
    known_fields = {f for f in SyncSettings.__dataclass_fields__}
    filtered = {k: v for k, v in raw.items() if k in known_fields}

    # SYNC-51 (found live on the EC2-broker host, 2026-09-02): the branch above is all-or-
    # nothing between Secrets Manager and .env -- on any host where Secrets Manager succeeds
    # (every EC2 host with an instance role that can reach it, which is most of them),
    # _load_from_env() -- and every os.getenv() call inside it -- never runs at all. That made
    # the 12 per-task flags above permanently inert wherever they're actually needed: setting
    # them in a container's real environment had zero effect, because the code that would read
    # them was never reached. These flags are deliberately per-HOST (the whole point of
    # SYNC-51) and are never part of the shared `ddp-sync/credentials` secret every host reads
    # identically, so unlike every other setting here, they always come from THIS process's own
    # environment when explicitly set, regardless of which branch supplied everything else.
    for field_name, env_var in _TASK_ENABLE_FLAG_ENV_VARS.items():
        env_value = os.getenv(env_var)
        if env_value is not None:
            filtered[field_name] = env_value.lower() == "true"

    # OPEN-193 (found live on the same EC2-broker host, 2026-09-02, verifying the flag fix
    # above): identical bug, different field. redis_url is host-specific in the same way the
    # 12 flags are -- different hosts point at different Redis instances/DBs -- but it isn't
    # one of them, so REDIS_URL set in the container's real environment was silently losing to
    # the `ddp-sync/credentials` secret's own stored redis_url whenever Secrets Manager
    # supplied the base config.
    env_redis_url = os.getenv("REDIS_URL")
    if env_redis_url is not None:
        filtered["redis_url"] = env_redis_url

    # SYNC-59/SYNC-65 (found live on the EC2-broker host, 2026-09-13, verifying PR #148's
    # Mac/EC2 archive-hook split): third instance of the exact same SYNC-51/OPEN-193 bug
    # class above. mac_ddp_sync_base_url and rds_openstates_api_base are per-host resource
    # addresses set only via docker-compose.prod.yml's `environment:` block -- unlike
    # mac_ddp_sync_api_key/rds_openstates_api_key, which flow through fine because they're
    # stored directly in the shared `ddp-sync/credentials` secret Secrets Manager returns.
    # Confirmed live: MAC_DDP_SYNC_BASE_URL/RDS_OPENSTATES_API_BASE were both correctly set
    # in the container's real environment, but get_settings().mac_ddp_sync_base_url /
    # .rds_openstates_api_base both came back "" regardless, since _load_from_env() (the only
    # code that would have read them) never runs on a host where Secrets Manager succeeds.
    # Silent, not crashing: resolve_touched_sessions(api_base="") raises
    # httpx.UnsupportedProtocol, caught by _maybe_trigger_legbot_for_archive's own
    # except Exception and logged -- the archive-completion hook looks like it ran
    # successfully and simply never triggers LegBot, on every EC2-orchestrated archive
    # completion.
    env_mac_ddp_sync_base_url = os.getenv("MAC_DDP_SYNC_BASE_URL")
    if env_mac_ddp_sync_base_url is not None:
        filtered["mac_ddp_sync_base_url"] = env_mac_ddp_sync_base_url
    env_rds_openstates_api_base = os.getenv("RDS_OPENSTATES_API_BASE")
    if env_rds_openstates_api_base is not None:
        filtered["rds_openstates_api_base"] = env_rds_openstates_api_base

    # OPEN-290 (found live on the EC2-broker host, 2026-09-14, verifying the WireGuard-
    # relayed dispatch body OPEN-290 added): fourth instance of the same SYNC-51/OPEN-193
    # bug class above. These four legbot_scrape_completion_trigger_* fields are per-host
    # the same way mac_ddp_sync_base_url/rds_openstates_api_base are -- EC2 and the Mac can
    # legitimately want different artifact_types/limit/include_concept_statements, and until
    # OPEN-290, nothing on EC2 ever needed to resolve them locally (the old /trigger/scraper-
    # session-legbot resolved them entirely on the Mac side, which receives the request).
    # OPEN-290's replacement (_trigger_legbot_session_via_mac_wireguard building its own
    # request body) is the first EC2-side code to read these fields, and found them silently
    # inert: LEGBOT_SCRAPE_COMPLETION_TRIGGER_ARTIFACT_TYPES/_LIMIT/
    # _INCLUDE_CONCEPT_STATEMENTS/_ENABLED set in the container's real environment had zero
    # effect, since _load_from_env() (the only code that would read them) never runs on a
    # host where Secrets Manager succeeds. legbot_scrape_completion_trigger_enabled is
    # included here too even though OPEN-290 didn't newly depend on it -- it's the exact same
    # bug on a sibling field in the same feature area, already load-bearing for whether
    # _maybe_trigger_legbot_for_archive's EC2 branch attempts a WireGuard call at all.
    env_legbot_trigger_enabled = os.getenv("LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED")
    if env_legbot_trigger_enabled is not None:
        filtered["legbot_scrape_completion_trigger_enabled"] = (
            env_legbot_trigger_enabled.lower() == "true"
        )
    env_legbot_trigger_artifact_types = os.getenv(
        "LEGBOT_SCRAPE_COMPLETION_TRIGGER_ARTIFACT_TYPES"
    )
    if env_legbot_trigger_artifact_types is not None:
        filtered["legbot_scrape_completion_trigger_artifact_types"] = [
            t.strip() for t in env_legbot_trigger_artifact_types.split(",") if t.strip()
        ]
    env_legbot_trigger_limit = os.getenv("LEGBOT_SCRAPE_COMPLETION_TRIGGER_LIMIT")
    if env_legbot_trigger_limit is not None:
        filtered["legbot_scrape_completion_trigger_limit"] = _parse_trigger_limit(
            env_legbot_trigger_limit
        )
    env_legbot_trigger_include_concept_statements = os.getenv(
        "LEGBOT_SCRAPE_COMPLETION_TRIGGER_INCLUDE_CONCEPT_STATEMENTS"
    )
    if env_legbot_trigger_include_concept_statements is not None:
        filtered["legbot_scrape_completion_trigger_include_concept_statements"] = (
            env_legbot_trigger_include_concept_statements.lower() == "true"
        )

    # OPEN-292: same SYNC-51/OPEN-193 gap, two more fields in this same area --
    # lock_ttl_seconds was already exposed to _load_from_env() but missing here (an
    # operator's env override was silently inert on any host where Secrets Manager
    # succeeds, same as the four fields above before OPEN-290 caught it), and
    # lock_renewal_seconds is new with this ticket, so it needs this wiring from
    # the start rather than waiting for its own separate discovery.
    env_legbot_trigger_lock_ttl_seconds = os.getenv(
        "LEGBOT_SCRAPE_COMPLETION_TRIGGER_LOCK_TTL_SECONDS"
    )
    if env_legbot_trigger_lock_ttl_seconds is not None:
        filtered["legbot_scrape_completion_trigger_lock_ttl_seconds"] = int(
            env_legbot_trigger_lock_ttl_seconds
        )
    env_legbot_trigger_lock_renewal_seconds = os.getenv(
        "LEGBOT_SCRAPE_COMPLETION_TRIGGER_LOCK_RENEWAL_SECONDS"
    )
    if env_legbot_trigger_lock_renewal_seconds is not None:
        filtered["legbot_scrape_completion_trigger_lock_renewal_seconds"] = int(
            env_legbot_trigger_lock_renewal_seconds
        )

    # SYNC-89: same SYNC-51/OPEN-193 gap, pre-empted rather than found live -- which index the
    # new embedding path writes is per-host (the votebot/ddp-api EC2 instance must never
    # enable it), so the process environment must win over the shared secret.
    env_knowledge_base_index_name = os.getenv("KNOWLEDGE_BASE_INDEX_NAME")
    if env_knowledge_base_index_name is not None:
        filtered["knowledge_base_index_name"] = env_knowledge_base_index_name.strip()

    # SYNC-91 (found live on the EC2-broker host, 2026-10-05, running the organization embedding
    # dry run): the fifth instance of the SYNC-51/OPEN-193 bug class. Which ddp-broker-py a host
    # reaches, and with what token, is per-host (the EC2 host reaches its own broker by public hostname;
    # the Mac has its own), and neither field is in the shared `ddp-sync/credentials` secret, so on a host
    # where Secrets Manager succeeds `ddp_broker_api_base` came back as the `http://localhost:8080` default
    # whatever the container's environment said, and every call to the broker failed to connect. Applied
    # only when the variable is set, so a host that gets these from the secret or the default is unchanged.
    env_ddp_broker_api_base = os.getenv("DDP_BROKER_API_BASE")
    if env_ddp_broker_api_base is not None:
        filtered["ddp_broker_api_base"] = env_ddp_broker_api_base
    env_ddp_broker_api_token = os.getenv("DDP_BROKER_API_TOKEN")
    if env_ddp_broker_api_token is not None:
        filtered["ddp_broker_api_token"] = env_ddp_broker_api_token
    # SYNC-298: same rule for the signal-only token, so a secret-JSON value can never shadow the container's env.
    env_ddp_broker_signal_token = os.getenv("DDP_BROKER_SIGNAL_TOKEN")
    if env_ddp_broker_signal_token is not None:
        filtered["ddp_broker_signal_token"] = env_ddp_broker_signal_token

    return SyncSettings(**filtered)


_LEGACY_INDEX_NAME = "votebot-large"  # never a valid knowledge-base target, whatever pinecone_index_name says


def knowledge_base_settings(settings: SyncSettings) -> SyncSettings:
    """SYNC-89: a copy of `settings` whose `pinecone_index_name` is the new knowledge-base
    index, for handing to `IngestionPipeline` / `VectorStoreService` (which read only
    `pinecone_index_name`). Refuses to build when the new setting is unset or equals the
    legacy index, so the new path can never silently write `votebot-large`."""
    name = (settings.knowledge_base_index_name or "").strip()
    if not name:
        raise ValueError("knowledge_base_index_name is unset; the knowledge-base path is disabled")
    if name == settings.pinecone_index_name or name == _LEGACY_INDEX_NAME:
        raise ValueError(
            f"knowledge_base_index_name must not be the legacy index ({name!r})"
        )
    return dataclasses.replace(settings, pinecone_index_name=name)


def get_config_source() -> str:
    """Return which config source was used (for health check)."""
    # Ensure config has been loaded
    get_settings()
    return _config_source
