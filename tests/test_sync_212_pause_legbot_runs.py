"""SYNC-212: pause ddp-sync's LegBot runs on demand, so api-v3 or the broker can be rebuilt without LegBot reads failing.

While paused no bill takes a place in a LegBotLine and no run starts a broker read; the bills already running finish, nothing is
cancelled or failed; `resume` goes on in the same process in the normal order; the switch is kept in Redis and survives a restart.
The lines here are real `LegBotLine` objects, including the shape SYNC-209 gives a bill (`_BillSlot`): a place in a small check line,
then a LegBot place when model work starts; and a run SYNC-211 starts again at start-up stays held behind a restored pause."""

from __future__ import annotations

import asyncio
import inspect
import json
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync import app as app_module
from ddp_sync import cli, status_report
from ddp_sync.api.routes.health import router as health_router
from ddp_sync.pipelines import bill_artifact_redo as redo
from ddp_sync.pipelines import scraper_triggered_legbot as stl
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.pipelines.session_pipeline_runner import (
    PRIORITY_OTHER,
    PRIORITY_POLLED,
    LegBotLine,
    _BillSlot,
    _RunBreaker,
    run_legbot_pipeline,
    run_single_bill_full,
)
from ddp_sync.services import activity, run_pause
from ddp_sync.services import redis_store as rs_module
from ddp_sync.services.redis_store import RedisStore, reconnect_until_available
from tests.test_sync_160_redis_reconnect import _connect_after, _FakeRedisWithScan
from tests.test_sync_179_restart_stops_session_runs import _Fake
from tests.test_sync_211_resume_session_runs import PREFIX, _put, _run as _resumable_run

_RUNNER = "ddp_sync.pipelines.session_pipeline_runner"


def _forget_the_lines():
    """A new line per test; SYNC-209's check line too when that PR is merged (`_reset_for_tests` forgets every line, so a cached
    one from an earlier test would never be woken by a resume)."""
    spr._legbot_line = None
    if hasattr(spr, "_check_line"):
        spr._check_line = None


@pytest.fixture(autouse=True)
def _fresh():
    run_pause._reset_for_tests()
    _forget_the_lines()
    activity._reset_for_tests()
    yield
    run_pause._reset_for_tests()
    _forget_the_lines()


class _Redis:
    """The three calls the pause switch makes; `down` makes every one fail."""

    def __init__(self):
        self.store: dict[str, str] = {}
        self.down = False

    def _check(self):
        if self.down:
            raise ConnectionError("redis down")

    async def get(self, key):
        self._check()
        return self.store.get(key)

    async def set(self, key, value, **kwargs):
        self._check()
        self.store[key] = value
        return True

    async def delete(self, *keys):
        self._check()
        for key in keys:
            self.store.pop(key, None)


@pytest.fixture
def redis(monkeypatch):
    fake = _Redis()
    monkeypatch.setattr(run_pause, "_client", lambda: fake)
    return fake


async def _settle():
    for _ in range(6):
        await asyncio.sleep(0)


class _Bills:
    """Bills that hold a place until let go, recording the order they started in (as in SYNC-185's tests)."""

    def __init__(self, line):
        self.line, self.started, self.done = line, [], {}

    def queue(self, run_id, name, priority=PRIORITY_OTHER):
        self.done[name] = asyncio.Event()

        async def bill():
            async with self.line.slot(run_id, priority):
                self.started.append(name)
                await self.done[name].wait()

        return asyncio.create_task(bill())

    async def finish(self, name):
        self.done[name].set()
        await _settle()

    async def finish_all(self, tasks):
        for name in list(self.done):
            self.done[name].set()
        await asyncio.gather(*tasks)


# --- the line --------------------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_pause_keeps_a_new_bill_from_taking_a_free_place_while_the_running_bill_finishes():
    line = LegBotLine(2)
    bills = _Bills(line)
    running = bills.queue("run", "A")
    await _settle()
    await run_pause.pause("test", "rebuild api-v3")
    waiting = bills.queue("run", "B")
    await _settle()
    assert bills.started == ["A"] and line._free == 1  # a place is free, and B still did not start
    assert not running.done()  # nothing was cancelled
    assert run_pause.pause_state()["state"] == "pausing" and run_pause.pause_state()["held"] == 1
    await bills.finish("A")
    assert running.done() and not running.cancelled()
    state = run_pause.pause_state()
    assert (state["state"], state["held"], state["waiting"]) == ("paused", 0, 1)
    assert bills.started == ["A"] and line._free == 2
    await run_pause.resume()
    await _settle()
    assert bills.started == ["A", "B"]
    await bills.finish_all([waiting])


@pytest.mark.asyncio
async def test_a_place_freed_during_a_pause_goes_to_nobody_until_the_resume():
    line = LegBotLine(1)
    bills = _Bills(line)
    first = bills.queue("run", "A")
    second = bills.queue("run", "B")  # queued before the pause
    await _settle()
    await run_pause.pause("test")
    await bills.finish("A")
    assert bills.started == ["A"] and line._free == 1 and line.waiting() == 1  # B was not woken by the release
    await run_pause.resume()
    await _settle()
    assert bills.started == ["A", "B"] and line._free == 0
    await bills.finish_all([first, second])


async def _wake_order(*, paused: bool) -> list[str]:
    """The order bills are woken in: a large run's three, a small run's one, and a polled bill of a third run, all queued
    before one place frees; the line is paused while they queue, or held by a bill that frees it (the normal way)."""
    line = LegBotLine(1)
    bills = _Bills(line)
    blocker = None
    if paused:
        await run_pause.pause("test")
    else:
        await line.acquire("blocker")
    tasks = [bills.queue("large", f"L{i}") for i in range(3)]
    tasks.append(bills.queue("small", "S0"))
    tasks.append(bills.queue("later", "P", PRIORITY_POLLED))
    await _settle()
    assert bills.started == []
    if paused:
        await run_pause.resume()
    else:
        line.release()
    await _settle()
    for _ in range(5):
        if bills.started:
            await bills.finish(bills.started[-1])
    await bills.finish_all(tasks)
    return bills.started


