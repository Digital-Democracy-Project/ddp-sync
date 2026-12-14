"""SYNC-268: `ddp-sync kill <run_id>` ends ONE background LegBot session run, waiting or running, with the pause on or off.
The run stops (its bills in flight with it, no new one starts), its record becomes `cancelled` with who and why, its session
lock is freed, bills already finished keep what they stored, no other run is touched or resumed, and a restart does not start
it again. The pipeline is stood in by a coroutine that waits where the real one waits (`light_read`, a `LegBotLine` place)."""

from __future__ import annotations

import asyncio
import json
import urllib.error
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync import cli, status_report
from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.health import router as health_router
from ddp_sync.config import SyncSettings
from ddp_sync.pipelines import scraper_triggered_legbot as stl
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.services import activity, run_pause
from ddp_sync.services import redis_store as rs_module
from ddp_sync.services.redis_store import RedisStore
from tests.test_sync_179_restart_stops_session_runs import _Fake
from tests.test_sync_211_resume_session_runs import _put, _run, _saved, _status_data

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")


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
    fake = _Fake()
    store._client = fake
    monkeypatch.setattr(rs_module, "_redis_store", store)
    monkeypatch.setattr(stl, "get_settings", lambda: SyncSettings(legbot_scrape_completion_trigger_enabled=True))
    return fake


async def _start(redis, run_id, iso2, session, pipeline):
    """Start a background run through the real wrapper (lock, record, heartbeat) with `pipeline` standing in for the bills."""
    record = _run(run_id, iso2, session, status="queued")
    _put(redis, record)
    with patch.object(spr, "run_legbot_pipeline", new=pipeline):
        task = asyncio.create_task(stl.run_session_pipeline_in_background(run_id, iso2, session, record=record,
                                                                          require_trigger_enabled=False, artifact_types=[],
                                                                          include_org_research=False, limit=None,
                                                                          include_concept_statements=False))
        for _ in range(200):
            await asyncio.sleep(0)
            if stl._ACTIVE_RUNS.get(run_id) and stl._lock_key(iso2, session) in redis.store:
                await asyncio.sleep(0.01)
                break
    return task


async def _waits_in_light_read(*args, **kwargs):
    await run_pause.light_read(asyncio.sleep(0))
    raise AssertionError("a killed run must not get past the read")


@pytest.mark.asyncio
async def test_a_waiting_run_under_the_pause_is_cancelled_without_resuming_anything(redis):
    await run_pause.pause("t", "rebuild")
    task = await _start(redis, "legbot-session-a", "FL", "2026", _waits_in_light_read)
    other = asyncio.create_task(run_pause.light_read(asyncio.sleep(0)))  # another run, also waiting at the pause
    await asyncio.sleep(0.01)
    assert len(run_pause._waiters) == 2 and stl._lock_key("FL", "2026") in redis.store

    answer = await stl.cancel_session_run("legbot-session-a", "ramon", "started by mistake")
    await task

    assert answer["result"] == "cancelled"
    record = _saved(redis, "legbot-session-a")
    assert record["status"] == "cancelled" and record["finished_at"] and record["cancelled_by"] == "ramon"
    assert record["cancel_reason"] == "started by mistake" and "started by mistake" in record["error"]
    assert stl._lock_key("FL", "2026") not in redis.store  # the session lock is free
    assert run_pause.is_paused() and len(run_pause._waiters) == 1  # the pause is still on; the other run still waits
    assert not other.done()
    assert "legbot-session-a" not in stl._ACTIVE_RUNS and not stl._CANCEL_REQUESTS
    other.cancel()


@pytest.mark.asyncio
async def test_a_bill_waiting_for_a_place_under_the_pause_never_starts(redis):
    await run_pause.pause("t", "")
    line = spr.LegBotLine(1)
    started = []

    async def bills(*args, **kwargs):
        async def one(n):
            await line.acquire("pipeline-run")
            started.append(n)

        await asyncio.gather(*(one(n) for n in range(3)))

    task = await _start(redis, "legbot-session-a", "FL", "2026", bills)
    assert line.waiting() == 3
    await stl.cancel_session_run("legbot-session-a", "ramon")
    await task
    await run_pause.resume()  # a later resume hands the place to nobody: the cancelled bills are gone
    assert started == [] and line.held() == 0
    assert _saved(redis, "legbot-session-a")["status"] == "cancelled"


