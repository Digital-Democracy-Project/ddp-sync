"""SYNC-274: `ddp-sync kill <id>` ends any run ddp-sync can end: a scrape pipeline (its loop over session entries, the Fargate
task in flight, the archive and hand-off after it), a load or archive job, by a cloud run id, a Fargate task id or a state code.
The Michigan comma loop (1,016 "sessions" from a launch-form error) is the scenario: killed after a few entries, no further
entry starts, nothing is archived, the state lock is freed, the persisted in-flight records are gone (so a restart resumes
nothing), the status record says who and why, the task is stopped in AWS, and no other state's run is touched."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync import cli
from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.health import router as health_router
from ddp_sync.pipelines import inflight_fargate_jobs as ifj
from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.pipelines import run_kill
from ddp_sync.pipelines.cloud_scrape_trigger import REMAINING_SESSIONS

CFG = {"cluster": "scrapers-cluster"}


class _SyncRedis:
    """The sync Redis client `inflight_fargate_jobs` uses, as a dict."""

    def __init__(self):
        self.h: dict[str, dict[str, str]] = {}

    def ping(self):
        return True

    def hset(self, key, field, value):
        self.h.setdefault(key, {})[field] = value

    def hget(self, key, field):
        return self.h.get(key, {}).get(field)

    def hdel(self, key, field):
        self.h.get(key, {}).pop(field, None)

    def hgetall(self, key):
        return dict(self.h.get(key, {}))


class _World:
    """Everything a pipeline touches, stood in: the lock, the entries (each an in-flight record, as the real task launch writes),
    the archive, the status records, ECS."""

    def __init__(self):
        self.redis = _SyncRedis()
        self.started: dict[str, list[str]] = {}
        self.archived: list[str] = []
        self.status: dict[str, dict] = {}
        self.locks_held: set[str] = set()
        self.stopped: list[tuple[str, str]] = []
        self.entry_seconds = 0.05
        self.archive_hangs = False

    def inflight(self):
        return {k: json.loads(v) for k, v in self.redis.h.get(ifj.INFLIGHT_KEY, {}).items()}

    async def run_scrape(self, jurisdiction, session_arg, openstates_root, _x, config):
        n = len(self.started.setdefault(jurisdiction, []))
        run_id = f"{jurisdiction}-{n:012d}"
        self.started[jurisdiction].append(run_id)
        remaining = list(REMAINING_SESSIONS.get())  # what the real launch records: the entries still to start
        ifj.record_started(run_id, jurisdiction, session_arg, f"arn:aws:ecs:us-east-1:1:task/scrapers-cluster/{run_id}", CFG, "/x",
                           remaining_sessions=remaining)
        await asyncio.sleep(self.entry_seconds)
        ifj.clear(run_id)
        return {"success": True, "jurisdiction": jurisdiction}

    async def archive(self, jurisdiction, archive_config):
        self.archived.append(jurisdiction)
        run_id = f"{jurisdiction}-archive-000000000001"
        ifj.record_archive_started(run_id, jurisdiction, f"arn:aws:ecs:us-east-1:1:task/scrapers-cluster/arch-{jurisdiction}", CFG, "t", 1)
        if self.archive_hangs:
            await asyncio.sleep(3600)
        ifj.clear(run_id)
        return True


@pytest.fixture
def world(monkeypatch):
    w = _World()
    monkeypatch.setattr(run_kill, "SETTLE_SECONDS", 0.02)
    monkeypatch.setattr(ifj, "_client", w.redis)
    run_kill._reset_for_tests()

    @asynccontextmanager
    async def fake_lock(jurisdiction, ttl_s, token=None):
        assert jurisdiction not in w.locks_held, "a second run took a held lock"
        w.locks_held.add(jurisdiction)
        try:
            yield True
        finally:
            w.locks_held.discard(jurisdiction)

    import ddp_sync.services.redis_store as rs

    monkeypatch.setattr(rs, "state_lock", fake_lock)
    monkeypatch.setattr(scrape, "pipeline_lock_ttl_s", lambda *a, **k: 100)
    monkeypatch.setattr(scrape, "_run_scrape", w.run_scrape)
    monkeypatch.setattr(scrape, "_get_root", lambda config: "/x")
    monkeypatch.setattr(scrape, "_record_scrape_history", AsyncMock())
    monkeypatch.setattr(scrape, "_maybe_signal_broker_bill_events", AsyncMock())
    monkeypatch.setattr(scrape, "_maybe_signal_broker_scorecard_refresh", AsyncMock())
    monkeypatch.setattr(scrape, "maybe_alert_unmatched_voters", AsyncMock())

    async def write_status(flow, status):
        w.status[flow] = status

    monkeypatch.setattr(scrape, "_write_flow_status", write_status)
    import ddp_sync.pipelines.openstates_archive as arch

    monkeypatch.setattr(arch, "archive_with_retry", w.archive)
    ecs = MagicMock()
    ecs.stop_task.side_effect = lambda cluster, task, reason: w.stopped.append((cluster, task))
    monkeypatch.setattr(run_kill, "_ecs_client", lambda: ecs)
    # SYNC-268's LegBot-run path knows nothing of these ids
    monkeypatch.setattr("ddp_sync.pipelines.scraper_triggered_legbot.cancel_session_run", AsyncMock(return_value={"result": "unknown"}))
    yield w
    run_kill._reset_for_tests()


def _start(jurisdiction, sessions):
    return asyncio.create_task(scrape.run_state_pipeline(jurisdiction, {}, {}, sessions=sessions))


async def _until(predicate, tries=400):
    for _ in range(tries):
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition never held")


@pytest.mark.asyncio
async def test_the_michigan_comma_loop_is_ended_after_a_few_entries(world):
    task = _start("mi", [str(i) for i in range(1016)])  # 1,016 bill numbers read as 1,016 session entries
    await _until(lambda: len(world.started.get("mi", [])) >= 3)
    current = world.started["mi"][-1]
    assert world.inflight() and "mi" in world.locks_held

    answer = await run_kill.kill_run(current, "ramon", "launch-form error: a comma list")
    result = await task

    assert answer["result"] == "cancelled" and answer["pipeline"] == "ended" and answer["jurisdiction"] == "mi"
    assert result["cancelled"] is True and result["cancelled_by"] == "ramon"
    started_at_kill = len(world.started["mi"])
    await asyncio.sleep(0.2)
    assert len(world.started["mi"]) == started_at_kill and started_at_kill < 20  # no further entry started
    assert world.archived == []  # the archive and hand-off after a scrape do not run for a killed loop
    assert "mi" not in world.locks_held  # the lock is free: the next nightly is not blocked
    assert world.inflight() == {}  # a restart resumes nothing
    assert world.stopped == [("scrapers-cluster", f"arn:aws:ecs:us-east-1:1:task/scrapers-cluster/{current}")]
    record = world.status["openstates_scrape_mi"]
    assert record["status"] == "cancelled" and record["cancelled_by"] == "ramon" and "comma" in record["cancel_reason"]
    assert run_kill.asked("mi") is None  # forgotten once the record is written


@pytest.mark.asyncio
async def test_a_state_code_ends_the_pipeline_between_two_entries(world):
    task = _start("mi", [str(i) for i in range(50)])
    await _until(lambda: len(world.started.get("mi", [])) >= 2)
    answer = await run_kill.kill_run("MI", "ramon")  # a bare state code, upper case as typed
    result = await task
    assert answer["kind"] == "state pipeline" and result["cancelled"] is True and "mi" not in world.locks_held
    assert world.status["openstates_scrape_mi"]["status"] == "cancelled"


@pytest.mark.asyncio
async def test_a_fargate_task_id_names_the_job(world):
    task = _start("mi", [str(i) for i in range(50)])
    await _until(lambda: len(world.started.get("mi", [])) >= 2)
    short = world.started["mi"][-1]  # the task's short id (the last part of its ARN) is the same string here
    answer = await run_kill.kill_run(f"arn:aws:ecs:us-east-1:1:task/scrapers-cluster/{short}", "ramon")
    await task
    assert answer["result"] == "cancelled" and answer["cleared_records"] == 1


@pytest.mark.asyncio
async def test_an_unknown_or_malformed_id_touches_nothing(world):
    task = _start("mi", [str(i) for i in range(50)])
    await _until(lambda: len(world.started.get("mi", [])) >= 1)
    before = world.inflight()
    for bad in ("tx-000000000009", "nope", "mi; rm -rf /", "", "x" * 300, "tx"):
        assert (await run_kill.kill_run(bad, "ramon"))["result"] == "unknown"
    assert world.inflight() == before and world.stopped == [] and not task.done() and run_kill.asked("mi") is None
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_another_states_pipeline_is_never_touched(world):
    mi = _start("mi", [str(i) for i in range(500)])
    tx = _start("tx", ["a", "b", "c"])
    await _until(lambda: len(world.started.get("mi", [])) >= 2 and len(world.started.get("tx", [])) >= 1)
    await run_kill.kill_run(world.started["mi"][-1], "ramon")
    await mi
    result = await tx
    assert result["success"] is True and world.archived == ["tx"]  # tx went on to the end and archived
    assert len(world.started["tx"]) == 3
    assert [s for _c, s in world.stopped if "tx-" in s] == []


@pytest.mark.asyncio
async def test_a_kill_while_the_archive_runs_stops_it_without_a_retry(world):
    world.archive_hangs = True
    task = _start("mi", ["119"])
    await _until(lambda: world.archived == ["mi"])
    archive_id = "mi-archive-000000000001"
    answer = await run_kill.kill_run(archive_id, "ramon", "enough")
    result = await task
    assert answer["kind"] == "archive job" and result["cancelled"] is True
    assert world.archived == ["mi"]  # started once, never again
    assert world.inflight() == {} and any("arch-mi" in s for _c, s in world.stopped) and "mi" not in world.locks_held


@pytest.mark.asyncio
async def test_a_record_with_no_pipeline_here_is_cleared_stopped_and_recorded(world):
    ifj.record_started("mi-aaaaaaaaaaaa", "mi", "session=1", "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/aaa", CFG, "/x",
                       remaining_sessions=["2", "3"])
    answer = await run_kill.kill_run("mi-aaaaaaaaaaaa", "prod-agent", "left by a restart")
    assert answer["pipeline"] == "not running in this process" and answer["cleared_records"] == 1
    assert world.inflight() == {} and world.stopped == [("scrapers-cluster", "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/aaa")]
    record = world.status["openstates_scrape_mi"]
    assert record["status"] == "cancelled" and record["cancelled_by"] == "prod-agent"


@pytest.mark.asyncio
async def test_the_unmatched_voter_check_alone_ends_only_its_task(world):
    task = _start("mi", [str(i) for i in range(50)])
    await _until(lambda: len(world.started.get("mi", [])) >= 1)
    ifj.record_unmatched_voters_started("mi-unmatched-000000000001", "mi", "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/uv", CFG)
    answer = await run_kill.kill_run("mi-unmatched-000000000001", "ramon")
    assert answer["kind"] == "unmatched-voter check" and answer["pipeline"] == "not running in this process"
    assert not task.done()  # the pipeline around the check goes on
    assert any(k.startswith("mi-0") for k in world.inflight())  # its scrape entry record is still there
    assert "mi-unmatched-000000000001" not in world.inflight()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_a_shutdown_cancel_is_not_swallowed_as_a_kill(world):
    task = _start("mi", [str(i) for i in range(50)])
    await _until(lambda: len(world.started.get("mi", [])) >= 1)
    task.cancel()  # not a kill: no kill was asked
    with pytest.raises(asyncio.CancelledError):
        await task
    assert world.status["openstates_scrape_mi"]["status"] == "cancelled" and "cancelled_by" not in world.status["openstates_scrape_mi"]
    assert "mi" not in world.locks_held


@pytest.mark.asyncio
async def test_a_kill_asked_of_an_earlier_run_does_not_end_the_next_one(world):
    run_kill._KILLS["mi"] = {"by": "ramon", "reason": "old", "at": "t"}  # left over from a run that has ended
    done = await scrape.run_state_pipeline("mi", {}, {}, sessions=["1"])
    assert done["success"] is True and world.archived == ["mi"]
    run_kill._KILLS["mi"] = {"by": "ramon", "reason": "old", "at": "t"}
    task = _start("mi", [str(i) for i in range(50)])
    await _until(lambda: len(world.started.get("mi", [])) >= 1)
    task.cancel()  # a shutdown: it must not be mistaken for the old kill and swallowed
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_a_legbot_session_run_id_still_goes_to_sync_268(world, monkeypatch):
    monkeypatch.setattr("ddp_sync.pipelines.scraper_triggered_legbot.cancel_session_run",
                        AsyncMock(return_value={"result": "cancelled", "record": {"run_id": "legbot-session-a"}}))
    answer = await run_kill.kill_run("legbot-session-a", "ramon")
    assert answer["result"] == "cancelled" and answer["kind"] == "LegBot session run" and world.stopped == []


def _client(world):
    app = FastAPI()
    app.include_router(health_router, prefix="/ddp-sync/v1")
    app.dependency_overrides[api_key_auth] = lambda: "t"
    return TestClient(app)


def test_the_route_answers_404_for_an_unknown_id_and_200_with_the_answer(world):
    client = _client(world)
    assert client.post("/ddp-sync/v1/session-runs/nothing-here/kill", json={}).status_code == 404
    ifj.record_started("mi-bbbbbbbbbbbb", "mi", None, "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/bbb", CFG, "/x")
    response = client.post("/ddp-sync/v1/session-runs/mi-bbbbbbbbbbbb/kill", json={"by": "ramon", "reason": "mistake"})
    assert response.status_code == 200 and response.json()["jurisdiction"] == "mi" and response.json()["cleared_records"] == 1


def test_the_cli_says_what_was_done_in_words():
    text = cli.describe_kill_answer("mi-1", {"result": "cancelled", "kind": "scrape or load job", "jurisdiction": "mi",
                                             "pipeline": "ended", "stopped_tasks": ["abc: stop requested"], "cleared_records": 1})
    assert "no further session entry" in text and "a restart will not resume it" in text and "abc: stop requested" in text
    assert "MI" in text


@pytest.mark.asyncio
async def test_a_record_written_late_by_the_worker_thread_is_cleared_and_stopped_too(world, monkeypatch):
    """pm-review: cancelling the pipeline stops its coroutine, not a worker thread already inside the entry: the thread launches its
    task and writes its record AFTER the kill's first look. The second look must end it, so a restart resumes nothing."""
    import threading
    import time

    release = threading.Event()

    def worker(jurisdiction, run_id):  # what `_run_scrape`'s thread does: waits, then launches and records
        release.wait(5)
        time.sleep(0.01)
        ifj.record_started(run_id, jurisdiction, "session=1", f"arn:aws:ecs:us-east-1:1:task/scrapers-cluster/{run_id}", CFG, "/x")

    async def entry(jurisdiction, session_arg, openstates_root, _x, config):
        world.started.setdefault(jurisdiction, []).append("late-entry")
        await asyncio.to_thread(worker, jurisdiction, "mi-late00000001")
        return {"success": True}

    monkeypatch.setattr(scrape, "_run_scrape", entry)
    task = _start("mi", [str(i) for i in range(50)])
    await _until(lambda: world.started.get("mi") == ["late-entry"])
    kill = asyncio.create_task(run_kill.kill_run("mi", "ramon", "loop"))  # the state code: no record exists yet
    await asyncio.sleep(0.01)
    release.set()  # the worker writes its record after the first look
    answer = await kill
    await task
    assert world.inflight() == {} and answer["cleared_records"] == 1
    assert world.stopped == [("scrapers-cluster", "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/mi-late00000001")]


