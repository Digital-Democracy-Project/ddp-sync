"""Health check and schedule endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from ddp_sync.api.auth import api_key_auth
from ddp_sync.config import get_config_source, get_settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/health")
async def health():
    """Health check with dependency status."""
    settings = get_settings()
    result = {
        "status": "healthy",
        "service": "ddp-sync",
        "version": "0.1.0",
        "config_source": get_config_source(),
        "scheduler": {"running": False, "jobs": 0},
        "redis": "unknown",
        "pinecone": "unknown",
    }

    # Scheduler status
    try:
        from ddp_sync.scheduler import get_scheduler
        scheduler = get_scheduler()
        if scheduler and scheduler.scheduler.running:
            jobs = scheduler.scheduler.get_jobs()
            next_run = min(
                (j.next_run_time for j in jobs if j.next_run_time),
                default=None,
            )
            result["scheduler"] = {
                "running": True,
                "jobs": len(jobs),
                "next_run": str(next_run) if next_run else None,
            }
    except Exception:
        pass

    # Redis
    try:
        from ddp_sync.services.redis_store import get_redis_store
        store = get_redis_store()
        if store._client:
            await store._client.ping()
            result["redis"] = "connected"
        else:
            result["redis"] = "not_connected"
    except Exception as e:
        result["redis"] = f"error: {e}"

    # Flow status (last run info for each data flow)
    try:
        from ddp_sync.services.redis_store import get_redis_store as _get_redis
        _store = _get_redis()
        flow_statuses = {}
        for flow_name in ("daily_bill_sync", "webflow_status", "pinecone_ingestion", "openstates_people_pull", "fork_upstream_check"):
            flow_data = await _store.get_flow_status(flow_name)
            if flow_data:
                flow_statuses[flow_name] = {
                    "status": flow_data.get("status"),
                    "completed_at": flow_data.get("completed_at"),
                    "duration_seconds": flow_data.get("duration_seconds"),
                }
        if flow_statuses:
            result["flows"] = flow_statuses
    except Exception:
        pass

    # Pinecone
    try:
        if settings.pinecone_api_key:
            from ddp_sync.services.vector_store import VectorStoreService
            vs = VectorStoreService(settings)
            stats = vs.index.describe_index_stats()
            result["pinecone"] = f"connected ({stats.total_vector_count} vectors)"
        else:
            result["pinecone"] = "not_configured"
    except Exception as e:
        result["pinecone"] = f"error: {e}"

    return result


@router.get("/schedule")
async def schedule():
    """Show all scheduled jobs and their next run times, next run first. OPEN-140: with the effective scrape cadence per
    jurisdiction (Redis is the runtime source of truth and the YAML value only a floor, so without this it would take a
    redis-cli to answer "is Florida nightly right now?"). The same listing `ddp-sync status` shows (SYNC-178)."""
    try:
        from ddp_sync.status_report import scheduled_jobs

        return scheduled_jobs()
    except Exception as e:
        return {"status": f"error: {e}", "jobs": []}


@router.get("/status")
async def status(format: str = "json", token: str = Depends(api_key_auth)):
    """SYNC-178: everything this ddp-sync is running, holding and has scheduled (`ddp-sync status` prints it):
    runs in flight with their progress, locks with their expiry, scheduled jobs (next first), recently finished runs
    (including any a restart stopped), and whether a restart now would interrupt something. Read only; behind the same
    API key as the trigger routes. `?format=text` answers in the plain text the command prints."""
    from ddp_sync.status_report import collect, format_text

    data = await collect()
    if format == "text":
        return PlainTextResponse(format_text(data) + "\n")
    return data


class PauseRequest(BaseModel):
    by: str = Field("operator", max_length=80, description="who is pausing (shown in `ddp-sync status`)")
    reason: str = Field("", max_length=200, description="why (shown in `ddp-sync status`)")


def _one_line(text: str) -> str:
    """A label printed in `ddp-sync status`: no line breaks or control characters."""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


@router.post("/pause")
async def pause_legbot_runs(body: PauseRequest | None = None, token: str = Depends(api_key_auth)):
    """SYNC-212: pause ddp-sync's LegBot session runs (`ddp-sync pause`): no new bill starts, the bills already running finish,
    nothing is cancelled. The answer's `state` is `pausing` while some still run and `paused` once none does (that is when
    api-v3 or the broker can be rebuilt). Kept in Redis, so a restart does not end it. A second call changes nothing."""
    from ddp_sync.services import run_pause

    body = body or PauseRequest()
    return await run_pause.pause(_one_line(body.by) or "operator", _one_line(body.reason))


@router.post("/resume")
async def resume_legbot_runs(token: str = Depends(api_key_auth)):
    """SYNC-212: resume (`ddp-sync resume`): the waiting bills go on in their normal order, in the same process."""
    from ddp_sync.services import run_pause

    return await run_pause.resume()


class RestartRequest(BaseModel):
    dry_run: bool = Field(False, description="only the checks: no pause, no pull, no exit")
    yes: bool = Field(False, description="accept what the safe-restart script's --yes accepts: a run one resume short of its limit, or "
                                         "resuming turned off, is marked lost and announced in the answer (a run AT its limit is still refused)")


@router.post("/restart", status_code=200)
async def restart_ddp_sync(response: Response, body: RestartRequest | None = None, token: str = Depends(api_key_auth)):
    """SYNC-286 (`ddp-sync restart`): the safe restart of this service, run by the service itself (no sudo). It runs the same checks
    as `scripts/ddp-sync-safe-restart`; `yes` (off by default) means what the script's `--yes` means: `result` is `refused` (with `why`; nothing was changed), `busy` (another
    restart is running), `ok` (a dry run that passed) or `started` (202: LegBot is being paused, then the process pulls main and
    stops, and launchd starts it again). With `yes`, `will_be_lost` and `warning` name every run the restart marks lost, to be re-sent.
    Follow it with GET /restart. Same API key as pause and resume."""
    from ddp_sync.services import safe_restart

    yes = bool(body and body.yes)
    if body is not None and body.dry_run:
        return await safe_restart.dry_run(yes)
    answer = await safe_restart.request_restart(yes=yes)
    if answer["result"] == "started":
        response.status_code = 202
    elif answer["result"] == "busy":
        response.status_code = 409
    return answer


@router.get("/restart")
async def restart_progress(token: str = Depends(api_key_auth)):
    """SYNC-286: the record of the latest restart (state, message, run ids, heads), kept 1 h; `{}` when there is none."""
    from ddp_sync.services import safe_restart

    return await safe_restart.read_record() or {}


@router.post("/session-runs/{run_id}/kill")
async def kill_session_run(run_id: str, body: PauseRequest | None = None, token: str = Depends(api_key_auth)):
    """SYNC-268, widened by SYNC-274: end ONE run (`ddp-sync kill <id>`). The id is a LegBot background session run (its bills in
    flight are stopped with it, no new bill starts, its record becomes `cancelled`, its session lock is freed; never resumed at a
    restart), or a scrape/load/archive job of one state (a cloud run id `<state>-<hex>`, a Fargate task id or ARN ddp-sync launched,
    or the state code of a pipeline running here): its persisted records are cleared so a restart does not resume it, its pipeline
    stops (no further session entry, no archive or hand-off after it, its state lock is freed, its status record reads
    `cancelled` with who and why) and its Fargate tasks are stopped. Work already stored stays. 404: no such run; 409: a LegBot
    run already ended. The path keeps its SYNC-268 name so a caller of that route keeps working."""
    from ddp_sync.pipelines.run_kill import kill_run

    body = body or PauseRequest()
    answer = await kill_run(run_id, _one_line(body.by) or "operator", _one_line(body.reason))
    if answer["result"] == "unknown":
        raise HTTPException(status_code=404, detail=f"No run {run_id!r} that ddp-sync can end here (a LegBot session run, an in-flight scrape, load or archive job, or a state pipeline running here).")
    if answer["result"] == "already_finished":
        raise HTTPException(status_code=409, detail=f"Run {run_id} already ended ({answer['status']}); nothing was changed.")
    return answer


@router.post("/session-runs/{run_id}/hold")
async def hold_session_run_route(run_id: str, body: PauseRequest | None = None, token: str = Depends(api_key_auth)):
    """SYNC-272: hold ONE background LegBot session run (`ddp-sync pause --run <id>`): it starts no new bill, its bills in flight
    finish, nothing is cancelled, other runs go on. Kept in Redis (a restart keeps it), dropped when the run ends. The global
    `/resume` does not release it. 404: no such run; 409: it already ended; a repeat changes nothing."""
    return await _hold_or_release(run_id, body, release=False)


@router.post("/session-runs/{run_id}/release")
async def release_session_run_route(run_id: str, token: str = Depends(api_key_auth)):
    """SYNC-272: let a held run go on in its normal turn (`ddp-sync resume --run <id>`). Same 404/409; nothing held is a no-op."""
    return await _hold_or_release(run_id, None, release=True)


async def _hold_or_release(run_id: str, body: PauseRequest | None, release: bool):
    from ddp_sync.pipelines.scraper_triggered_legbot import hold_session_run

    body = body or PauseRequest()
    answer = await hold_session_run(run_id, _one_line(body.by) or "operator", _one_line(body.reason), release=release)
    if answer["result"] == "unknown":
        raise HTTPException(status_code=404, detail=f"No LegBot session run {run_id!r}.")
    if answer["result"] == "already_finished":
        raise HTTPException(status_code=409, detail=f"Run {run_id} already ended ({answer['status']}); nothing was changed.")
    return answer


@router.post("/session-runs/no-resume")
async def set_no_resume(token: str = Depends(api_key_auth)):
    """SYNC-211: ask the NEXT ddp-sync start-up not to resume any background LegBot session run (they are marked `lost`
    instead) and to forget this request afterwards. Use it before a restart that is meant to STOP the runs (`ddp-sync
    no-resume`); a restart without it brings every resumable run back. Expires by itself if no restart comes within 6 h."""
    from ddp_sync.pipelines.scraper_triggered_legbot import NO_RESUME_TTL_SECONDS, set_no_resume_marker
    from ddp_sync.services.redis_store import get_redis_store

    if not await set_no_resume_marker(get_redis_store()):
        raise HTTPException(status_code=503, detail="Redis did not take the marker; runs WOULD be resumed at a restart.")
    return {"status": "set", "expires_in_seconds": NO_RESUME_TTL_SECONDS}


@router.delete("/session-runs/no-resume")
async def clear_no_resume(token: str = Depends(api_key_auth)):
    """SYNC-211: withdraw the do-not-resume marker (`ddp-sync no-resume --clear`)."""
    from ddp_sync.pipelines.scraper_triggered_legbot import clear_no_resume_marker
    from ddp_sync.services.redis_store import get_redis_store

    if not await clear_no_resume_marker(get_redis_store()):
        raise HTTPException(status_code=503, detail="Redis did not answer; the marker may still be set.")
    return {"status": "cleared"}
