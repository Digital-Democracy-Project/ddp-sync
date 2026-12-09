"""Weekly pre-flight of the scrapers' session lists (OPEN-1475).

openstates-core refuses a scrape in 3 seconds when a state's site lists a session our scraper's `legislative_sessions` and
`ignored_scraped_sessions` do not know (`check_session_list()`: Mississippi's first scheduled run, 2026-12-06, OPEN-1331). A new
special session therefore fails a state's whole weekly run, and nothing said so until someone read the log. This job runs the same
guard READ-ONLY the day before the Sunday window: it launches ddp-open-states' `cloud_session_list_check.py <run_id> <states>` on
the **collection** task definition (no database login; the scrapes run on Fargate too, so the site sees the same egress), reads the
per-state JSON it wrote to S3, and sends ONE alert through `post_alert` naming each state that is not clean and why (core's own
refusal text, which names the unlisted sessions). A clean run sends nothing. It never scrapes and never writes a session list.

WHO: every state the manifest calls `live` (the `live` feature of `jurisdiction_enrollment`). ddp-sync names no state (SYNC-157).
A failure of the pre-flight itself (no task, no result) is alerted too: a check that silently does not run is the original problem.
Nothing here raises into the scheduler. Not built: an in-flight record (a restart during the few minutes of a run loses that week's
answer; the next Saturday runs again, and the scrape's own guard still stops a bad run as before).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import structlog

from ddp_sync.services import jurisdiction_enrollment as enrollment
from ddp_sync.slack_alerts import post_alert, safe_dedupe_key

logger = structlog.get_logger(__name__)

RUNNER = "cloud_session_list_check.py"
FLOW_KEY = "session_list_preflight"
ALERT_SOURCE = "session_list_preflight"
FARGATE_TIMEOUT_S = 3600  # the task checks states one after another and times each out at 60 s, so ~60 states fit
WORKING_TIER_PREFIX = "working-tier"  # where the task writes (cloud_session_list_check.py)
RESULT_NAME = "session-list-check.json"
_LISTED = 15  # states named in one alert; the count is always the full number


def new_run_id() -> str:
    return f"session-list-check-{uuid.uuid4().hex[:12]}"


def launch_task(states: list[str], run_id: str, config: dict | None, *, ecs_client=None) -> tuple[str, dict]:
    """Launch the task on the collection definition. Blocking (run it in a thread). Returns (task_arn, fargate_cfg).
    Raises RuntimeError when it cannot start."""
    import boto3

    from ddp_sync.pipelines.cloud_scrape_trigger import _fargate_config
    from ddp_sync.pipelines.openstates_archive import _launch_archive_fargate_task

    try:
        fargate_cfg = _fargate_config(config)
    except ValueError as e:
        raise RuntimeError(f"fargate config error: {e}") from e
    started, task_arn, detail = _launch_archive_fargate_task(
        "session-list-check", run_id, None, fargate_cfg, ecs_client or boto3.client("ecs"),
        runner=RUNNER, command=[run_id, ",".join(states)], task_definition_key="task_definition",
    )
    if not started:
        raise RuntimeError(f"task did not start: {detail}")
    return task_arn, fargate_cfg


def read_result(run_id: str, fargate_cfg: dict, states: list[str], s3_client=None) -> dict[str, Any]:
    """{state: entry} for each requested state. A requested state the result does not list counts as unreadable.
    Raises RuntimeError when the object is absent, unreadable or not this run's."""
    from ddp_sync.pipelines.cloud_scrape_trigger import _s3_client

    bucket = fargate_cfg.get("memory_bucket", os.environ.get("MEMORY_BUCKET", ""))
    if not bucket:
        raise RuntimeError("no memory_bucket configured")
    key = f"{WORKING_TIER_PREFIX}/session-list-check/{run_id}/{RESULT_NAME}"
    try:
        document = json.loads((s3_client or _s3_client()).get_object(Bucket=bucket, Key=key)["Body"].read())
    except Exception as e:
        raise RuntimeError(f"cannot read the task's result {key}: {type(e).__name__}") from e
    if not isinstance(document, dict) or document.get("run_id") != run_id or not isinstance(document.get("states"), dict):
        raise RuntimeError(f"the task's result {key} is not this run's session-list-check JSON")
    listed = document["states"]
    return {s: listed[s] if isinstance(listed.get(s), dict) else {"status": "unreadable", "message": "not in the result"}
            for s in states}


