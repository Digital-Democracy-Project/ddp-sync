"""On-demand trigger endpoints for scheduled jobs."""

import asyncio
import logging
import re
from dataclasses import asdict
from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from ddp_sync.api.auth import api_key_auth
from ddp_sync.config import get_settings
from ddp_sync.services.jurisdiction_enrollment import is_valid_key

router = APIRouter()
logger = logging.getLogger(__name__)
# SYNC-258: the answer to a key that is not shaped like a manifest key (jurisdiction_enrollment.is_valid_key).
_BAD_KEY = "jurisdiction must be a manifest key: lowercase letters, digits and single hyphens, starting with a letter"


@router.post("/trigger/user-sync")
async def trigger_user_sync(token: str = Depends(api_key_auth)):
    """Trigger incremental Voatz -> Brevo user sync."""
    try:
        from ddp_sync.pipelines.voatz_brevo import run_sync_job
        await asyncio.get_event_loop().run_in_executor(None, run_sync_job)
        return {"status": "completed", "job": "user_sync"}
    except Exception as e:
        logger.error(f"User sync trigger failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/trigger/full-sync")
async def trigger_full_sync(token: str = Depends(api_key_auth)):
    """Trigger full-attribute Voatz -> Brevo sync."""
    try:
        from ddp_sync.pipelines.voatz_brevo import run_full_sync_job
        await asyncio.get_event_loop().run_in_executor(None, run_full_sync_job)
        return {"status": "completed", "job": "full_sync"}
    except Exception as e:
        logger.error(f"Full sync trigger failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/trigger/bill-version-check")
