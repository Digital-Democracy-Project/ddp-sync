"""The "redo older versions" run (SYNC-206, part 3 of SYNC-205).

Every bill artifact LegBot writes now carries the prompt version that wrote it (AGENTS-282, `_pin_fields` in
bill_artifact_generation.py). When a prompt changes, the broker can list the complete AI-written rows still on an older
version (BROKER-649, `GET /api/bill-artifacts/stale/`). This module walks that list for ONE state and ONE artifact type,
asks LegBot again for each row and writes the new answer over that same row (`target_artifact_id`, SYNC-62).

Never automatic. There is no schedule, no post-archive hook and no sweep: a run starts only from
`POST /trigger/bill-artifact-redo`, and Ramon's go for each state is a person's step, not this code's (his decision on
SYNC-205, 2026-11-29: "state by state on request, each with its own go"). `dry_run` is a required argument, so a caller
chooses it every time; a dry run lists and counts and calls LegBot for nothing.

What a redo never does:
- delete anything (it replaces a row's answer in place, or leaves the row alone);
- replace a good row with a failed one. When LegBot cannot answer now (`insufficient_information`, no valid topics) the
  old row stays and the run counts it as failed (`write_failed_row=False` below);
- touch a row a person decided on. The broker never lists one (staff edited, approved, rejected, or already revised under
  the current prompt), and a live row's new text is queued as a revision for review (BROKER-105), not published over it.

LegBot's own capacity is shared fairly with every other run through the same `LegBotLine` the session pipeline uses (so at
most that many rows are in flight, and none starts once the run has stopped). A run stops after `_STOP_AFTER_FAILURES`
errors in a row, like the session pipeline's breaker: only LegBot or broker EXCEPTIONS count (a service down). An answer
LegBot declines ("failed", old row kept) is a normal outcome, counted but never a reason to stop.
"""

from __future__ import annotations

import asyncio
import uuid

import structlog

from ddp_sync.pipelines.bill_artifact_generation import (
    _ARTIFACT_TYPE_TO_QUESTION_TYPE,
    _dispatch_and_write_changelog,
    generate_and_store_bill_artifact,
)
from ddp_sync.pipelines.session_pipeline_runner import PRIORITY_OTHER, get_legbot_line
from ddp_sync.services import activity, run_pause
from ddp_sync.services.broker_client import BrokerClientError, list_stale_bill_artifacts
from ddp_sync.services.legbot_client import LegBotDispatchError, get_prompt_pins
from ddp_sync.services.local_openstates_client import TextSourceUnreachable, get_archived_version_transitions

logger = structlog.get_logger(__name__)

REDO_ARTIFACT_TYPES = (*_ARTIFACT_TYPE_TO_QUESTION_TYPE, "bill_changelog")
_STOP_AFTER_FAILURES = 3
_PAGE_SIZE = 100
_RESULTS_KEPT = 20
_RESULTS: dict[str, dict] = {}  # run_id -> the run's counts, this process only (lost on a restart; the log line is not)
_active_run: str | None = None  # the one redo this process admits at a time (like activity and the other leases: per process)


def reserve(run_id: str) -> bool:
    """Admit `run_id` as THE running redo, or say no. Called by the trigger route before it answers 202, with no `await`
    between the check and the set, so two requests can never both be admitted (asyncio's one thread needs no lock)."""
    global _active_run
    if _active_run is not None:
        return False
    _active_run = run_id
    return True


def release(run_id: str) -> None:
    global _active_run
    if _active_run == run_id:
        _active_run = None


def run_result(run_id: str) -> dict | None:
    """The counts of a run this process finished or is running (GET /trigger/bill-artifact-redo/{run_id}), else None."""
    return _RESULTS.get(run_id)


def _question_type(artifact_type: str) -> str:
    return "bill_changelog" if artifact_type == "bill_changelog" else _ARTIFACT_TYPE_TO_QUESTION_TYPE[artifact_type]


async def _redo_one(row: dict, *, artifact_type: str, broker_api_base: str | None, broker_api_token: str | None) -> str:
    """Ask LegBot again for one listed row and write the answer over it. "redone", "failed" (LegBot could not answer now;
    the old row is kept) or "skipped" (the bill no longer has this version's transition). Raises LegBotDispatchError or
    BrokerClientError for the caller to count."""
    common = {"bill_openstates_id": row["bill_openstates_id"], "jurisdiction": row["jurisdiction"],
              "session_code": row["session"], "target_artifact_id": row["id"], "write_failed_row": False,
              "broker_api_base": broker_api_base, "broker_api_token": broker_api_token}
    if artifact_type != "bill_changelog":
        result = await generate_and_store_bill_artifact(
            version_date=row["version_date"], version_note=row["version_note"], artifact_type=artifact_type, **common)
    else:
        resolved = await get_archived_version_transitions(row["bill_openstates_id"])
        transition = next((t for t in (resolved or {}).get("transitions", [])
                           if t["new_version_note"] == row["version_note"]
                           and (not row["version_date"] or t["new_version_date"] == row["version_date"])), None)
        if transition is None:
            return "skipped"
        result = await _dispatch_and_write_changelog(
            version_date=transition["new_version_date"], version_note=transition["new_version_note"],
            old_bill_source=transition["old_bill_source"], diff_source=transition["diff_source"],
            old_version_date=transition["old_version_date"], old_version_note=transition["old_version_note"], **common)
    status = result.get("status")
    return "redone" if status == "complete" else "skipped" if status == "not_applicable" else "failed"