@pytest.mark.asyncio
async def test_the_resume_wakes_the_waiting_bills_in_the_order_a_normal_release_would():
    unpaused = await _wake_order(paused=False)
    run_pause._reset_for_tests()
    paused = await _wake_order(paused=True)
    assert paused == unpaused == ["P", "L0", "S0", "L1", "L2"]  # polled first, then the runs take turns


@pytest.mark.asyncio
async def test_a_bill_cancelled_while_it_waits_at_a_paused_line_leaves_the_line_whole():
    line = LegBotLine(2)
    bills = _Bills(line)
    await run_pause.pause("test")
    waiter = bills.queue("run", "A")
    other = bills.queue("run", "B")
    await _settle()
    waiter.cancel()
    await _settle()
    await run_pause.resume()
    await _settle()
    assert bills.started == ["B"]
    await bills.finish_all([other])
    assert line._free == 2 and line.waiting() == 0 and run_pause.pause_state()["state"] == "running"


@pytest.mark.asyncio
async def test_a_slot_granted_just_before_a_pause_and_cancelled_after_it_is_not_lost():
    line = LegBotLine(1)
    await line.acquire("A")
    loser = asyncio.create_task(line.acquire("B"))
    winner = asyncio.create_task(line.acquire("C"))
    await _settle()
    line.release()  # hands the place to B's future ...
    await run_pause.pause("test")
    loser.cancel()  # ... B is cancelled before it runs, and the line is paused: the place goes back, nobody gets it yet
    await _settle()
    assert not winner.done() and line._free == 1
    await run_pause.resume()
    await _settle()
    assert winner.done() and line._free == 0


@pytest.mark.asyncio
async def test_pausing_twice_changes_nothing_and_resuming_when_running_changes_nothing(redis):
    first = await run_pause.pause("ramon", "rebuild")
    second = await run_pause.pause("someone else", "other")
    assert first["already_paused"] is False and second["already_paused"] is True
    assert (second["paused_by"], second["reason"], second["paused_at"]) == ("ramon", "rebuild", first["paused_at"])
    assert (await run_pause.resume())["was_paused"] is True
    assert (await run_pause.resume())["was_paused"] is False
    assert run_pause.pause_state() == {"state": "running"}


# --- the two lines of PR #332 ------------------------------------------------------------------------------------------


async def _two_line_bill(check, line, run, name, log, gates):
    """A bill's flow once SYNC-209 is merged: a place in the check line for the light reads, then (`hold`) the check place goes
    back and a LegBot place is taken for model work, kept until the bill ends."""
    await check.acquire(run, PRIORITY_OTHER)
    log.append(("checking", name))
    check.release()
    await line.acquire(run, PRIORITY_OTHER)
    try:
        log.append(("model", name))
        await gates[name].wait()
    finally:
        line.release()


@pytest.mark.asyncio
async def test_a_pause_holds_both_the_check_line_and_the_legbot_line_and_the_resume_releases_both():
    check, line = LegBotLine(4), LegBotLine(2)
    log: list[tuple[str, str]] = []
    gates = {n: asyncio.Event() for n in "ABCD"}
    tasks = {n: asyncio.create_task(_two_line_bill(check, line, "r", n, log, gates)) for n in "A"}
    await _settle()
    assert log == [("checking", "A"), ("model", "A")]  # A is running model work and holds a LegBot place
    await run_pause.pause("test", "rebuild api-v3")
    for n in "BCD":  # three more bills arrive: the check line has free places, yet none starts
        tasks[n] = asyncio.create_task(_two_line_bill(check, line, "r", n, log, gates))
    await _settle()
    assert log == [("checking", "A"), ("model", "A")]
    state = run_pause.pause_state()
    assert (state["state"], state["held"], state["waiting"]) == ("pausing", 1, 3)  # A still holds its place
    gates["A"].set()
    await _settle()
    state = run_pause.pause_state()
    assert (state["state"], state["held"], state["waiting"]) == ("paused", 0, 3)
    assert (check._free, line._free) == (4, 2) and log == [("checking", "A"), ("model", "A")]
    await run_pause.resume()
    await _settle()
    assert [e for e in log if e[0] == "model"] == [("model", "A"), ("model", "B"), ("model", "C")]  # two LegBot places
    for n in "BCD":
        gates[n].set()
    await asyncio.gather(*tasks.values())
    assert (check._free, line._free) == (4, 2) and run_pause.pause_state() == {"state": "running"}


@pytest.mark.asyncio
async def test_a_bill_between_its_check_and_its_model_work_when_the_pause_comes_waits_holding_nothing():
    """The moment SYNC-209's `hold` gives the check place back and asks for a LegBot place: with the pause on, the bill waits
    at the LegBot line holding no place, so the pause can reach `paused` with it parked, and it starts model work only on resume."""
    check, line = LegBotLine(4), LegBotLine(2)
    log: list[tuple[str, str]] = []
    gates = {"A": asyncio.Event()}
    await check.acquire("r")  # A is in its light phase
    await run_pause.pause("test")
    parked = asyncio.create_task(_after_check(check, line, log, gates))
    await _settle()
    assert run_pause.pause_state()["state"] == "paused" and log == []
    await run_pause.resume()
    await _settle()
    assert log == [("model", "A")]
    gates["A"].set()
    await parked


async def _after_check(check, line, log, gates):
    check.release()
    await line.acquire("r", PRIORITY_OTHER)
    try:
        log.append(("model", "A"))
        await gates["A"].wait()
    finally:
        line.release()