def await_result(run_id: str, task_arn: str, fargate_cfg: dict, ecs_client, states: list[str], s3_client=None) -> dict[str, Any]:
    """Wait for the task to stop, then read its result. Exit 0 (all clean) and 1 (some state not clean) both left a result;
    any other exit left none and raises."""
    from ddp_sync.pipelines.cloud_scrape_trigger import _wait_for_task_stop
    from ddp_sync.pipelines.openstates_archive import redact_dsn

    wait_cfg = {**fargate_cfg, "max_wait_seconds": FARGATE_TIMEOUT_S}
    exit_code, detail = _wait_for_task_stop(task_arn, wait_cfg, ecs_client, label="session list pre-flight")
    if exit_code not in (0, 1):
        raise RuntimeError(f"task exited {exit_code} (task_arn={task_arn}): {redact_dsn(detail)}")
    return read_result(run_id, fargate_cfg, states, s3_client)


def build_alert(results: dict[str, Any]) -> str | None:
    """The one alert text for a run, or None when every state is clean. Each state that is not clean is named with the
    task's message: for a `mismatch` core's own refusal (scraper and unlisted sessions), for `unreadable` the reason."""
    bad = sorted((s, r) for s, r in results.items() if (r or {}).get("status") != "clean")
    if not bad:
        return None
    lines = []
    for state, entry in bad[:_LISTED]:
        what = "site session list not matched" if entry.get("status") == "mismatch" else "session list could not be read"
        lines.append(f"- {state.upper()}: {what}: {entry.get('message') or entry.get('status')}")
    more = f"\n(+{len(bad) - _LISTED} more)" if len(bad) > _LISTED else ""
    return (f":warning: *Session-list pre-flight: {len(bad)} of {len(results)} live state(s) would fail Sunday's scrape or could not be checked.* "
            "Add the session to the scraper's `legislative_sessions` (or `ignored_scraped_sessions`) before 02:00 UTC Sunday.\n"
            + "\n".join(lines) + more)


async def finish(results: dict[str, Any] | None, states: list[str], started_at: datetime, duration: float,
                 error: str | None = None) -> dict[str, Any]:
    """Status record and the alert. `results` None (the task or its result is unusable) means nothing was checked: `error` says why."""
    from ddp_sync.pipelines.openstates_scrape import _write_flow_status

    if results is None:
        text = (f":warning: *Session-list pre-flight did not run to the end* — {error}. The states were not checked; "
                "the Sunday scrape's own guard still applies.")
        not_ok = list(states)
    else:
        text = build_alert(results)
        not_ok = sorted(s for s, r in results.items() if (r or {}).get("status") != "clean")
    await _write_flow_status(FLOW_KEY, {
        "flow": FLOW_KEY, "started_at": started_at.isoformat(), "completed_at": datetime.now(UTC).isoformat(),
        "status": "failed" if results is None else ("attention" if not_ok else "completed"),
        "duration_seconds": duration, "states_checked": len(states), "states_not_ok": not_ok,
        **({"error": error} if error else {}),
    })
    if text:
        key = safe_dedupe_key(f"{ALERT_SOURCE}:" + hashlib.sha256(text.encode()).hexdigest()[:16])
        await asyncio.to_thread(post_alert, text, source="session_list_preflight", dedupe_key=key)
    logger.info("session_list_preflight: done", states=len(states), not_ok=not_ok, error=error)
    return {"success": results is not None and not not_ok, "states_not_ok": not_ok, "alerted": bool(text)}


async def run_session_list_preflight_job(config: dict | None, *, ecs_client=None, s3_client=None) -> dict[str, Any]:
    """The scheduled body. `config` is the `openstates_scrape` section. Never raises into the scheduler."""
    import boto3

    from ddp_sync.pipelines.openstates_archive import redact_dsn
    from ddp_sync.pipelines.openstates_scrape import _get_root

    started_at = datetime.now(UTC)
    t = time.monotonic()
    states: list[str] = []
    try:
        states = enrollment.manifest_codes("live", _get_root(config)) or []
        if not states:  # no manifest or none live: say so, never "all clean"
            raise RuntimeError("the manifest names no live state (or cannot be read)")
        run_id = new_run_id()
        client = ecs_client or boto3.client("ecs")
        task_arn, fargate_cfg = await asyncio.to_thread(launch_task, states, run_id, config, ecs_client=client)
        results = await asyncio.to_thread(await_result, run_id, task_arn, fargate_cfg, client, states, s3_client)
    except Exception as e:  # noqa: BLE001 -- the status record and the alert say it
        return await finish(None, states, started_at, round(time.monotonic() - t, 1), error=redact_dsn(str(e)))
    return await finish(results, states, started_at, round(time.monotonic() - t, 1))
