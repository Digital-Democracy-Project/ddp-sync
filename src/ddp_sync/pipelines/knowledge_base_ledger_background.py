"""SYNC-287: the background shape of POST /trigger/knowledge-base-ledger-embed/{jurisdiction}.

The plan of a big state is a sequential read of api-v3 (every ledger page, then a sample of bill details, each read allowed 120 s and
three attempts), with no overall limit, so the request answers 202 at once and the plan, and with `execute=true` the run, happen afterwards. The
record lives in Redis exactly like SYNC-280's one-bill background run (`single_bill_background`: the same store methods, record shape, heartbeat and
`lost` reading, its own key prefix), under the run id the 202 returned; read it with GET /trigger/knowledge-base-ledger-embed/{run_id}. A
restart ends the run (its record carries no resumable request, so the start-up scan marks it `lost`); call again after one."""
from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime
from typing import Any

from ddp_sync.pipelines.scraper_triggered_legbot import SESSION_RUN_HEARTBEAT_SECONDS

KEY_PREFIX = "kb-ledger-embed-"  # never collides with a session run's `legbot-session-...` or a one-bill run's `legbot-bill-...`


def storage_id(run_id: str) -> str:
    return f"{KEY_PREFIX}{run_id}"


def new_run_record(run_id: str, request: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(UTC).isoformat()
    return {"run_id": run_id, "status": "queued", "accepted_at": now, "updated_at": now, "finished_at": None, "error": None,
            "result": None, "request": request}


def would_embed(plan: dict[str, Any]) -> dict[str, Any]:
    return {"bills": plan.get("unrecorded"), "new_documents": plan.get("missing_documents"),
            "changed_documents": plan.get("changed_documents"), "estimated_usd": (plan.get("estimate") or {}).get("usd")}


async def run_ledger_embed_in_background(
    run_id: str, record: dict[str, Any], *, jurisdiction: str, execute: bool, max_usd: float, config: dict,
    lock_token: str | None, settings, api_base: str, api_key: str, allowed_sessions: list[str] | None,
) -> None:
    """Plan (always) and, with `execute`, refuse or run, keeping the record in Redis: `running` (heartbeat), then `completed` (`result`: the
    plan, `would_embed` and, when it ran, the run's summary), `partial` (the run stopped early: `cap_reached`, `failed_bills_limit`, `error`) or `failed`
    (`estimate_over_cap`, `plan_error:<why>`, `state_busy`, `pipeline_error`). With `execute` the run holds the state's pipeline lock (taken before the
    202, `lock_token`) from here to the end. Never raises."""
    from ddp_sync.pipelines.knowledge_base_embedding import (
        ledger_embed_refusal,
        plan_reconcile,
        run_ledger_embed,
    )
    from ddp_sync.pipelines.openstates_scrape import pipeline_lock_ttl_s
    from ddp_sync.services.redis_store import get_redis_store, release_state_lock, state_lock

    store = get_redis_store()
    record = dict(record)

    async def save() -> None:
        record["updated_at"] = datetime.now(UTC).isoformat()
        await store.set_legbot_session_run(storage_id(run_id), record)

    async def heartbeat() -> None:
        while True:
            await asyncio.sleep(SESSION_RUN_HEARTBEAT_SECONDS)
            await save()

    beat = None
    try:
        record["status"] = "running"
        await save()
        beat = asyncio.create_task(heartbeat())
        lock = (state_lock(jurisdiction, pipeline_lock_ttl_s(jurisdiction, None, config), token=lock_token)
                if execute else contextlib.nullcontext(True))
        async with lock as held:
            if not held:
                record.update(status="failed", error="state_busy")
                return
            plan = await plan_reconcile(jurisdiction, api_base=api_base, api_key=api_key, run_id=run_id, use_ledger=True,
                                        delete_orphans=False, allowed_sessions=allowed_sessions)
            result: dict[str, Any] = {"plan": plan, "would_embed": would_embed(plan)}
            record["result"] = result
            refusal = ledger_embed_refusal(plan, max_usd)
            if refusal and (execute or refusal.startswith("plan_error")):  # a dry run is told the plan failed, not that it is dear
                record.update(status="failed", error=refusal)
                return
            if execute:
                result["run"] = await run_ledger_embed(
                    jurisdiction, settings=settings, api_base=api_base, api_key=api_key, allowed_sessions=allowed_sessions,
                    max_usd=max_usd, run_id=run_id, plan=plan)
            stopped = (result.get("run") or {}).get("stopped_reason", "done")
            record.update(status="completed" if stopped == "done" else "partial", error=None if stopped == "done" else stopped)
    except asyncio.CancelledError:
        record.update(status="cancelled", error="cancelled")
        raise
    except Exception as exc:  # noqa: BLE001 - the record, not an HTTP status, carries a background failure
        record.update(status="failed", error="pipeline_error", detail=f"{type(exc).__name__}: {str(exc)[:300]}")
    finally:
        if beat is not None:
            beat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await beat  # no heartbeat save can land after the final one
        if execute:
            await release_state_lock(jurisdiction, lock_token)  # fenced: a no-op when state_lock already released it; frees a hand-off lock if we never got to it
        record["finished_at"] = datetime.now(UTC).isoformat()
        with contextlib.suppress(Exception):  # a store that went away leaves the last heartbeat; the read side then reports `lost`
            await save()