@pytest.mark.asyncio
async def test_the_real_bill_slot_hold_waits_at_the_paused_legbot_line_holding_nothing():
    line, check = LegBotLine(2), LegBotLine(4)
    slot = _BillSlot(line=line, check_line=check, run_id="r", priority=PRIORITY_OTHER, label="HB 1", breaker=_RunBreaker(0))
    await slot.begin()
    assert check.held() == 1
    await run_pause.pause("test")
    holding = asyncio.create_task(slot.hold())
    await _settle()
    assert not holding.done() and check.held() == 0 and line.held() == 0  # the check place went back; no LegBot place yet
    assert run_pause.pause_state()["state"] == "paused"
    await run_pause.resume()
    await asyncio.wait_for(holding, 1)
    assert line.held() == 1 and spr._session_pipeline_active_holders == 1
    slot.release()
    assert (line.held(), check.held(), spr._session_pipeline_active_holders) == (0, 0, 0)


@pytest.mark.asyncio
async def test_the_real_bill_slot_begin_waits_at_the_paused_check_line():
    line, check = LegBotLine(2), LegBotLine(4)
    await run_pause.pause("test")
    slot = _BillSlot(line=line, check_line=check, run_id="r", priority=PRIORITY_OTHER, label="HB 1", breaker=_RunBreaker(0))
    begun = asyncio.create_task(slot.begin())
    await _settle()
    assert not begun.done() and check.held() == 0
    await run_pause.resume()
    await asyncio.wait_for(begun, 1)
    slot.release()
    assert check.held() == 0


# --- reads before a bill reaches a line ----------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_read_that_arrives_during_a_pause_does_not_start_until_the_resume():
    started = []

    async def read():
        started.append("read")
        return "page"

    await run_pause.pause("test")
    waiting = asyncio.create_task(run_pause.light_read(read()))
    await _settle()
    assert started == [] and run_pause.pause_state()["state"] == "paused"  # waiting, not counted as running
    await run_pause.resume()
    assert await waiting == "page" and started == ["read"]


@pytest.mark.asyncio
async def test_a_read_in_flight_keeps_the_pause_from_saying_it_is_safe():
    release = asyncio.Event()

    async def read():
        await release.wait()
        return 1

    running = asyncio.create_task(run_pause.light_read(read()))
    await _settle()
    await run_pause.pause("test")
    assert run_pause.pause_state()["state"] == "pausing" and run_pause.pause_state()["held"] == 1
    release.set()
    assert await running == 1
    assert run_pause.pause_state()["state"] == "paused" and run_pause.pause_state()["held"] == 0


@pytest.mark.asyncio
async def test_a_read_cancelled_while_it_waits_is_closed_and_never_counted():
    async def read():
        raise AssertionError("never started")

    coroutine = read()
    await run_pause.pause("test")
    waiting = asyncio.create_task(run_pause.light_read(coroutine))
    await _settle()
    waiting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting
    assert inspect.getcoroutinestate(coroutine) == inspect.CORO_CLOSED
    assert run_pause.pause_state()["held"] == 0


@pytest.mark.asyncio
async def test_a_read_that_fails_is_not_left_counted():
    async def read():
        raise RuntimeError("502")

    await run_pause.pause("test")
    await run_pause.resume()
    with pytest.raises(RuntimeError):
        await run_pause.light_read(read())
    await run_pause.pause("test")
    assert run_pause.pause_state()["held"] == 0


# --- through run_legbot_pipeline ------------------------------------------------------------------------------------------


def _candidates(prefix, n):
    return [{"gov_id": f"{prefix} {i}", "bill_openstates_id": f"{prefix}-{i}", "live_url_fallback": ""} for i in range(n)]


def _settings():
    return SimpleNamespace(session_pipeline_concurrency=2, session_pipeline_check_concurrency=4,  # SYNC-209's check line, if merged
                           replica_freshness_check_enabled=False, policy_statement_stop_after_failures=3)


def _run(state, *, candidates=None):
    return run_legbot_pipeline(state, "2026", ["bill_summary"], False, None, include_concept_statements=False,
                               retry_failed=False, dry_run=True, bill_candidates=candidates)


@pytest.mark.asyncio
async def test_a_run_started_during_a_pause_reads_nothing_and_processes_nothing_until_the_resume(monkeypatch):
    listed, polled, processed = [], [], []

    async def lister(jurisdiction, session_code, **kwargs):
        listed.append(jurisdiction)
        return _candidates("FL", 4)

    async def polled_ids(jurisdiction, **kwargs):
        polled.append(jurisdiction)
        return set()

    async def bill(candidate, **kwargs):
        processed.append(candidate["gov_id"])
        return {"gov_id": candidate["gov_id"]}

    monkeypatch.setattr(spr, "list_polled_bill_ids", polled_ids)
    await run_pause.pause("test", "rebuild api-v3")
    with patch(f"{_RUNNER}.list_current_session_bill_candidates", new=lister), patch(f"{_RUNNER}._process_bill", new=bill), \
            patch(f"{_RUNNER}.get_settings", return_value=_settings()):
        run = asyncio.create_task(_run("fl"))
        await _settle()
        assert (listed, polled, processed) == ([], [], [])  # not one read, not one bill
        assert run_pause.pause_state()["state"] == "paused"
        await run_pause.resume()
        summary = await asyncio.wait_for(run, timeout=2)
    assert listed == ["fl"] and polled == ["fl"] and sorted(processed) == [f"FL {i}" for i in range(4)]
    assert summary["bills_processed"] == 4 and len(summary["results"]) == 4


@pytest.mark.asyncio
async def test_a_pause_that_comes_after_the_candidate_list_still_holds_the_polled_ids_read(monkeypatch):
    polled, processed = [], []

    async def lister(jurisdiction, session_code, **kwargs):
        await run_pause.pause("test")  # the pause lands while the list is being read
        return _candidates("FL", 2)

    async def polled_ids(jurisdiction, **kwargs):
        polled.append(jurisdiction)
        return set()

    async def bill(candidate, **kwargs):
        processed.append(candidate["gov_id"])
        return {}

    monkeypatch.setattr(spr, "list_polled_bill_ids", polled_ids)
    with patch(f"{_RUNNER}.list_current_session_bill_candidates", new=lister), patch(f"{_RUNNER}._process_bill", new=bill), \
            patch(f"{_RUNNER}.get_settings", return_value=_settings()):
        run = asyncio.create_task(_run("fl"))
        await _settle()
        assert polled == [] and processed == [] and run_pause.pause_state()["state"] == "paused"  # the second read waits too
        await run_pause.resume()
        await asyncio.wait_for(run, timeout=2)
    assert polled == ["fl"] and len(processed) == 2