@pytest.mark.asyncio
async def test_a_running_run_stops_at_once_and_bills_already_finished_keep_their_results(redis):
    finished, gate = [], asyncio.Event()

    async def bills(*args, **kwargs):
        finished.append("HB 1")  # a bill that finished (and stored its result) before the kill
        await gate.wait()  # the next bill is in flight
        finished.append("HB 2")

    task = await _start(redis, "legbot-session-a", "FL", "2026", bills)
    answer = await stl.cancel_session_run("legbot-session-a", "ramon", "")
    await task
    assert answer["result"] == "cancelled" and finished == ["HB 1"]
    record = _saved(redis, "legbot-session-a")
    assert record["status"] == "cancelled" and record["error"] == "cancelled by ramon"
    assert stl._lock_key("FL", "2026") not in redis.store


@pytest.mark.asyncio
async def test_a_kill_does_not_touch_another_run(redis):
    gate = asyncio.Event()

    async def waits(*args, **kwargs):
        await gate.wait()
        return {}

    a = await _start(redis, "legbot-session-a", "FL", "2026", waits)
    b = await _start(redis, "legbot-session-b", "NC", "2025", waits)
    await stl.cancel_session_run("legbot-session-a", "ramon")
    await a
    assert not b.done() and _saved(redis, "legbot-session-b")["status"] == "running"
    assert stl._lock_key("NC", "2025") in redis.store
    gate.set()
    await b
    assert _saved(redis, "legbot-session-b")["status"] == "completed"


@pytest.mark.asyncio
async def test_an_unknown_run_and_a_finished_run_are_answered_and_changed_not(redis):
    assert (await stl.cancel_session_run("legbot-session-nope", "ramon"))["result"] == "unknown"
    _put(redis, {**_run("legbot-session-done", status="completed"), "finished_at": "2026-12-14T10:00:00+00:00"})
    answer = await stl.cancel_session_run("legbot-session-done", "ramon")
    assert answer == {"result": "already_finished", "status": "completed"}
    assert _saved(redis, "legbot-session-done")["status"] == "completed"


@pytest.mark.asyncio
async def test_a_second_kill_of_the_same_run_changes_nothing(redis):
    await run_pause.pause("t", "")
    task = await _start(redis, "legbot-session-a", "FL", "2026", _waits_in_light_read)
    await stl.cancel_session_run("legbot-session-a", "ramon", "first")
    await task
    again = await stl.cancel_session_run("legbot-session-a", "someone", "second")
    assert again == {"result": "already_finished", "status": "cancelled"}
    assert _saved(redis, "legbot-session-a")["cancel_reason"] == "first"


@pytest.mark.asyncio
async def test_a_run_killed_before_it_started_never_starts(redis):
    _put(redis, _run("legbot-session-a", status="queued"))
    answer = await stl.cancel_session_run("legbot-session-a", "ramon", "oops")  # the 202 went out; the task has not begun
    assert answer["result"] == "cancelled"
    with patch.object(stl, "trigger_scraper_session_pipeline", new=AsyncMock()) as pipeline:
        await stl.run_session_pipeline_in_background("legbot-session-a", "FL", "2026", record=_saved(redis, "legbot-session-a"))
    pipeline.assert_not_awaited()
    assert _saved(redis, "legbot-session-a")["status"] == "cancelled" and not stl._CANCEL_REQUESTS


@pytest.mark.asyncio
async def test_a_shutdown_cancel_is_not_mistaken_for_a_kill(redis):
    gate = asyncio.Event()

    async def waits(*args, **kwargs):
        await gate.wait()

    task = await _start(redis, "legbot-session-a", "FL", "2026", waits)
    task.cancel()  # not through cancel_session_run: the process is shutting down
    with pytest.raises(asyncio.CancelledError):
        await task
    assert _saved(redis, "legbot-session-a")["status"] == "running"  # the restart's own rules deal with it