async def trigger_bill_version_check(token: str = Depends(api_key_auth)):
    """Trigger the daily bill version check (status updates to Webflow CMS)."""
    try:
        from ddp_sync.scheduler import get_scheduler
        scheduler = get_scheduler()
        if not scheduler:
            raise HTTPException(status_code=503, detail="Scheduler not initialized")
        result = await scheduler.trigger_openstates_sync(force_all=False)
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Bill version check trigger failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/trigger/bill-status-sync")
async def trigger_bill_status_sync(
    all_sessions: bool = False,
    jurisdiction: str | None = None,
    token: str = Depends(api_key_auth),
):
    """Sync OpenStates → Webflow CMS status fields only (no Pinecone).

    Lightweight alternative to bill-version-check that only updates
    status, status-date, status-chamber, and gov-url in Webflow CMS.

    Query params:
        all_sessions: Bypass session filters for backfill (default false)
        jurisdiction: Filter to a single state code (e.g. FL)
    """
    try:
        from ddp_sync.scheduler import get_scheduler
        scheduler = get_scheduler()
        if not scheduler:
            raise HTTPException(status_code=503, detail="Scheduler not initialized")
        result = await scheduler.trigger_bill_status_sync(
            all_sessions=all_sessions,
            jurisdiction=jurisdiction,
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Bill status sync trigger failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class BillCandidateInput(BaseModel):
    """One entry of BillArtifactGenerationRequest.bill_candidates (SYNC-63) --
    the same {"gov_id", "bill_openstates_id", "live_url_fallback"} shape
    list_current_session_bill_candidates already returns internally, so a
    caller with a broker-derived gap list can pass it through directly."""

    gov_id: str = Field(
        ..., min_length=1, description="Bill's short public identifier, e.g. 'SJR 2F'."
    )
    bill_openstates_id: str = Field(
        ..., min_length=1,
        description=(
            "Bare UUID identifying this bill in OpenStates/the local api-v3 "
            "instance (no 'ocd-bill/' prefix)."
        ),
    )
    live_url_fallback: str = Field(
        "",
        description=(
            "Optional live-fetch fallback bill_source, used only if no "
            "archived text exists for this bill. Empty string (the "
            "default) matches this pipeline's existing behavior when a "
            "candidate has none."
        ),
    )


class BillArtifactGenerationRequest(BaseModel):
    """Request body for POST /trigger/bill-artifact-generation.

    No field has a default -- every cost-relevant parameter must be an
    explicit, reviewed choice per call, mirroring run_legbot_pipeline's own
    "no silent defaults" discipline (pipelines/session_pipeline_runner.py).
    bill_candidates (below) is the one exception, since it's an opt-in mode
    switch rather than a cost-relevant knob -- omitting it (None, the
    default) preserves this endpoint's original session-wide-scan behavior
    unchanged.
    """

    jurisdiction_iso2: str = Field(..., description="Two-letter state code, e.g. 'FL'.")
    session_code: str = Field(..., description="Legislative session identifier, e.g. '2026F'.")
    artifact_types: list[str] = Field(
        ...,
        description=(
            "BillArtifact types to fill in for this run (from the types "
            "session_pipeline_runner.ALL_ARTIFACT_TYPES supports -- "
            "bill_summary, bill_pros_cons, bill_changelog, etc.). Start "
            "with a small subset, not all of them at once. May be empty only when include_policy_statement is true "
            "(SYNC-193): a run of that step alone."
        ),
    )
    include_org_research: bool = Field(
        ...,
        description=(
            "Whether to also dispatch Organization Position Research for "
            "bills not yet researched. THE ONLY PARAMETER HERE THAT COSTS "
            "MONEY: this is the one dispatch that leaves the local MLX model "
            "for a metered cloud API with server-side web search. Measured "
            "2026-08-28 on FL 2026E: 17 calls, $7.26 -- about $0.43 per bill "
            "researched, against $0 for all nine artifact_types combined. "
            "Scales per bill, so a 200-bill session is on the order of $85. "
            "Already-researched bills are skipped and cost nothing, which is "
            "why the figure is per bill researched rather than per bill "
            "considered."
        ),
    )
    include_concept_statements: bool = Field(
        ...,
        description=(
            "Whether to also generate ConceptStatementSet rows (LegBot's "
            "concept_statements question type) for bills without an "
            "existing published set (SYNC-31)."
        ),
    )
    include_policy_statement: bool = Field(
        False,
        description=(
            "Whether to also run the policy_statement step (SYNC-183): LegBot drafts a Policy for each statement of the "
            "bill's published set that has no current match row, Jev matches it against the broker's Policy list (a "
            "score of at least POLICY_STATEMENT_MATCH_CUTOFF is a match, else a new Policy under the Concept Jev picks), "
            "and the result is written to the broker. Default false so a caller that does not send it (the post-archive "
            "hook) is unchanged; `dry_run` only reports how many statements would be done."
        ),
    )
    limit: int | None = Field(
        ...,
        description=(
            "Max bills to consider this run (must be >= 1), or null for no limit "
            "(SYNC-103: every bill in the session; the key is still required, so the "
            "caller has to choose). No upper ceiling: "
            "run_legbot_pipeline dispatches sequentially anyway, and real "
            "concurrent-load protection for MLX already exists one layer "
            "down -- CAMS's own _mlx_semaphore (ddp-agents/src/legbot/"
            "reasoning.py, shipped 2026-08-04) serializes every MLX call it "
            "receives from any caller, this batch included, so simultaneous "
            "requests queue safely instead of contending for the GPU. This "
            "endpoint is still synchronous, though (see the route's own "
            "docstring): a very large limit means a very long-held HTTP "
            "request, which is a timeout consideration for the caller, not "
            "a cost or concurrency one."
        ),
    )
    retry_failed: bool = Field(
        ...,
        description=(
            "Whether to re-dispatch artifacts whose stored status is "
            "'failed' (SYNC-42). Without this, a failed artifact is skipped "
            "by every later run forever -- so a failure caused by a bug, an "
            "outage or a prompt change since fixed can only be cleared by "
            "deleting rows in the broker by hand. Reaches 'failed' and "
            "nothing else: a 'complete' artifact is never re-dispatched at "
            "any value of this flag, and neither are 'pending'/'processing'. "
            "Retrying costs real inference and rewrites real rows, so like "
            "every other cost-relevant field here it has no default. Pair it "
            "with dry_run=true first -- the preview honours it and lists "
            "exactly what a real retry would dispatch."
        ),
    )
    dry_run: bool = Field(False, description="Preview scope without dispatching anything.")
    bill_candidates: list[BillCandidateInput] | None = Field(
        default=None,
        description=(
            "SYNC-63: optional explicit list of bills to process, as an "
            "alternative to scanning the whole jurisdiction/session for "
            "candidates. When provided, `limit` does not select or truncate "
            "which bills are considered -- every entry here is processed, "
            "through the exact same bounded-concurrency, coverage-aware "
            "pipeline as the session-wide scan (retry_failed and dry_run "
            "work identically). Use this for a targeted backfill against a "
            "caller-supplied list (e.g. bills known to be missing a "
            "specific artifact_type) instead of calling the on-demand "
            "single-bill endpoint in an uncoordinated loop -- that shape of "
            "ad hoc script overloaded CAMS and triggered the SYNC-56/60/61/"
            "62 incident chain this mode exists to prevent a repeat of."
        ),
    )
    full_sweep: bool = Field(
        default=False,
        description=(
            "SYNC-281. True: check EVERY bill of the session one by one (the old walk, with the per-bill rules), instead of "
            "working only on the broker's bulk list of bills that lack an artifact for their latest version. A run is a full "
            "sweep anyway once every `BILL_ARTIFACT_FULL_SWEEP_DAYS` days per session. The result's `candidate_mode` says "
            "which it was (bulk | full_sweep | full_walk_fallback | explicit_list) and `candidate_stats` the bulk size beside "
            "the per-bill count; with `dry_run` the same line is printed for a full sweep too."
        ),
    )
    regenerate_changelog: bool = Field(
        default=False,
        description=(
            "SYNC-304, opt-in. True: instead of filling what is missing, ask LegBot again for every hop of each LISTED bill whose "
            "bill_changelog is already complete, and replace a row only with a clean new answer: a decline, an insufficient-"
            "information, cut-off or unreadable answer, a timeout or an error keeps the old row (logged, counted "
            "`changelog_hops_kept_after_failure`); no Claude retry; a hop whose diff is over the paid-backend size "
            "(`CHANGELOG_REDO_MAX_DIFF_CHARS`) is skipped and counted (`changelog_hops_skipped_for_size`). Needs "
            "artifact_types ['bill_changelog'], include_* false, a non-empty `bill_candidates` list (ddp-sync cannot read when a "
            "comparison changed, so the caller names the bills) and a session api-v3 flags current: else 400 before anything "
            "is read. One jurisdiction per run. `dry_run` lists the hops (`changelog_hops_planned`) and asks LegBot nothing. A "
            "background run of this is never resumed after a restart."
        ),
    )
    background: bool = Field(
        default=False,
        description=(
            "SYNC-162. False (default): the request answers with the run's full result when it ends. True: answer 202 "
            "with a `run_id` at once and run it afterwards (same overlap lock, same result); read it with GET "
            "/trigger/bill-artifact-generation/{run_id}. EC2's archive hook uses this, so a pass longer than an hour "
            "is not a timed-out request. A refusal (already running, paused, Redis down) is then the record's "
            "`error`, not an HTTP status."
        ),
    )


def _resolve_batch_broker_target(environment: str | None) -> tuple[str | None, str | None]:
    """Resolve /trigger/bill-artifact-generation's own broker target from an
    optional X-DDP-Environment header -- distinct from
    _resolve_ondemand_broker_target below (used by the on-demand single-bill
    endpoints), which requires the header and is meant only for calls
    forwarded through ddp-api's own trusted proxy. This endpoint predates
    that header entirely and has real existing callers (the
    archive-completion hook, direct operator calls) that never
    set it -- a missing/omitted header must keep this endpoint's original
    behavior (None, None), letting run_legbot_pipeline fall through to
    whatever DDP_BROKER_API_BASE/DDP_BROKER_API_TOKEN are globally
    configured, rather than erroring the way the on-demand endpoints do.
    """
    if environment is None:
        return None, None
    if environment not in ("dev", "prod"):
        raise HTTPException(
            status_code=400,
            detail="X-DDP-Environment, if set, must be 'dev' or 'prod'.",
        )
    settings = get_settings()
    if environment == "dev":
        return settings.ondemand_broker_api_base_dev, settings.ondemand_broker_api_token_dev
    if not settings.ondemand_broker_api_base_prod:
        raise HTTPException(
            status_code=503,
            detail="ONDEMAND_BROKER_API_BASE_PROD is not configured -- production "
            "ddp-broker-py routing isn't set up on this instance yet.",
        )
    return settings.ondemand_broker_api_base_prod, settings.ondemand_broker_api_token_prod


@router.post("/trigger/bill-artifact-generation")
async def trigger_bill_artifact_generation(
    body: BillArtifactGenerationRequest,
    response: Response,
    background_tasks: BackgroundTasks,
    x_ddp_environment: str | None = Header(default=None),
    x_ddp_automated_trigger: bool = Header(default=False),
    token: str = Depends(api_key_auth),
):
    """Fill in missing BillArtifact rows for every bill in one jurisdiction/session.

    run_legbot_pipeline's (pipelines/session_pipeline_runner.py) first real
    production caller (SYNC-9) -- ddp-infra's PLAN-bill-document-
    provenance.md "Step 1, scoped version". Synchronous, like
    /trigger/bill-version-check: returns the full result payload so an
    operator can review exactly what was generated/skipped/failed before
    running a broader batch.

    OPEN-290: dispatches through pipelines.scraper_triggered_legbot.
    trigger_scraper_session_pipeline (SYNC-48's overlap-safe wrapper,
    require_trigger_enabled=False) instead of calling run_legbot_pipeline
    directly, so this endpoint now shares the same Redis overlap lock as
    the archive-completion hook (previously /trigger/scraper-session-legbot,
    now removed -- see that endpoint's old docstring in git history). This
    closes a real gap found in production 2026-09-13: a manual dispatch here
    and an automated one for the same jurisdiction+session could run fully
    concurrently, neither visible to the other, because only the automated
    path's own trigger had a lock.

    x_ddp_automated_trigger (pm-review, OPEN-290): the old
    /trigger/scraper-session-legbot gave the Mac operator an independent
    kill switch for automated dispatch (LEGBOT_SCRAPE_COMPLETION_TRIGGER_
    ENABLED, checked on the Mac, regardless of what the EC2 caller's own
    copy of that flag says) -- naively defaulting this endpoint's
    require_trigger_enabled to False for every caller would have silently
    dropped that switch for the one real automated caller that still
    reaches this endpoint (the archive-completion hook's WireGuard hop,
    _trigger_legbot_session_via_mac_wireguard), leaving only EC2's own
    flag as protection with no Mac-side override. This header lets that one
    caller identify itself so its call is still gated by THIS instance's
    LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED, same as before OPEN-290. Every
    other caller (the default, omitted) keeps this endpoint's original,
    always-available manual behavior, unaffected by that flag -- exactly
    like before this ticket.

    A non-2xx result from the wrapper is translated to an HTTP response
    below rather than returned as a 200 body the way the old automated-only
    endpoint did, since this one has always had a real human/caller
    inspecting the status code, not just a body field.

    `limit` has no upper ceiling (removed 2026-08-15 -- the previous hard
    cap of 25 was meant to protect against concurrent load on a shared
    CAMS/LegBot/MLX backend, but that protection already exists one layer
    down (CAMS's own `_mlx_semaphore`, `ddp-agents/src/legbot/reasoning.py`,
    shipped 2026-08-04, serializes every MLX call it receives regardless of
    caller) and this pipeline dispatches sequentially anyway; MLX inference
    also has no per-call cost, unlike a metered cloud API. See `limit`'s own
    field description above for what remains a real consideration -- this
    endpoint's synchronous request/response shape means a very large
    `limit` is a client/proxy timeout question, not a cost or concurrency
    one.

    x_ddp_environment: optional 'dev'/'prod' X-DDP-Environment header --
    mirrors the on-demand single-bill endpoints' own environment switch
    (_resolve_ondemand_broker_target below), so a caller can point one run
    at dev ddp-broker-py without touching this instance's global
    DDP_BROKER_API_BASE/DDP_BROKER_API_TOKEN, which every OTHER broker-
    writing path in this service also reads (including real scheduled
    production jobs) -- added after a live incident where testing a full
    session run required a manual, global .env swap to avoid writing to
    production, with no per-request way to ask for dev instead. Omitted
    (the default) preserves this endpoint's original behavior unchanged.

    body.bill_candidates (SYNC-63): when set, replaces the session-wide
    scan with this caller-supplied list -- see BillArtifactGenerationRequest
    and run_legbot_pipeline's own bill_candidates docstring for the full
    rationale (the incident this mode exists to prevent a repeat of). This
    is the intended way to run a large targeted backfill going forward,
    rather than an uncoordinated external script hitting the on-demand
    single-bill endpoint in a loop.
    """
    if body.limit is not None and body.limit < 1:
        raise HTTPException(
            status_code=400,
            detail=f"limit must be >= 1, got {body.limit}.",
        )

    # SYNC-283: the one line that says this host RECEIVED a hand-off (the EC2 archiver's relayed trigger, or a manual call), whatever
    # happens to it next; the archiver's own `archiver_triggered_legbot_*` lines are written on the sending host.
    logger.info(
        "archiver_triggered_legbot_received jurisdiction=%s session_codes=%s automated=%s dry_run=%s background=%s "
        "limit=%s explicit_candidates=%s full_sweep=%s",
        body.jurisdiction_iso2, [body.session_code], x_ddp_automated_trigger, body.dry_run, body.background, body.limit,
        len(body.bill_candidates) if body.bill_candidates is not None else None, body.full_sweep)

    broker_api_base, broker_api_token = _resolve_batch_broker_target(x_ddp_environment)

    from ddp_sync.pipelines.scraper_triggered_legbot import trigger_scraper_session_pipeline

    bill_candidates = (
        [c.model_dump() for c in body.bill_candidates]
        if body.bill_candidates is not None else None
    )

    run_kwargs = dict(
        artifact_types=body.artifact_types,
        include_org_research=body.include_org_research,
        limit=body.limit,
        include_concept_statements=body.include_concept_statements,
        include_policy_statement=body.include_policy_statement,
        retry_failed=body.retry_failed,
        dry_run=body.dry_run,
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
        bill_candidates=bill_candidates,
        require_trigger_enabled=x_ddp_automated_trigger,
        full_sweep=body.full_sweep,
        **({"regenerate_changelog": True} if body.regenerate_changelog else {}),  # SYNC-304: absent unless asked
    )

    if body.background:
        # SYNC-162: answer now, run afterwards; the record is written before the 202 so a read straight after finds it
        import uuid

        from ddp_sync.pipelines.scraper_triggered_legbot import (
            new_session_run_record,
            run_session_pipeline_in_background,
            session_run_request,
        )
        from ddp_sync.services.redis_store import get_redis_store

        run_id = f"legbot-session-{uuid.uuid4().hex[:12]}"
        # SYNC-211: the request is saved with the record (no token or address: the environment label only) so a restart can
        # start this run again
        request = session_run_request(
            **{k: v for k, v in run_kwargs.items() if k not in ("broker_api_base", "broker_api_token")},
            environment=x_ddp_environment)
        record = new_session_run_record(run_id, body.jurisdiction_iso2, body.session_code, request)
        await get_redis_store().set_legbot_session_run(run_id, record)
        background_tasks.add_task(
            run_session_pipeline_in_background, run_id, body.jurisdiction_iso2, body.session_code, record=record,
            **run_kwargs)
        response.status_code = 202
        logger.info("archiver_triggered_legbot_received_result jurisdiction=%s session_codes=%s outcome=accepted run_id=%s",
                    body.jurisdiction_iso2, [body.session_code], run_id)
        return {"status": "accepted", "run_id": run_id}

    result = await trigger_scraper_session_pipeline(body.jurisdiction_iso2, body.session_code, **run_kwargs)
    # SYNC-283: accepted (a run started) or dropped (and why: trigger_disabled, legbot_replica_off, already_running, ...)
    logger.info("archiver_triggered_legbot_received_result jurisdiction=%s session_codes=%s outcome=%s error=%s run_id=%s",
                body.jurisdiction_iso2, [body.session_code], "accepted" if result.get("success") else "dropped",
                result.get("error"), result.get("run_id") or result.get("current_run_id"))

    if result.get("success"):
        return result

    error = result.get("error")
    if error == "trigger_disabled":
        # Reachable only via X-DDP-Automated-Trigger (require_trigger_enabled=True) --
        # a manual caller can never hit this, since it defaults require_trigger_enabled
        # to False. An operator deliberately pausing the automated path is an expected,
        # routine state, not a server fault -- returned as 200 (matching the removed
        # /trigger/scraper-session-legbot's own always-200 contract for this exact case)
        # so the WireGuard caller's own success-field check logs it at warning, not the
        # error-level alert a raised HTTPException here would produce on every archive
        # completion for as long as the pause is in effect.
        return result
    if error == "invalid_request":
        raise HTTPException(status_code=400, detail=result.get("detail"))
    if error == "legbot_replica_off":
        # SYNC-186: the manifest says LegBot is off for this state; a refusal, not a server fault.
        raise HTTPException(
            status_code=409,
            detail={"error": "legbot_replica_off", "jurisdiction_iso2": body.jurisdiction_iso2.upper()},
        )
    if error == "already_running":
        raise HTTPException(
            status_code=409,
            detail={"error": "already_running", "current_run_id": result.get("current_run_id")},
        )
    if error == "redis_unavailable":
        raise HTTPException(
            status_code=503,
            detail="Overlap lock unavailable (Redis unreachable) -- retry shortly.",
        )
    # pipeline_error, or any other value this wrapper might return in the future.
    logger.error(f"Bill artifact generation trigger failed: {result.get('detail')}")
    raise HTTPException(status_code=500, detail=result.get("detail", "Unknown pipeline error."))


@router.get("/trigger/bill-artifact-generation/{run_id}")
async def get_bill_artifact_generation_run(run_id: str, token: str = Depends(api_key_auth)):
    """A background run's record (SYNC-162): status queued / running / completed / failed / lost, `error` (the
    wrapper's: already_running, trigger_disabled, redis_unavailable, invalid_request, pipeline_error), and `result`
    (the run's counts). 404 for a run id it has no record of (never accepted here, or older than 7 days)."""
    from ddp_sync.pipelines.scraper_triggered_legbot import session_run_as_read
    from ddp_sync.services.redis_store import get_redis_store

    record = await get_redis_store().get_legbot_session_run(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"No LegBot session run {run_id}.")
    return session_run_as_read(record)


class BillArtifactRedoRequest(BaseModel):
    """POST /trigger/bill-artifact-redo (SYNC-206): redo one state's older-version rows of one artifact type."""

    jurisdiction_iso2: str = Field(..., description="The jurisdiction's manifest key, e.g. 'VA'. One jurisdiction per run.")
    artifact_type: Literal[
        "bill_summary", "bill_pros_cons", "bill_vote_yes_frame", "bill_vote_no_frame", "bill_supporting_orgs",
        "bill_opposing_orgs", "bill_impact_analysis", "bill_topics", "bill_changelog",
    ] = Field(..., description="One artifact type per run.")
    dry_run: bool = Field(
        ..., description="No default, on purpose: true lists and counts what a real run would redo and calls LegBot for "
        "nothing; false redoes them. Each real run is its own go (Ramon, SYNC-205).")
    session_code: str | None = Field(None, description="Narrow to one session (e.g. '2026').")
    gov_id: str | None = Field(None, description="Narrow to one bill (e.g. 'HB 1').")
    limit: int | None = Field(None, ge=1, description="Most rows this run handles; default every listed row.")

    @field_validator("jurisdiction_iso2")
    @classmethod
    def _well_formed_key(cls, value: str) -> str:
        # SYNC-258: shape only (a state's two letters and a place key both pass); whether the jurisdiction may run is the
        # manifest's `enrollment.legbot_replica` answer, checked by the run itself.
        if not is_valid_key(value):
            raise ValueError(_BAD_KEY)
        return value


@router.post("/trigger/bill-artifact-redo", status_code=202)
async def trigger_bill_artifact_redo(
    body: BillArtifactRedoRequest,
    background_tasks: BackgroundTasks,
    x_ddp_environment: str | None = Header(default=None),
    token: str = Depends(api_key_auth),
):
    """The "redo older versions" run (SYNC-206; pipelines/bill_artifact_redo.py): asks the broker which complete AI rows of
    one artifact type, in one state, were written by an older prompt than LegBot's current one, asks LegBot again for each
    and writes the answer over that row (a live row's new text becomes a queued revision, not an overwrite). Never scheduled
    and never part of another run: it starts only here. 202 at once with a `run_id`; read the counts with
    GET /trigger/bill-artifact-redo/{run_id} (this process only) and progress with `ddp-sync status`. 409 while another
    redo is running (this process). Use `dry_run: true` first. Needs CAMS with AGENTS-282 and a broker with BROKER-649 live."""
    import uuid

    from ddp_sync.pipelines.bill_artifact_redo import (
        release,
        reserve,
        run_bill_artifact_redo,
    )

    broker_api_base, broker_api_token = _resolve_batch_broker_target(x_ddp_environment)
    run_id = f"bill-artifact-redo-{uuid.uuid4().hex[:12]}"
    if not reserve(run_id):  # before the 202, so two requests can never both be admitted
        raise HTTPException(status_code=409, detail={"error": "already_running"})

    async def _run() -> None:
        try:
            await run_bill_artifact_redo(
                jurisdiction_iso2=body.jurisdiction_iso2, artifact_type=body.artifact_type, dry_run=body.dry_run,
                session_code=body.session_code, gov_id=body.gov_id, limit=body.limit, run_id=run_id,
                broker_api_base=broker_api_base, broker_api_token=broker_api_token)
        except Exception:  # already logged and recorded in the run's result by the run itself; nothing to raise to
            logger.exception("bill_artifact_redo_run_failed run_id=%s", run_id)
        finally:
            release(run_id)

    background_tasks.add_task(_run)
    return {"status": "accepted", "run_id": run_id, "dry_run": body.dry_run}


@router.get("/trigger/bill-artifact-redo/{run_id}")
async def get_bill_artifact_redo_run(run_id: str, token: str = Depends(api_key_auth)):
    """The counts of a redo run started on this process (listed, redone, failed, skipped, by_why, stopped_early, finished).
    404 for a run id this process has no record of (never started here, or lost in a restart; the log keeps
    `bill_artifact_redo_end`)."""
    from ddp_sync.pipelines.bill_artifact_redo import run_result

    result = run_result(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No bill artifact redo run {run_id}.")
    return result


# Which of the two configured ddp-broker-py instances (dev vs. prod) an
# on-demand single-bill dispatch writes its BillArtifact to (SYNC-10) --
# keyed by the trusted X-DDP-Environment header ddp-api's /trigger/* proxy
# stamps onto the forwarded request based on which API key made the call
# (API-5), never a value trusted from the caller's own request body.
def _resolve_ondemand_broker_target(environment: str | None) -> tuple[str, str]:
    if environment not in ("dev", "prod"):
        raise HTTPException(
            status_code=400,
            detail=(
                "Missing or invalid X-DDP-Environment header (must be 'dev' or "
                "'prod') -- this endpoint only accepts calls forwarded through "
                "ddp-api's proxy, which stamps this header from the calling "
                "API key's own environment tag (see API-5)."
            ),
        )
    settings = get_settings()
    if environment == "dev":
        return settings.ondemand_broker_api_base_dev, settings.ondemand_broker_api_token_dev
    if not settings.ondemand_broker_api_base_prod:
        raise HTTPException(
            status_code=503,
            detail="ONDEMAND_BROKER_API_BASE_PROD is not configured -- production "
            "ddp-broker-py routing isn't set up on this instance yet.",
        )
    return settings.ondemand_broker_api_base_prod, settings.ondemand_broker_api_token_prod


class LegBotAnalyzeBillRequest(BaseModel):
    """Request body for POST /trigger/legbot-analyze-bill.

    No field has a default -- same "every consequential param is a
    conscious choice" discipline as BillArtifactGenerationRequest above.
    bill_source is caller-supplied here (unlike the batch pipeline, where it
    always comes from trusted internal candidate-listing code) -- ddp-sync
    itself never fetches it; it's passed straight through to CAMS/LegBot's
    task API as a plain string, the same as every other dispatch in this
    codebase. Any URL-fetch safety for it is CAMS/LegBot's own ingest-path
    responsibility (already shared across every analyze_bill caller), not
    something this endpoint duplicates.
    """

    bill_openstates_id: str = Field(..., description="OpenStates bill ID.")
    jurisdiction: str = Field(..., description="Two-letter state code, e.g. 'FL'.")
    session_code: str = Field(..., description="Legislative session identifier, e.g. '2026F'.")
    bill_source: str = Field(..., description="URL to the bill's PDF/HTML, or its raw text.")
    artifact_type: str = Field(
        ...,
        description=(
            "One of the BillArtifact types "
            "(session_pipeline_runner.ALL_ARTIFACT_TYPES) -- bill_summary, "
            "bill_pros_cons, bill_changelog, etc."
        ),
    )


@router.post("/trigger/legbot-analyze-bill", status_code=202)
async def trigger_legbot_analyze_bill(
    body: LegBotAnalyzeBillRequest,
    background_tasks: BackgroundTasks,
    x_ddp_environment: str | None = Header(default=None),
    token: str = Depends(api_key_auth),
):
    """Dispatch an on-demand single-bill LegBot analysis (SYNC-10).

    ddp-next's interactive "explain this bill"/"pros and cons" UX --
    distinct from /trigger/bill-artifact-generation above, which fills in a
    whole jurisdiction/session batch. Reuses the exact same dispatch ->
    ddp-broker-py write path as that batch pipeline
    (bill_artifact_generation.py), just for one bill.

    Mac-Studio-only by construction: CAMS/LegBot dispatch is a same-box
    call (legbot_client.py reads CAMS's result off the local filesystem,
    with no network equivalent), so this endpoint only ever works correctly
    when ddp-sync itself is running on the same host as CAMS. Host-guards
    on CAMS_BASE_URL/CAMS_ARTIFACTS_DIR being configured (503, not a
    confusing stack trace) rather than assuming the caller reached the
    right instance -- see ddp-api's own routing-fix ticket (the
    /trigger/legbot-analyze-bill path needs a scoped override to reach this
    instance specifically; not yet built, tracked separately).

    Async, pending-row + background-task shape: writes an initial `pending`
    BillArtifact row via dispatch_and_record_bill_artifact, then dispatches
    to LegBot in the background and returns 202 immediately -- ddp-next
    polls ddp-broker-py's BillArtifact row (via ddp-api's existing /broker
    proxy) until status is no longer pending, rather than blocking this
    request on LegBot's own response time.
    """
    settings = get_settings()
    if not settings.cams_base_url or not settings.cams_artifacts_dir:
        raise HTTPException(
            status_code=503,
            detail=(
                "CAMS_BASE_URL/CAMS_ARTIFACTS_DIR not configured on this "
                "instance -- this endpoint only works on the same host as "
                "CAMS (Mac Studio), not a co-located ddp-sync instance "
                "elsewhere."
            ),
        )

    from ddp_sync.pipelines.session_pipeline_runner import ALL_ARTIFACT_TYPES

    if body.artifact_type not in ALL_ARTIFACT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unrecognized artifact_type: {body.artifact_type!r}. "
            f"Must be one of {sorted(ALL_ARTIFACT_TYPES)}.",
        )

    broker_api_base, broker_api_token = _resolve_ondemand_broker_target(x_ddp_environment)

    from ddp_sync.services.local_openstates_client import get_current_version_identity, get_empty_bill_reason

    # SYNC-241: an empty bill answers 409 BEFORE the `pending` placeholder below exists. A pending row counts as present
    # (never regenerated), and a result that comes back not_applicable used to leave it pending for ever.
    empty_reason = await get_empty_bill_reason(body.bill_openstates_id)
    if empty_reason is not None:
        logger.info("skipped_empty_bill bill_openstates_id=%s artifact_type=%s reason=%s", body.bill_openstates_id,
                    body.artifact_type, empty_reason)
        raise HTTPException(
            status_code=409,
            detail={"error": "empty_bill", "reason": empty_reason, "bill_openstates_id": body.bill_openstates_id},
        )

    version = await get_current_version_identity(body.bill_openstates_id)
    if version is None:
        raise HTTPException(
            status_code=404,
            detail=f"No archived version found for bill_openstates_id={body.bill_openstates_id!r}.",
        )

    from ddp_sync.pipelines.bill_artifact_generation import dispatch_and_record_bill_artifact

    background_tasks.add_task(
        dispatch_and_record_bill_artifact,
        bill_openstates_id=body.bill_openstates_id,
        jurisdiction=body.jurisdiction,
        session_code=body.session_code,
        version_date=version["version_date"],
        version_note=version["version_note"],
        bill_source=body.bill_source,
        artifact_type=body.artifact_type,
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
    )

    return {
        "status": "pending",
        "bill_openstates_id": body.bill_openstates_id,
        "artifact_type": body.artifact_type,
        "environment": x_ddp_environment,
    }


class LegBotRedo(BaseModel):
    """A staff redo of one result (SYNC-140; ddp-agents docs/reference/legbot-redo-contract.md): sent to LegBot as given."""

    reason: Literal["bill_information_wrong_or_missing", "result_does_not_match_bill", "other"]
    note: str | None = Field(None, max_length=500, description="Optional free text, at most 500 characters.")


OCD_BILL_PREFIX = "ocd-bill/"  # SYNC-288: the form api-v3 returns a bill id in


class LegBotAnalyzeBillFullRequest(BaseModel):
    """Request body for POST /trigger/legbot-analyze-bill-full (SYNC-15).

    The single-parameter "run everything for this bill" counterpart to
    LegBotAnalyzeBillRequest above -- one call for all 8 artifact types plus
    org position research, instead of 8+ separate calls. gov_id has no
    default (required, unlike artifact_types) -- see
    run_single_bill_full's own docstring for why it can't be derived or
    skipped. include_org_research and include_concept_statements (SYNC-31)
    still have no default, matching this codebase's "every cost-relevant
    parameter is a conscious choice" discipline used everywhere else in
    this file -- only artifact_types gets a real default (all of them),
    since that's this endpoint's whole reason to exist.
    """

    bill_openstates_id: str = Field(
        ...,
        description=(
            "OpenStates bill ID: the bare uuid. A leading `ocd-bill/` (api-v3's own form of the id) is removed here (SYNC-288)."
        ),
    )
    jurisdiction: str = Field(..., description="Two-letter state code, e.g. 'FL'.")
    session_code: str = Field(..., description="Legislative session identifier, e.g. '2026F'.")
    gov_id: str = Field(..., description="Bill's gov_id, e.g. 'SB2B' -- required for the broker coverage check.")
    bill_source: str = Field(..., description="URL to the bill's PDF/HTML, or its raw text.")
    artifact_types: list[str] | None = Field(
        None,
        description=(
            "BillArtifact types to run for this bill. Omit or pass null "
            "for all of ALL_ARTIFACT_TYPES -- this endpoint's whole "
            "point is not having to enumerate them. An EMPTY list is "
            "organization research alone (SYNC-140): it needs "
            "include_org_research true, and runs no result type; with "
            "research off an empty list is refused."
        ),
    )
    request_id: str | None = Field(
        None,
        pattern=r"^[A-Za-z0-9:._-]{1,120}$",
        description=(
            "SYNC-140: the caller's id for this request, sent to LegBot unchanged, so a retry with the same id is ONE "
            "LegBot run (LegBot answers 200 with the task it already made). Made by the caller, never per attempt here. "
            "It belongs to one LegBot task, so it needs exactly one artifact type, and not bill_changelog (one task per "
            "version change). After a failure send a NEW id: a cancelled or failed request keeps its id."
        ),
    )
    redo: LegBotRedo | None = Field(
        None,
        description=(
            "SYNC-140: a staff redo of the one result type in artifact_types: its reason and note go to LegBot. Needs "
            "request_id. The result is regenerated only when its stored row is rejected or missing (SYNC-115): a present "
            "result is skipped, as everywhere here."
        ),
    )
    background: bool = Field(
        False,
        description=(
            "SYNC-280. False (default): the request answers with the run's full result when it ends, as always. True: answer 202 "
            "with the `run_id` at once and run the bill afterwards (same run, same result); read it with GET "
            "/trigger/legbot-analyze-bill-full/{run_id}. A repeat of the same `run_id` is ONE run: it answers 202 with the run it "
            "already has. Needs Redis (503 without it)."
        ),
    )
    run_id: str | None = Field(
        None,
        pattern=r"^[A-Za-z0-9:._-]{8,120}$",
        description=(
            "SYNC-280: the caller's id for a background run (only with `background`): its status is kept under it and a repeat "
            "of the same id is not a second run. Made by the caller once per request, never per attempt (the broker sends its own "
            "LegBotRequest id). Omitted: one is made here. Not the LegBot `request_id` above (that one is for a redo)."
        ),
    )
    include_org_research: bool = Field(
        ...,
        description=(
            "Whether to also dispatch Organization Position Research for this "
            "bill. THE ONLY PARAMETER HERE THAT COSTS MONEY -- roughly $0.43 "
            "per bill against $0 for every artifact type, because it is the "
            "one dispatch that uses a metered cloud API with server-side web "
            "search rather than the local MLX model. See "
            "BillArtifactGenerationRequest.include_org_research for the "
            "measurement this came from."
        ),
    )
    include_concept_statements: bool = Field(
        ...,
        description=(
            "Whether to also generate a ConceptStatementSet for this bill, "
            "if none is already published (SYNC-31)."
        ),
    )
    include_policy_statement: bool = Field(
        False,
        description="Whether to also run the policy_statement step for this bill (SYNC-183); default false.",
    )
    retry_failed: bool = Field(
        ...,
        description=(
            "Whether to re-dispatch artifacts whose stored status is "
            "'failed' (SYNC-42). Without this, a failed artifact is skipped "
            "by every later run forever -- so a failure caused by a bug, an "
            "outage or a prompt change since fixed can only be cleared by "
            "deleting rows in the broker by hand. Reaches 'failed' and "
            "nothing else: a 'complete' artifact is never re-dispatched at "
            "any value of this flag, and neither are 'pending'/'processing'. "
            "Retrying costs real inference and rewrites real rows, so like "
            "every other cost-relevant field here it has no default. Pair it "
            "with dry_run=true first -- the preview honours it and lists "
            "exactly what a real retry would dispatch."
        ),
    )
    force_org_research: bool = Field(
        False,
        description=(
            "SYNC-204: a staff request to research this bill's organization positions AGAIN. Without it, research is "
            "skipped (org_research_skipped_reason \"already_researched\") once the bill has ever been researched, which "
            "is right for a big batch and wrong when a bill changes and new organizations take a position. Needs "
            "include_org_research true. Costs money like any research (about $0.43 per bill); the broker stores findings "
            "as an upsert, so a repeat adds new organizations and updates re-checked ones. Never sent by a session run."
        ),
    )
    dry_run: bool = Field(False, description="Preview scope without dispatching anything.")


@router.post("/trigger/legbot-analyze-bill-full")
async def trigger_legbot_analyze_bill_full(
    body: LegBotAnalyzeBillFullRequest,
    background_tasks: BackgroundTasks,
    response: Response,
    x_ddp_environment: str | None = Header(default=None),
    token: str = Depends(api_key_auth),
):
    """Run every requested artifact type (default: all 8) plus optional org
    research for one bill, in a single call (SYNC-15).

    Synchronous, like /trigger/bill-artifact-generation -- returns the full
    per-bill result payload rather than the dispatch-and-poll shape
    /trigger/legbot-analyze-bill uses. That endpoint's async/202 design
    exists because it's ddp-next's public-facing interactive UX with a real
    user waiting; this one is operator/backfill-facing (at most 10 real
    dispatches -- 9 artifact types + org research -- for one bill), which
    comfortably fits the same synchronous convention the batch endpoint
    already established for potentially many more dispatches than that.

    Same Mac-Studio-only construction as /trigger/legbot-analyze-bill --
    see that endpoint's own docstring for why (CAMS/LegBot dispatch reads
    results off local disk, no network equivalent).
    """
    settings = get_settings()
    if not settings.cams_base_url or not settings.cams_artifacts_dir:
        raise HTTPException(
            status_code=503,
            detail=(
                "CAMS_BASE_URL/CAMS_ARTIFACTS_DIR not configured on this "
                "instance -- this endpoint only works on the same host as "
                "CAMS (Mac Studio), not a co-located ddp-sync instance "
                "elsewhere."
            ),
        )

    broker_api_base, broker_api_token = _resolve_ondemand_broker_target(x_ddp_environment)

    from ddp_sync.pipelines.session_pipeline_runner import run_single_bill_full

    # SYNC-288: api-v3 returns a bill's id as `ocd-bill/<uuid>`; the lookups here add that prefix themselves, so a caller that holds
    # the api-v3 form is answered as if it sent the bare uuid (the session walk strips it the same way)
    bill_openstates_id = body.bill_openstates_id
    if bill_openstates_id.startswith(OCD_BILL_PREFIX):
        bill_openstates_id = bill_openstates_id[len(OCD_BILL_PREFIX):]
        logger.info("bill_openstates_id_prefix_stripped gov_id=%s jurisdiction=%s", body.gov_id, body.jurisdiction)

    run_kwargs = dict(
        bill_openstates_id=bill_openstates_id,
        jurisdiction_iso2=body.jurisdiction,
        session_code=body.session_code,
        gov_id=body.gov_id,
        bill_source=body.bill_source,
        artifact_types=body.artifact_types,
        include_org_research=body.include_org_research,
        include_concept_statements=body.include_concept_statements,
        include_policy_statement=body.include_policy_statement,
        retry_failed=body.retry_failed,
        dry_run=body.dry_run,
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
        request_id=body.request_id,
        redo=body.redo.model_dump() if body.redo is not None else None,
        force_org_research=body.force_org_research,
    )

    if body.background:
        # SYNC-280: answer 202 now, run afterwards; the record is written BEFORE the 202 so a read straight after finds it, and a repeat of
        # the same run_id is the run it already has (the broker's retry of a request that was "not sent" relies on this)
        import uuid

        from ddp_sync.pipelines.single_bill_background import (
            new_bill_run_record,
            run_single_bill_in_background,
            storage_id,
        )
        from ddp_sync.services.redis_store import get_redis_store

        store = get_redis_store()
        if not store.is_available:
            raise HTTPException(status_code=503, detail="Redis is not available: a background run needs its record (retry shortly).")
        run_id = body.run_id or f"bill-{uuid.uuid4().hex[:16]}"
        request_facts = {"bill_openstates_id": bill_openstates_id, "jurisdiction": body.jurisdiction, "session_code": body.session_code,
                         "gov_id": body.gov_id, "include_org_research": body.include_org_research,
                         "include_concept_statements": body.include_concept_statements,
                         "include_policy_statement": body.include_policy_statement, "environment": x_ddp_environment}
        record = new_bill_run_record(run_id, request_facts)
        if not await store.create_legbot_session_run(storage_id(run_id), record):  # atomic: one winner per id; a loser (or a failed write) starts nothing
            if await store.get_legbot_session_run(storage_id(run_id)) is None:
                raise HTTPException(status_code=503, detail="The run record could not be written: retry shortly.")
            response.status_code = 202
            return {"status": "accepted", "run_id": run_id, "already_known": True}
        background_tasks.add_task(run_single_bill_in_background, run_id, record, **run_kwargs)
        response.status_code = 202
        return {"status": "accepted", "run_id": run_id}

    try:
        result = await run_single_bill_full(**run_kwargs)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    result["environment"] = x_ddp_environment
    return result


@router.get("/trigger/legbot-analyze-bill-full/{run_id}")
async def get_legbot_analyze_bill_full_run(run_id: str, token: str = Depends(api_key_auth)):
    """A background one-bill run's record (SYNC-280): status queued / running / completed / failed / lost, `error` (invalid_request,
    pipeline_error), `detail`, and `result` (what the synchronous route would have answered). 404 for a run id it has no record of
    (never accepted here, or older than 7 days)."""
    from ddp_sync.pipelines.scraper_triggered_legbot import session_run_as_read
    from ddp_sync.pipelines.single_bill_background import storage_id
    from ddp_sync.services.redis_store import get_redis_store

    record = await get_redis_store().get_legbot_session_run(storage_id(run_id))
    if record is None:
        raise HTTPException(status_code=404, detail=f"No one-bill LegBot run {run_id}.")
    return session_run_as_read(record)


class VerifyOrgCitationItem(BaseModel):
    bill_openstates_id: str
    jurisdiction: str = Field(..., description="Two-letter state code, e.g. 'FL'.")
    session_code: str
    gov_id: str
    org_name: str = Field(..., min_length=1)
    position: Literal["support", "oppose"]
    citation_url: str = Field(..., min_length=1)


class VerifyOrgCitationsRequest(BaseModel):
    """Request body for POST /trigger/verify-org-citations (SYNC-100)."""

    source: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description=(
            "Where these citations came from, e.g. 'slack-legislation-zapier' or 'user-form'. "
            "Stored as find_model_name on a row this request creates, so the row says its citation "
            "was not found by a LegBot model. An existing row keeps the source it was written with."
        ),
    )
    items: list[VerifyOrgCitationItem] = Field(
        ...,
        min_length=1,
        description=(
            "The citations to check, one after another, with no limit on how many. EACH ONE COSTS A "
            "METERED CLAUDE CALL, whether or not it was checked before: nothing here asks the broker "
            "if a citation is already settled, so send only what needs checking. A large list is one "
            "long request (about 6 seconds per item) unless `background` is set; a caller that goes "
            "through ddp-api's proxy has 300 seconds and should send small batches or set `background`."
        ),
    )
    background: bool = Field(
        default=False,
        description=(
            "False (default): the request answers with the per-item verdicts when every item is "
            "checked, which is what a caller acting on one citation needs. True (SYNC-106): answer "
            "202 with a run_id right away and run the checks in the background, one run at a time "
            "(a second waits for the first); read progress with GET /trigger/verify-org-citations/{run_id}. "
            "Use it for a long list."
        ),
    )


