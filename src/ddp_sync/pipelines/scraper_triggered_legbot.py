"""SYNC-48: overlap-safe, independently-gated scraper-triggered LegBot dispatch.

Where this came from: ddp-infra's PLAN-legbot.md §32 (production-operations
readiness gate) found that every LegBot dispatch to date has been a manual
batch call via POST /trigger/bill-artifact-generation -- nothing defines or
protects the actual "run this automatically whenever a scraper finishes"
hook ddp-sync would need for a real pilot. This module is that primitive:
a thin, overlap-safe wrapper around run_legbot_pipeline
(session_pipeline_runner.py), meant to be called by whatever eventually
becomes the real scraper-completion hook.

Three design points, already decided in SYNC-48's own ticket (not open
questions -- see the ticket for the full rationale):

1. Full-session re-evaluation, not changed-bills-only. This function does
   not track "what the scraper noticed as new" -- it always asks
   run_legbot_pipeline to re-check the whole session's coverage, exactly
   like a manual dispatch does. run_legbot_pipeline already "fills in
   whatever's missing" (its own docstring), so this is a property this
   module *relies on*, not one it re-implements.

2. Overlap handling: reject outright, never queue or coalesce. A plain
   Redis SET-NX-EX lock keyed by (jurisdiction_iso2, session_code) -- same
   primitive/pattern votebot_eval.py's own concurrency lock already uses in
   this codebase (LOCK_KEY, ex=lock_ttl, fenced release). Full
   lock-correctness machinery (atomic multi-key acquisition, stale-lock
   recovery, fencing tokens beyond the simple owner-check below) is
   deliberately NOT built here, per an explicit operator anti-overengineering
   instruction on this ticket -- and it isn't needed: because of point 1,
   a rejected trigger's work is never lost, only deferred to the next
   trigger for that same jurisdiction/session. A lock that occasionally
   over-rejects (e.g. a slow release) costs a few minutes of staleness, not
   a missed bill.

   OPEN-292: this lock is now a renewed LEASE, not a flat one-shot TTL. A
   real full-session sweep (limit=5000, no bill_candidates cap) has no
   bound on how long it takes -- MI's own 2025-2026 sweep ran 24-30+ hours,
   far past the original flat 4-hour TTL, leaving the run with zero overlap
   protection for most of its own runtime. `_lock_heartbeat_loop` below
   renews the lease every `lock_renewal_seconds` (default 120s, comfortably
   under the now-shorter `lock_ttl_seconds` default of 600s) for as long as
   the pipeline is still genuinely running, re-checking ownership before
   each renewal (same GET-and-compare pattern the existing fenced release
   already uses) so it can never resurrect a lock a later trigger has
   already legitimately acquired. This is still the anti-overengineering
   instruction's spirit, not a reversal of it: a short TTL plus renewal is
   less machinery than a fixed-but-large TTL that still eventually needs
   raising again for whatever the next longer session turns out to be --
   and it has a real, concrete side benefit the old flat TTL did not: a
   process that crashes hard (no clean shutdown, no `finally` reached) now
   loses its lock within roughly one TTL window instead of up to 4 hours.

3. A trigger-specific enable flag, independent of CAMS's own LEGBOT_ENABLED.
   LEGBOT_ENABLED (on the ddp-agents/CAMS side) is the last-resort "stop
   everything, including Agent Smith's manual dispatches" switch. This
   module's own LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED flag (SyncSettings)
   is a routine, ddp-sync-local control: flip it off to pause only the
   automated path while manual dispatches (this endpoint's own sibling,
   /trigger/bill-artifact-generation) keep working.

What this module deliberately does NOT do: wire itself into a real scraper
job. openstates_scrape.py's job function (run_state_pipeline, SYNC-152) does
not carry a resolved session_code per jurisdiction -- a state with no
`sessions` in its timing is scraped with session None (VA and UT have had two sessions
simultaneously active at once, so there is no single "the session that just
finished scraping" per jurisdiction to hand this function without first
solving that separately). Wiring a real completion hook needs that problem
solved first; forcing a wrong session_code through this trigger to make the
wiring exist would defeat point 1's whole safety argument (full-session
re-evaluation only makes overlap-rejection safe for the session it actually
re-evaluates). Tracked as a named follow-up, not built here.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

import structlog

from ddp_sync.config import get_settings
from ddp_sync.services import run_pause
from ddp_sync.slack_alerts import post_alert

logger = structlog.get_logger()

_LOCK_KEY_PREFIX = "ddp_sync:scraper_triggered_legbot:lock:"


async def legbot_session_run_in_flight(jurisdiction: str) -> bool:
    """SYNC-294: is a LegBot session run holding a per-session lock for this state right now? The same locks
    `trigger_scraper_session_pipeline` takes (one per state and session), read with a key scan. True when Redis cannot
    answer: the caller (the periodic full walk) is optional and must not start on a guess."""
    from ddp_sync.pipelines.openstates_archive import _archive_jurisdiction_code
    from ddp_sync.services.redis_store import get_redis_store

    client = get_redis_store()._client
    if client is None:
        return True
    try:
        code = _archive_jurisdiction_code(str(jurisdiction).strip().lower()).upper()
        async for _ in client.scan_iter(match=f"{_LOCK_KEY_PREFIX}{code}:*", count=1000):
            return True
        return False
    except Exception as e:  # noqa: BLE001
        logger.warning("legbot_session_run_check_failed", jurisdiction=jurisdiction, error=str(e))
        return True


async def _renew_lock_if_owned(redis_store, lock_key: str, run_id: str, ttl: int) -> bool:
    """OPEN-292: one lease-renewal attempt. Re-checks ownership (same GET-and-
    compare pattern the fenced release below already uses) before extending the
    expiry -- an EXPIRE issued blindly could otherwise resurrect a lock that has
    already legitimately passed to a newer trigger (this run's own TTL lapsed
    and nothing renewed it in time), silently defeating the exact overlap
    protection this lock exists for.

    Never raises: a renewal failure (a Redis blip, a dropped connection) must
    never abort the LegBot pipeline this lease is only there to protect --
    same "an auxiliary concern can't affect the primary job's own result"
    contract every other hook in this codebase already follows. Returns
    whether the renewal actually happened, for the heartbeat loop's own
    logging; a caller that only cares about "did this raise" doesn't need to
    look at the return value.
    """
    try:
        current = await redis_store._client.get(lock_key)
        current_id = current.decode() if isinstance(current, bytes) else current
        if current_id != run_id:
            return False
        await redis_store._client.expire(lock_key, ttl)
        return True
    except Exception as e:  # noqa: BLE001 -- must never affect the pipeline's own result
        logger.warning(
            "scraper_triggered_legbot_lock_renewal_failed",
            run_id=run_id,
            lock_key=lock_key,
            error=str(e),
        )
        return False


async def _lock_heartbeat_loop(redis_store, lock_key: str, run_id: str, ttl: int, interval: int) -> None:
    """OPEN-292: renews the lease on a fixed cadence for as long as this task is
    alive. The caller starts this as a background asyncio task right after
    acquiring the lock, and cancels it (see trigger_scraper_session_pipeline's
    own finally block) the moment the pipeline itself finishes -- cancellation
    is the only way this loop ever stops short of the process dying outright,
    which is exactly the behavior wanted: a genuinely-crashed process stops
    renewing and its lock expires within roughly one `ttl` window, same as
    before this existed, just a much shorter window now.
    """
    while True:
        await asyncio.sleep(interval)
        await _renew_lock_if_owned(redis_store, lock_key, run_id, ttl)


def _lock_key(jurisdiction_iso2: str, session_code: str) -> str:
    """Uppercased (pm-review, OPEN-290): the two real callers that now share
    this lock don't agree on casing -- the archive-completion hook always
    passes jurisdiction.upper() (openstates_archive.py), while a manual
    bill-artifact-generation caller can send whatever case they typed (e.g.
    the lowercase 'fl' this project's own tests use). Before OPEN-290 this
    never mattered (only one caller, always uppercase, ever touched the
    lock); consolidating a second caller with untrusted casing onto the same
    lock means an exact-string mismatch would silently defeat the very
    overlap protection this ticket exists to add. session_pipeline_runner.py
    already treats jurisdiction_iso2 as case-insensitive the same way
    (`.upper()` before its own allowlist check) -- same normalization here,
    for the same reason.
    """
    return f"{_LOCK_KEY_PREFIX}{jurisdiction_iso2.upper()}:{session_code.upper()}"


async def _candidate_mode(redis_store, jurisdiction_iso2: str, session_code: str, *, force: bool, settings) -> str:
    """SYNC-281: "full_sweep" (check every bill, the old walk) or "bulk" (only the broker's needs-work list). A sweep when the
    caller forces it, when `bill_artifact_full_sweep_days` is 0, or when this session's last finished sweep (a Redis key that
    survives restarts and never expires) is missing, unreadable, in the future or `bill_artifact_full_sweep_days` old.
    Anything unreadable means a sweep: the safe direction. One rule for every state."""
    if force or settings.bill_artifact_full_sweep_days <= 0:
        return "full_sweep"
    try:
        raw = await redis_store.get_legbot_full_sweep(jurisdiction_iso2, session_code)
        last = datetime.fromisoformat(raw) if raw else None
    except Exception:  # noqa: BLE001 - a Redis blip or a bad value: sweep
        return "full_sweep"
    if last is None:
        return "full_sweep"
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    age_days = (datetime.now(timezone.utc) - last).total_seconds() / 86400
    return "full_sweep" if age_days < 0 or age_days >= settings.bill_artifact_full_sweep_days else "bulk"


async def _record_full_sweep(redis_store, jurisdiction_iso2: str, session_code: str, result: dict, *, limit: int | None,
                             dry_run: bool) -> None:
    """SYNC-281: remember the time of a full sweep that really covered the session: a real run (not a dry run) of every bill
    (no limit, nothing cut off) that was not stopped early and did not end partial or failed. Never raises."""
    if (dry_run or limit is not None or result.get("candidate_mode") != "full_sweep" or result.get("truncated")
            or result.get("stopped_early") or result.get("status") in ("partial", "failed")):
        return
    try:
        await redis_store.set_legbot_full_sweep(jurisdiction_iso2, session_code, datetime.now(timezone.utc).isoformat())
    except Exception as e:  # noqa: BLE001 - the next run is then a sweep again, which is safe
        logger.warning("legbot_full_sweep_not_recorded", jurisdiction_iso2=jurisdiction_iso2, session_code=session_code,
                       error=str(e))


async def trigger_scraper_session_pipeline(
    jurisdiction_iso2: str,
    session_code: str,
    artifact_types: list[str],
    include_org_research: bool,
    limit: int | None,
    *,
    include_concept_statements: bool,
    include_policy_statement: bool = False,
    retry_failed: bool = False,
    dry_run: bool = False,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
    bill_candidates: list[dict] | None = None,
    require_trigger_enabled: bool = True,
    full_sweep: bool = False,
    regenerate_changelog: bool = False,
) -> dict[str, Any]:
    """Overlap-safe entry point for both an automated scraper/archive-
    completion caller AND (OPEN-290) a manual dispatch via
    /trigger/bill-artifact-generation. Both now share this same Redis
    overlap lock, closing the gap where a manual call and an automated call
    for the same jurisdiction+session could run concurrently -- confirmed as
    a real, live incident on 2026-09-13 (two full FL/2026E runs dispatched
    20 seconds apart through the two previously-separate endpoints, neither
    visible to the other's lock).

    require_trigger_enabled: the automated caller's own
    LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED gate exists to let an operator
    pause *only* the automated path while manual dispatches keep working
    (see module docstring, point 3) -- a manual caller must not become
    newly subject to that same flag just by sharing this function, or
    flipping it off would silently break the manual endpoint too. Pass
    False for a manual/human-reviewed call; the lock itself (below) still
    always applies regardless of this flag's value.

    full_sweep (SYNC-281): force this run to be a full sweep (every bill of the session checked one by one) instead of
    working only on the broker's bulk list. Without it a run is a sweep only when the session's last finished sweep is
    older than `bill_artifact_full_sweep_days` (see `_candidate_mode`); the result's `candidate_mode` says which it was.

    regenerate_changelog (SYNC-304): the opt-in regeneration of complete bill_changelog rows for the listed bills; passed to
    run_legbot_pipeline unchanged (its docstring has the rules; a request it refuses comes back as `invalid_request`).

    Never raises: mirrors run_votebot_eval's own "always return a dict,
    caller decides what to do with success=False" convention, since this is
    meant to be called from a background job path with no request/response
    cycle to raise into.

    Returns one of:
        {"success": False, "error": "trigger_disabled"}
        {"success": False, "error": "legbot_replica_off"}  (SYNC-186)
        {"success": False, "error": "redis_unavailable"}
        {"success": False, "error": "already_running", "current_run_id": str}
        {"success": False, "error": "invalid_request", "detail": str}
        {"success": False, "error": "pipeline_error", "detail": str}
        {"success": True, "run_id": str, **run_legbot_pipeline's own result}
    """
    settings = get_settings()
    if require_trigger_enabled and not settings.legbot_scrape_completion_trigger_enabled:
        logger.info(
            "scraper_triggered_legbot_disabled",
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
        )
        return {"success": False, "error": "trigger_disabled"}

    # SYNC-186: refused for a state whose manifest `legbot_replica` is false, whoever calls (the archive hook, EC2 over
    # WireGuard, a manual trigger), before the lock is taken and a LegBot slot is held. Same reader as the per-bill check.
    from ddp_sync.pipelines.session_pipeline_runner import _legbot_allowed_codes

    if jurisdiction_iso2.upper() not in _legbot_allowed_codes(settings):
        logger.info(
            "scraper_triggered_legbot_refused_legbot_replica_off",
            jurisdiction_iso2=jurisdiction_iso2.upper(),
            session_code=session_code,
        )
        return {"success": False, "error": "legbot_replica_off"}

    from ddp_sync.services.redis_store import get_redis_store

    redis_store = get_redis_store()
    if not redis_store._client:
        logger.error(
            "scraper_triggered_legbot_redis_unavailable",
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
        )
        return {"success": False, "error": "redis_unavailable"}

    run_id = uuid.uuid4().hex
    lock_key = _lock_key(jurisdiction_iso2, session_code)
    lock_ttl = settings.legbot_scrape_completion_trigger_lock_ttl_seconds

    # PM review (SYNC-48): acquisition itself must not raise either -- a
    # Redis timeout/connection drop here previously would have propagated
    # out of this function despite the "never raises" contract documented
    # above. Same fenceable failure mode as the pre-pipeline branch further
    # down; both convert to redis_unavailable rather than escaping.
    try:
        acquired = await redis_store._client.set(lock_key, run_id, nx=True, ex=lock_ttl)
        if not acquired:
            existing = await redis_store._client.get(lock_key)
            existing_id = existing.decode() if isinstance(existing, bytes) else existing
    except Exception as e:  # noqa: BLE001
        logger.error(
            "scraper_triggered_legbot_redis_unavailable",
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
            error=str(e),
        )
        return {"success": False, "error": "redis_unavailable"}

    if not acquired:
        logger.warning(
            "scraper_triggered_legbot_overlap_rejected",
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
            current_run_id=existing_id,
        )
        return {
            "success": False,
            "error": "already_running",
            "current_run_id": existing_id,
        }

    start_time = datetime.now(timezone.utc)
    logger.info(
        "scraper_triggered_legbot_start",
        run_id=run_id,
        jurisdiction_iso2=jurisdiction_iso2,
        session_code=session_code,
    )
    # OPEN-292: keeps the lease above alive for as long as the pipeline call below
    # actually runs -- started only now (after acquisition succeeded), cancelled in
    # the finally block below before the existing fenced release runs, so the two
    # never race each other over the same key.
    renewal_seconds = settings.legbot_scrape_completion_trigger_lock_renewal_seconds
    heartbeat_task = asyncio.create_task(
        _lock_heartbeat_loop(redis_store, lock_key, run_id, lock_ttl, renewal_seconds)
    )
    try:
        from ddp_sync.pipelines.session_pipeline_runner import run_legbot_pipeline

        candidate_mode = (await _candidate_mode(redis_store, jurisdiction_iso2, session_code, force=full_sweep, settings=settings)
                          if bill_candidates is None else "full_sweep")
        result = await run_legbot_pipeline(
            jurisdiction_iso2,
            session_code,
            artifact_types,
            include_org_research,
            limit,
            include_concept_statements=include_concept_statements,
            include_policy_statement=include_policy_statement,
            retry_failed=retry_failed,
            dry_run=dry_run,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
            bill_candidates=bill_candidates,
            # SYNC-178: require_trigger_enabled is the automated caller's flag (the archive hook, EC2's call)
            started_by="automated, after an archive" if require_trigger_enabled else "manual trigger",
            candidate_mode=candidate_mode,
            **({"regenerate_changelog": True} if regenerate_changelog else {}),
        )
        await _record_full_sweep(redis_store, jurisdiction_iso2, session_code, result, limit=limit, dry_run=dry_run)
        logger.info(
            "scraper_triggered_legbot_complete",
            run_id=run_id,
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
            duration_seconds=(datetime.now(timezone.utc) - start_time).total_seconds(),
        )
        return {"success": True, "run_id": run_id, **result}
    except ValueError as e:
        # OPEN-290: a manual caller (bill-artifact-generation) needs this
        # distinguished from pipeline_error so its route can map it to 400,
        # same as before this function mediated the call -- run_legbot_
        # pipeline raises ValueError for caller-fixable bad input (unknown
        # artifact_types, missing jurisdiction, etc.), not a server fault.
        logger.warning(
            "scraper_triggered_legbot_invalid_request",
            run_id=run_id,
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
            error=str(e),
        )
        return {"success": False, "error": "invalid_request", "detail": str(e)}
    except Exception as e:  # noqa: BLE001 -- never raise into a background caller
        logger.exception(
            "scraper_triggered_legbot_pipeline_error",
            run_id=run_id,
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
        )
        return {"success": False, "error": "pipeline_error", "detail": str(e)}
    finally:
        # OPEN-292: stop renewing before releasing, on every exit path -- a
        # cancelled-but-still-pending renewal racing the delete below could
        # otherwise re-set the TTL on a key this same call is simultaneously
        # deleting. asyncio.CancelledError is expected here, not a real failure;
        # suppressing it is what "cancel and wait for it to actually stop"
        # means for a task, not just "ask it to stop and move on."
        heartbeat_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await heartbeat_task

        # Fenced release, same pattern as votebot_eval.py's own lock: only
        # delete the lock if we still own it, so a run that outlived its own
        # TTL (and was already picked up by a newer trigger) doesn't delete
        # that newer trigger's lock out from under it.
        try:
            current = await redis_store._client.get(lock_key)
            current_id = current.decode() if isinstance(current, bytes) else current
            if current_id == run_id:
                await redis_store._client.delete(lock_key)
        except Exception as e:  # noqa: BLE001
            logger.warning(
                "scraper_triggered_legbot_lock_release_failed",
                run_id=run_id,
                error=str(e),
            )


# ---- SYNC-162: the same run, answered at once and checked back on ----
#
# EC2's archive hook used to hold one request open for the whole run and gave up at 3,600 s, while Massachusetts' pass
# took 88 minutes: logged as a failure every week although the run finished. With `background`, the Mac answers 202 with
# a run id, runs `trigger_scraper_session_pipeline` (same lock, same result) afterwards, and keeps a record that
# GET /trigger/bill-artifact-generation/{run_id} returns. `updated_at` moves every SESSION_RUN_HEARTBEAT_SECONDS while the
# run is going, so a run that died with the process reads as "lost" instead of "running" forever.

SESSION_RUN_HEARTBEAT_SECONDS = 60
SESSION_RUN_LOST_AFTER_SECONDS = 600
SESSION_RUN_FINAL = ("completed", "partial", "failed", "lost", "cancelled")  # SYNC-196: "partial" = a policy_statement run that stopped early or had failed bills; SYNC-268: "cancelled" = `ddp-sync kill`


# SYNC-211: the record also holds the REQUEST the run was started with, so a restart can start the same run again (below). It
# holds what the caller asked for and which broker it meant ("dev" or "prod"), never a token or an address: the broker target
# is looked up again from this host's settings when the run is resumed. A run that cannot be started again says why.
SESSION_RUN_REQUEST_VERSION = 1
RESUME_MAX_BILL_CANDIDATES = 2000  # a caller-supplied bill list is kept in the record (and rewritten at every heartbeat): bounded


def session_run_request(*, artifact_types: list[str], include_org_research: bool, limit: int | None,
                        include_concept_statements: bool, include_policy_statement: bool, retry_failed: bool, dry_run: bool,
                        bill_candidates: list[dict] | None, require_trigger_enabled: bool,
                        environment: str | None, full_sweep: bool = False,
                        regenerate_changelog: bool = False) -> dict[str, Any]:
    """What a background run was asked to do, as saved in its record (SYNC-211). `resumable` is False, with the reason, for a
    dry run (it writes nothing, so there is nothing to bring back) and for a bill list over RESUME_MAX_BILL_CANDIDATES."""
    request: dict[str, Any] = {
        "version": SESSION_RUN_REQUEST_VERSION, "artifact_types": list(artifact_types),
        "include_org_research": include_org_research, "limit": limit,
        "include_concept_statements": include_concept_statements, "include_policy_statement": include_policy_statement,
        "retry_failed": retry_failed, "dry_run": dry_run, "bill_candidates": bill_candidates,
        "require_trigger_enabled": require_trigger_enabled, "environment": environment,
        "full_sweep": full_sweep,  # SYNC-281: the request, never the bulk list: a resumed run works its list out again
        "resumable": True, "not_resumable_because": None,
    }
    if regenerate_changelog:  # SYNC-304: a restart must never start a regeneration again by itself (a person's go each time)
        request.update(resumable=False, not_resumable_because="a changelog regeneration is never resumed")
    elif dry_run:
        request.update(resumable=False, not_resumable_because="a dry run is never resumed")
    elif bill_candidates is not None and len(bill_candidates) > RESUME_MAX_BILL_CANDIDATES:
        request.update(bill_candidates=None, resumable=False,
                       not_resumable_because=f"bill list of {len(bill_candidates)} is over {RESUME_MAX_BILL_CANDIDATES}")
    return request


def new_session_run_record(run_id: str, jurisdiction_iso2: str, session_code: str,
                           request: dict[str, Any] | None = None) -> dict[str, Any]:
    """The record of a background run that has been accepted and not started yet."""
    now = datetime.now(timezone.utc).isoformat()
    return {"run_id": run_id, "status": "queued", "jurisdiction_iso2": jurisdiction_iso2, "session_code": session_code,
            "accepted_at": now, "updated_at": now, "finished_at": None, "error": None, "result": None,
            "request": request, "resume_count": 0, "paused_resume_count": 0}


def _summary(result: dict[str, Any]) -> dict[str, Any]:
    """The run's result for the record: every value except long per-bill lists, which become their length."""
    return {key: (len(value) if isinstance(value, list) else value) for key, value in result.items()}


async def run_session_pipeline_in_background(run_id: str, jurisdiction_iso2: str, session_code: str,
                                             *, record: dict[str, Any] | None = None, **kwargs: Any) -> None:
    """Run `trigger_scraper_session_pipeline(jurisdiction_iso2, session_code, **kwargs)` for a 202 caller, keeping its
    record in Redis: `running` (with `updated_at` renewed every SESSION_RUN_HEARTBEAT_SECONDS), then `completed`, or
    `failed` with the wrapper's `error` (trigger_disabled, legbot_replica_off, already_running, redis_unavailable, invalid_request,
    pipeline_error). Never raises.

    `record` (SYNC-211): the record the caller (the route) or a resume already wrote, passed in so the run keeps its saved
    request, `accepted_at` and `resume_count`; without it a fresh record is made, as before.

    SYNC-268: a kill (`cancel_session_run`) cancels this task; the run then writes `cancelled` and returns (a cancel from
    anything else, a shutdown, is re-raised as before)."""
    from ddp_sync.services.redis_store import get_redis_store

    store = get_redis_store()
    record = dict(record) if record else new_session_run_record(run_id, jurisdiction_iso2, session_code)

    async def save() -> None:
        record["updated_at"] = datetime.now(timezone.utc).isoformat()
        await store.set_legbot_session_run(run_id, record)

    async def heartbeat() -> None:
        while True:
            await asyncio.sleep(SESSION_RUN_HEARTBEAT_SECONDS)
            await save()
            await run_pause.alert_if_stale()  # SYNC-212: never raises; at most one alert per pause

    def write_cancelled() -> None:
        _mark_cancelled(record, _CANCEL_REQUESTS.get(run_id) or {})

    if run_id in _CANCEL_REQUESTS:  # killed before it started (the 202 went out, this had not begun)
        write_cancelled()
        await save()
        _CANCEL_REQUESTS.pop(run_id, None)
        await run_pause.release_run(run_id)
        return
    # Registered before the first await, so a kill from here on finds the task and cancels it (it cannot be missed between
    # "saved as running" and "registered").
    _ACTIVE_RUNS[run_id] = asyncio.current_task()
    beat = None
    try:
        record["status"] = "running"
        await save()
        beat = asyncio.create_task(heartbeat())
        result = await trigger_scraper_session_pipeline(jurisdiction_iso2, session_code, **kwargs)
    except asyncio.CancelledError:
        if run_id not in _CANCEL_REQUESTS:
            raise  # a shutdown, not a kill
        asyncio.current_task().uncancel()
        result = None
    except Exception as e:  # noqa: BLE001 -- the wrapper never raises; this is the backstop
        result = {"success": False, "error": "pipeline_error", "detail": str(e)}
    finally:
        _ACTIVE_RUNS.pop(run_id, None)
        if beat is not None:
            beat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await beat  # stopped before the final write, so a late heartbeat cannot write "running" after it
    if result is None or run_id in _CANCEL_REQUESTS:
        # Killed (also when the kill came as the run finished: the work is stored either way, and the record says what was
        # asked). The pipeline's own finally has stopped its bills and freed the session lock by now.
        write_cancelled()
        await save()
        _CANCEL_REQUESTS.pop(run_id, None)
        await run_pause.release_run(run_id)  # SYNC-272: after the final record, so a hold set meanwhile is caught by `hold_session_run`'s re-read
        logger.warning("legbot_session_background_run_cancelled", run_id=run_id, jurisdiction_iso2=jurisdiction_iso2,
                       session_code=session_code, error=record["error"])
        return
    # SYNC-196: a policy_statement run reports its own `status` ("partial" or "failed" when a dependency failed bills)
    ran = bool(result.get("success"))
    status = result["status"] if ran and result.get("status") in ("partial", "failed") else ("completed" if ran else "failed")
    record.update(status=status,
                  finished_at=datetime.now(timezone.utc).isoformat(),
                  error=(result.get("stopped_early") or result.get("first_failure")) if ran and status != "completed"
                  else (None if ran else result.get("error")),
                  result=_summary(result), candidate_mode=result.get("candidate_mode"))  # SYNC-281: the mode, never the list
    await save()
    if run_id in _CANCEL_REQUESTS:  # a kill that arrived during that last save: the kill wins
        write_cancelled()
        await save()
    _CANCEL_REQUESTS.pop(run_id, None)
    await run_pause.release_run(run_id)  # SYNC-272: the run is over (a shutdown re-raised above keeps the hold for the restart)
    logger.info("legbot_session_background_run_end", run_id=run_id, jurisdiction_iso2=jurisdiction_iso2,
                session_code=session_code, status=record["status"], error=record["error"])


# ---- SYNC-268: `ddp-sync kill <run_id>` ends ONE background session run ----
#
# `_ACTIVE_RUNS` is the one place a running background run is found (run id -> its asyncio task; the route's background task and a
# SYNC-211 resume both go through `run_session_pipeline_in_background`). A kill records the request, then cancels the task:
# a run waiting in `run_pause.light_read` or at a `LegBotLine` place is woken by the cancel (both already handle it), so a kill
# works with the pause on and wakes nothing else; the pipeline's own `finally` stops its bills and releases the session lock;
# the run writes `cancelled` itself. One ddp-sync process serves the route and runs the background runs (one uvicorn process per
# host, see SYNC-179 below), so the registry is the whole truth; a record with no task here is one not started yet or one whose
# process is gone. A kill request still present when a run finishes wins over its result. `cancelled` is a final status, so SYNC-211's start-up never resumes it.
CANCEL_WAIT_SECONDS = 30
_ACTIVE_RUNS: dict[str, asyncio.Task] = {}
_CANCEL_REQUESTS: dict[str, dict[str, str]] = {}  # run id -> {by, reason, at}, until that run has written its record


async def cancel_session_run(run_id: str, by: str, reason: str = "") -> dict[str, Any]:
    """Kill one background session run. Answers `{"result": "unknown"}` (no such record), `{"result": "already_finished",
    "status": ...}` (including one already cancelled), or `{"result": "cancelled" | "cancelling", "record": ...}`
    (`cancelling`: the bills in flight had not stopped after CANCEL_WAIT_SECONDS; the run writes `cancelled` when they do).
    A bill in flight is stopped with the run (its CAMS task keeps going unattended, as at a restart); bills already finished
    keep what they stored, and nothing stored is deleted."""
    from ddp_sync.services.redis_store import get_redis_store

    store = get_redis_store()
    record = await store.get_legbot_session_run(run_id)
    if record is None:
        return {"result": "unknown"}
    if record.get("status") in SESSION_RUN_FINAL:
        return {"result": "already_finished", "status": record.get("status")}
    _CANCEL_REQUESTS[run_id] = {"by": by, "reason": reason, "at": datetime.now(timezone.utc).isoformat()}
    task = _ACTIVE_RUNS.get(run_id)
    logger.warning("legbot_session_run_kill_requested", run_id=run_id, by=by, reason=reason, running=task is not None)
    if task is None:
        # No task in this process: not started yet (the run function sees the request and ends), or a record whose process is
        # gone (it would read `lost`). Write it now so nothing can resume it.
        _mark_cancelled(record, _CANCEL_REQUESTS[run_id])
        await store.set_legbot_session_run(run_id, record)
        await run_pause.release_run(run_id)
        return {"result": "cancelled", "record": record}
    task.cancel()
    done, _pending = await asyncio.wait({task}, timeout=CANCEL_WAIT_SECONDS)
    record = await store.get_legbot_session_run(run_id) or record
    return {"result": "cancelled" if done else "cancelling", "record": record}


async def hold_session_run(run_id: str, by: str, reason: str = "", release: bool = False) -> dict[str, Any]:
    """SYNC-272: hold (or `release`) one background session run (`ddp-sync pause|resume --run <id>`). `{"result": "unknown"}`
    (no such record), `{"result": "already_finished", "status": ...}`, or `{"result": "held" | "released", ...}`. Nothing is
    cancelled: bills in flight finish. A repeat is a no-op."""
    from ddp_sync.services.redis_store import get_redis_store

    store = get_redis_store()
    record = await store.get_legbot_session_run(run_id)
    if record is None:
        return {"result": "unknown"}
    if record.get("status") in SESSION_RUN_FINAL:
        return {"result": "already_finished", "status": record.get("status")}
    if release:
        return {"result": "released", **await run_pause.release_run(run_id)}
    held = await run_pause.hold_run(run_id, by, reason)
    after = await store.get_legbot_session_run(run_id)  # the run may have ended since the check above: a final run keeps no hold
    if after is None or after.get("status") in SESSION_RUN_FINAL:
        await run_pause.release_run(run_id)
        return {"result": "already_finished", "status": (after or {}).get("status")}
    return {"result": "held", **held}


def _mark_cancelled(record: dict[str, Any], asked: dict[str, str]) -> None:
    """The one place a record becomes `cancelled` (who, when, why), whether the run wrote it or the kill did."""
    now = datetime.now(timezone.utc).isoformat()
    by, reason = asked.get("by") or "operator", asked.get("reason") or ""
    record.update(status="cancelled", finished_at=now, updated_at=now, cancelled_at=asked.get("at") or now, cancelled_by=by,
                  cancel_reason=reason, result=None, error=f"cancelled by {by}" + (f": {reason}" if reason else ""))


def session_run_as_read(record: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """The record as GET returns it: a `queued` or `running` one whose `updated_at` is older than
    SESSION_RUN_LOST_AFTER_SECONDS is reported `lost` (ddp-sync restarted under it; nothing resumes it)."""
    if record.get("status") in SESSION_RUN_FINAL:
        return record
    try:
        age = ((now or datetime.now(timezone.utc)) - datetime.fromisoformat(record["updated_at"])).total_seconds()
    except (KeyError, TypeError, ValueError):
        age = SESSION_RUN_LOST_AFTER_SECONDS + 1
    if age > SESSION_RUN_LOST_AFTER_SECONDS:
        return {**record, "status": "lost", "error": "no heartbeat: ddp-sync restarted during the run"}
    return record


# ---- SYNC-179: nothing of the previous process's session runs survives a restart ----
#
# A background session run lives in this process (run_session_pipeline_in_background), so a restart ends it. Its Redis record
# still said "running" (for up to SESSION_RUN_LOST_AFTER_SECONDS, then `lost`), so `ddp-sync status` showed it running and
# "Safe to restart: NO"; and its per-session lock (_LOCK_KEY_PREFIX) stayed held until its TTL, so a resend for the same
# state was refused "already running" (2026-11-18: North Carolina's OPEN-390 batch 3 waited again). Like SYNC-153's
# clear_state_locks, this runs at start-up before the scheduler (and again when Redis comes up late, SYNC-160): only this
# process takes these locks and writes these records, so whatever is there then belongs to a process that is gone.

RESTART_STOPPED_ERROR = "stopped by a restart: ddp-sync restarted during the run"

# SYNC-211: a run whose request is saved in its record is started AGAIN at start-up instead of being marked `lost`. The same run
# id is kept, on purpose: the record, `ddp-sync status`, EC2's poller (`_wait_for_mac_run`, which polls GET by that id and only
# stops on a final status) and whoever started the run all keep following one run; the per-session lock is taken again by the
# normal path (this function has just deleted the old one). Nothing is restored from memory: the broker is the progress record
# (the coverage check skips covered artifacts, the policy_statement work list offers only statements with no match row), so a
# run started again works only what is left. The one or two bills in flight at the restart are abandoned and done again.
NO_RESUME_KEY = "ddp:legbot_session:no_resume"
_NO_RESUME_SEEN = False  # SYNC-274: this process's start-up found the marker (it is consumed there); the Fargate-job reconcile asks
NO_RESUME_TTL_SECONDS = 6 * 3600  # set before a restart meant to stop the runs; forgotten if no restart comes within 6 h
_RESUMED_RUN_TASKS: set[asyncio.Task] = set()  # strong references: the loop only holds tasks weakly


async def consume_no_resume_marker(redis_store) -> None:
    """SYNC-274: the in-flight job cleanup of a start-up with the marker is done: forget the marker (read once)."""
    client = getattr(redis_store, "_client", None)
    if client is not None:
        await _consume_no_resume_marker(client)


def no_resume_seen() -> bool:
    """SYNC-274: whether this process's start-up found the do-not-resume marker. The LegBot sweep reads and consumes it first; the
    scrape/archive in-flight jobs are reconciled after it, so they ask here instead of reading a marker that is already gone."""
    return _NO_RESUME_SEEN


async def set_no_resume_marker(redis_store) -> bool:
    """Ask the NEXT start-up not to resume any session run (it marks them `lost`, as SYNC-179 did) and to forget the request
    afterwards (read once). For a restart that is meant to stop a runaway run. True if it was saved."""
    client = redis_store._client
    if client is None:
        return False
    try:
        await client.set(NO_RESUME_KEY, datetime.now(timezone.utc).isoformat(), ex=NO_RESUME_TTL_SECONDS)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error("legbot_session_no_resume_marker_failed", error=str(e))
        return False


async def clear_no_resume_marker(redis_store) -> bool:
    """Withdraw the marker (the operator changed their mind). True if Redis answered."""
    client = redis_store._client
    if client is None:
        return False
    try:
        await client.delete(NO_RESUME_KEY)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error("legbot_session_no_resume_marker_clear_failed", error=str(e))
        return False


async def _read_no_resume_marker(client) -> bool:
    """Is the do-not-resume marker set? If Redis cannot be read the answer is True (do not resume): a run must never be brought
    back against the operator's wish just because the wish could not be read. It is deleted only AFTER the start-up scan has
    gone through every record (`_consume_no_resume_marker`), so a failure part-way leaves it for the next start-up."""
    try:
        return bool(await client.get(NO_RESUME_KEY))
    except Exception as e:  # noqa: BLE001
        logger.error("legbot_session_no_resume_marker_unreadable", error=str(e))
        return True


async def _consume_no_resume_marker(client) -> None:
    """Forget the marker: it holds for one start-up only. A failure to delete it is logged; it then expires on its own."""
    try:
        await client.delete(NO_RESUME_KEY)
    except Exception as e:  # noqa: BLE001
        logger.error("legbot_session_no_resume_marker_not_cleared", error=str(e))


def _resume_kwargs(request: dict[str, Any]) -> dict[str, Any]:
    """`trigger_scraper_session_pipeline` kwargs rebuilt from a saved request. The broker target is looked up again from this
    host's settings by the saved environment label (the route's own rule); nothing secret was ever saved."""
    from ddp_sync.api.routes.triggers import _resolve_batch_broker_target

    base, token = _resolve_batch_broker_target(request.get("environment"))
    return dict(
        artifact_types=request["artifact_types"], include_org_research=request["include_org_research"],
        limit=request["limit"], include_concept_statements=request["include_concept_statements"],
        include_policy_statement=request["include_policy_statement"], retry_failed=request["retry_failed"],
        dry_run=False, broker_api_base=base, broker_api_token=token, bill_candidates=request["bill_candidates"],
        require_trigger_enabled=request["require_trigger_enabled"], full_sweep=bool(request.get("full_sweep", False)),
    )


def _resume_refusal(record: dict[str, Any], cap: int, marker: bool, paused: bool = False) -> str | None:
    """Why this run is not resumed, or None if it is. A record with no saved request (written before SYNC-211) is simply
    `lost` as before, with no reason attached. `paused` (SYNC-276): a restart while ddp-sync is paused is not counted, so the cap
    does not stop it."""
    request = record.get("request")
    if not isinstance(request, dict) or request.get("version") != SESSION_RUN_REQUEST_VERSION:
        return "no_saved_request"
    if marker:
        return "do_not_resume_marker"
    if cap <= 0:
        return "resuming_is_off"
    if not request.get("resumable", False) or request.get("dry_run"):
        return request.get("not_resumable_because") or "not_resumable"
    if not (record.get("jurisdiction_iso2") and record.get("session_code")):
        return "incomplete_record"  # one record's bad field must not stop the scan or the start of the other runs
    try:
        resumed_before = int(record.get("resume_count") or 0)
    except (TypeError, ValueError):
        return "resume_count_unreadable"
    if resumed_before >= cap and not paused:
        return "resume_cap_reached"
    return None


async def _alert_resume_cap(record: dict[str, Any], cap: int) -> None:
    """One alert for a run that has been resumed `cap` times and was taken down again (the dedupe key is the run). Off the
    event loop (`post_alert` blocks); never fails start-up."""
    run_id = record.get("run_id")
    text = (f"The LegBot session run {run_id} ({record.get('jurisdiction_iso2')} {record.get('session_code')}) was resumed "
            f"{cap} time(s) after ddp-sync restarts and ddp-sync restarted again, so it is NOT resumed any more and is "
            f"marked lost. Bills that finished are kept; send the same request again when it is safe.")
    try:
        await asyncio.to_thread(post_alert, text, source="legbot_session.resume_cap",
                                dedupe_key=f"legbot_session_resume_cap:{run_id}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("legbot_session_resume_cap_alert_failed", run_id=run_id, error=str(exc))


async def stop_previous_process_session_runs() -> dict[str, int]:
    """Delete every per-session LegBot lock, then deal with every background session-run record whose status is exactly `queued`
    or `running`: START IT AGAIN from its saved request (SYNC-211: same run id, `resume_count` + 1, `resumed_at` now, status
    `running`), or mark it `lost` (error RESTART_STOPPED_ERROR, finished now; plus `resume_refused` when there was a reason: the
    do-not-resume marker, resuming off, a dry run, a bill list too long, the cap reached, the broker target not configured).
    A record with no saved request, and any other status, behaves as under SYNC-179. Returns
    {"runs": lost, "locks": n, "resumed": n}. The locks go first, each step on its own: they are what refuses a resend, and a
    Redis error in one step must not skip the other. Never raises: start-up must not fail on it.

    Safe because no run of the previous process can still be alive: ddp-sync is one uvicorn process per host bound to its port
    (a second cannot start while the first holds it, and launchd's `kickstart -k` / systemd stop the old one first), and this
    runs before the scheduler and before Redis-backed triggers can take a lock (the same ground SYNC-153 stands on)."""
    from ddp_sync.services.redis_store import RedisStore, get_redis_store

    store = get_redis_store()
    client = store._client
    counts = {"runs": 0, "locks": 0, "resumed": 0}
    if client is None:
        return counts
    try:
        locks = [k async for k in client.scan_iter(match=f"{_LOCK_KEY_PREFIX}*", count=1000)]
        if locks:
            await client.delete(*locks)
        counts["locks"] = len(locks)
    except Exception as e:  # noqa: BLE001 -- startup must not fail on this
        logger.error("legbot_session_locks_startup_release_failed", error=str(e))
    to_start: list[tuple[str, dict[str, Any], dict[str, Any]]] = []
    capped: list[dict[str, Any]] = []
    try:
        cap = get_settings().legbot_session_resume_max
        marker = await _read_no_resume_marker(client)
        # SYNC-276: a restart while ddp-sync is PAUSED is not counted. The saved pause was restored (`run_pause.restore()`) before this
        # scan, in the lifespan and in the late-Redis path alike, so `is_paused()` is the one pause reader (no second one).
        paused = run_pause.is_paused()
        global _NO_RESUME_SEEN
        _NO_RESUME_SEEN = bool(marker)
        now = datetime.now(timezone.utc).isoformat()
        async for key in client.scan_iter(match=f"{RedisStore.LEGBOT_SESSION_RUN_PREFIX}*", count=1000):
            raw = await client.get(key)
            try:
                record = json.loads(raw)
            except (TypeError, ValueError):
                continue
            if record.get("status") not in ("queued", "running"):
                continue
            key_text = key.decode() if isinstance(key, bytes) else str(key)
            run_id = record.get("run_id") or key_text.removeprefix(RedisStore.LEGBOT_SESSION_RUN_PREFIX)
            refusal = _resume_refusal(record, cap, marker, paused)
            kwargs: dict[str, Any] = {}
            if refusal is None:
                try:
                    kwargs = _resume_kwargs(record["request"])
                except Exception as e:  # noqa: BLE001 -- e.g. the prod broker target is not configured on this host
                    refusal = f"cannot_resume: {getattr(e, 'detail', None) or e}"[:200]
            if refusal is None:
                counted = 0 if paused else 1  # SYNC-276: a paused restart is shown (`paused_resume_count`), not counted
                record.update(status="running", resume_count=int(record.get("resume_count") or 0) + counted,
                              paused_resume_count=int(record.get("paused_resume_count") or 0) + (1 - counted), resumed_at=now,
                              updated_at=now, finished_at=None, error=None, result=None)
                await store.set_legbot_session_run(run_id, record)
                to_start.append((run_id, record, kwargs))
                counts["resumed"] += 1
                continue
            record.update(status="lost", error=RESTART_STOPPED_ERROR, finished_at=now, updated_at=now)
            if refusal != "no_saved_request":
                record["resume_refused"] = refusal
            if refusal == "resume_cap_reached":
                capped.append(record)
            await store.set_legbot_session_run(run_id, record)
            await run_pause.release_run(run_id)  # SYNC-272: a run that ended has no hold
            counts["runs"] += 1
        if marker:
            # SYNC-274: with persisted scrape/load/archive jobs still to deal with, `reconcile_inflight_fargate_jobs` ends them and
            # consumes the marker itself afterwards, so a crash between the two start-up steps leaves it for the next start-up.
            from ddp_sync.pipelines import inflight_fargate_jobs

            if not await asyncio.to_thread(inflight_fargate_jobs.list_inflight):
                await _consume_no_resume_marker(client)  # only after every record was dealt with: a failure above keeps it
    except Exception as e:  # noqa: BLE001 -- startup must not fail on this
        logger.error("legbot_session_runs_startup_cleanup_failed", error=str(e))
    for run_id, record, kwargs in to_start:
        coro = None
        try:
            coro = run_session_pipeline_in_background(
                run_id, record["jurisdiction_iso2"], record["session_code"], record=record, **kwargs)
            task = asyncio.create_task(coro)
        except Exception as e:  # noqa: BLE001 -- start-up never raises; the record must not keep saying `running` with no run
            if coro is not None:
                coro.close()
            logger.error("legbot_session_run_resume_failed", run_id=run_id, error=str(e))
            failed_at = datetime.now(timezone.utc).isoformat()
            record.update(status="lost", error=RESTART_STOPPED_ERROR, finished_at=failed_at, updated_at=failed_at,
                          resume_refused=f"cannot_start: {e}"[:200])
            await store.set_legbot_session_run(run_id, record)
            counts["resumed"] -= 1
            counts["runs"] += 1
            continue
        _RESUMED_RUN_TASKS.add(task)
        task.add_done_callback(_RESUMED_RUN_TASKS.discard)
        logger.info("legbot_session_run_resumed", run_id=run_id, jurisdiction_iso2=record["jurisdiction_iso2"],
                    session_code=record["session_code"], resume_count=record["resume_count"],
                    paused_resume_count=record.get("paused_resume_count", 0), paused=paused)
    for record in capped:
        await _alert_resume_cap(record, get_settings().legbot_session_resume_max)
    logger.info("legbot_session_runs_stopped_at_startup", **counts)
    return counts