@pytest.mark.asyncio
async def test_a_restart_after_the_kill_does_not_start_the_run_again(redis):
    _put(redis, _run("legbot-session-a"))
    await stl.cancel_session_run("legbot-session-a", "ramon", "oops")
    _put(redis, _run("legbot-session-b", "NC", "2025"))  # an ordinary run still comes back
    started = AsyncMock()
    with patch.object(stl, "run_session_pipeline_in_background", new=started):
        counts = await stl.stop_previous_process_session_runs()
        await asyncio.gather(*list(stl._RESUMED_RUN_TASKS))
    assert counts["resumed"] == 1 and started.await_count == 1 and started.await_args.args[0] == "legbot-session-b"
    record = _saved(redis, "legbot-session-a")
    assert record["status"] == "cancelled" and "resume_refused" not in record


def test_a_cancelled_record_is_final_and_never_reads_as_lost():
    old = {**_run("legbot-session-a", status="cancelled"), "updated_at": "2026-01-01T00:00:00+00:00"}
    assert stl.session_run_as_read(old)["status"] == "cancelled"


def test_status_shows_the_cancelled_run_with_who_and_why():
    record = {**_run("legbot-session-a", status="cancelled"), "finished_at": "2026-12-14T20:00:00+00:00",
              "error": "cancelled by ramon: started by mistake"}
    text = status_report.format_text(_status_data([record]))
    assert "cancelled" in text and "legbot-session-a" in text and "cancelled by ramon: started by mistake" in text


# --- the route and the command -----------------------------------------------------------------------------------------