@pytest.mark.asyncio
async def test_a_pause_in_the_middle_of_a_run_lets_the_running_bills_finish_and_starts_no_more():
    gates = {f"FL {i}": asyncio.Event() for i in range(8)}
    started = []

    async def bill(candidate, **kwargs):
        started.append(candidate["gov_id"])
        await gates[candidate["gov_id"]].wait()
        return {"gov_id": candidate["gov_id"], "bill_openstates_id": candidate["bill_openstates_id"]}

    with patch(f"{_RUNNER}._process_bill", new=bill), patch(f"{_RUNNER}.get_settings", return_value=_settings()), \
            patch(f"{_RUNNER}.list_polled_bill_ids", new=AsyncMock(return_value=set())):
        run = asyncio.create_task(_run("fl", candidates=_candidates("FL", 8)))
        await _settle()
        before = list(started)  # the bills in flight when the pause comes (2 on main; 4 once SYNC-209's check line is merged)
        assert 2 <= len(before) < 8
        await run_pause.pause("test")
        for name in before:
            gates[name].set()
        await _settle()
        assert started == before  # the running bills finished; not one more bill started
        assert not run.done() and run_pause.pause_state()["state"] == "paused"
        await run_pause.resume()
        for gate in gates.values():
            gate.set()
        summary = await asyncio.wait_for(run, timeout=2)
    assert sorted(started) == sorted(gates)
    assert summary["bills_processed"] == 8
    assert not [r for r in summary["results"] if r.get("error") or r.get("not_started")]  # waiting is not a failure


@pytest.mark.asyncio
async def test_a_staff_single_bill_run_is_not_held_by_a_pause():
    await run_pause.pause("test")
    with patch(f"{_RUNNER}._process_bill", new=AsyncMock(return_value={"gov_id": "HB 1"})) as bill, \
            patch(f"{_RUNNER}.get_settings", return_value=_settings()):
        result = await asyncio.wait_for(run_single_bill_full(
            bill_openstates_id="ocd-bill/1", jurisdiction_iso2="fl", session_code="2026", gov_id="HB 1",
            bill_source="https://example.org/hb1", artifact_types=["bill_summary"], include_org_research=False,
            include_concept_statements=False, retry_failed=False), timeout=1)
    bill.assert_awaited_once()
    assert result["gov_id"] == "HB 1"


@pytest.mark.asyncio
async def test_the_redo_runs_stale_list_read_waits_for_the_resume():
    from tests.test_sync_206_pinned_artifact_writes import RedoWorld, _page, _row

    with RedoWorld([_page([_row(1)])]) as world:
        await run_pause.pause("test")
        run = asyncio.create_task(redo.run_bill_artifact_redo(jurisdiction_iso2="va", artifact_type="bill_summary",
                                                              dry_run=True))
        await _settle()
        world.list.assert_not_awaited()
        await run_pause.resume()
        out = await asyncio.wait_for(run, timeout=2)
    assert out["listed"] == 1


# --- the progress watchdog and the heartbeat ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_no_progress_alert_does_not_fire_for_a_run_whose_bills_wait_at_a_paused_line():
    """AGENTS-271's alert looks at bills IN FLIGHT with no progress. A bill waiting for a place is not in flight (it is added
    to the register only when it has one), so a paused run is quiet, not stuck; a run with a bill truly in flight still alerts."""
    now = {"t": 1000.0}
    with patch.object(activity, "clock", lambda: now["t"]), patch(f"{_RUNNER}.post_alert", return_value=True) as alert:
        activity.start("run-1", "LegBot session pipeline", started_by="trigger", jurisdiction="FL", session="2026", total=3)
        await run_pause.pause("test")
        waiting = [asyncio.create_task(LegBotLine(1).acquire("run-1")) for _ in range(1)]  # a waiting bill: nothing registered
        now["t"] += 7200  # two hours of silence
        watcher = asyncio.create_task(spr._watch_no_progress("run-1", "fl", "2026", alert_after=60, interval=0.01))
        await asyncio.sleep(0.1)
        assert alert.call_count == 0
        activity.bill_started("run-1", "FL 1")  # a bill really in flight ...
        now["t"] += 7200  # ... and silent
        await asyncio.sleep(0.1)
        assert alert.call_count == 1  # the control: the watchdog is alive and does fire for a stuck bill
        watcher.cancel()
        for task in waiting:
            task.cancel()
        await asyncio.gather(watcher, *waiting, return_exceptions=True)


@pytest.mark.asyncio
async def test_a_run_waiting_at_a_paused_line_has_no_bill_in_flight_in_the_register():
    started = []

    async def bill(candidate, **kwargs):
        started.append(candidate["gov_id"])
        return {}

    await run_pause.pause("test")
    with patch(f"{_RUNNER}._process_bill", new=bill), patch(f"{_RUNNER}.get_settings", return_value=_settings()), \
            patch(f"{_RUNNER}.list_polled_bill_ids", new=AsyncMock(return_value=set())):
        run = asyncio.create_task(_run("fl", candidates=_candidates("FL", 3)))
        await _settle()
        entries = activity.running()
        assert len(entries) == 1 and entries[0]["current"] == [] and started == []
        await run_pause.resume()
        await asyncio.wait_for(run, timeout=2)


