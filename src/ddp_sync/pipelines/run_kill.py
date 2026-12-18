"""SYNC-274: `ddp-sync kill <id>` ends any run this ddp-sync can end, on the Mac and on EC2 (each host kills what it runs).

SYNC-268's kill ended one LegBot background session run and answered "unknown" to anything else. A scrape pipeline (the loop
over a state's session entries: scrape, load, then the archive and LegBot hand-off) and the Fargate tasks it launched had no way
to end: on 2026-12-18 a launch-form error (the `sessions` parameter is split on commas) turned a list of 1,016 Michigan bill
numbers into 1,016 session entries, about one failing task a minute, and only a restart could stop it (a restart resumes it).

What an id can be (checked in this order; anything else is `unknown`, and nothing is touched):

1. a LegBot background session run id: SYNC-268, unchanged (`cancel_session_run`);
2. the id of a persisted in-flight job (`inflight_fargate_jobs`): a scrape's cloud run id (`<state>-<hex>`, the id each session
   entry's task carries), or the ARN or short id of any Fargate task ddp-sync launched for a scrape, a load, an archive, the
   unmatched-voter check or the people refresh (the Hash is the one list of those);
3. a bare state code (`mi`) whose pipeline is running in this process: the pipeline of that state, for the moment between two
   entries when no task of it is in flight.

What a kill does, for a scrape or archive job or a state: the persisted records of that state's scrape and archive jobs are
cleared FIRST (so no restart resumes the loop: SYNC-208/210), then the pipeline's task is cancelled (no further session entry
starts; the archive and LegBot hand-off that follow do not run; its state lock is released by the pipeline's own `async with`;
its status record `openstates_scrape_<state>` reads `cancelled` with who, when and why), then every task ARN of those records is
stopped with ECS `stop_task` (best effort; the answer lists each outcome). A pipeline that is not running in this process (a
record left by a process that is gone) is cleared and its status record written by the kill. For the unmatched-voter check and
the people refresh only that task and record are ended (the pipeline around the check goes on).

One state's pipeline is the unit: records and pipelines of other states are never matched. Work already loaded stays; nothing
stored is deleted. One ddp-sync process per host serves the route and runs the pipelines (see activity.py), so the registry
below is the whole truth about what runs here."""

from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

CANCEL_WAIT_SECONDS = 30
SETTLE_PASSES = 2  # after the pipeline is cancelled, how often to look again for a record its worker thread wrote late
SETTLE_SECONDS = 1.0
_ID_SHAPE = re.compile(r"[A-Za-z0-9:/._-]{1,200}")  # an id is only ever compared with stored ids, never put in a command
_PIPELINE_KINDS = (None, "archive")  # records of the state's own pipeline: a scrape/load job (no kind) and its archive

_PIPELINES: dict[str, asyncio.Task] = {}  # state -> the task running its pipeline body (set in `run_state_pipeline`)
_KILLS: dict[str, dict[str, str]] = {}  # state -> {by, reason, at}, until that pipeline has written its record


def register(jurisdiction: str, task: asyncio.Task) -> None:
    _PIPELINES[jurisdiction] = task


def unregister(jurisdiction: str, task: asyncio.Task) -> None:
    if _PIPELINES.get(jurisdiction) is task:
        del _PIPELINES[jurisdiction]


def asked(jurisdiction: str) -> dict[str, str] | None:
    """The kill asked of this state's running pipeline, or None."""
    return _KILLS.get(jurisdiction)


def forget(jurisdiction: str) -> None:
    _KILLS.pop(jurisdiction, None)


def _reset_for_tests() -> None:
    _PIPELINES.clear()
    _KILLS.clear()


def _short(arn: str) -> str:
    return arn.rsplit("/", 1)[-1]


def _match(records: dict[str, dict[str, Any]], ident: str) -> tuple[str, dict[str, Any]] | None:
    """The one record whose run id, task ARN or load task ARN is `ident` (an ARN also matches by its short id)."""
    for run_id, record in records.items():
        arns = [a for a in (record.get("task_arn"), record.get("load_task_arn")) if isinstance(a, str) and a]
        if run_id == ident or ident in arns or ident in [_short(a) for a in arns]:
            return run_id, record
    return None


