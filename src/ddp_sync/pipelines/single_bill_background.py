"""SYNC-280: a background mode for the one-bill LegBot run (POST /trigger/legbot-analyze-bill-full).

The route was built synchronous (SYNC-15: for staff and backfills), so its caller waits, up to 30 minutes, while LegBot runs. The broker's automatic polls
(BROKER-483) ask for many bills at once, and each wait holds one of the broker's shared celery workers. `background: true` answers 202 at once and runs the
bill afterwards; its record lives in Redis exactly like a session run's (SYNC-162: the same store methods, the same record shape, the same heartbeat and `lost`
reading), under the caller's own `run_id`, so a repeat of the same request is ONE run. Read it with GET /trigger/legbot-analyze-bill-full/{run_id}.

Nothing here queues or limits LegBot: the shared LegBot line (`LegBotLine`) inside `run_single_bill_full` still does, as before. Nothing resumes a run after a
restart: the record goes `lost` after the heartbeat stops (SESSION_RUN_LOST_AFTER_SECONDS), and the caller sends the same `run_id` again with a NEW one if it
wants a fresh run (a `lost` or `failed` record is not rerun by a repeat of its own id)."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from ddp_sync.pipelines.scraper_triggered_legbot import SESSION_RUN_HEARTBEAT_SECONDS

KEY_PREFIX = "legbot-bill-"  # the Redis id of a one-bill run: never collides with a session run's `legbot-session-...`


def storage_id(run_id: str) -> str:
    return f"{KEY_PREFIX}{run_id}"


def new_bill_run_record(run_id: str, request: dict[str, Any]) -> dict[str, Any]:
    """The record of a one-bill run that has been accepted and not started yet (`request`: what was asked, no token or address)."""
    now = datetime.now(timezone.utc).isoformat()
    return {"run_id": run_id, "status": "queued", "accepted_at": now, "updated_at": now, "finished_at": None, "error": None,
            "result": None, "request": request}


async def run_single_bill_in_background(run_id: str, record: dict[str, Any], **kwargs: Any) -> None:
    """Run `run_single_bill_full(**kwargs)` for a 202 caller, keeping the record in Redis: `running` (with `updated_at` renewed every
    SESSION_RUN_HEARTBEAT_SECONDS), then `completed` with the run's result, or `failed` (`invalid_request`: the run refused the request,
    `pipeline_error`: anything else). Never raises."""
    from ddp_sync.pipelines.session_pipeline_runner import run_single_bill_full
    from ddp_sync.services.redis_store import get_redis_store

    store = get_redis_store()
    record = dict(record)

    async def save() -> None:
        record["updated_at"] = datetime.now(timezone.utc).isoformat()
        await store.set_legbot_session_run(storage_id(run_id), record)

    async def heartbeat() -> None:
        while True:
            await asyncio.sleep(SESSION_RUN_HEARTBEAT_SECONDS)
            await save()

    record["status"] = "running"
    await save()
    beat = asyncio.create_task(heartbeat())
    try:
        result = await run_single_bill_full(**kwargs)
        # SYNC-288: a bill whose version identity could not be read ends `completed` (the run ran) but carries the reason on the record
        # too, so a reader of the record alone sees it; every other result keeps error None, as before
        unresolved = str(result.get("error") or "")
        record.update(status="completed", result=result, error=unresolved if unresolved.startswith("no_version_identity") else None)
    except ValueError as exc:  # the run refused the request (the same 400 the synchronous route answers)
        record.update(status="failed", error="invalid_request", detail=str(exc)[:300])
    except asyncio.CancelledError:
        record.update(status="cancelled", error="cancelled")  # a final status, so the record never reads "running" and finished at once
        raise
    except Exception as exc:  # noqa: BLE001 - the record, not an HTTP status, carries a background failure
        record.update(status="failed", error="pipeline_error", detail=f"{type(exc).__name__}: {str(exc)[:300]}")
    finally:
        beat.cancel()
        record["finished_at"] = datetime.now(timezone.utc).isoformat()
        try:
            await save()
        except Exception:  # noqa: BLE001 - a store that went away leaves the last heartbeat; the read side then reports `lost`
            pass