@pytest.mark.asyncio
async def test_the_run_records_heartbeat_keeps_going_while_its_bills_wait_for_a_resume():
    saved = []
    store = MagicMock()

    async def set_run(run_id, data):
        saved.append(dict(data))
    store.set_legbot_session_run = set_run

    async def pipeline(*args, **kwargs):
        await run_pause.light_read(asyncio.sleep(0))  # a run's first read waits while paused
        return {"success": True, "run_id": "x"}

    await run_pause.pause("test")
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store), \
            patch.object(stl, "SESSION_RUN_HEARTBEAT_SECONDS", 0.01), \
            patch.object(stl, "trigger_scraper_session_pipeline", new=pipeline):
        run = asyncio.create_task(stl.run_session_pipeline_in_background("r1", "FL", "2026F"))
        await asyncio.sleep(0.15)
        beats = [s for s in saved if s["status"] == "running"]
        assert len(beats) >= 4 and len({s["updated_at"] for s in beats}) >= 4  # still heartbeating, `updated_at` moving
        assert not run.done()
        await run_pause.resume()
        await asyncio.wait_for(run, timeout=2)
    assert saved[-1]["status"] == "completed"


# --- the switch kept in Redis -------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_pause_is_written_to_redis_and_a_resume_clears_it(redis):
    result = await run_pause.pause("ramon", "rebuild api-v3")
    assert result["saved"] is True
    record = json.loads(redis.store[run_pause.PAUSE_KEY])
    assert (record["paused_by"], record["reason"]) == ("ramon", "rebuild api-v3") and record["paused_at"]
    assert (await run_pause.resume())["cleared"] is True
    assert run_pause.PAUSE_KEY not in redis.store


@pytest.mark.asyncio
async def test_a_restart_keeps_the_pause_and_holds_the_runs_it_resumes(redis):
    first = await run_pause.pause("ramon", "rebuild api-v3")
    run_pause._reset_for_tests()  # the process restarted: memory is empty, Redis is not
    assert run_pause.is_paused() is False
    assert await run_pause.restore() is True
    state = run_pause.pause_state()
    assert (state["paused_by"], state["reason"], state["paused_at"]) == ("ramon", "rebuild api-v3", first["paused_at"])
    started = []

    async def read():
        started.append(1)

    waiting = asyncio.create_task(run_pause.light_read(read()))
    await _settle()
    assert started == []  # a run resumed after the restart (SYNC-211) waits behind the restored pause
    await run_pause.resume()
    await waiting


@pytest.mark.asyncio
async def test_a_record_that_cannot_be_read_is_treated_as_a_pause_and_resume_removes_it(redis):
    redis.store[run_pause.PAUSE_KEY] = "{not json"
    assert await run_pause.restore() is True
    assert run_pause.pause_state()["paused_by"] == "unknown (unreadable record)"
    await run_pause.resume()
    assert run_pause.PAUSE_KEY not in redis.store


@pytest.mark.asyncio
async def test_a_restore_never_overrides_a_pause_already_in_memory_and_never_invents_one(redis):
    assert await run_pause.restore() is False and run_pause.is_paused() is False  # nothing saved: running
    await run_pause.pause("ramon", "first")
    redis.store[run_pause.PAUSE_KEY] = json.dumps({"paused_by": "other", "paused_at": "2020-01-01T00:00:00+00:00", "reason": "x"})
    assert await run_pause.restore() is False
    assert run_pause.pause_state()["paused_by"] == "ramon"


@pytest.mark.asyncio
async def test_a_redis_that_cannot_save_still_pauses_and_says_so(redis):
    redis.down = True
    result = await run_pause.pause("ramon", "rebuild")
    assert result["saved"] is False and run_pause.is_paused() is True  # a pause that refuses to start is worse
    line = LegBotLine(1)
    waiter = asyncio.create_task(line.acquire("run"))
    await _settle()
    assert not waiter.done()  # and it holds
    resumed = await run_pause.resume()
    assert resumed["was_paused"] is True and resumed["cleared"] is False  # the caller is told the key may remain
    await asyncio.wait_for(waiter, timeout=1)


@pytest.mark.asyncio
async def test_a_redis_that_cannot_be_read_at_start_up_leaves_runs_unpaused_and_does_not_raise(redis):
    redis.down = True
    assert await run_pause.restore() is False and run_pause.is_paused() is False


@pytest.mark.asyncio
async def test_redis_arriving_late_restores_the_pause_before_the_old_runs_are_cleaned_up(monkeypatch):
    store = RedisStore()
    monkeypatch.setattr(rs_module, "_redis_store", store)
    fake = _FakeRedisWithScan()
    fake.store[run_pause.PAUSE_KEY] = json.dumps({"paused_by": "ramon", "paused_at": datetime.now(UTC).isoformat(),
                                                  "reason": "rebuild api-v3"})
    _connect_after(store, failures=1, client=fake)
    await reconnect_until_available(interval=0, alert_after=10_000)
    assert run_pause.is_paused() is True and run_pause.pause_state()["reason"] == "rebuild api-v3"


@pytest.mark.asyncio
async def test_a_repeated_pause_saves_again_and_never_claims_saved_on_the_strength_of_an_earlier_try(redis):
    redis.down = True
    first = await run_pause.pause("ramon", "rebuild")
    again = await run_pause.pause("ramon", "rebuild")
    assert first["saved"] is False and again["saved"] is False and again["already_paused"] is True  # still not saved: said so
    assert run_pause.PAUSE_KEY not in redis.store
    redis.down = False
    healed = await run_pause.pause("ramon", "rebuild")
    assert healed["saved"] is True and healed["already_paused"] is True
    assert json.loads(redis.store[run_pause.PAUSE_KEY])["paused_at"] == first["paused_at"]  # the same pause, now kept