async def run_bill_artifact_redo(
    *,
    jurisdiction_iso2: str,
    artifact_type: str,
    dry_run: bool,
    session_code: str | None = None,
    gov_id: str | None = None,
    limit: int | None = None,
    started_by: str = "trigger",
    run_id: str | None = None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Redo one artifact type's older-version rows for one state (optionally one session or one bill).

    Raises ValueError for an unknown artifact_type, an empty jurisdiction or a limit below 1 (before anything is read);
    LegBotDispatchError when CAMS cannot give the current prompt pins (nothing is listed or written then); BrokerClientError
    when the broker cannot give the list (rows already redone stay redone: each is its own write).

    Returns {"run_id", "artifact_type", "jurisdiction", "current_prompt_version", "dry_run", "listed", "by_why":
    {"legacy": n, "prompt": n}, "redone", "failed", "skipped", "stopped_early", "failures": [first few]}. In a dry run
    "listed" is how many rows a real run would redo (up to `limit`) and nothing else is touched.
    """
    if artifact_type not in REDO_ARTIFACT_TYPES:
        raise ValueError(f"artifact_type must be one of: {', '.join(REDO_ARTIFACT_TYPES)}")
    if not jurisdiction_iso2:
        raise ValueError("jurisdiction_iso2 is required: a redo runs state by state")
    if limit is not None and limit < 1:
        raise ValueError("limit must be 1 or more (None = every listed row)")
    run_id = run_id or f"bill-artifact-redo-{uuid.uuid4().hex[:12]}"
    jurisdiction = jurisdiction_iso2.upper()

    # The record exists before the first call that can fail, so a run accepted by the trigger is never a 404 afterwards.
    summary = {"run_id": run_id, "artifact_type": artifact_type, "jurisdiction": jurisdiction, "session": session_code,
               "current_prompt_version": None, "dry_run": dry_run, "listed": 0, "by_why": {}, "redone": 0,
               "failed": 0, "skipped": 0, "stopped_early": False, "failures": [], "finished": False}
    _RESULTS[run_id] = summary
    while len(_RESULTS) > _RESULTS_KEPT:
        _RESULTS.pop(next(iter(_RESULTS)))
    try:
        pin = (await get_prompt_pins()).get(_question_type(artifact_type))
        if not pin or not pin.get("prompt_version"):
            raise LegBotDispatchError(f"CAMS gave no current prompt version for {artifact_type}: not starting")
    except Exception as exc:
        summary.update(finished=True, error=f"{type(exc).__name__}: {exc}"[:300])
        logger.error("bill_artifact_redo_not_started", run_id=run_id, error=str(exc))
        raise
    current = summary["current_prompt_version"] = str(pin["prompt_version"])
    activity.start(run_id, "LegBot redo older versions", started_by=started_by, jurisdiction=jurisdiction,
                   session=session_code, detail=f"{artifact_type}, current prompt {current}" + (" (dry run)" if dry_run else ""))
    logger.info("bill_artifact_redo_start", **{k: v for k, v in summary.items() if k != "failures"})

    line = get_legbot_line()
    consecutive_errors = 0

    async def one(row: dict) -> None:
        nonlocal consecutive_errors
        label = str(row.get("gov_id") or row.get("bill_openstates_id") or "?")
        async with line.slot(run_id, PRIORITY_OTHER):
            if summary["stopped_early"]:
                return
            activity.bill_started(run_id, label)
            try:
                outcome = await _redo_one(row, artifact_type=artifact_type, broker_api_base=broker_api_base,
                                          broker_api_token=broker_api_token)
                consecutive_errors = 0
            except (LegBotDispatchError, BrokerClientError, TextSourceUnreachable) as exc:
                outcome = "failed"
                consecutive_errors += 1
                if len(summary["failures"]) < 10:
                    summary["failures"].append({"id": row["id"], "gov_id": label, "error": f"{type(exc).__name__}: {exc}"[:300]})
                if consecutive_errors >= _STOP_AFTER_FAILURES:
                    summary["stopped_early"] = True
        summary[outcome] += 1
        activity.bill_finished(run_id, label, {"redone": "generated"}.get(outcome, outcome))

    try:
        after = 0
        while not summary["stopped_early"]:
            wanted = _PAGE_SIZE if limit is None else min(_PAGE_SIZE, limit - summary["listed"])
            if wanted < 1:
                break
            page = await run_pause.light_read(list_stale_bill_artifacts(  # SYNC-212: a broker read: not while paused
                artifact_type=artifact_type, prompt_version=current, jurisdiction=jurisdiction, session_code=session_code,
                gov_id=gov_id, after=after, limit=wanted, broker_api_base=broker_api_base,
                broker_api_token=broker_api_token))
            rows = page.get("results") or []
            for row in rows:
                summary["by_why"][row["why"]] = summary["by_why"].get(row["why"], 0) + 1
            summary["listed"] += len(rows)
            if not dry_run:
                await asyncio.gather(*(one(row) for row in rows))
            next_after = page.get("next_after")
            if next_after is None:
                break
            if next_after <= after:  # ids only go up: a cursor that does not would list the same page for ever
                raise BrokerClientError(f"the broker's stale list did not advance (next_after {next_after} after {after})")
            after = next_after
    except Exception as exc:
        summary["finished"] = True
        summary["error"] = type(exc).__name__
        activity.finish(run_id, "failed", error=type(exc).__name__)
        logger.error("bill_artifact_redo_failed", run_id=run_id, error=str(exc), **_counts(summary))
        raise
    summary["finished"] = True
    activity.finish(run_id, "partial" if summary["stopped_early"] else "done",
                    error="stopped after repeated errors" if summary["stopped_early"] else None)
    logger.info("bill_artifact_redo_end", run_id=run_id, **_counts(summary))
    return summary


def _counts(summary: dict) -> dict:
    return {k: summary[k] for k in ("artifact_type", "jurisdiction", "dry_run", "listed", "redone", "failed", "skipped",
                                    "stopped_early")}
