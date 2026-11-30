"""SYNC-212: pause ddp-sync's LegBot runs on demand, so api-v3 or the broker can be rebuilt without LegBot reads failing.

A LegBot session run reads api-v3 and the broker for every bill. Rebuild either one mid-run and those reads fail; three failed
bills in a row trip SYNC-196's breaker and the run stops (the broker restart on 2026-11-29 08:58 UTC ended chunk 06 that way:
19 x 502, 265 bills never started). Until now the only ways to avoid it were to wait for the run or to restart ddp-sync,
which abandons the run.

`pause` is one switch for all of this process's LegBot runs. While it is on:

* no bill takes a place in a `LegBotLine` (`acquire` queues even when a place is free, and `release` hands a freed place to
  nobody), so no new bill starts; a bill that already holds a place finishes its work, and nothing is cancelled or failed;
* the reads a run makes before its first bill reaches a line (the candidate list, the polled ids, the redo's stale list) wait
  at `light_read` instead of running;
* `resume` wakes the waiting bills in their normal order (polled first, runs take turns: `LegBotLine` is unchanged in that),
  in the same process.

Safe means no place is held on any line and no run is inside one of those reads (`pause_state()`: `pausing` while some are,
`paused` when none is). `ddp-sync status` shows it, and its "Safe to rebuild" line is true only then.

The switch is ONE Redis key (`PAUSE_KEY`: who, when, why), written when it is set and read at start-up before any run starts, so
a restart does not quietly end a pause. Redis failing: a pause still takes effect in this process (a pause that refuses to start
is worse) and the answer says it was not saved; a resume that cannot clear the key says so (a restart would pause again until
`resume` is sent once more). Redis down at start-up: runs cannot start anyway (their session lock needs Redis), and the reconnect
loop restores the switch the moment Redis answers.

What it does not hold: a staff single-bill run (`run_single_bill_full` goes straight through, by design: a person asked for
it), scheduled jobs, scrapes, the post-archive embedding hook, and CAMS tasks already running (they finish).

Do not add a second pause switch, a per-run pause, or a second Redis key for it: anything that must wait for a pause goes through
a `LegBotLine` or `light_read`.
"""

from __future__ import annotations

import asyncio
import json
import weakref
from datetime import UTC, datetime
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

PAUSE_KEY = "ddp:run_pause"

_state: dict[str, Any] | None = None  # {"paused_by", "paused_at", "reason"} while paused, else None
_lines: weakref.WeakSet = weakref.WeakSet()  # every LegBotLine (the LegBot line, and SYNC-209's check line when it exists)
_waiters: list[asyncio.Future] = []  # `light_read` callers waiting for a resume
_reading = 0  # runs inside a `light_read` right now
_alerted = False  # the long-pause alert was sent for this pause


def _new_lock() -> asyncio.Lock:
    return asyncio.Lock()


_lock = _new_lock()  # pause and resume change the memory and Redis together, one at a time (an older write cannot land last)


def _now() -> datetime:
    return datetime.now(UTC)


def _client():
    try:
        from ddp_sync.services.redis_store import get_redis_store

        return get_redis_store()._client
    except Exception:  # noqa: BLE001 -- the switch must work with no Redis
        return None


def is_paused() -> bool:
    return _state is not None


def register_line(line: Any) -> None:
    """Called by `LegBotLine.__init__`: a line asks `is_paused()` itself and is counted in `pause_state()`."""
    _lines.add(line)


def _held() -> int:
    return sum(line.held() for line in _lines) + _reading


def pause_state() -> dict[str, Any]:
    """`running`, or `pausing` (some places are still held or reads still running), or `paused` (nothing is). `held` counts
    the bills that still hold a place plus the runs inside a `light_read`; `waiting` counts the bills queued at the lines."""
    if _state is None:
        return {"state": "running"}
    held = _held()
    return {"state": "paused" if held == 0 else "pausing", "held": held, "waiting": sum(line.waiting() for line in _lines),
            **_state}


async def light_read(awaitable):
    """Await `awaitable` (a coroutine not yet started) unless paused: while paused it waits for the resume first, so no read
    starts during a pause. A run inside the read is counted in `pause_state()['held']`, so a pause is not "safe" while a read
    is in flight. Cancelled while waiting: the unstarted coroutine is closed and nothing is counted."""
    global _reading
    loop = asyncio.get_running_loop()
    try:
        while _state is not None:
            waiter = loop.create_future()
            _waiters.append(waiter)
            try:
                await waiter
            finally:
                if waiter in _waiters:
                    _waiters.remove(waiter)
    except BaseException:
        close = getattr(awaitable, "close", None)
        if close is not None:
            close()
        raise
    _reading += 1  # no await between the last check of `_state` and this: a pause cannot slip in between
    try:
        return await awaitable
    finally:
        _reading -= 1