@pytest.mark.asyncio
async def test_a_repeated_resume_clears_the_key_an_earlier_failed_clear_left_behind(redis):
    await run_pause.pause("ramon", "rebuild")
    redis.down = True
    first = await run_pause.resume()
    assert first["was_paused"] is True and first["cleared"] is False and run_pause.PAUSE_KEY in redis.store
    still_down = await run_pause.resume()
    assert still_down["was_paused"] is False and still_down["cleared"] is False  # nothing paused here, key still there: said so
    redis.down = False
    healed = await run_pause.resume()
    assert healed["was_paused"] is False and healed["cleared"] is True and run_pause.PAUSE_KEY not in redis.store
    run_pause._reset_for_tests()
    assert await run_pause.restore() is False  # a restart no longer pauses again


class _SlowSetRedis(_Redis):
    """A Redis whose SET is slow and whose DELETE is not: the order the two writes LAND in is the reverse of the order they
    were asked for, unless pause and resume are taken one at a time."""

    async def set(self, key, value, **kwargs):
        await asyncio.sleep(0.05)
        return await super().set(key, value, **kwargs)


@pytest.mark.asyncio
@pytest.mark.parametrize("order", ["pause_then_resume", "resume_then_pause"])
async def test_overlapping_pause_and_resume_leave_memory_and_redis_agreeing(monkeypatch, order):
    fake = _SlowSetRedis()
    monkeypatch.setattr(run_pause, "_client", lambda: fake)
    calls = [run_pause.pause("ramon", "x"), run_pause.resume()]
    tasks = []
    for call in (calls if order == "pause_then_resume" else reversed(calls)):
        tasks.append(asyncio.create_task(call))
        await asyncio.sleep(0)  # each one is asked for before the next
    await asyncio.gather(*tasks)
    assert (run_pause.PAUSE_KEY in fake.store) == run_pause.is_paused()  # never running with a key, never paused without one
    assert run_pause.is_paused() is (order == "resume_then_pause")  # and the last one asked for wins


@pytest.mark.asyncio
async def test_a_saved_record_with_an_invalid_time_restores_as_a_pause_by_unknown(redis):
    redis.store[run_pause.PAUSE_KEY] = json.dumps({"paused_by": "ramon", "paused_at": "last tuesday", "reason": "x"})
    assert await run_pause.restore() is True
    state = run_pause.pause_state()
    assert state["paused_by"] == "unknown (unreadable record)"
    datetime.fromisoformat(state["paused_at"])  # a time the alert and the status can read


@pytest.mark.asyncio
async def test_a_saved_record_with_a_time_that_has_no_zone_is_read_as_utc_and_still_alerts(redis):
    old = (datetime.now(UTC) - timedelta(hours=5)).replace(tzinfo=None).isoformat()
    redis.store[run_pause.PAUSE_KEY] = json.dumps({"paused_by": "ramon", "paused_at": old, "reason": "rebuild"})
    assert await run_pause.restore() is True
    assert run_pause.pause_state()["paused_by"] == "ramon" and datetime.fromisoformat(run_pause.pause_state()["paused_at"]).tzinfo
    settings, alert = _alert_world(60)
    with settings, alert as post:
        await run_pause.alert_if_stale()
    assert post.call_count == 1  # the age could be worked out, so the alert was not silently dropped


@pytest.fixture
def resume_world(monkeypatch):
    """What SYNC-211's start-up scan sees: a real RedisStore over a fake client, resuming on, the manifest stood in."""
    store = RedisStore()
    fake = _Fake()
    store._client = fake
    monkeypatch.setattr(rs_module, "_redis_store", store)
    monkeypatch.setattr(stl, "get_settings", lambda: SimpleNamespace(
        legbot_scrape_completion_trigger_enabled=True, legbot_session_resume_max=2,
        legbot_session_resume_planned_pause_minutes=15, legbot_session_resume_progress_bills=25,
        legbot_scrape_completion_trigger_lock_ttl_seconds=600, legbot_scrape_completion_trigger_lock_renewal_seconds=120,
        run_pause_alert_after_seconds=7200))
    monkeypatch.setattr("ddp_sync.config.get_settings", stl.get_settings)
    return fake


@pytest.mark.asyncio
@pytest.mark.usefixtures("legbot_stand_in_manifest")
async def test_a_run_ddp_sync_starts_again_at_start_up_stays_held_while_the_pause_is_set(resume_world):
    """SYNC-211 brings a run back at start-up; with the pause restored first (as `app.lifespan` does), it is back but held: its
    first read waits, its record keeps saying running, and a resume lets it carry on."""
    resume_world.store[run_pause.PAUSE_KEY] = json.dumps({"paused_by": "ramon", "paused_at": datetime.now(UTC).isoformat(),
                                                          "reason": "rebuild api-v3"})
    _put(resume_world, _resumable_run("legbot-session-held"))
    trace: list[str] = []

    async def pipeline(*args, **kwargs):
        await run_pause.light_read(asyncio.sleep(0))  # the run's first read: held while paused
        trace.append("read")
        return {"success": True, "run_id": "x"}

    # the start-up order of app.lifespan: restore the pause, then the SYNC-211 scan that starts the runs again
    assert await run_pause.restore() is True
    with patch.object(stl, "trigger_scraper_session_pipeline", new=pipeline), patch.object(stl, "SESSION_RUN_HEARTBEAT_SECONDS", 0.01):
        counts = await stl.stop_previous_process_session_runs()
        assert counts["resumed"] == 1
        await asyncio.sleep(0.1)
        assert trace == []  # the resumed run is held
        record = json.loads(resume_world.store[f"{PREFIX}legbot-session-held"])
        assert record["status"] == "running" and record["resume_count"] == 1  # still alive, heartbeating, not failed
        assert run_pause.pause_state()["state"] == "paused"
        await run_pause.resume()
        await asyncio.gather(*list(stl._RESUMED_RUN_TASKS))
    assert trace == ["read"]
    assert json.loads(resume_world.store[f"{PREFIX}legbot-session-held"])["status"] == "completed"