def _client():
    app = FastAPI()
    app.include_router(health_router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    return TestClient(app)


def _path(run_id):
    return f"/session-runs/{run_id}/kill"


def test_the_route_answers_200_404_and_409(redis):
    _put(redis, _run("legbot-session-a", status="queued"))
    _put(redis, {**_run("legbot-session-done", status="failed"), "finished_at": "2026-12-14T10:00:00+00:00"})
    client = _client()
    ok = client.post(_path("legbot-session-a"), json={"by": "ramon\nx", "reason": "mistake"})
    assert ok.status_code == 200 and ok.json()["result"] == "cancelled"
    assert _saved(redis, "legbot-session-a")["cancelled_by"] == "ramon x"  # one line, like pause's labels
    assert client.post(_path("legbot-session-nope")).status_code == 404
    assert client.post(_path("legbot-session-done")).status_code == 409


def test_the_route_needs_the_api_key():
    app = FastAPI()
    app.include_router(health_router)
    with patch("ddp_sync.api.auth.get_settings", return_value=SyncSettings(api_key="right")):
        assert TestClient(app).post(_path("legbot-session-a")).status_code in (401, 403)


def test_the_kill_command_posts_to_the_run_and_says_what_it_did(capsys):
    seen = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps({"result": "cancelled"}).encode()

    def fake_urlopen(request, timeout=None):
        seen.append((request.method, request.full_url, json.loads(request.data), request.get_header("Authorization")))
        return Response()

    with patch.object(cli.urllib.request, "urlopen", fake_urlopen):
        assert cli.kill("legbot-session-a", "mistake", url="http://sync.test", api_key="k") == 0
    method, url, body, auth = seen[-1]
    assert (method, url) == ("POST", "http://sync.test/ddp-sync/v1/session-runs/legbot-session-a/kill")
    assert body["reason"] == "mistake" and auth == "Bearer k"
    assert "cancelled" in capsys.readouterr().out


def test_the_kill_command_says_plainly_when_there_is_no_such_run(capsys):
    error = urllib.error.HTTPError("http://x", 404, "nf", {}, None)
    with patch.object(cli.urllib.request, "urlopen", side_effect=error):
        assert cli.kill("legbot-session-nope", url="http://sync.test", api_key="k") == 1
    assert "no run legbot-session-nope" in capsys.readouterr().err


# --- the races pm-review named ------------------------------------------------------------------------------------------


def _hold_saves_of(redis, status):
    """Hold the first save of the run record with `status`, so a test can kill at exactly that moment."""
    store = rs_module.get_redis_store()
    real = store.set_legbot_session_run
    reached, release = asyncio.Event(), asyncio.Event()
    held = []

    async def save(run_id, data):
        if data.get("status") == status and not held:
            held.append(1)
            reached.set()
            await release.wait()
        await real(run_id, data)

    store.set_legbot_session_run = save
    return reached, release


@pytest.mark.asyncio
async def test_a_kill_between_saved_as_running_and_the_pipeline_cancels_the_run(redis):
    reached, release = _hold_saves_of(redis, "running")
    ran = []

    async def pipeline(*args, **kwargs):
        ran.append(1)
        return {}

    record = _run("legbot-session-a", status="queued")
    _put(redis, record)
    with patch.object(spr, "run_legbot_pipeline", new=pipeline):
        task = asyncio.create_task(stl.run_session_pipeline_in_background(
            "legbot-session-a", "FL", "2026", record=record, require_trigger_enabled=False, artifact_types=[],
            include_org_research=False, limit=None, include_concept_statements=False))
        await reached.wait()  # the run is saving "running"; it is already registered
        killer = asyncio.create_task(stl.cancel_session_run("legbot-session-a", "ramon", "oops"))
        await asyncio.sleep(0)
        release.set()
        answer = await killer
        await task
    assert answer["result"] == "cancelled" and ran == []
    assert _saved(redis, "legbot-session-a")["status"] == "cancelled"
    assert stl._lock_key("FL", "2026") not in redis.store


@pytest.mark.asyncio
async def test_a_kill_while_the_final_result_is_being_saved_wins(redis):
    reached, release = _hold_saves_of(redis, "completed")

    async def pipeline(*args, **kwargs):
        return {}

    record = _run("legbot-session-a", status="queued")
    _put(redis, record)
    with patch.object(spr, "run_legbot_pipeline", new=pipeline):
        task = asyncio.create_task(stl.run_session_pipeline_in_background(
            "legbot-session-a", "FL", "2026", record=record, require_trigger_enabled=False, artifact_types=[],
            include_org_research=False, limit=None, include_concept_statements=False))
        await reached.wait()  # the pipeline has ended; its "completed" record is being written
        answer = await stl.cancel_session_run("legbot-session-a", "ramon", "late")  # no task any more: written directly
        release.set()
        await task
    assert answer["result"] == "cancelled"
    final = _saved(redis, "legbot-session-a")
    assert final["status"] == "cancelled" and final["cancel_reason"] == "late"
    assert not stl._CANCEL_REQUESTS


@pytest.mark.asyncio
async def test_a_kill_that_is_still_stopping_is_accepted_and_the_run_ends_cancelled_even_if_it_finishes(redis):
    gate = asyncio.Event()

    async def slow(*args, **kwargs):
        try:
            await gate.wait()
        except asyncio.CancelledError:
            await gate.wait()  # a bill that does not stop at once
        return {}

    task = await _start(redis, "legbot-session-a", "FL", "2026", slow)
    with patch.object(stl, "CANCEL_WAIT_SECONDS", 0.05):
        answer = await stl.cancel_session_run("legbot-session-a", "ramon")
    assert answer["result"] == "cancelling" and _saved(redis, "legbot-session-a")["status"] == "running"
    gate.set()
    await task
    assert _saved(redis, "legbot-session-a")["status"] == "cancelled"
    assert cli.describe_kill_answer("legbot-session-a", answer).startswith("Run legbot-session-a is being cancelled")


@pytest.mark.asyncio
async def test_the_archive_hooks_poller_stops_waiting_on_a_cancelled_run(monkeypatch):
    """SYNC-268: EC2's poller must treat a killed run as final; before this it kept polling until its 6 h limit and then raised the
    false "did not complete" alert."""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from ddp_sync.pipelines import openstates_archive as oa

    class Client:
        async def get(self, url, headers=None, timeout=None):
            return SimpleNamespace(status_code=200, raise_for_status=lambda: None,
                                   json=lambda: {"run_id": "r", "status": "cancelled", "updated_at": "now"})

    monkeypatch.setattr(oa.asyncio, "sleep", AsyncMock())
    record = await oa._wait_for_mac_run(Client(), "http://mac/x", {}, "r")
    assert record["status"] == "cancelled"