async def pause(by: str, reason: str = "") -> dict[str, Any]:
    """Pause now (a second call changes nothing and returns the pause already in force). The switch is set before anything is
    awaited, so no bill can start after this returns."""
    global _state, _alerted
    async with _lock:
        already = _state is not None
        if not already:
            _state = {"paused_by": by, "paused_at": _now().isoformat(), "reason": reason}
            _alerted = False
        saved = await _save()  # a repeat call saves again: it never reports `saved` on the strength of an earlier try
        if not already:
            logger.warning("run_pause_set", paused_by=by, reason=reason, saved=saved)
        return {**pause_state(), "already_paused": already, "saved": saved}


async def resume() -> dict[str, Any]:
    """Resume: the waiting reads and bills go on, in their normal order. A resume with nothing paused changes nothing."""
    global _state
    async with _lock:
        was_paused = _state is not None
        if was_paused:
            paused = dict(_state)
            _state = None
            for waiter in list(_waiters):
                if not waiter.done():
                    waiter.set_result(None)
            for line in list(_lines):
                line.grant_waiting()
        cleared = await _delete()  # also when nothing is paused here: a key an earlier failed clear left behind goes now
        if was_paused:
            logger.warning("run_pause_cleared", paused_by=paused.get("paused_by"), paused_at=paused.get("paused_at"),
                           cleared=cleared)
        return {**pause_state(), "was_paused": was_paused, "cleared": cleared}


async def _save() -> bool:
    client = _client()
    if client is None:
        return False
    try:
        await client.set(PAUSE_KEY, json.dumps(_state))
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("run_pause_save_failed", error=str(exc))
        return False


async def _delete() -> bool:
    client = _client()
    if client is None:
        return False
    try:
        await client.delete(PAUSE_KEY)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("run_pause_clear_failed", error=str(exc))
        return False


async def restore() -> bool:
    """At start-up, before any run starts (and again when Redis comes back late): a pause the previous process left stays on.
    A record that cannot be read is treated as a pause by "unknown" (the safe side for a rebuild; `resume` removes it). Returns
    True when a pause was restored."""
    global _state, _alerted
    if _state is not None:
        return False
    client = _client()
    if client is None:
        return False
    try:
        raw = await client.get(PAUSE_KEY)
    except Exception as exc:  # noqa: BLE001
        logger.warning("run_pause_restore_failed", error=str(exc))
        return False
    if raw is None:
        return False
    try:
        state = json.loads(raw)
        if not isinstance(state, dict) or not state.get("paused_at"):
            raise ValueError("not a pause record")
        paused_at = datetime.fromisoformat(str(state["paused_at"]))  # a ValueError here is an unreadable record
        if paused_at.tzinfo is None:
            paused_at = paused_at.replace(tzinfo=UTC)
        _state = {"paused_by": str(state.get("paused_by") or "unknown"), "paused_at": paused_at.isoformat(),
                  "reason": str(state.get("reason") or "")}
    except (TypeError, ValueError):
        _state = {"paused_by": "unknown (unreadable record)", "paused_at": _now().isoformat(), "reason": ""}
    _alerted = False
    logger.warning("run_pause_restored", paused_by=_state["paused_by"], paused_at=_state["paused_at"])
    return True


async def alert_if_stale() -> None:
    """ONE alert when a pause is older than `RUN_PAUSE_ALERT_AFTER_SECONDS` (0 = never). Alert only: nothing is resumed.
    Called from the background run's heartbeat (every 60 s while a run exists, which is when a forgotten pause matters).
    Never raises; a send that failed is tried again at the next beat."""
    global _alerted
    try:
        if _state is None or _alerted:
            return
        from ddp_sync.config import get_settings

        limit = get_settings().run_pause_alert_after_seconds
        if limit <= 0:
            return
        age = (_now() - datetime.fromisoformat(_state["paused_at"])).total_seconds()
        if age < limit:
            return
        from ddp_sync.slack_alerts import post_alert

        waiting = sum(line.waiting() for line in _lines)
        text = (f"ddp-sync's LegBot runs have been paused for {int(age // 3600)} h {int(age % 3600 // 60)} min "
                f"(by {_state['paused_by']}{', ' + _state['reason'] if _state['reason'] else ''}); {waiting} bill(s) are waiting. "
                f"Nothing was resumed. `ddp-sync resume` continues them.")
        sent = await asyncio.to_thread(post_alert, text, source="legbot.run_paused",
                                       dedupe_key=f"legbot_run_paused:{_state['paused_at']}")
        _alerted = bool(sent)
    except Exception as exc:  # noqa: BLE001 -- an alert must never touch a run
        logger.warning("run_pause_alert_failed", error=str(exc))


def _reset_for_tests() -> None:
    global _state, _reading, _alerted, _lock
    _lock = _new_lock()
    _state = None
    _reading = 0
    _alerted = False
    _waiters.clear()
    _lines.clear()
