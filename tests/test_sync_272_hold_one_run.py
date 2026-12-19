"""SYNC-272: `ddp-sync pause --run <id>` holds ONE LegBot session run (no new bill; bills in flight finish; other runs go on) and
`resume --run <id>` lets it go on. The lines here are real `LegBotLine` objects, as in SYNC-212's tests."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync import cli, status_report
from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.health import router as health_router
from ddp_sync.pipelines import scraper_triggered_legbot as stl
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.pipelines.session_pipeline_runner import LegBotLine
from ddp_sync.services import activity, run_pause
from ddp_sync.services import redis_store as rs_module
from ddp_sync.services.redis_store import RedisStore
from tests.test_sync_179_restart_stops_session_runs import _Fake
from tests.test_sync_211_resume_session_runs import _put, _run, _status_data
from tests.test_sync_212_pause_legbot_runs import _Bills, _settle

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")


class _HashFake(_Fake):
    """SYNC-179's fake plus the three hash calls the holds make."""

    def __init__(self):
        super().__init__()
        self.hashes: dict[str, dict[str, str]] = {}

    async def hset(self, key, field, value):
        self.hashes.setdefault(key, {})[field] = value

    async def hdel(self, key, *fields):
        for f in fields:
            self.hashes.get(key, {}).pop(f, None)

    async def hgetall(self, key):
        return dict(self.hashes.get(key, {}))


@pytest.fixture(autouse=True)
def _fresh():
    run_pause._reset_for_tests()
    spr._legbot_line = None
    spr._check_line = None
    activity._reset_for_tests()
    stl._ACTIVE_RUNS.clear()
    stl._CANCEL_REQUESTS.clear()
    yield
    run_pause._reset_for_tests()
    stl._ACTIVE_RUNS.clear()
    stl._CANCEL_REQUESTS.clear()


@pytest.fixture
def redis(monkeypatch):
    store = RedisStore()
    fake = _HashFake()
    store._client = fake
    monkeypatch.setattr(rs_module, "_redis_store", store)
    return fake


# --- the line ---------------------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_held_runs_bill_gets_no_place_and_another_runs_bill_does(redis):
    line = LegBotLine(2)
    bills = _Bills(line)
    await run_pause.hold_run("run-a", "ramon", "check")
    tasks = [bills.queue("run-a", "a1"), bills.queue("run-b", "b1"), bills.queue("run-a", "a2"), bills.queue("run-b", "b2")]
    await _settle()
    assert sorted(bills.started) == ["b1", "b2"]  # both places went to run B; run A's bills wait although A came first
    await bills.finish("b1")
    assert "a1" not in bills.started  # the freed place idles rather than start the held run's bill
    await run_pause.release_run("run-a")
    await _settle()
    assert bills.started[2:] == ["a1"]  # normal turn, run A's own order
    await bills.finish("b2")
    assert bills.started[2:] == ["a1", "a2"]
    await bills.finish_all(tasks)


@pytest.mark.asyncio
async def test_a_freed_place_goes_to_the_other_run_not_the_held_one(redis):
    line = LegBotLine(1)
    bills = _Bills(line)
    first = bills.queue("run-b", "b1")
    await _settle()
    await run_pause.hold_run("run-a", "ramon")
    tasks = [first, bills.queue("run-a", "a1"), bills.queue("run-b", "b2")]
    await _settle()
    await bills.finish("b1")
    assert bills.started == ["b1", "b2"]  # a1 queued first but its run is held
    await bills.finish("b2")
    assert "a1" not in bills.started
    await run_pause.release_run("run-a")
    await _settle()
    assert bills.started == ["b1", "b2", "a1"]
    await bills.finish_all(tasks)


@pytest.mark.asyncio
async def test_the_bill_in_flight_finishes_and_is_not_cancelled(redis):
    line = LegBotLine(1)
    bills = _Bills(line)
    task = bills.queue("run-a", "a1")
    await _settle()
    await run_pause.hold_run("run-a", "ramon")
    await bills.finish("a1")
    await task
    assert bills.started == ["a1"] and line.held() == 0


