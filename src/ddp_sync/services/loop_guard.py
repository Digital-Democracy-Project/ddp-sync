"""Keeping the event loop alive and noticing when it is not (SYNC-224).

On 2026-12-02 ddp-sync stood still for 6 h 15 min (01:16:05 to 07:31:34 EST): its whole scheduler stopped (three jobs
"missed by" 6 h / 6 h / 3.5 h) and everything resumed in the same second. The task it was waiting on had been finished by
CAMS two seconds after it started. The result was read with a plain `Path.read_text()` on the event loop, from the
artifacts folder on the external drive `/Volumes/DDP-HOT`: a read that hangs there blocks the whole process. Two parts:

* `run_disk_read` runs a blocking read of that folder on its own small thread pool with a time limit, so a stalled drive
  fails one read (and the caller treats it like any unreadable file) instead of freezing the scheduler.
* `LoopMonitor` notices a stalled loop from OUTSIDE it: a ticker on the loop writes a timestamp, a daemon thread reads it,
  and when the loop has not ticked for `stall_seconds` the thread logs every thread's stack (so the next stall names the
  blocking call) and sends one operator alert. A loop that stalls for any other reason (a blocking call nobody has found)
  is caught the same way.

Not here: AGENTS-271's `session_pipeline_no_progress` watchdog (a LegBot bill that makes no progress) stays as it is.
"""

from __future__ import annotations

import asyncio
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, TypeVar

import structlog

from ddp_sync.slack_alerts import post_alert

logger = structlog.get_logger()

T = TypeVar("T")

# How long one read of the artifacts folder may take before the caller gives up on it. A healthy read is milliseconds.
DISK_READ_TIMEOUT_SECONDS = 60.0
# The pool's own size: a hung read keeps its thread until the drive answers, so it must never be the default pool (alerts and
# every other `asyncio.to_thread` share that one: SYNC-187's rule for blocking work).
DISK_READ_THREADS = 4
_disk_pool = ThreadPoolExecutor(max_workers=DISK_READ_THREADS, thread_name_prefix="disk-read")


class DiskReadTimeout(TimeoutError):
    """A read of the artifacts folder did not finish in time. A `TimeoutError` is an `OSError`, so a caller that already
    treats an unreadable file as a failure catches it with the same `except OSError`."""


async def run_disk_read(fn: Callable[..., T], *args, timeout: float | None = None) -> T:
    """`fn(*args)` on the disk-read pool, never on the event loop; `DiskReadTimeout` if it takes longer than `timeout`.
    The thread of a timed-out read stays blocked until the drive answers; the loop is free either way."""
    timeout = DISK_READ_TIMEOUT_SECONDS if timeout is None else timeout
    loop = asyncio.get_running_loop()
    try:
        return await asyncio.wait_for(loop.run_in_executor(_disk_pool, lambda: fn(*args)), timeout)
    except asyncio.TimeoutError:
        name = getattr(fn, "__name__", "read")
        logger.warning("disk_read_timed_out", read=name, timeout_seconds=timeout)
        raise DiskReadTimeout(f"{name} took over {timeout:.0f}s (the drive holding the artifacts folder may be stalled)") from None


# --- the loop monitor ------------------------------------------------------------------------------------------------

TICK_SECONDS = 5.0
STALL_SECONDS = 60.0
_STACK_LOG_CHARS = 12000
_ALERT_FRAMES = 8


def format_thread_stacks(loop_thread_id: int | None) -> tuple[str, str]:
    """(every thread's stack as text with the loop's thread first, the last frames of the loop thread's stack for an alert)."""
    names = {t.ident: t.name for t in threading.enumerate()}
    frames = sys._current_frames()
    order = sorted(frames, key=lambda ident: (ident != loop_thread_id, str(names.get(ident, ident))))
    parts, loop_tail = [], ""
    for ident in order:
        stack = traceback.format_stack(frames[ident])
        label = "LOOP THREAD" if ident == loop_thread_id else "thread"
        parts.append(f"--- {label} {names.get(ident, ident)} ---\n" + "".join(stack))
        if ident == loop_thread_id:
            loop_tail = "".join(stack[-_ALERT_FRAMES:])
    return "\n".join(parts), loop_tail


class LoopMonitor:
    """Start with `await monitor.start()` from the running loop (it records that thread as the loop's); `await monitor.stop()`
    at shutdown. `interval`, `stall_seconds`, `alert` and `clock` are parameters only so a test can run it in a fraction
    of a second; production uses the defaults."""

    def __init__(self, *, interval: float = TICK_SECONDS, stall_seconds: float = STALL_SECONDS, alert=post_alert,
                 clock: Callable[[], float] = time.monotonic):
        self.interval, self.stall_seconds, self.alert, self.clock = interval, stall_seconds, alert, clock
        self.last_tick = clock()
        self._loop_thread_id: int | None = None
        self._reported_at: float | None = None      # last_tick value of the stall already reported (one alert per stall)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._ticker: asyncio.Task | None = None

    async def start(self) -> None:
        self._loop_thread_id = threading.get_ident()
        self.last_tick = self.clock()
        self._ticker = asyncio.create_task(self._tick())
        self._thread = threading.Thread(target=self._watch, name="loop-monitor", daemon=True)
        self._thread.start()

    async def stop(self) -> None:
        self._stop.set()
        if self._ticker:
            self._ticker.cancel()
            try:
                await self._ticker
            except asyncio.CancelledError:
                pass
        if self._thread:
            self._thread.join(timeout=self.interval * 2 + 1)

    async def _tick(self) -> None:
        while True:
            now = self.clock()
            gap = now - self.last_tick
            if gap > self.stall_seconds:
                # The loop is back: say how long it was away (the thread said, while it was away, where it was stuck).
                logger.warning("event_loop_stall_recovered", stalled_seconds=round(gap, 1))
            self.last_tick = now
            await asyncio.sleep(self.interval)

    def _watch(self) -> None:
        while not self._stop.wait(self.interval):
            quiet = self.clock() - self.last_tick
            if quiet > self.stall_seconds and self._reported_at != self.last_tick:
                self._reported_at = self.last_tick
                self._report(quiet)

    def _report(self, quiet: float) -> None:
        """Runs on the monitor's own thread, never on the loop: the loop is the thing that is stuck."""
        try:
            stacks, loop_tail = format_thread_stacks(self._loop_thread_id)
            # The alert goes first: the stuck thread could hold a logging lock, and the alert text already carries the loop's stack.
            try:
                self.alert(
                    f"ddp-sync's event loop has not run for {round(quiet)} s (the whole process, scheduler included, is stuck). "
                    f"Where its loop thread is, innermost last:\n```{loop_tail[-1500:]}```",
                    source="loop_monitor.stall",
                    dedupe_key=f"loop_stall:{int(self.last_tick)}",
                )
            finally:
                logger.error("event_loop_stalled", quiet_seconds=round(quiet), stacks=stacks[:_STACK_LOG_CHARS])
        except Exception as exc:  # noqa: BLE001 -- a monitor that dies silently is worse than one noisy line
            logger.warning("event_loop_monitor_report_failed", error=str(exc))