@pytest.mark.asyncio
async def test_killing_a_scrape_task_clears_every_record_of_that_state_and_no_other(world):
    for rid, kind in (("mi-aaaaaaaaaaaa", None), ("mi-archive-bbbbbbbbbbbb", "archive"), ("tx-cccccccccccc", None)):
        arn = f"arn:aws:ecs:us-east-1:1:task/scrapers-cluster/{rid}"
        if kind == "archive":
            ifj.record_archive_started(rid, "mi", arn, CFG, "t", 1)
        else:
            ifj.record_started(rid, rid.split("-")[0], None, arn, CFG, "/x", remaining_sessions=["2"])
    answer = await run_kill.kill_run("mi-aaaaaaaaaaaa", "ramon")
    assert answer["cleared_records"] == 2 and set(world.inflight()) == {"tx-cccccccccccc"}  # a restart resumes none of MI's
    assert len(world.stopped) == 2 and all("mi-" in s for _c, s in world.stopped)


@pytest.mark.asyncio
async def test_a_failed_ecs_stop_is_shown_and_the_other_tasks_are_still_stopped(world, monkeypatch):
    ifj.record_started("mi-dddddddddddd", "mi", None, "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/ddd", CFG, "/x")
    ifj.record_archive_started("mi-archive-eeeeeeeeeeee", "mi", "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/eee", CFG, "t", 1)
    ecs = MagicMock()

    def stop_task(cluster, task, reason):
        if task.endswith("/ddd"):
            raise RuntimeError("AccessDenied")
        world.stopped.append((cluster, task))

    ecs.stop_task.side_effect = stop_task
    monkeypatch.setattr(run_kill, "_ecs_client", lambda: ecs)
    answer = await run_kill.kill_run("mi-dddddddddddd", "ramon")
    assert answer["result"] == "cancelled" and len(answer["stop_failed"]) == 1 and "AccessDenied" in answer["stop_failed"][0]
    assert [s for _c, s in world.stopped] == ["arn:aws:ecs:us-east-1:1:task/scrapers-cluster/eee"]  # the other one was still stopped
    text = cli.describe_kill_answer("mi-dddddddddddd", answer)
    assert "WARNING" in text and "stop request FAILED" in text