@router.post("/trigger/verify-org-citations")
async def trigger_verify_org_citations(
    body: VerifyOrgCitationsRequest,
    response: Response,
    background_tasks: BackgroundTasks,
    x_ddp_environment: str | None = Header(default=None),
    token: str = Depends(api_key_auth),
):
    """Check whether each cited page shows the organization holds the stated position on the bill,
    and store the answer on that bill's records (SYNC-100).

    Each item runs verify_bill_position against its page, then the result is written through the
    same code find_bill_positions research uses. The broker's write is an upsert on (bill version,
    organization, position, citation_url): a citation that is not on the bill yet is added; one that
    is has its verification updated, never duplicated. A settled answer (confirmed / not_confirmed)
    replaces the stored one, so a re-check can demote a confirmed row and take it off the public
    read; an inconclusive answer (page unreadable) never overwrites a settled row.

    Synchronous: returns the per-item results (outcome, the broker's `result`, and the stored
    verdict), because a caller acting on one citation needs the answer, and a batch caller needs to
    know which items to resend. Serial, with no cap on items; each item logs
    org_citation_verify_item as it finishes.

    background=true (SYNC-106) is for a long list: it answers 202 with a `run_id` at once and runs the
    same serial checks afterwards, recording progress that GET /trigger/verify-org-citations/{run_id}
    returns (`processed` is how many items, in the order sent, have been handled, so an interrupted
    run is resumed by resending the list from there; a repeated item is an update, not a duplicate).
    Results of a background run are the broker rows (tagged with `source`) and the per-item log lines.

    Same Mac-Studio-only construction as /trigger/legbot-analyze-bill-full: the verify dispatch
    reads CAMS results off local disk. Which broker the rows land on comes from the trusted
    X-DDP-Environment header, never the body.
    """
    settings = get_settings()
    if not settings.cams_base_url or not settings.cams_artifacts_dir:
        raise HTTPException(
            status_code=503,
            detail=(
                "CAMS_BASE_URL/CAMS_ARTIFACTS_DIR not configured on this instance -- this "
                "endpoint only works on the same host as CAMS (Mac Studio)."
            ),
        )
    broker_api_base, broker_api_token = _resolve_ondemand_broker_target(x_ddp_environment)

    from ddp_sync.pipelines.verify_org_citations import (
        new_run_record,
        run_verify_org_citations_in_background,
        verify_org_citations,
    )

    if body.background:
        import uuid

        from ddp_sync.services.redis_store import get_redis_store

        run_id = f"org-citation-verify-{uuid.uuid4().hex[:12]}"
        # Written before the 202 so a read straight after finds the run.
        await get_redis_store().set_verify_run(
            run_id,
            new_run_record(run_id, source=body.source, environment=x_ddp_environment, total=len(body.items)),
        )
        background_tasks.add_task(
            run_verify_org_citations_in_background,
            [item.model_dump() for item in body.items],
            source=body.source,
            run_id=run_id,
            environment=x_ddp_environment,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
        response.status_code = 202
        return {"status": "started", "run_id": run_id, "total": len(body.items), "environment": x_ddp_environment}

    result = await verify_org_citations(
        [item.model_dump() for item in body.items],
        source=body.source,
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
    )
    result["environment"] = x_ddp_environment
    return result


@router.post("/trigger/docker-cleanup", status_code=202)
async def trigger_docker_cleanup(
    background_tasks: BackgroundTasks,
    token: str = Depends(api_key_auth),
):
    """Run the nightly Docker cleanup once, now (SYNC-119): ddp-agents' docker-prune.sh, with the same
    timeout and failure alert as the scheduled run. 202 at once; the outcome is logged as
    docker_cleanup: done / failed, and the script's own log is ddp-agents logs/docker-prune.log.
    Refused (409) on a host whose DOCKER_CLEANUP_ENABLED is off (a host without Docker)."""
    from ddp_sync.pipelines.docker_cleanup import (
        DEFAULT_TIMEOUT_SECONDS,
        run_docker_cleanup_job,
    )
    from ddp_sync.scheduler import get_scheduler

    settings = get_settings()
    if not settings.docker_cleanup_enabled:
        raise HTTPException(status_code=409, detail="DOCKER_CLEANUP_ENABLED is off on this host")
    scheduler = get_scheduler()
    config = scheduler._sync_config.get("docker_cleanup", {}) if scheduler else {}
    timeout_seconds = int(config.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS))
    background_tasks.add_task(run_docker_cleanup_job, settings.docker_prune_script, timeout_seconds=timeout_seconds)
    return {"status": "started", "script": settings.docker_prune_script}