def test_start_up_restores_the_pause_before_anything_can_run():
    source = inspect.getsource(app_module.lifespan)
    assert source.index("await run_pause.restore()") < source.index("await clear_state_locks()")
    assert source.index("await run_pause.restore()") < source.index("await stop_previous_process_session_runs()")  # SYNC-211's scan
    assert source.index("await run_pause.restore()") < source.index("scheduler.start()")
    late = inspect.getsource(reconnect_until_available)
    assert late.index("await run_pause.restore()") < late.index("await clear_state_locks()")
    assert late.index("await run_pause.restore()") < late.index("await stop_previous_process_session_runs()")


# --- the long-pause alert ------------------------------------------------------------------------------------------------


def test_the_alert_age_setting_defaults_to_two_hours_and_reads_the_environment(monkeypatch):
    from ddp_sync.config import SyncSettings, _load_from_env

    assert SyncSettings().run_pause_alert_after_seconds == 7200
    monkeypatch.delenv("RUN_PAUSE_ALERT_AFTER_SECONDS", raising=False)
    assert _load_from_env()["run_pause_alert_after_seconds"] == 7200
    monkeypatch.setenv("RUN_PAUSE_ALERT_AFTER_SECONDS", "600")
    assert _load_from_env()["run_pause_alert_after_seconds"] == 600



def _alert_world(limit):
    return (patch("ddp_sync.config.get_settings", return_value=SimpleNamespace(run_pause_alert_after_seconds=limit)),
            patch("ddp_sync.slack_alerts.post_alert", return_value=True))


async def _pause_aged(seconds):
    await run_pause.pause("ramon", "rebuild api-v3")
    run_pause._state["paused_at"] = (datetime.now(UTC) - timedelta(seconds=seconds)).isoformat()


@pytest.mark.asyncio
async def test_a_pause_older_than_the_limit_alerts_once_and_not_before():
    settings, alert = _alert_world(7200)
    with settings, alert as post:
        await run_pause.alert_if_stale()  # running: nothing
        await _pause_aged(60)
        await run_pause.alert_if_stale()
        assert post.call_count == 0  # too young
        await _pause_aged_reset(7300)
        await run_pause.alert_if_stale()
        await run_pause.alert_if_stale()
        await run_pause.alert_if_stale()
        assert post.call_count == 1  # once, however many heartbeats follow
        text = post.call_args.args[0]
        assert "paused for 2 h" in text and "ramon" in text and "rebuild api-v3" in text
        assert post.call_args.kwargs["source"] == "legbot.run_paused"
        await run_pause.resume()
        await _pause_aged(7300)  # a new pause is a new alert
        await run_pause.alert_if_stale()
        assert post.call_count == 2


async def _pause_aged_reset(seconds):
    run_pause._state["paused_at"] = (datetime.now(UTC) - timedelta(seconds=seconds)).isoformat()


@pytest.mark.asyncio
async def test_the_alert_is_tried_again_when_the_send_failed_and_is_off_at_zero():
    settings, alert = _alert_world(60)
    with settings, alert as post:
        post.return_value = False
        await _pause_aged(3600)
        await run_pause.alert_if_stale()
        await run_pause.alert_if_stale()
        assert post.call_count == 2  # not marked as sent: tried at the next beat
        post.return_value = True
        await run_pause.alert_if_stale()
        await run_pause.alert_if_stale()
        assert post.call_count == 3
    settings, alert = _alert_world(0)
    run_pause._alerted = False
    with settings, alert as post:
        await run_pause.alert_if_stale()
        assert post.call_count == 0


@pytest.mark.asyncio
async def test_the_alert_never_raises_into_the_run():
    with patch("ddp_sync.config.get_settings", side_effect=RuntimeError("settings broke")):
        await _pause_aged(10_000)
        await run_pause.alert_if_stale()  # swallowed


@pytest.mark.asyncio
async def test_the_background_runs_heartbeat_sends_the_alert():
    settings, alert = _alert_world(60)
    store = MagicMock()
    store.set_legbot_session_run = AsyncMock()

    async def slow(*args, **kwargs):
        await asyncio.sleep(0.1)
        return {"success": True}

    with settings, alert as post, patch("ddp_sync.services.redis_store.get_redis_store", return_value=store), \
            patch.object(stl, "SESSION_RUN_HEARTBEAT_SECONDS", 0.01), patch.object(stl, "trigger_scraper_session_pipeline", new=slow):
        await _pause_aged(3600)
        await stl.run_session_pipeline_in_background("r1", "FL", "2026F")
    assert post.call_count == 1


# --- `ddp-sync status`, the route and the command ---------------------------------------------------------------------


def test_status_says_not_paused_when_nothing_is_paused():
    """SYNC-269: an explicit line, and no pause detail or "Safe to rebuild" claim."""
    text = status_report.format_text({"running": [], "locks": [], "recent": [], "scheduled": {"status": "running", "jobs": []},
                                      "pause": {"state": "running"}})
    assert text.splitlines()[0] == "LegBot runs: not paused"
    assert "PAUS" not in text and "Safe to rebuild" not in text


def test_status_pause_line_survives_a_record_with_missing_fields():
    """SYNC-269: a pause whose record lacks who / when / why prints "unknown" and "?", never "None"."""
    base = {"running": [], "locks": [], "recent": [], "scheduled": {"status": "running", "jobs": []}}
    text = status_report.format_text({**base, "pause": {"state": "paused", "held": 0, "waiting": 0}})
    assert "LegBot runs: PAUSED since ? (?) by unknown" in text and "None" not in text
    text = status_report.format_text({**base, "pause": {"state": "paused", "held": 0, "waiting": 0, "paused_by": "unknown",
                                                         "paused_at": "2026-12-14T21:03:00+00:00"}})
    assert "since 12-14 21:03 UTC" in text and "reason" not in text