def _ecs_client():
    import boto3

    return boto3.client("ecs")


def _stop_tasks(targets: list[tuple[str, str]], reason: str) -> list[dict[str, Any]]:
    """ECS `stop_task` for each (cluster, task ARN), best effort; one answer per task: `{"task", "ok", "detail"}` (`ok` is whether
    the stop REQUEST was accepted: ECS stops the task afterwards, and nothing here confirms that). Every task is attempted.
    Blocking: run in a thread."""
    from ddp_sync.pipelines.cloud_scrape_trigger import (
        _STOP_REQUESTED,
        _stop_orphaned_task,
    )

    try:
        ecs = _ecs_client()
    except Exception as e:  # noqa: BLE001 -- no client: report it, the records are already cleared
        return [{"task": _short(arn), "ok": False, "detail": f"no ECS client ({e})"} for _cluster, arn in targets]
    answers: list[dict[str, Any]] = []
    for cluster, arn in targets:
        outcome = _stop_orphaned_task(ecs, cluster, arn, reason)
        ok = outcome == _STOP_REQUESTED
        answers.append({"task": _short(arn), "ok": ok, "detail": "stop requested" if ok else outcome})
    return answers


def stop_records_tasks(records: dict[str, dict[str, Any]], reason: str) -> list[str]:
    """SYNC-274: ECS stop for every task ARN (scrape, load, archive, ...) of the given in-flight records; one line per task.
    Blocking: run in a thread. Used by the start-up when the do-not-resume marker is set."""
    targets: list[tuple[str, str]] = []
    for rec in records.values():
        cluster = (rec.get("fargate_cfg") or {}).get("cluster") or ""
        for key in ("task_arn", "load_task_arn"):
            if isinstance(rec.get(key), str) and rec[key]:
                targets.append((cluster, rec[key]))
    return [f"{a['task']}: {a['detail']}" for a in _stop_tasks(targets, reason[:250])] if targets else []