@router.post("/trigger/organization-logo-backfill", status_code=202)
async def trigger_organization_logo_backfill(
    background_tasks: BackgroundTasks,
    limit: int | None = None,
    older_than_days: int | None = None,
    dry_run: bool = False,
    organization_ids: str | None = None,
    force: bool = False,
    token: str = Depends(api_key_auth),
):
    """Run the organization logo catch-up now, in this service (SYNC-171): the same run as the weekly schedule
    (`organization_logo.run_organization_logo_catch_up_job`, which calls `backfill_organization_logos`). 202 at once with a
    `run_id`, which is in every log line of the run (`organization_logo_backfill_*`, `organization_logo_catch_up_*`).

    `limit` (default: the whole due list), `older_than_days` (the refresh), `dry_run` (writes nothing),
    `organization_ids` (comma-separated: re-check exactly these instead of the broker's list) with `force` (look even when
    the broker says no logo is needed; never a hidden one). 409 while a catch-up is running (scheduled or manual), with its
    run id; 503 when the run lock cannot be read (Redis), since without it two runs could overlap. Production runs go
    through here, not the script (the script stays for dev and dry runs)."""
    import uuid

    from ddp_sync.pipelines.organization_logo import acquire_catch_up_lease, run_organization_logo_catch_up_job

    if limit is not None and limit < 1:
        raise HTTPException(status_code=422, detail="limit must be 1 or more")
    if older_than_days is not None and older_than_days < 1:
        raise HTTPException(status_code=422, detail="older_than_days must be 1 or more")
    ids = None
    if organization_ids is not None:
        try:
            ids = [int(part) for part in organization_ids.split(",") if part.strip()]
        except ValueError:
            raise HTTPException(status_code=422, detail="organization_ids must be comma-separated numbers") from None
        if not ids:
            raise HTTPException(status_code=422, detail="organization_ids is empty")
    run_id = f"organization-logo-backfill-{uuid.uuid4().hex[:12]}"
    acquired, current = await acquire_catch_up_lease(run_id)
    if not acquired:
        if current is None:
            raise HTTPException(status_code=503, detail="the catch-up lock (Redis) cannot be read; not starting")
        raise HTTPException(status_code=409, detail={"error": "already_running", "current_run_id": current})
    background_tasks.add_task(
        run_organization_logo_catch_up_job, limit=limit, older_than_days=older_than_days, dry_run=dry_run,
        organization_ids=ids, force=force, run_id=run_id, lease_held=True, trigger="manual")
    return {"status": "started", "run_id": run_id, "limit": limit, "older_than_days": older_than_days,
            "dry_run": dry_run, "organization_ids": len(ids) if ids is not None else None, "force": force}


class SlackCitationsRange(BaseModel):
    """A one-off import of the citations posted in a date range (SYNC-195)."""

    since: date = Field(description="First day to read, UTC, included")
    until: date = Field(description="Last day to read, UTC, included")
    limit: int | None = Field(
        None, ge=1, le=2000, description="Most citations this call may verify; default: the yaml max_citations_per_run"
    )
    mode: Literal["report_only", "write"] = Field(
        "report_only", description="report_only logs what it would send and writes nothing; write must be asked for"
    )

    @model_validator(mode="after")
    def _since_not_after_until(self):
        if self.since > self.until:
            raise ValueError("since must not be after until")
        if self.until >= date.max:  # the window ends at the start of the next day, which must exist
            raise ValueError("until must be before 9999-12-31")
        return self


@router.post("/trigger/slack-citations", status_code=202)
async def trigger_slack_citations(
    background_tasks: BackgroundTasks,
    body: SlackCitationsRange | None = None,
    token: str = Depends(api_key_auth),
):
    """Run the Slack #legislation citation pull once, now (SYNC-127, SYNC-195).

    **With no body:** the nightly pull as it stands, using sync_schedule.yaml's `slack_citations` block
    including its `mode`.

    **With a body** (`since`, `until`, optional `limit`, optional `mode`): a one-off import of the citations
    posted from `since` through `until` (UTC days), for a gap the nightly window never covered. It reads that
    range instead of the nightly window, uses its own `limit`, and is **report_only unless the body says
    `"mode": "write"`**. It works on a copy of the yaml block, so `start_date` and `lookback_days` are never
    changed. Handled messages are skipped, so repeating the same range continues where a capped run stopped.

    report_only logs what it would send and writes nothing. 202 at once; the summary is logged as
    slack_citations_summary, and in write mode the verification progress is readable at
    GET /trigger/verify-org-citations/{run_id} under the run id that summary names. Refused (409)
    on a host whose SLACK_CITATIONS_ENABLED is off, so a manual call cannot make a second host read
    Slack and verify the same citations again.
    """
    from ddp_sync.pipelines.slack_citations import run_slack_citations_job
    from ddp_sync.scheduler import get_scheduler

    if not get_settings().slack_citations_enabled:
        raise HTTPException(status_code=409, detail="SLACK_CITATIONS_ENABLED is off on this host")
    scheduler = get_scheduler()
    config = scheduler._sync_config.get("slack_citations", {}) if scheduler else {}
    if body is None:
        background_tasks.add_task(run_slack_citations_job, config, trigger="manual")
        return {"status": "started", "mode": config.get("mode", "report_only")}
    limit = body.limit or config.get("max_citations_per_run", 200)
    one_off = {**config, "mode": body.mode, "max_citations_per_run": limit}  # a copy: the yaml block stays as it is
    background_tasks.add_task(run_slack_citations_job, one_off, trigger="manual", window=(body.since, body.until))
    return {"status": "started", "mode": body.mode, "since": body.since.isoformat(), "until": body.until.isoformat(),
            "limit": limit}