def test_status_shows_pausing_as_not_yet_safe_and_paused_as_safe_with_who_and_why():
    base = {"running": [], "locks": [], "recent": [], "scheduled": {"status": "running", "jobs": []}}
    stamp = (datetime.now(UTC) - timedelta(minutes=5)).isoformat()
    pausing = status_report.format_text({**base, "pause": {"state": "pausing", "held": 2, "waiting": 7, "paused_by": "ramon",
                                                            "reason": "rebuild api-v3", "paused_at": stamp}})
    assert "PAUSING" in pausing and "2 bill(s) still running" in pausing and "7 waiting" in pausing
    assert "by ramon, reason: rebuild api-v3" in pausing and "Safe to rebuild api-v3 or the broker: NOT YET" in pausing
    paused = status_report.format_text({**base, "pause": {"state": "paused", "held": 0, "waiting": 7, "paused_by": "ramon",
                                                           "reason": "", "paused_at": stamp}})
    assert "PAUSED" in paused and "Safe to rebuild api-v3 or the broker: yes" in paused
    assert "staff single-bill run" in paused  # what a pause does not hold is said in the status itself


@pytest.mark.asyncio
async def test_collect_carries_the_pause(monkeypatch):
    monkeypatch.setattr(status_report, "_client", lambda: None)
    await run_pause.pause("ramon", "rebuild")
    data = await status_report.collect()
    assert data["pause"]["state"] == "paused" and data["pause"]["paused_by"] == "ramon"


@pytest.mark.asyncio
async def test_status_data_and_text_for_running_then_pausing_and_reading_never_changes_it(monkeypatch):
    """SYNC-269: `status --json` carries the pause for every state, the text says it, and reading changes nothing."""
    monkeypatch.setattr(status_report, "_client", lambda: None)
    data = await status_report.collect()
    assert data["pause"] == {"state": "running"} and status_report.format_text(data).startswith("LegBot runs: not paused")
    assert run_pause.is_paused() is False  # reading did not pause
    line = LegBotLine(1)
    bills = _Bills(line)
    first = bills.queue("run", "A")  # holds the only place
    await _settle()
    await run_pause.pause("ramon", "rebuild api-v3")
    second = bills.queue("run", "B")  # queued behind the pause
    await _settle()
    data = await status_report.collect()
    assert data["pause"]["state"] == "pausing" and data["pause"]["held"] == 1 and data["pause"]["waiting"] == 1
    before = dict(run_pause._state)
    text = status_report.format_text(data)
    assert "LegBot runs: PAUSING since" in text and "by ramon, reason: rebuild api-v3" in text and "1 waiting" in text
    assert run_pause._state == before and run_pause.is_paused() is True  # reading did not change it
    await run_pause.resume()
    await _settle()
    await bills.finish_all([first, second])


def _client_app(monkeypatch):
    app = FastAPI()
    app.include_router(health_router, prefix="/ddp-sync/v1")
    monkeypatch.setattr("ddp_sync.api.auth.get_settings", lambda: SimpleNamespace(api_key="right-key"))
    return TestClient(app), {"Authorization": "Bearer right-key"}


def test_the_pause_and_resume_routes_need_the_api_key_and_work(monkeypatch, redis):
    client, headers = _client_app(monkeypatch)
    assert client.post("/ddp-sync/v1/pause").status_code == 401
    assert client.post("/ddp-sync/v1/resume", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert run_pause.is_paused() is False
    paused = client.post("/ddp-sync/v1/pause", headers=headers, json={"by": "ramon", "reason": "rebuild\napi-v3\x07"})
    assert paused.status_code == 200 and paused.json()["state"] == "paused"
    assert paused.json()["reason"] == "rebuild api-v3" and paused.json()["saved"] is True  # no control characters kept
    assert run_pause.is_paused() is True
    assert client.post("/ddp-sync/v1/pause", headers=headers).json()["already_paused"] is True  # no body: allowed
    resumed = client.post("/ddp-sync/v1/resume", headers=headers)
    assert resumed.status_code == 200 and resumed.json()["was_paused"] is True and run_pause.is_paused() is False


class _Response:
    def __init__(self, body):
        self._body = json.dumps(body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body


def test_the_command_posts_the_reason_with_the_key_and_prints_the_state(monkeypatch, capsys):
    seen = {}

    def fake_urlopen(request, timeout=None):
        seen["url"], seen["method"] = request.full_url, request.get_method()
        seen["body"], seen["auth"] = json.loads(request.data), request.get_header("Authorization")
        return _Response({"state": "pausing", "held": 2, "saved": True, "already_paused": False})

    monkeypatch.setattr(cli, "_api_key", lambda: "the-key")
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("USER", "ramon")
    assert cli.main(["pause", "--reason", "rebuild api-v3", "--url", "http://sync:8001"]) == 0
    assert seen == {"url": "http://sync:8001/ddp-sync/v1/pause", "method": "POST",
                    "body": {"by": "ramon", "reason": "rebuild api-v3"}, "auth": "Bearer the-key"}
    assert "Pausing: 2 bill(s) still running" in capsys.readouterr().out


def test_the_command_warns_when_the_pause_was_not_saved_or_the_resume_was_not_cleared():
    assert "WARNING" in cli.describe_pause_answer("pause", {"state": "paused", "saved": False})
    assert "safe to rebuild" in cli.describe_pause_answer("pause", {"state": "paused", "saved": True})
    assert cli.describe_pause_answer("pause", {"state": "paused", "already_paused": True}).startswith("Already paused.")
    assert "WARNING" in cli.describe_pause_answer("resume", {"was_paused": True, "cleared": False})
    assert "WARNING" in cli.describe_pause_answer("resume", {"was_paused": False, "cleared": False})  # a stale key may remain
    assert cli.describe_pause_answer("resume", {"was_paused": False, "cleared": True}) == "Nothing was paused."


def test_the_command_says_so_when_ddp_sync_is_not_answering(monkeypatch, capsys):
    def refuse(request, timeout=None):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(cli, "_api_key", lambda: "k")
    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    assert cli.main(["resume"]) == 1
    assert "not answering" in capsys.readouterr().err
