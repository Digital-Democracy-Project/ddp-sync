"""OPEN-1789: ONE more attempt, later, for a scheduled state scrape whose collection never reached the source site.

The rule, in one place and naming no state: a SCHEDULED `run_state_pipeline` run that ends with every scrape session failed on
a connection failure (the Fargate collection task exited 1 and its own log says the connect timed out: nothing was collected
and nothing was loaded) gets one more attempt `delay_minutes` later. Nothing else does: a run that finished, a run that loaded
anything, a WAF block (the collector exits 90, never retried, OPEN-53), a data/parse error, a load failure and a manual trigger
are all left alone. The scheduler (`UpdateScheduler._maybe_schedule_scrape_retry`) applies it; this module holds the pure
parts: the signature, the settings, and the Redis record that makes "at most one per state per scheduled day" survive a restart.

Not `openstates_scrape.scrape_retry` (OPEN-87): that is the Mac's run-scrape.sh wrapper retrying a local run in a loop of
minutes. The cloud collection path (the only path that sets `connection_failure`) had no retry at all.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import structlog

logger = structlog.get_logger()

# The collection task's exit code for an ordinary failure (the collector's `ERROR: <source> scrape failed, exit 1`). 90 is
# EXIT_DO_NOT_RETRY (a WAF block / block page, OPEN-53) and is never read as a connection failure.
COLLECTION_FAILED_EXIT = 1

# The ONE list of what counts as "the connection to the source never came up", matched (lower case) against the tail of the
# collection task's CloudWatch log: requests / urllib3 / httpx spell a connect timeout `ConnectTimeout`,
# `ConnectTimeoutError` or "(connect timeout=15)", and a refused or unreachable host `NewConnectionError` /
# "Failed to establish a new connection". A read timeout, an HTTP 4xx/5xx, a parse error or a WAF marker is NOT on it.
CONNECTION_FAILURE_MARKERS = ("connecttimeout", "connect timeout", "newconnectionerror", "failed to establish a new connection")

# How much of the log's end is read when a collection fails with exit 1 (the error and the collector's own closing lines).
LOG_TAIL_EVENTS = 200

DEFAULT_DELAY_MINUTES = 720  # 12 h: a 02:00 UTC run that fails at about 02:06 is tried again at about 14:06 UTC
RECORD_TTL_S = 48 * 3600
KEY_PREFIX = "ddp:sync:scrape_retry:"


def log_shows_connection_failure(text: str) -> bool:
    """True when the collection's log tail names a connection failure (CONNECTION_FAILURE_MARKERS)."""
    haystack = (text or "").lower()
    return any(marker in haystack for marker in CONNECTION_FAILURE_MARKERS)


def is_connection_failure_run(results: list[dict[str, Any]], archived: bool | None) -> bool:
    """A finished-and-failed run whose every session ended on a connection failure and that loaded nothing: at least one
    result, none successful, each flagged `connection_failure` by the collection's own failure branch, and no archive."""
    return bool(results) and archived is None and all(
        not r.get("success") and r.get("connection_failure") is True for r in results)


def retry_settings(config: dict | None) -> tuple[bool, int]:
    """`(enabled, delay_minutes)` from `openstates_scrape.retry_after_connection_failure`. Absent block: on, the default
    delay. `enabled: false` is the off switch. A delay that is not a positive whole number is ignored with a warning."""
    block = (config or {}).get("retry_after_connection_failure")
    if not isinstance(block, dict):
        return True, DEFAULT_DELAY_MINUTES
    enabled = block.get("enabled", True) is not False
    delay = block.get("delay_minutes", DEFAULT_DELAY_MINUTES)
    if isinstance(delay, bool) or not isinstance(delay, int) or delay < 1:
        logger.warning("scrape_retry_bad_delay_ignored", value=repr(delay), using=DEFAULT_DELAY_MINUTES)
        delay = DEFAULT_DELAY_MINUTES
    return enabled, delay


def record_key(state: str, day: str) -> str:
    return f"{KEY_PREFIX}{state}:{day}"


def _client():
    from ddp_sync.services.redis_store import get_redis_store

    return get_redis_store()._client


async def claim(state: str, day: str, due_at: datetime, scheduled_at: datetime) -> bool | None:
    """Use up the state's one retry for the scheduled day `day`: True when this call took it, False when it was already
    taken (a second failure, or a restart), None when Redis cannot answer (the caller does NOT retry: without the record
    nothing stops a loop)."""
    client = _client()
    if client is None:
        return None
    record = {"state": state, "day": day, "scheduled_at": scheduled_at.isoformat(), "due_at": due_at.isoformat(),
              "attempt": 1, "status": "pending"}
    try:
        return bool(await client.set(record_key(state, day), json.dumps(record), nx=True, ex=RECORD_TTL_S))
    except Exception as e:  # noqa: BLE001
        logger.warning("scrape_retry_record_unavailable", state=state, error=str(e))
        return None


async def begin(state: str, day: str) -> dict[str, Any] | None:
    """The fence in front of the run: move the day's record `pending` -> `started` and return it, or None when it is not
    `pending` (already started, finished, skipped, no record) or Redis cannot confirm the move. The retry runs only on a record
    returned here, so a restored job that fires twice, or a job firing after a crash between "started" and the run, runs at
    most once (one scheduler process, so a read then write needs no script: see redis_store's lock note)."""
    client = _client()
    if client is None:
        return None
    try:
        raw = await client.get(record_key(state, day))
        record = json.loads(raw) if raw else None
        if not isinstance(record, dict) or record.get("status") != "pending":
            return None
        record["status"] = "started"
        await client.set(record_key(state, day), json.dumps(record), keepttl=True)
        return record
    except Exception as e:  # noqa: BLE001
        logger.warning("scrape_retry_record_unavailable", state=state, error=str(e))
        return None


async def update(state: str, day: str, **fields: Any) -> None:
    """Change fields of the day's record, keeping its expiry. Never raises: the record is bookkeeping for the status and
    for the restart, and a failed write changes nothing about the retry itself."""
    client = _client()
    if client is None:
        return
    try:
        raw = await client.get(record_key(state, day))
        if raw is None:
            return
        record = {**json.loads(raw), **fields}
        await client.set(record_key(state, day), json.dumps(record), keepttl=True)
    except Exception as e:  # noqa: BLE001
        logger.warning("scrape_retry_record_update_failed", state=state, error=str(e))


async def pending() -> list[dict[str, Any]]:
    """Every record still `pending` (its retry not started yet), oldest due first. Empty when Redis cannot answer."""
    client = _client()
    if client is None:
        return []
    out: list[dict[str, Any]] = []
    try:
        async for key in client.scan_iter(match=f"{KEY_PREFIX}*"):
            raw = await client.get(key)
            record = json.loads(raw) if raw else None
            if isinstance(record, dict) and record.get("status") == "pending":
                out.append(record)
    except Exception as e:  # noqa: BLE001
        logger.warning("scrape_retry_records_unreadable", error=str(e))
        return []
    return sorted(out, key=lambda r: str(r.get("due_at")))