@router.post("/trigger/wikipedia-descriptions", status_code=202)
async def trigger_wikipedia_descriptions(
    background_tasks: BackgroundTasks,
    dry_run: bool = True,
    jurisdictions: str | None = None,
    limit: int | None = None,
    connectivity_check: bool = False,
    token: str = Depends(api_key_auth),
):
    """Run the Wikipedia paragraph job once, now (SYNC-144), in the background (202).

    **`connectivity_check=true` (SYNC-305)** does NOT run the job: it makes ONE read-only GET to Wikipedia's summary service for a
    fixed article and answers 200 `{ok, status, latency_ms, error}` (a failure is `ok: false`, still 200). It writes nothing, calls no
    broker, and works whether or not WIKIPEDIA_DESCRIPTIONS_ENABLED is on (so it can be run before the host is switched on).

    **`dry_run` is true unless the call says `dry_run=false`:** it fetches from Wikipedia and counts (found, no article,
    skipped) and sends nothing to the broker. Narrow a rehearsal with `jurisdictions=wa,ut` and/or `limit=20`. The summary
    is logged as `wikipedia_descriptions_summary`. Refused (409) on a host whose WIKIPEDIA_DESCRIPTIONS_ENABLED is off,
    so a manual call cannot make a second host post to a broker.
    """
    from ddp_sync.pipelines.wikipedia_descriptions import check_connectivity, run_wikipedia_descriptions_job
    from ddp_sync.scheduler import get_scheduler

    if connectivity_check:
        return JSONResponse(await check_connectivity(), status_code=200)
    if not get_settings().wikipedia_descriptions_enabled:
        raise HTTPException(status_code=409, detail="WIKIPEDIA_DESCRIPTIONS_ENABLED is off on this host")
    if limit is not None and limit < 1:
        raise HTTPException(status_code=422, detail="limit must be 1 or more")
    scheduler = get_scheduler()
    config = scheduler._sync_config.get("wikipedia_descriptions", {}) if scheduler else {}
    codes = [c.strip() for c in (jurisdictions or "").split(",") if c.strip()] or None
    background_tasks.add_task(run_wikipedia_descriptions_job, config, dry_run=dry_run, jurisdictions=codes, limit=limit,
                              trigger="manual")
    return {"status": "started", "dry_run": dry_run, "jurisdictions": codes, "limit": limit}


@router.get("/trigger/verify-org-citations/{run_id}")
async def get_verify_org_citations_run(run_id: str, token: str = Depends(api_key_auth)):
    """Progress of a background verify-org-citations run (SYNC-106): status (queued / running /
    finished / failed), total, processed, outcome counts, timestamps. Kept 7 days."""
    from ddp_sync.services.redis_store import get_redis_store

    run = await get_redis_store().get_verify_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"No background verify-org-citations run {run_id!r}.")
    return run


@router.post("/trigger/legislator-bio-sync")
async def trigger_legislator_bio_sync(
    request: Request,
    dry_run: bool = False,
    auto_create: bool | None = None,
    jurisdiction: str | None = None,
    target: str = "all",
    limit: int = 0,
    historical_since: str | None = None,
    audit_only: str | None = None,
    strict_schema: bool = False,
    upload_photos: bool = False,
    upload_photos_dry_run: bool = False,
    token: str = Depends(api_key_auth),
):
    """Trigger the legislator bio + contact sync.

    See plans/PLAN-legislator-bio-sync.md for the full design. Phase 1
    federal-only; state path is a clear stub.

    Query params:
        dry_run:          Preview the diff without writing.
        auto_create:      Create drafts for upstream-only members. Defaults
                          to the per-jurisdiction config (currently false).
        jurisdiction:     Filter to one state code ("FL", "WA", ..., "us"
                          for federal). Default: all configured.
        target:           "all" / "webflow" / "pinecone".
        limit:            Cap items processed. 0 = unlimited.
        historical_since: Federal historical backfill cutoff (YYYY-MM-DD).
                          Default: 2023-01-01.
        audit_only:       Skip the sync and return just an audit report.
                          Values: "A" (federal join-key coverage),
                          "B" (bulk-import readiness — every record has
                          openstatesid + no duplicates), "C" (pre-existing
                          state CMS records lacking openstatesid).
        strict_schema:    Phase-3 validation flag. When True, any payload
                          field that the schema cache would silently drop
                          (slug missing from the live CMS collection)
                          becomes a per-record error. Default False;
                          flip True for the first deploy after adding a
                          new write target so missing slugs surface
                          instead of silently no-op'ing.
        upload_photos:    Phase-3 photo-upload pipeline. When True, the
                          orchestrator fetches the source image from
                          photo-source-url and uploads to Webflow's
                          asset library, populating the legislator-image
                          (Image type) field. Default False; flip True
                          after editor verification of a sample. Skipped
                          when CMS already has a legislator-image set
                          (cardinal rule). Per-record upload failures
                          are logged + isolated, don't abort the run.
        upload_photos_dry_run: Phase-3 connectivity smoke. When True
                          (with upload_photos=True), the source image
                          is fetched + size-validated + hashed but the
                          Webflow asset-creation step is skipped.
                          Lets operators smoke-test source-CDN
                          reachability without consuming Webflow's
                          asset rate limit or storage. No-op when
                          upload_photos is False.

    Returns: BioSyncReport JSON.

    503 if the congress-legislators source isn't yet warmed at app
    startup — retry in ~60s. Set Retry-After header.
    """
    # ALB-timeout safety gate (round-7 fix). The startup pre-warm task
    # in app.py::lifespan usually finishes before any trigger arrives,
    # but a request can race the pre-warm on a freshly-scaled-up
    # container. Returning 503 with Retry-After is honest about the
    # actual state and avoids a silent 30s ALB idle timeout on the cold
    # path.
    source = getattr(request.app.state, "congress_legislators", None)
    if source is None or not source._warmed:
        logger.warning(
            "legislator-bio-sync trigger arrived before pre-warm complete; "
            "returning 503 Retry-After=60"
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "Bio-sync source still warming up; retry in ~60s. "
                "(8.6 MB historical YAML parse runs once at app startup.)"
            ),
            headers={"Retry-After": "60"},
        )

    # Validate target
    if target not in ("all", "webflow", "pinecone"):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid target '{target}'. Must be all/webflow/pinecone.",
        )

    # Audit-only short-circuits the sync (step 6: Audits A and C; Audit B
    # added before scheduler enable).
    if audit_only is not None:
        audit_code = audit_only.upper()
        if audit_code not in ("A", "B", "C"):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Invalid audit_only='{audit_only}'. Use 'A' (federal "
                    "join-key), 'B' (bulk-import readiness — no missing or "
                    "duplicate openstatesid), or 'C' (pre-existing state "
                    "lacking openstatesid)."
                ),
            )
        from ddp_sync.pipelines.legislator_bio import LegislatorBioPipeline
        try:
            pipeline = LegislatorBioPipeline(congress=source)
            if audit_code == "A":
                report = await pipeline.audit_federal_join_keys()
            elif audit_code == "B":
                report = await pipeline.audit_bulk_import_readiness()
            else:  # "C"
                report = await pipeline.audit_state_join_keys(
                    jurisdiction=jurisdiction,
                )
            return asdict(report)
        except HTTPException:
            raise
        except Exception as e:
            logger.exception("legislator-bio-sync audit failed")
            raise HTTPException(status_code=500, detail=str(e))

    # Parse historical_since
    try:
        if historical_since:
            since = date.fromisoformat(historical_since)
        else:
            since = date(2023, 1, 1)
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid historical_since '{historical_since}': {e}",
        )

    # Build options + run
    from ddp_sync.pipelines.legislator_bio import (
        BioSyncOptions,
        LegislatorBioPipeline,
    )

    # auto_create defaults: currently always false until per-jurisdiction
    # config wiring lands (step 7). Editors can flip explicitly via the
    # query param.
    effective_auto_create = bool(auto_create) if auto_create is not None else False

    options = BioSyncOptions(
        target=target,  # type: ignore[arg-type]
        jurisdiction=jurisdiction,
        auto_create=effective_auto_create,
        dry_run=dry_run,
        limit=limit,
        historical_since=since,
        strict_schema=strict_schema,
        upload_photos=upload_photos,
        upload_photos_dry_run=upload_photos_dry_run,
    )

    try:
        # Reuse the pre-warmed source from app.state so we don't pay
        # the parse cost again.
        pipeline = LegislatorBioPipeline(congress=source)
        report = await pipeline.run(options)
        return asdict(report)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("legislator-bio-sync trigger failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/trigger/votebot-eval")
async def trigger_votebot_eval(
    days: int = 7,
    token: str = Depends(api_key_auth),
):
    """Trigger an on-demand votebot eval run.

    See plans/PLAN-eval-and-cache-hit-logging.md §3.4 for the full design.

    Query params:
        days: Window passed to evaluate_production.py --days. Bounded by
              the YAML config's ``max_days`` (default 30). Out-of-range
              returns 400.

    Status codes:
        200 — run completed successfully (returns headline + regressions).
        400 — days outside [1, max_days].
        409 — another run is currently in flight (returns current_run_id
              + lock TTL).
        500 — unexpected error.
        503 — votebot path is invalid (Phase 1 not deployed, EC2 path
              moved, etc.).
    """
    from ddp_sync.pipelines.votebot_eval import (
        run_votebot_eval,
        DEFAULT_MAX_DAYS,
    )
    from ddp_sync.scheduler import get_scheduler

    scheduler = get_scheduler()
    yaml_config = (
        scheduler._sync_config.get("votebot_eval") if scheduler else None
    )
    max_days = (yaml_config or {}).get("max_days", DEFAULT_MAX_DAYS)
    if not isinstance(days, int) or days < 1 or days > max_days:
        raise HTTPException(
            status_code=400,
            detail=f"days must be in [1, {max_days}], got {days}",
        )

    try:
        result = await run_votebot_eval(
            days=days,
            yaml_config=yaml_config,
            trigger="manual",
        )
    except Exception as e:
        logger.exception("votebot-eval trigger failed unexpectedly")
        raise HTTPException(status_code=500, detail=str(e))

    if result.get("success"):
        return result

    err = result.get("error")
    if err == "already_running":
        raise HTTPException(
            status_code=409,
            detail={
                "error": "already_running",
                "current_run_id": result.get("current_run_id"),
            },
        )
    if err == "votebot_path_invalid":
        raise HTTPException(
            status_code=503,
            detail={
                "error": "votebot_path_invalid",
                "message": result.get("detail"),
            },
        )
    # Other failures (timeout, subprocess_nonzero, redis_unavailable, parse_error)
    raise HTTPException(status_code=500, detail=result)