@pytest.mark.asyncio
async def test_the_global_resume_leaves_the_hold_and_the_global_pause_still_stops_an_unheld_run(redis):
    line = LegBotLine(1)
    bills = _Bills(line)
    await run_pause.hold_run("run-a", "ramon")
    await run_pause.pause("ramon")
    tasks = [bills.queue("run-a", "a1"), bills.queue("run-b", "b1")]
    await _settle()
    assert bills.started == []  # the pause stops an unheld run too
    await run_pause.resume()
    await _settle()
    assert bills.started == ["b1"]  # a1 stays held after the global resume
    assert run_pause.is_run_held("run-a")
    await bills.finish("b1")
    await run_pause.release_run("run-a")
    await _settle()
    assert bills.started == ["b1", "a1"]
    await bills.finish_all(tasks)


@pytest.mark.asyncio
async def test_a_release_during_the_global_pause_grants_nothing_until_the_resume(redis):
    line = LegBotLine(1)
    bills = _Bills(line)
    await run_pause.hold_run("run-a", "ramon")
    await run_pause.pause("ramon")
    tasks = [bills.queue("run-a", "a1")]
    await run_pause.release_run("run-a")
    await _settle()
    assert bills.started == []
    await run_pause.resume()
    await _settle()
    assert bills.started == ["a1"]
    await bills.finish_all(tasks)


@pytest.mark.asyncio
async def test_a_repeat_hold_and_a_release_of_nothing_change_nothing(redis):
    first = await run_pause.hold_run("run-a", "ramon", "why")
    again = await run_pause.hold_run("run-a", "someone else", "other")
    assert first["already_held"] is False and again["already_held"] is True
    assert again["held_by"] == "ramon" and again["saved"] is True
    assert json.loads(redis.hashes[run_pause.HOLDS_KEY]["run-a"])["held_by"] == "ramon"  # the stored record is the first one
    assert json.loads(redis.hashes[run_pause.HOLDS_KEY]["run-a"])["reason"] == "why"
    assert (await run_pause.release_run("run-zzz"))["was_held"] is False


# --- the restart ------------------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_hold_is_kept_in_redis_and_read_back_at_start_up(redis):
    await run_pause.hold_run("run-a", "ramon", "why")
    saved = json.loads(redis.hashes[run_pause.HOLDS_KEY]["run-a"])
    assert saved["held_by"] == "ramon" and saved["reason"] == "why"
    run_pause._held_runs.clear()  # the process restarted
    await run_pause.restore()
    assert run_pause.pause_state()["held_runs"]["run-a"]["reason"] == "why"
    redis.hashes[run_pause.HOLDS_KEY]["run-bad"] = "not json"
    await run_pause.restore()
    assert "unknown" in run_pause._held_runs["run-bad"]["held_by"]  # unreadable: still a hold


@pytest.mark.asyncio
async def test_a_hold_still_takes_effect_when_redis_cannot_save_it(redis, monkeypatch):
    monkeypatch.setattr(run_pause, "_client", lambda: None)
    answer = await run_pause.hold_run("run-a", "ramon")
    assert answer["saved"] is False and run_pause.is_run_held("run-a")


@pytest.mark.asyncio
async def test_a_run_lost_at_a_restart_drops_its_hold(redis):
    _put(redis, _run("legbot-session-a", status="running"))
    await run_pause.hold_run("legbot-session-a", "ramon")
    with patch.object(stl, "get_settings", return_value=type("S", (), {"legbot_session_resume_max": 0, "legbot_session_resume_planned_pause_minutes": 15, "legbot_session_resume_progress_bills": 25})()):
        await stl.stop_previous_process_session_runs()
    assert not run_pause.is_run_held("legbot-session-a")
    assert "legbot-session-a" not in redis.hashes.get(run_pause.HOLDS_KEY, {})


# --- hold_session_run, the routes, status, the command ------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_kill_drops_the_hold(redis):
    _put(redis, _run("legbot-session-a", status="queued"))
    await run_pause.hold_run("legbot-session-a", "ramon")
    assert (await stl.cancel_session_run("legbot-session-a", "ramon"))["result"] == "cancelled"
    assert not run_pause.is_run_held("legbot-session-a")
    assert redis.hashes[run_pause.HOLDS_KEY] == {}