async def kill_run(identifier: str, by: str, reason: str = "") -> dict[str, Any]:
    """End the run `identifier` names (see the module docstring). Answers `{"result": "unknown"}`, or SYNC-268's answers for a
    LegBot session run, or `{"result": "cancelled" | "cancelling", "kind", "jurisdiction", "pipeline", "stopped_tasks",
    "stop_failed", "cleared_records"}` (`stopped_tasks`: one line per task, "stop requested" or why not; `stop_failed`: only the tasks whose stop REQUEST failed) (`cancelling`: the pipeline had not stopped after CANCEL_WAIT_SECONDS; it writes `cancelled` when it does)."""
    from ddp_sync.pipelines import inflight_fargate_jobs
    from ddp_sync.pipelines.scraper_triggered_legbot import cancel_session_run

    ident = (identifier or "").strip()
    if not _ID_SHAPE.fullmatch(ident):
        return {"result": "unknown"}
    answer = await cancel_session_run(ident, by, reason)
    if answer["result"] != "unknown":
        return {**answer, "kind": "LegBot session run"}

    records = await asyncio.to_thread(inflight_fargate_jobs.list_inflight)
    found = _match(records, ident)
    if found is not None:
        run_id, record = found
        jurisdiction = str(record.get("jurisdiction") or "").lower()
        kind = record.get("kind")
        ends_pipeline = kind in _PIPELINE_KINDS and bool(jurisdiction)
        label = {None: "scrape or load job", "archive": "archive job", "unmatched_voters": "unmatched-voter check",
                 "people_refresh": "people refresh"}.get(kind, f"{kind} job")
        if ends_pipeline:  # the state's whole pipeline: every record of its scrape, load and archive jobs goes with it
            targets = {rid: rec for rid, rec in records.items()
                       if str(rec.get("jurisdiction") or "").lower() == jurisdiction and rec.get("kind") in _PIPELINE_KINDS}
        else:
            targets = {run_id: record}
    else:
        jurisdiction = ident.lower()
        if jurisdiction not in _PIPELINES:
            return {"result": "unknown"}
        label, ends_pipeline = "state pipeline", True
        targets = {rid: rec for rid, rec in records.items()
                   if str(rec.get("jurisdiction") or "").lower() == jurisdiction and rec.get("kind") in _PIPELINE_KINDS}

    now = datetime.now(UTC).isoformat()
    why = {"by": by or "operator", "reason": reason or "", "at": now}
    logger.warning("run_kill_requested", id=ident, kind=label, jurisdiction=jurisdiction, by=why["by"], reason=why["reason"],
                   records=sorted(targets))
    # 1. The records first: from here on no restart resumes this loop, whatever happens to the rest of the kill.
    for rid in targets:
        await asyncio.to_thread(inflight_fargate_jobs.clear, rid)
    # 2. The pipeline: no further entry starts; the archive and hand-off after the scrape do not run; its lock is released.
    pipeline = "not running in this process"
    task = _PIPELINES.get(jurisdiction) if ends_pipeline else None
    if task is not None:
        _KILLS[jurisdiction] = why
        task.cancel()
        done, _pending = await asyncio.wait({task}, timeout=CANCEL_WAIT_SECONDS)
        pipeline = "ended" if done else "stopping"
    # 3. The tasks in AWS (the pipeline's thread, waiting on one, then sees it stop).
    stop_reason = f"ddp-sync kill by {why['by']}" + (f": {why['reason']}" if why["reason"] else "")

    async def stop(batch: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        arns: list[tuple[str, str]] = []
        for rec in batch.values():
            cluster = (rec.get("fargate_cfg") or {}).get("cluster") or ""
            for key in ("task_arn", "load_task_arn"):
                if isinstance(rec.get(key), str) and rec[key]:
                    arns.append((cluster, rec[key]))
        return await asyncio.to_thread(_stop_tasks, arns, stop_reason[:250]) if arns else []

    stopped = await stop(targets)
    # 3b. Cancelling the pipeline stops its coroutine, not a worker thread already inside `_run_scrape` for the entry in flight:
    # that thread can still launch its task and write its record just after the first look. The gap between ECS `run_task`
    # returning and `record_started` is one log line and a return (cloud_scrape_trigger `_launch_fargate_task`), milliseconds, so
    # looking again twice, a second apart, ends whatever of this state's pipeline records has appeared since (cleared first,
    # then its task stopped). A thread that was already waiting on its task wrote its record long before the first look.
    handled = set(targets)
    for _ in range(SETTLE_PASSES if ends_pipeline else 0):
        await asyncio.sleep(SETTLE_SECONDS)
        again = await asyncio.to_thread(inflight_fargate_jobs.list_inflight)
        late = {rid: rec for rid, rec in again.items() if rid not in handled
                and str(rec.get("jurisdiction") or "").lower() == jurisdiction and rec.get("kind") in _PIPELINE_KINDS}
        if not late:
            continue
        logger.warning("run_kill_late_records", jurisdiction=jurisdiction, records=sorted(late))
        for rid in late:
            await asyncio.to_thread(inflight_fargate_jobs.clear, rid)
        stopped += await stop(late)
        handled |= set(late)
        targets = {**targets, **late}
    # 4. No pipeline here to write the record: the kill writes it (who, when, why), so `cancelled` is what status shows.
    if ends_pipeline and task is None:
        from ddp_sync.pipelines.openstates_scrape import _write_flow_status

        flow = f"openstates_{'archive' if label == 'archive job' else 'scrape'}_{jurisdiction}"
        await _write_flow_status(flow, {"flow": flow, "status": "cancelled", "completed_at": now, "cancelled_by": why["by"],
                                        "cancel_reason": why["reason"], "cancelled_run": ident})
    not_stopped = [f"{a['task']}: {a['detail']}" for a in stopped if not a["ok"]]  # the stop REQUEST failed for these
    return {"result": "cancelled" if pipeline != "stopping" else "cancelling", "kind": label, "jurisdiction": jurisdiction,
            "pipeline": pipeline, "stopped_tasks": [f"{a['task']}: {a['detail']}" for a in stopped], "stop_failed": not_stopped, "cleared_records": len(targets)}