@router.post("/trigger/webflow/{job_name}")
async def trigger_webflow_job(job_name: str, token: str = Depends(api_key_auth)):
    """Trigger a specific Webflow CMS batch job."""
    from ddp_sync.pipelines import webflow_batch

    job_map = {
        "fill-session-code": webflow_batch.run_webflow_fill_session_code,
        "fill-map-url": webflow_batch.run_webflow_fill_map_url,
        "bill-org-sync": webflow_batch.run_webflow_bill_org_sync,
        "org-about-parse": webflow_batch.run_webflow_org_about_parse,
        "check-org-missing": webflow_batch.run_webflow_check_org_missing,
        "find-duplicates": webflow_batch.run_webflow_find_duplicates,
    }

    func = job_map.get(job_name)
    if not func:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown job: {job_name}. Available: {', '.join(job_map.keys())}"
        )

    try:
        await asyncio.get_event_loop().run_in_executor(None, func)
        return {"status": "completed", "job": f"webflow_{job_name}"}
    except Exception as e:
        logger.error(f"Webflow {job_name} trigger failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# OpenStates scrape triggers
# ---------------------------------------------------------------------------

# Targets that map to a named job function (not a state).
_OPENSTATES_JOB_TARGETS = {"patches", "people", "people-pull", "fork-check", "drift-check"}


def _single_jurisdiction_targets(config: dict) -> set[str]:
    """Every state the manifest says we scrape (status not probing or paused). SYNC-152: one rule, the same one the
    scheduler registers a job for; no tier, no yaml list. This used to read only the secondary list, so a nightly
    state (Pennsylvania, 2026-11-10) answered 404, and SYNC-57 had already fixed the same reader once."""
    from ddp_sync.pipelines.openstates_scrape import enrolled_scrape_states

    return {str(j).strip().lower() for j in enrolled_scrape_states(config) or []} - _OPENSTATES_JOB_TARGETS


_SESSION_CODE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_SESSION_EXTRA = re.compile(r"^([a-z_]+)=([A-Za-z0-9_.-]+)$")
# SYNC-275: `bill_no=HB1+HB2+...` is ONE entry's whole bill list. The entry is split on commas here, so the scraper's own
# comma list cannot ride inside it; the plus is carried as is until the scrape turns the entry into its argument
# (`openstates_scrape.session_entry_arg`). A plus is allowed here and nowhere else. An operator sends it as `%2B`: a raw
# plus in a query string decodes to a space, which would split the list into separate arguments.
_BILL_NO_PLUS = re.compile(r"^bill_no=[A-Za-z0-9_.-]+(\+[A-Za-z0-9_.-]+)*$")
# Words a session entry may not carry: the session is the entry's first word, `start=` is the collector's cutoff (a
# full re-import drops it), and `full=` is `?full=true`.
_SESSION_RESERVED = {"session", "start", "full"}
# SYNC-278: a bare bill number (`HB4003`, `SB 12`, `HR5`), the shape of a piece left over when a bill list was joined with
# commas. No session code has letters first and then only digits.
_BARE_BILL_NO = re.compile(r"^[A-Za-z]+ ?\d+$")
COMMA_BILL_LIST_MESSAGE = "join bills with +, not commas: put all the bills in ONE entry as 'bill_no=HB1+HB2' (send the plus as %2B)"


def _refuse_comma_joined_bills(entries: list[str]) -> None:
    """SYNC-278: on 2026-12-18 a list of 1,016 bills joined with commas became 1,016 sessions and 1,016 failing cloud scrapes.
    An entry after one that carries `bill_no=` and that is only a bill number is that mistake: a 400 before anything starts."""
    seen_bill_no = False
    bare = []
    for entry in entries:
        if seen_bill_no and _BARE_BILL_NO.match(entry):
            bare.append(entry)
        seen_bill_no = seen_bill_no or any(x.startswith("bill_no=") for x in entry.split()[1:])
    if bare:
        logger.warning("refused sessions: %d entries after a bill_no= entry are bill numbers (first %r); bills must be joined with +",
                       len(bare), bare[0])
        raise HTTPException(status_code=400, detail=f"{len(bare)} of the sessions entries are bill numbers (first: {bare[0]!r}); "
                                                    f"{COMMA_BILL_LIST_MESSAGE}")


def _parse_sessions(raw: str | None) -> list[str] | None:
    """SYNC-181: `?sessions=` as the scrape runs them, comma-separated, each in the form of `timing.<state>.sessions` in
    sync_schedule.yaml: a session code, then optional scraper arguments (`118 chamber=lower`; `bill_no=HB1` also works; `bill_no=HB1+HB2` is a list of bills in one entry, sent as `%2B`).
    None when absent; a 400 on anything else, so nothing unexpected reaches the scraper's command."""
    if raw is None:
        return None
    entries = [" ".join(e.split()) for e in raw.split(",")]  # one spelling per entry, so duplicates collapse
    if not entries or any(not e for e in entries):
        raise HTTPException(status_code=400, detail="sessions must be a comma-separated list of non-empty entries")
    _refuse_comma_joined_bills(entries)
    for entry in entries:
        code, *extras = entry.split()
        bad = not _SESSION_CODE.match(code) or any(
            not (_BILL_NO_PLUS.match(x) or ((m := _SESSION_EXTRA.match(x)) and m.group(1) not in _SESSION_RESERVED))
            for x in extras)
        if bad:
            raise HTTPException(status_code=400, detail=(
                f"bad session entry {entry!r}: a session code, then optional key=value scraper arguments "
                f"(not {', '.join(sorted(_SESSION_RESERVED))}), for example '118 chamber=lower'"))
    return list(dict.fromkeys(entries))


async def _take_state_lock(target: str) -> str:
    """SYNC-153: take the state's pipeline lock before answering, so the answer cannot race the run: 409 while it is
    held; otherwise the token goes to the background run, which never takes the lock a second time."""
    from ddp_sync.services.redis_store import HANDOFF_TTL_S, acquire_state_lock

    # A short TTL until the background run starts and extends it to the full one (redis_store.HANDOFF_TTL_S).
    token = await acquire_state_lock(target, HANDOFF_TTL_S)
    if token is None:
        raise HTTPException(status_code=409, detail=f"a run for {target} is in progress (its pipeline lock is held)")
    return token


async def _run_state_pipeline_in_background(target: str, config: dict, archive_config: dict, **kwargs) -> None:
    """The manual trigger's background task: the scheduler's own pipeline. Its outcome is the status record
    `openstates_scrape_<state>` (written by the pipeline) and the log; a failed run is logged here, not raised into
    the web server after the 202 has gone."""
    from ddp_sync.pipelines.openstates_scrape import (
        PipelineBusy,
        PipelineFailed,
        run_state_pipeline,
    )

    try:
        await run_state_pipeline(target, config, archive_config, **kwargs)
    except (PipelineFailed, PipelineBusy) as e:
        logger.error("manual openstates pipeline failed: %s", e)
    except Exception:  # a background task has no caller left to raise to
        logger.exception("manual openstates pipeline for %s raised", target)


@router.post("/trigger/openstates-scrape/{target}", status_code=202)
async def trigger_openstates_scrape(
    target: str,
    background_tasks: BackgroundTasks,
    skip_people_check: bool = False,
    full: bool = False,
    sessions: str | None = None,
    token: str = Depends(api_key_auth),
):
    """Trigger an OpenStates job immediately, without waiting for its cron.

    Returns 202 Accepted immediately; the job runs in the background. A state's outcome is its status record in
    Redis (ddp:flow:openstates_scrape_<state>) and ddp-sync's structured log; the answer never says "archived".

    Targets:
        patches     — run apply-local-patches.sh (idempotent, ~30s)
        people      — git pull people repo + os-people to-database for all states
        people-pull — git pull --ff-only of the people checkout only (SYNC-102)
        fork-check  — how far each DDP fork is behind its upstream (measure and alert only)
        drift-check — compare this host's jurisdiction lists with jurisdictions.yaml (OPEN-330; alerts on drift)
        <state>     — any state the manifest says we scrape (status not paused or probing; `usa` for the US):
                      the same pipeline as its scheduled job (SYNC-152): scrape every session, then archive,
                      then LegBot. SYNC-147: a state that is not live yet and has no legislators in production
                      answers 409 (runbook rule 1); `?skip_people_check=true` starts it anyway.
                      SYNC-153: the state's pipeline lock is taken BEFORE the answer: 409 while a run for that
                      state (scheduled, manual scrape or manual archive) holds it; a 202 means this run owns it.
                      SYNC-181: `?sessions=118 chamber=lower,118 chamber=upper` runs those sessions instead of the
                      scheduled ones (each entry in the form of `timing.<state>.sessions`); `?full=true` makes every
                      collection full, with no `start=` cutoff, so every bill is scraped again (a whole-session
                      re-import; the cloud path only, a 400 otherwise). A full run renews the state's lock for as
                      long as it lasts, so the state's nightly is refused throughout. Example (the US re-import):
                      `?full=true&sessions=118%20chamber%3Dlower,118%20chamber%3Dupper,119%20chamber%3Dlower,...`
    """
    from ddp_sync.pipelines.fork_upstream_check import run_fork_upstream_check_job
    from ddp_sync.pipelines.jurisdiction_drift_check import run_jurisdiction_drift_check
    from ddp_sync.pipelines.openstates_scrape import (
        run_patch_refresh_job,
        run_people_pull_job,
        run_people_refresh_job,
    )
    from ddp_sync.scheduler import get_scheduler

    scheduler = get_scheduler()
    config = scheduler._sync_config.get("openstates_scrape", {}) if scheduler else {}
    archive_config = scheduler._sync_config.get("openstates_archive", {}) if scheduler else {}

    session_list = _parse_sessions(sessions)
    if target in _OPENSTATES_JOB_TARGETS:
        if full or session_list is not None:
            raise HTTPException(status_code=400, detail=f"full and sessions apply to a state, not to {target}")
        job_map = {
            "patches": run_patch_refresh_job,
            "people": run_people_refresh_job,
            "people-pull": run_people_pull_job,
            "fork-check": run_fork_upstream_check_job,
            "drift-check": run_jurisdiction_drift_check,
        }
        background_tasks.add_task(job_map[target], config)
        return {"status": "started", "target": target}

    single_targets = _single_jurisdiction_targets(config)
    if target in single_targets:
        # SYNC-147: a state that is not live yet and has no legislators in production is refused HERE, so the answer
        # to the person triggering it says so (the job itself runs in the background). `?skip_people_check=true` starts
        # it anyway, on purpose; the job logs that.
        from ddp_sync.pipelines.openstates_scrape import (
            _cloud_path_owns,
            people_check_refusal,
        )

        if full and not _cloud_path_owns(target, config):
            raise HTTPException(status_code=400, detail=f"full=true runs on the cloud path only, and {target} is not on it")
        # only what was asked for, so an ordinary run is started exactly as before
        run = {k: v for k, v in (("sessions", session_list), ("full", True if full else None)) if v is not None}
        if not skip_people_check:
            refusal = await people_check_refusal(target, config)
            if refusal:
                raise HTTPException(status_code=409, detail=f"{refusal} Add ?skip_people_check=true to start it anyway (recorded in the log).")
        token = await _take_state_lock(target)
        if skip_people_check:
            background_tasks.add_task(_run_state_pipeline_in_background, target, config, archive_config,
                                      skip_people_check=True, lock_token=token, **run)
            return {"status": "started", "target": target, "people_check": "skipped on purpose", **run}
        background_tasks.add_task(_run_state_pipeline_in_background, target, config, archive_config,
                                  people_checked=True, lock_token=token, **run)
        return {"status": "started", "target": target, **run}

    available = sorted(_OPENSTATES_JOB_TARGETS | single_targets)
    raise HTTPException(
        status_code=404,
        detail=f"Unknown target '{target}'. Available: {', '.join(available)}",
    )


async def _run_archive_only_in_background(
    target: str, archive_config: dict, lock_token: str, limit: int | None = None
) -> None:
    """The manual archive trigger's background task: a failed or raising run is logged, never raised into the server."""
    from ddp_sync.pipelines.openstates_archive import run_archive_only

    try:
        await run_archive_only(target, archive_config, lock_token=lock_token, **({"limit": limit} if limit is not None else {}))
    except Exception:  # a background task has no caller left to raise to
        logger.exception("manual openstates archive for %s raised", target)


@router.post("/trigger/openstates-archive/{target}", status_code=202)
async def trigger_openstates_archive(
    target: str,
    background_tasks: BackgroundTasks,
    limit: int | None = Query(None, ge=1),
    token: str = Depends(api_key_auth),
):
    """Archive one state now (SYNC-153), with the same retry and alert as the archive after its scrape.

    `limit` (SYNC-264, optional, a positive whole number; 422 otherwise) caps the run at that many bills (cloud_archiver's
    `n=<count>`): a first run of a new state, a few bills, before a full one. Only for an archive that runs on Fargate
    (`openstates_archive.use_fargate`); 422 otherwise rather than ignored. Without it the run is exactly what it was.

    Accepts any state whose manifest entry has `archive.enabled` (spelled `us` for the US; `usa` is accepted as an
    alias). Takes the state's pipeline lock BEFORE answering: 409 while a run for that state (a scrape pipeline or
    another archive) holds it; 202 means this run owns it; 404 for any other target (the old `all` target is gone:
    a batch of every archive at once would bypass the per-state lock). The outcome is the status record
    `openstates_archive_<state>` (completed / failed, with the attempt count) and the log, never the HTTP answer.
    """
    from ddp_sync.pipelines.openstates_archive import _archive_jurisdiction_code
    from ddp_sync.pipelines.openstates_scrape import _get_root
    from ddp_sync.scheduler import get_scheduler
    from ddp_sync.services.jurisdiction_enrollment import enrolled

    scheduler = get_scheduler()
    config = scheduler._sync_config.get("openstates_archive", {}) if scheduler else {}
    # The manifest's archive.enabled is the ONE list (no yaml list, no default list).
    jurisdictions = set(enrolled("archive", None, _get_root(config)) or [])
    code = _archive_jurisdiction_code(target.strip().lower())
    if code not in jurisdictions:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown target '{target}'. Available: {', '.join(sorted(jurisdictions))}",
        )
    if limit is not None and not config.get("use_fargate", False):
        raise HTTPException(status_code=422, detail="limit needs the archive to run on Fargate (openstates_archive.use_fargate); it is not applied to a local run")
    lock = await _take_state_lock(code)
    background_tasks.add_task(_run_archive_only_in_background, code, config, lock, *([limit] if limit is not None else []))
    return {"status": "started", "target": code}


# A one-off publish may only write under a probe prefix (`dev-probe-...`, the read-only probes' own space); the host's own
# prefix, `prod`, or any other is refused, so a person's one-off can never overwrite what a real run reads.
_COOKIE_PUBLISH_PREFIX = re.compile(r"^dev-probe-[A-Za-z0-9._-]{1,70}$")


async def _run_cookie_publish_in_background(jurisdiction: str, prefix: str) -> None:
    """The one-off cookie publish's background task: the outcome is the log line, never the HTTP answer."""
    from ddp_sync.pipelines.mi_cookie_publish import run_cookie_publish_job

    try:
        result = await run_cookie_publish_job(jurisdiction, prefix=prefix)
        logger.info("manual cookie publish for %s finished: %s", jurisdiction, result)
    except Exception:  # a background task has no caller left to raise to
        logger.exception("manual cookie publish for %s raised", jurisdiction)