@pytest.mark.asyncio
async def test_a_run_that_ends_between_the_check_and_the_hold_keeps_no_hold(redis):
    _put(redis, _run("legbot-session-a", status="running"))
    store = rs_module.get_redis_store()
    real = store.get_legbot_session_run
    calls = []

    async def ends_after_the_first_read(run_id):
        calls.append(run_id)
        record = await real(run_id)
        if len(calls) == 2:  # the re-read after the hold: the run has finished meanwhile
            record = {**record, "status": "completed"}
        return record

    with patch.object(store, "get_legbot_session_run", ends_after_the_first_read):
        answer = await stl.hold_session_run("legbot-session-a", "ramon")
    assert answer["result"] == "already_finished"
    assert not run_pause.is_run_held("legbot-session-a")
    assert redis.hashes[run_pause.HOLDS_KEY] == {}


@pytest.mark.asyncio
async def test_a_finished_run_drops_its_hold_after_its_final_record(redis):
    _put(redis, _run("legbot-session-a", status="queued"))
    await run_pause.hold_run("legbot-session-a", "ramon")

    async def pipeline(*a, **k):
        return {"success": True}

    record = _run("legbot-session-a", status="queued")
    with patch.object(spr, "run_legbot_pipeline", new=pipeline), \
         patch.object(stl, "trigger_scraper_session_pipeline", new=pipeline):
        await stl.run_session_pipeline_in_background("legbot-session-a", "US", "119", record=record)
    assert _saved_status(redis, "legbot-session-a") == "completed"
    assert not run_pause.is_run_held("legbot-session-a")


def _saved_status(redis, run_id):
    return json.loads(redis.store[f"{RedisStore.LEGBOT_SESSION_RUN_PREFIX}{run_id}"])["status"]


def _client():
    app = FastAPI()
    app.include_router(health_router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    return TestClient(app)


def test_the_routes_hold_release_and_answer_404_and_409(redis):
    _put(redis, _run("legbot-session-a", status="running"))
    _put(redis, {**_run("legbot-session-done", status="failed"), "finished_at": "2026-12-14T10:00:00+00:00"})
    client = _client()
    held = client.post("/session-runs/legbot-session-a/hold", json={"by": "ramon\nx", "reason": "look"})
    assert held.status_code == 200 and held.json()["result"] == "held" and held.json()["held_by"] == "ramon x"
    assert client.post("/session-runs/legbot-session-a/hold").json()["already_held"] is True
    released = client.post("/session-runs/legbot-session-a/release")
    assert released.json()["result"] == "released" and released.json()["was_held"] is True
    assert client.post("/session-runs/legbot-session-a/release").json()["was_held"] is False
    for verb in ("hold", "release"):
        assert client.post(f"/session-runs/legbot-session-nope/{verb}").status_code == 404
        assert client.post(f"/session-runs/legbot-session-done/{verb}").status_code == 409
    assert not run_pause.is_run_held("legbot-session-done")


@pytest.mark.asyncio
async def test_status_shows_who_since_when_and_why_on_the_run(redis):
    record = _run("legbot-session-a", status="running")
    await run_pause.hold_run("legbot-session-a", "ramon", "check the bills")
    data = _status_data([record])
    data["pause"] = run_pause.pause_state()
    text = status_report.format_text(data)
    assert "HELD by ramon since" in text and "check the bills" in text
    assert "LegBot runs: not paused" in text  # the global line is untouched


def _urlopen_recorder(answer, seen):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps(answer).encode()

    def fake(request, timeout=None):
        seen.append((request.full_url, json.loads(request.data)))
        return Response()

    return fake


def test_the_command_takes_run_for_pause_and_resume_and_stays_global_without_it(capsys):
    seen = []
    with patch.object(cli.urllib.request, "urlopen", _urlopen_recorder({"run_id": "r1", "saved": True}, seen)), \
         patch.object(cli, "_api_key", return_value="k"):
        assert cli.main(["pause", "--run", "r1", "--reason", "look", "--url", "http://sync.test"]) == 0
        assert seen[-1][0] == "http://sync.test/ddp-sync/v1/session-runs/r1/hold" and seen[-1][1]["reason"] == "look"
        assert "r1 is held" in capsys.readouterr().out
        assert cli.main(["resume", "--run", "r1", "--url", "http://sync.test"]) == 0
        assert seen[-1][0].endswith("/session-runs/r1/release")
        assert cli.main(["pause", "--url", "http://sync.test"]) == 0
        assert seen[-1][0] == "http://sync.test/ddp-sync/v1/pause"
        assert cli.main(["resume", "--url", "http://sync.test"]) == 0
        assert seen[-1][0] == "http://sync.test/ddp-sync/v1/resume"
