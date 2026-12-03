"""SYNC-224: a stalled drive must fail one read, not freeze ddp-sync; a stalled event loop must be noticed from outside it.

On 2026-12-02 the whole process stood still for 6 h 15 min (scheduler included). These tests block the real event loop (or a
real pool thread) for a fraction of a second and check what the guard does while it is blocked.
"""

from __future__ import annotations

import asyncio
import threading
import time
from pathlib import Path

import pytest
from structlog.testing import capture_logs

from ddp_sync.services import loop_guard
from ddp_sync.services.loop_guard import DiskReadTimeout, LoopMonitor, run_disk_read


# --- run_disk_read -----------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_disk_read_returns_its_value_and_runs_off_the_event_loop():
    loop_thread = threading.get_ident()
    seen = {}

    def read():
        seen["thread"] = threading.current_thread().name
        return "text"

    assert await run_disk_read(read) == "text"
    assert seen["thread"].startswith("disk-read") and threading.get_ident() == loop_thread


@pytest.mark.asyncio
async def test_a_stalled_read_times_out_while_the_event_loop_keeps_running():
    """The 12-02 failure, in small: the read hangs; everything else on the loop must carry on."""
    release = threading.Event()
    ticks = []

    async def ticker():
        while True:
            ticks.append(time.monotonic())
            await asyncio.sleep(0.02)

    t = asyncio.create_task(ticker())
    t0 = time.monotonic()
    try:
        with pytest.raises(DiskReadTimeout) as exc:
            await run_disk_read(lambda: release.wait(10), timeout=0.3)
    finally:
        release.set()
        t.cancel()
    assert time.monotonic() - t0 < 2.0
    assert len(ticks) >= 8, len(ticks)                      # the loop was free the whole time (about 15 expected)
    assert isinstance(exc.value, OSError)                    # callers that treat an unreadable file as a failure catch it
    assert "stalled" in str(exc.value)


@pytest.mark.asyncio
async def test_an_error_from_the_read_itself_passes_through_unchanged(tmp_path):
    with pytest.raises(FileNotFoundError):
        await run_disk_read(Path(tmp_path / "missing.json").read_text)


@pytest.mark.asyncio
async def test_hung_reads_do_not_use_the_default_thread_pool():
    """Alerts and every other `asyncio.to_thread` share the default pool: it must still answer while every disk thread is hung."""
    release = threading.Event()
    hung = [asyncio.create_task(run_disk_read(lambda: release.wait(10), timeout=0.2)) for _ in range(loop_guard.DISK_READ_THREADS + 2)]
    try:
        assert await asyncio.wait_for(asyncio.to_thread(lambda: "alert sent"), 2) == "alert sent"
        # every disk thread is still stuck: a further read fails fast (DiskReadTimeout), the loop is not affected
        with pytest.raises(DiskReadTimeout):
            await run_disk_read(lambda: "never runs", timeout=0.2)
    finally:
        await asyncio.gather(*hung, return_exceptions=True)
        release.set()


# --- LoopMonitor -------------------------------------------------------------------------------------------------------

def blocking_call_on_the_loop(seconds):
    time.sleep(seconds)


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, text, **kw):
        self.calls.append({"text": text, "thread": threading.current_thread().name, "at": time.monotonic(), **kw})
        return True


async def _monitor(rec, **kw):
    m = LoopMonitor(interval=0.05, stall_seconds=0.3, alert=rec, **kw)
    await m.start()
    return m


@pytest.mark.asyncio
async def test_a_blocked_loop_is_reported_from_the_monitor_thread_while_it_is_still_blocked():
    rec = Recorder()
    m = await _monitor(rec)
    try:
        await asyncio.sleep(0.2)                              # healthy first
        with capture_logs() as logs:
            blocking_call_on_the_loop(1.0)                    # the loop is stuck for 1 s
            ended = time.monotonic()
            await asyncio.sleep(0.2)                          # the ticker runs again and says the loop is back
    finally:
        await m.stop()
    assert len(rec.calls) == 1, rec.calls
    call = rec.calls[0]
    assert call["thread"] == "loop-monitor" and call["at"] < ended          # reported DURING the stall, not after it
    assert call["source"] == "loop_monitor.stall" and call["dedupe_key"].startswith("loop_stall:")
    assert "blocking_call_on_the_loop" in call["text"]                      # the alert names where the loop thread is stuck
    stalled = [l for l in logs if l["event"] == "event_loop_stalled"]
    assert len(stalled) == 1 and "LOOP THREAD" in stalled[0]["stacks"] and "blocking_call_on_the_loop" in stalled[0]["stacks"]
    assert any(l["event"] == "event_loop_stall_recovered" and l["stalled_seconds"] >= 0.9 for l in logs)


@pytest.mark.asyncio
async def test_one_alert_per_stall_not_one_per_check_and_a_later_stall_alerts_again():
    rec = Recorder()
    m = await _monitor(rec)
    try:
        blocking_call_on_the_loop(1.0)                        # about 14 monitor checks inside one stall
        await asyncio.sleep(0.3)
        assert len(rec.calls) == 1
        blocking_call_on_the_loop(0.8)
        await asyncio.sleep(0.3)
    finally:
        await m.stop()
    assert len(rec.calls) == 2 and rec.calls[0]["dedupe_key"] != rec.calls[1]["dedupe_key"]


@pytest.mark.asyncio
async def test_a_healthy_loop_never_alerts_even_when_busy_in_short_bursts():
    rec = Recorder()
    m = await _monitor(rec)
    try:
        for _ in range(10):
            blocking_call_on_the_loop(0.1)                    # under the 0.3 s limit each time
            await asyncio.sleep(0.05)
    finally:
        await m.stop()
    assert rec.calls == []


@pytest.mark.asyncio
async def test_an_alert_that_fails_is_logged_and_the_monitor_keeps_watching():
    def broken(text, **kw):
        raise RuntimeError("Slack is down")

    m = await _monitor(broken)
    try:
        with capture_logs() as logs:
            blocking_call_on_the_loop(0.8)
            await asyncio.sleep(0.2)
            blocking_call_on_the_loop(0.8)
            await asyncio.sleep(0.2)
    finally:
        await m.stop()
    assert sum(l["event"] == "event_loop_monitor_report_failed" for l in logs) == 2     # the second stall was still noticed


@pytest.mark.asyncio
async def test_stop_ends_the_monitor_thread():
    m = await _monitor(Recorder())
    await m.stop()
    assert not m._thread.is_alive()


def test_the_app_starts_and_stops_the_monitor():
    """Source check (the app's lifespan needs Redis and the scheduler to run for real): the monitor is started inside the
    running loop and stopped before the other background tasks."""
    src = (Path(__file__).resolve().parents[1] / "src" / "ddp_sync" / "app.py").read_text()
    assert "loop_monitor = LoopMonitor()" in src and "await loop_monitor.start()" in src and "await loop_monitor.stop()" in src