@router.post("/trigger/cookie-publish/{jurisdiction}", status_code=202)
async def trigger_cookie_publish(
    jurisdiction: str,
    prefix: str,
    background_tasks: BackgroundTasks,
    token: str = Depends(api_key_auth),
):
    """SYNC-225: mint one jurisdiction's WAF cookies through ScrapeBot now and publish them to
    `<prefix>/<jurisdiction>/_cache/<jurisdiction>_waf_cookies.json` in the scraper-memory bucket (a person's one-off,
    for example Kansas's first publish for the read-only Fargate probe).

    `prefix` is REQUIRED, has no default, and must start with `dev-probe-` (422 otherwise): a one-off only ever writes
    into a probe's own space, never under the host's SCRAPER_MEMORY_PREFIX or `prod` (the scheduled Michigan job is
    separate and uses the host's prefix). Which jurisdictions can be minted is ScrapeBot's registry
    (an unknown one fails the mint and nothing is uploaded); ddp-sync keeps no list. Returns 202; the result (the key, or
    the reason it failed: names only, never a cookie value) is in the log.
    """
    jurisdiction = jurisdiction.strip().lower()
    if not is_valid_key(jurisdiction):
        raise HTTPException(status_code=422, detail=_BAD_KEY)
    if not _COOKIE_PUBLISH_PREFIX.fullmatch(prefix):
        raise HTTPException(status_code=422, detail="prefix must start with 'dev-probe-' and use only letters, digits, '.', '_' or '-'")
    background_tasks.add_task(_run_cookie_publish_in_background, jurisdiction, prefix)
    return {"status": "started", "jurisdiction": jurisdiction, "prefix": prefix}


@router.post("/trigger/openstates-backfill/{jurisdiction}", status_code=202)
async def trigger_openstates_backfill(
    jurisdiction: str,
    subcommand: str,
    background_tasks: BackgroundTasks,
    mode: str = "dry-run",
    session: str | None = None,
    token: str = Depends(api_key_auth),
):
    """OPEN-268: run an os-text-extract data-quality subcommand for one jurisdiction as a
    Fargate task, instead of an ad-hoc invocation in this host's own bare venv.

    Returns 202 Accepted immediately, with a `run_id` that also appears in every structured
    log line the job itself produces (openstates_backfill.py) -- the correlation handle
    between this immediate response and the job's eventual result, since a dry-run's whole
    value is its printed summary (`output` in the log line, once the job finishes) and
    nothing about it lands anywhere else to check instead. Unlike the scrape/archive triggers,
    there is no flow-status Redis key or jurisdiction allowlist here -- this is meant for
    occasional, deliberate, human/prod-agent-watched invocations (the RDS data-quality
    backfill this ticket comes out of), not a scheduled job with its own config section, so
    the caller is trusted to know which jurisdiction and subcommand they mean rather than this
    endpoint validating against a pre-declared list.

    subcommand: one of reextract, refresh-extraction, recompute-diff-order
    mode: dry-run (default) or commit
    session: optional, passed through as os-text-extract's own --session flag
    """
    import uuid

    from ddp_sync.pipelines.openstates_backfill import (
        ALLOWED_MODES,
        ALLOWED_SUBCOMMANDS,
        run_backfill_job,
    )
    from ddp_sync.scheduler import get_scheduler

    if subcommand not in ALLOWED_SUBCOMMANDS:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown subcommand '{subcommand}'. Available: {sorted(ALLOWED_SUBCOMMANDS)}",
        )
    if mode not in ALLOWED_MODES:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown mode '{mode}'. Available: {sorted(ALLOWED_MODES)}",
        )

    if not is_valid_key(jurisdiction):  # SYNC-258: it goes into a Fargate command line as given
        raise HTTPException(status_code=422, detail=_BAD_KEY)

    scheduler = get_scheduler()
    config = scheduler._sync_config.get("openstates_archive", {}) if scheduler else {}
    run_id = f"{jurisdiction}-{subcommand}-{mode}-{uuid.uuid4().hex[:12]}"
    background_tasks.add_task(
        run_backfill_job,
        jurisdiction,
        subcommand,
        mode,
        session=session,
        config=config,
        run_id=run_id,
    )
    return {
        "status": "started",
        "run_id": run_id,
        "jurisdiction": jurisdiction,
        "subcommand": subcommand,
        "mode": mode,
    }


@router.post("/trigger/knowledge-base-backfill/{jurisdiction}", status_code=202)
async def trigger_knowledge_base_backfill(
    jurisdiction: str,
    background_tasks: BackgroundTasks,
    stage: str | None = None,
    dry_run: bool = True,
    restart: bool = False,
    token: str = Depends(api_key_auth),
):
    """SYNC-90: backfill the `ddp-knowledge-base` index for one jurisdiction (PLAN-enterprise-
    search.md 5.6), through the same embedding code as the post-archive hook.

    Returns 202 at once with a `run_id` that appears in every structured log line the run writes;
    like OPEN-268's backfill, the dry run's result (bills per stage and how many remain) lands in
    the log line `knowledge_base_backfill_dry_run`, not in this response, because a real run lasts
    hours. Defaults to `dry_run=true`.

    stage: one of current, diffs, prior-sessions, history; omit to run current, prior-sessions and history in
    order (`diffs` is valid but never in the default: version diffs are not embedded, 2026-10-05)
    (finished stages are skipped, interrupted ones resume from their checkpoint).
    restart: forget the checkpoint(s) and walk from the start.

    404 for an unknown stage or a jurisdiction not enrolled in
    the manifest's `enrollment.embedding` (SYNC-157); 503 when `KNOWLEDGE_BASE_INDEX_NAME` or the read api
    is not configured on this host; 409 when a backfill of this jurisdiction is already running.
    """
    from ddp_sync.config import get_settings, knowledge_base_settings
    from ddp_sync.pipelines.knowledge_base_backfill import (
        DEFAULT_STAGES,
        STAGES,
        lock_holder,
        run_knowledge_base_backfill,
    )
    from ddp_sync.pipelines.knowledge_base_embedding import read_target
    from ddp_sync.pipelines.openstates_archive import _mac_capable
    from ddp_sync.scheduler import get_scheduler

    if stage is not None and stage not in STAGES:
        raise HTTPException(status_code=404, detail=f"Unknown stage '{stage}'. Available: {list(STAGES)}")

    scheduler = get_scheduler()
    config = scheduler._sync_config.get("openstates_archive", {}) if scheduler else {}
    from ddp_sync.pipelines.openstates_scrape import _get_root
    from ddp_sync.services.jurisdiction_enrollment import enrolled as _enrolled

    enrolled = {str(j).lower() for j in (_enrolled("embedding", None, _get_root(config)) or [])}  # SYNC-157: the manifest
    if jurisdiction.lower() not in enrolled:
        raise HTTPException(
            status_code=404,
            detail=f"'{jurisdiction}' is not enrolled in the manifest's enrollment.embedding: {sorted(enrolled)}",
        )

    settings = get_settings()
    if not settings.knowledge_base_index_name:
        raise HTTPException(status_code=503, detail="KNOWLEDGE_BASE_INDEX_NAME is not set on this host")
    try:
        knowledge_base_settings(settings)  # refuses the legacy index here, not silently in the background
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    api_base, api_key = read_target(settings, mac_capable=_mac_capable())
    if not api_base:
        raise HTTPException(status_code=503, detail="no api-v3 read path is configured on this host")

    if not dry_run:
        holder = await lock_holder(jurisdiction)
        if holder:
            raise HTTPException(status_code=409, detail={"error": "already_running", "current_run_id": holder})

    import uuid

    run_id = f"{jurisdiction}-kb-backfill-{'dry' if dry_run else 'run'}-{uuid.uuid4().hex[:12]}"
    background_tasks.add_task(
        run_knowledge_base_backfill,
        jurisdiction,
        [stage] if stage else None,
        settings=settings,
        api_base=api_base,
        api_key=api_key,
        config=config,
        dry_run=dry_run,
        restart=restart,
        run_id=run_id,
    )
    return {
        "status": "started",
        "run_id": run_id,
        "jurisdiction": jurisdiction,
        "stages": [stage] if stage else list(DEFAULT_STAGES),
        "dry_run": dry_run,
        "restart": restart,
    }


@router.post("/trigger/vote-person-backfill", status_code=202)
async def trigger_vote_person_backfill(
    background_tasks: BackgroundTasks,
    mode: str = "dry-run",
    token: str = Depends(api_key_auth),
):
    """SYNC-74 (VOTEBOT-7/OPEN-2 recurrence): run backfill-vote-person-resolution.py as a
    Fargate task, the same way OPEN-268's openstates-backfill endpoint runs os-text-extract
    subcommands -- a separate, small endpoint rather than a fourth allowed subcommand there,
    since the vote-person backfill has a genuinely different CLI shape (no jurisdiction or
    subcommand, just an optional --dry-run/--commit).

    Returns 202 Accepted immediately, with a `run_id` that also appears in every structured
    log line the job itself produces (vote_person_backfill.py) -- the correlation handle
    between this immediate response and the job's eventual result, matching
    trigger_openstates_backfill's own reasoning.

    mode: dry-run (default) or commit
    """
    import uuid

    from ddp_sync.pipelines.vote_person_backfill import (
        ALLOWED_MODES,
        run_fargate_script_job,
    )
    from ddp_sync.scheduler import get_scheduler

    if mode not in ALLOWED_MODES:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown mode '{mode}'. Available: {sorted(ALLOWED_MODES)}",
        )

    scheduler = get_scheduler()
    config = scheduler._sync_config.get("openstates_archive", {}) if scheduler else {}
    run_id = f"vote-person-backfill-{mode}-{uuid.uuid4().hex[:12]}"
    background_tasks.add_task(
        run_fargate_script_job,
        "vote-person-backfill",
        mode,
        config=config,
        run_id=run_id,
    )
    return {"status": "started", "run_id": run_id, "mode": mode}


@router.post("/trigger/knowledge-base-reconcile/{jurisdiction}", status_code=202)
async def trigger_knowledge_base_reconcile_plan(
    jurisdiction: str,
    background_tasks: BackgroundTasks,
    ledger: bool = False,
    token: str = Depends(api_key_auth),
):
    """SYNC-95: the dry run of the reconcile pass for one jurisdiction. It always plans and never
    writes: it lists the jurisdiction's archived bills, counts the ones the Redis version cache has no
    record of, samples a few to estimate the documents, chunks, tokens and dollars they would cost, and
    logs the result as `knowledge_base_reconcile_plan` (like the backfill's dry run, the numbers land in
    the log, not in this 202). The real pass is the post-archive hook's, switched on by
    `openstates_archive.knowledge_base_embedding.reconcile.max_bills_per_run`.

    404 for a jurisdiction not enrolled in the manifest's `enrollment.embedding` (SYNC-157); 503 when
    `KNOWLEDGE_BASE_INDEX_NAME` or the read api is not configured on this host.

    `ledger=true` plans the api-v3 ledger reconcile instead (`knowledge_base_embedding.ledger`): the bills
    whose documents are missing, changed or (if `delete_orphans` is on) orphaned, rather than the ones with
    no record. Needs api-v3's `/ddp/embedding/ledger` (OPEN-319); without it the plan reports
    `ledger_unavailable`."""
    import uuid

    from ddp_sync.config import get_settings, knowledge_base_settings
    from ddp_sync.pipelines.knowledge_base_embedding import plan_reconcile, read_target, session_scope
    from ddp_sync.pipelines.openstates_archive import _delete_orphans, _mac_capable
    from ddp_sync.scheduler import get_scheduler

    scheduler = get_scheduler()
    config = scheduler._sync_config.get("openstates_archive", {}) if scheduler else {}
    from ddp_sync.pipelines.openstates_scrape import _get_root
    from ddp_sync.services.jurisdiction_enrollment import enrolled as _enrolled

    enrolled = {
        str(j).lower()
        for j in (_enrolled("embedding", None, _get_root(config)) or [])  # SYNC-157: the manifest
    }
    if jurisdiction.lower() not in enrolled:
        raise HTTPException(
            status_code=404,
            detail=f"'{jurisdiction}' is not enrolled in the manifest's enrollment.embedding: {sorted(enrolled)}",
        )
    settings = get_settings()
    if not settings.knowledge_base_index_name:
        raise HTTPException(status_code=503, detail="KNOWLEDGE_BASE_INDEX_NAME is not set on this host")
    try:
        knowledge_base_settings(settings)  # refuses the legacy index here, not silently in the background
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    api_base, api_key = read_target(settings, mac_capable=_mac_capable())
    if not api_base:
        raise HTTPException(status_code=503, detail="no api-v3 read path is configured on this host")

    run_id = f"{jurisdiction}-kb-reconcile-plan-{uuid.uuid4().hex[:12]}"
    background_tasks.add_task(plan_reconcile, jurisdiction.lower(), api_base=api_base, api_key=api_key, run_id=run_id,
                              use_ledger=ledger, delete_orphans=_delete_orphans(config),
                              allowed_sessions=session_scope(jurisdiction.lower(), _get_root(config)))
    return {"status": "started", "run_id": run_id, "jurisdiction": jurisdiction, "dry_run": True, "ledger": ledger}


@router.post("/trigger/knowledge-base-ledger-embed/{jurisdiction}", status_code=202)
async def trigger_knowledge_base_ledger_embed(
    jurisdiction: str,
    background_tasks: BackgroundTasks,
    max_usd: float = Query(...),
    execute: bool = False,
    token: str = Depends(api_key_auth),
):
    """SYNC-287: re-embed one state's missing and changed knowledge-base documents NOW, without a re-archive, with a dollar
    cap. It runs `_reconcile_from_ledger`, the same code as the post-archive hook, with orphan deletion forced OFF and only
    the sessions the manifest's `enrollment.embedding_sessions` allows (none listed = every stored session).

    `max_usd` is required and positive (422 otherwise). It is checked twice against the ESTIMATE formula (tokens x $0.13 per
    million, 4 characters per token, as the dry run), never a billed amount: the plan's `estimate.usd` above it refuses the
    run, and the running estimated spend stops the run cleanly BEFORE the next bill that would pass it.

    Answers 202 at once with a `run_id`; everything slow (the plan of a big state reads every ledger page and a sample of bills,
    with no overall limit) happens afterwards, like SYNC-280's background run. Read the outcome with
    GET /trigger/knowledge-base-ledger-embed/{run_id}: status queued / running / completed / partial / failed / lost, `error`
    (`estimate_over_cap`, `plan_error:<why>`, `state_busy`, `pipeline_error`, or the stop reason of a partial run) and `result`
    (`plan`, `would_embed`, and `run`: the summary of the execute run). The plan is also the log line `knowledge_base_reconcile_plan`
    and a run ends with `knowledge_base_ledger_embed_done` (stopped_reason `done` | `cap_reached` | `failed_bills_limit` | `error`).

    Dry run by default: without `execute=true` it only plans and writes nothing. With `execute=true` it takes the state's pipeline
    lock before answering (409 while a scrape, an archive or another run of this route holds it) and holds it to the end; after the
    plan it refuses (`estimate_over_cap`, `plan_error`) or embeds. A stopped or crashed run is continued by calling again: the
    documents already embedded are in the version records and are skipped.

    404 for a jurisdiction not enrolled in the manifest's `enrollment.embedding`; 503 when `KNOWLEDGE_BASE_INDEX_NAME`, the read
    api or Redis (the record) is not available on this host."""
    import math

    from ddp_sync.config import get_settings, knowledge_base_settings
    from ddp_sync.pipelines.knowledge_base_embedding import read_target, session_scope
    from ddp_sync.pipelines.knowledge_base_ledger_background import (
        new_run_record,
        run_ledger_embed_in_background,
        storage_id,
    )
    from ddp_sync.pipelines.openstates_archive import _mac_capable
    from ddp_sync.pipelines.openstates_scrape import _get_root
    from ddp_sync.scheduler import get_scheduler
    from ddp_sync.services.jurisdiction_enrollment import enrolled as _enrolled
    from ddp_sync.services.redis_store import get_redis_store, release_state_lock

    if not math.isfinite(max_usd) or max_usd <= 0:
        raise HTTPException(status_code=422, detail="max_usd must be a positive number (the most this run may spend, estimated)")
    scheduler = get_scheduler()
    config = scheduler._sync_config.get("openstates_archive", {}) if scheduler else {}
    enrolled = {str(j).lower() for j in (_enrolled("embedding", None, _get_root(config)) or [])}
    if jurisdiction.lower() not in enrolled:
        raise HTTPException(
            status_code=404,
            detail=f"'{jurisdiction}' is not enrolled in the manifest's enrollment.embedding: {sorted(enrolled)}",
        )
    settings = get_settings()
    if not settings.knowledge_base_index_name:
        raise HTTPException(status_code=503, detail="KNOWLEDGE_BASE_INDEX_NAME is not set on this host")
    try:
        knowledge_base_settings(settings)  # refuses the legacy index here, not silently in the background
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    api_base, api_key = read_target(settings, mac_capable=_mac_capable())
    if not api_base:
        raise HTTPException(status_code=503, detail="no api-v3 read path is configured on this host")
    store = get_redis_store()
    if not store.is_available:
        raise HTTPException(status_code=503, detail="Redis is not available: the run's record needs it (retry shortly).")

    import uuid

    j = jurisdiction.lower()
    sessions = session_scope(j, _get_root(config))
    run_id = f"{j}-kb-ledger-embed-{'run' if execute else 'dry'}-{uuid.uuid4().hex[:12]}"
    lock = await _take_state_lock(j) if execute else None  # 409 now, not after a long plan; the run keeps it to the end
    record = new_run_record(run_id, {"jurisdiction": j, "execute": execute, "max_usd": max_usd, "sessions": sessions})
    if not await store.create_legbot_session_run(storage_id(run_id), record):
        await release_state_lock(j, lock)
        raise HTTPException(status_code=503, detail="The run record could not be written: retry shortly.")
    background_tasks.add_task(
        run_ledger_embed_in_background, run_id, record, jurisdiction=j, execute=execute, max_usd=max_usd, config=config,
        lock_token=lock, settings=settings, api_base=api_base, api_key=api_key, allowed_sessions=sessions,
    )
    return {"status": "accepted", "run_id": run_id, "jurisdiction": j, "execute": execute, "max_usd": max_usd}


@router.get("/trigger/knowledge-base-ledger-embed/{run_id}")
async def get_knowledge_base_ledger_embed_run(run_id: str, token: str = Depends(api_key_auth)):
    """A ledger embed run's record (SYNC-287): status queued / running / completed / partial / failed / lost, `error`, `result`
    (`plan`, `would_embed`, `run`). 404 for a run id it has no record of (never accepted here, or older than 7 days)."""
    from ddp_sync.pipelines.knowledge_base_ledger_background import storage_id
    from ddp_sync.pipelines.scraper_triggered_legbot import session_run_as_read
    from ddp_sync.services.redis_store import get_redis_store

    record = await get_redis_store().get_legbot_session_run(storage_id(run_id))
    if record is None:
        raise HTTPException(status_code=404, detail=f"No ledger embed run {run_id}.")
    return session_run_as_read(record)


@router.post("/trigger/knowledge-base-draft-cleanup/{jurisdiction}", status_code=202)
async def trigger_knowledge_base_draft_cleanup(
    jurisdiction: str,
    background_tasks: BackgroundTasks,
    dry_run: bool = True,
    token: str = Depends(api_key_auth),
):
    """SYNC-191 (OPEN-861): remove the knowledge-base vectors of drafts a bill has since replaced (Montana's "LC nnnn").
    Dry run by default: it lists the introduced drafts api-v3 names (the ledger with and without
    `exclude_introduced_drafts`) and counts the documents and vectors recorded for them; `dry_run=false` deletes those
    vectors by exact id and empties their version records. Bill data and LegBot's artifacts are never touched. The result
    lands in the log line `knowledge_base_draft_cleanup` (not in this 202). Run the dry run, read it, then apply.

    404 for a jurisdiction not enrolled in the manifest's `enrollment.embedding`; 503 when `KNOWLEDGE_BASE_INDEX_NAME` or
    the read api is not configured on this host. Needs api-v3's OPEN-870 option: an older api-v3 ignores it, both ledgers
    then match and the run finds no drafts."""
    import uuid

    from ddp_sync.config import get_settings, knowledge_base_settings
    from ddp_sync.pipelines.knowledge_base_draft_cleanup import remove_introduced_draft_vectors
    from ddp_sync.pipelines.knowledge_base_embedding import read_target
    from ddp_sync.pipelines.openstates_archive import _mac_capable
    from ddp_sync.pipelines.openstates_scrape import _get_root
    from ddp_sync.scheduler import get_scheduler
    from ddp_sync.services.jurisdiction_enrollment import enrolled as _enrolled

    scheduler = get_scheduler()
    config = scheduler._sync_config.get("openstates_archive", {}) if scheduler else {}
    enrolled = {str(j).lower() for j in (_enrolled("embedding", None, _get_root(config)) or [])}
    if jurisdiction.lower() not in enrolled:
        raise HTTPException(
            status_code=404,
            detail=f"'{jurisdiction}' is not enrolled in the manifest's enrollment.embedding: {sorted(enrolled)}",
        )
    settings = get_settings()
    if not settings.knowledge_base_index_name:
        raise HTTPException(status_code=503, detail="KNOWLEDGE_BASE_INDEX_NAME is not set on this host")
    try:
        knowledge_base_settings(settings)  # refuses the legacy index here, not silently in the background
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    api_base, api_key = read_target(settings, mac_capable=_mac_capable())
    if not api_base:
        raise HTTPException(status_code=503, detail="no api-v3 read path is configured on this host")

    run_id = f"{jurisdiction}-kb-draft-cleanup-{'dry' if dry_run else 'run'}-{uuid.uuid4().hex[:12]}"
    background_tasks.add_task(remove_introduced_draft_vectors, jurisdiction.lower(), api_base=api_base, api_key=api_key,
                              settings=settings, apply=not dry_run, run_id=run_id)
    return {"status": "started", "run_id": run_id, "jurisdiction": jurisdiction, "dry_run": dry_run}


@router.post("/trigger/knowledge-base-entities/{entity}", status_code=202)
async def trigger_knowledge_base_entities(
    entity: str,
    background_tasks: BackgroundTasks,
    dry_run: bool = True,
    token: str = Depends(api_key_auth),
):
    """SYNC-91: embed organizations into `ddp-knowledge-base` (PLAN-enterprise-search.md 5.6), through
    the same embedder as the bill hook. Returns 202 with a `run_id`; the totals land in the log
    (`knowledge_base_entities_run` / `_incomplete`). Defaults to a dry run (counts what it would
    write, writes nothing).

    entity: `organizations` (every public organization in ddp-broker-py; needs BROKER-144 deployed
    there). Legislators are not embedded (SYNC-94), so `legislators` is an unknown entity.

    404 for an unknown entity; 503 when `KNOWLEDGE_BASE_INDEX_NAME` is not usable on this host or
    `DDP_BROKER_API_BASE` is not configured."""
    import uuid

    from ddp_sync.config import get_settings, knowledge_base_settings
    from ddp_sync.pipelines.knowledge_base_entities import run_knowledge_base_entities

    if entity != "organizations":
        raise HTTPException(status_code=404, detail=f"Unknown entity '{entity}'. Available: ['organizations']")

    settings = get_settings()
    try:
        knowledge_base_settings(settings)  # unset or the legacy index: refuse here, not in the background
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if not settings.ddp_broker_api_base:
        raise HTTPException(status_code=503, detail="DDP_BROKER_API_BASE is not configured on this host")

    run_id = f"kb-entities-{entity}-{'dry' if dry_run else 'run'}-{uuid.uuid4().hex[:12]}"
    background_tasks.add_task(
        run_knowledge_base_entities,
        settings=settings,
        dry_run=dry_run,
        run_id=run_id,
    )
    return {"status": "started", "run_id": run_id, "entity": entity, "dry_run": dry_run}


@router.post("/trigger/open304-lis-identifiers", status_code=202)
async def trigger_open304_lis_identifiers(
    background_tasks: BackgroundTasks,
    mode: str = "dry-run",
    token: str = Depends(api_key_auth),
):
    """OPEN-304: run open304-add-lis-identifiers.py as a Fargate task -- adds the 14 missing
    `lis`-scheme PersonIdentifier rows for senators whose votes can't resolve to a person (and
    so show as "Unknown" party in VoteBot) until this exists. Shares run_fargate_script_job with
    /trigger/vote-person-backfill above (see that pipeline module's docstring for why this is a
    registered `job` key rather than a third near-duplicate module) -- this endpoint just wires
    up the "open304-lis-identifiers" key with its own dedicated, discoverable URL rather than a
    generic `/trigger/fargate-script/{job}` route, matching every other one-off trigger in this
    file.

    Note: this only lets *future* scrapes resolve these 14 senators' votes correctly. It does not
    retroactively fix votes already imported before these identifiers existed -- that needs a
    follow-up run of /trigger/vote-person-backfill (safe to re-run any time; it only fills in
    still-null voter_id values, using whatever identifiers exist in PersonIdentifier at the time
    it runs).

    Returns 202 Accepted immediately, with a `run_id` that also appears in every structured log
    line the job itself produces, same correlation-handle reasoning as
    trigger_vote_person_backfill above.

    mode: dry-run (default) or commit
    """
    import uuid

    from ddp_sync.pipelines.vote_person_backfill import (
        ALLOWED_MODES,
        run_fargate_script_job,
    )
    from ddp_sync.scheduler import get_scheduler

    if mode not in ALLOWED_MODES:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown mode '{mode}'. Available: {sorted(ALLOWED_MODES)}",
        )

    scheduler = get_scheduler()
    config = scheduler._sync_config.get("openstates_archive", {}) if scheduler else {}
    run_id = f"open304-lis-identifiers-{mode}-{uuid.uuid4().hex[:12]}"
    background_tasks.add_task(
        run_fargate_script_job,
        "open304-lis-identifiers",
        mode,
        config=config,
        run_id=run_id,
    )
    return {"status": "started", "run_id": run_id, "mode": mode}


@router.post("/trigger/grantbot-similarity-refresh")
async def trigger_grantbot_similarity_refresh(token: str = Depends(api_key_auth)):
    """Start GrantBot's full grantee-similarity refresh on demand (AGENTS-128).

    Mirrors the twice-yearly scheduled job (scheduler.py's grantbot_similarity_refresh): same wrapper,
    same CAMS endpoint. CAMS runs the work in its own background for a day or more and answers 409 when
    one is already running, which this reports as success with ``status: already_running``.
    """
    from ddp_sync.pipelines.grantbot_scrape import run_grantbot_similarity_refresh_job

    result = await run_grantbot_similarity_refresh_job(trigger="manual")
    if result.get("success"):
        return result

    if result.get("error") == "cams_not_configured":
        raise HTTPException(
            status_code=503,
            detail="CAMS_API_TOKEN not configured on this instance -- this "
            "endpoint only works on the Mac Studio instance, co-located "
            "with CAMS.",
        )
    raise HTTPException(status_code=502, detail=result)


@router.post("/trigger/grantbot-scrape-funders")
async def trigger_grantbot_scrape_funders(token: str = Depends(api_key_auth)):
    """Fire GrantBot's funder-scrape + Kindora enrichment job on demand (SYNC-36).

    Mirrors the monthly scheduled job (scheduler.py's grantbot_scrape) --
    same wrapper function, same CAMS endpoint, so an operator can trigger it
    ad hoc without waiting for the 1st of the month. Synchronous, not
    background-tasked: CAMS's own POST /api/v1/admin/scrape-funders already
    returns 202 and runs the real work in ITS background, so this call
    itself completes almost immediately either way.
    """
    from ddp_sync.pipelines.grantbot_scrape import run_grantbot_scrape_job

    result = await run_grantbot_scrape_job(trigger="manual")
    if result.get("success"):
        return result

    error = result.get("error")
    if error == "cams_not_configured":
        raise HTTPException(
            status_code=503,
            detail="CAMS_API_TOKEN not configured on this instance -- this "
            "endpoint only works on the Mac Studio instance, co-located "
            "with CAMS.",
        )
    if error == "cams_error":
        raise HTTPException(status_code=502, detail=result)
    # cams_unreachable, or any other value this wrapper might return in the future.
    raise HTTPException(status_code=502, detail=result)
