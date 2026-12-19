"""SYNC-274 (second PR): `ddp-sync pause` and `ddp-sync no-resume` apply to every kind of run, not only LegBot.

Pause: a scrape pipeline does not start its next session entry, and an archive does not start (nor retry), while paused; a task
already launched finishes; resume goes on; a waiting step is visible in the pause state and the stale-pause reminder is sent
from the wait itself. No-resume: a restart with the marker resumes no persisted scrape, load or archive job: the records are
cleared, the Fargate tasks stopped and the status record says `cancelled`; without the marker everything is resumed as before."""

# ruff: noqa: F811 -- the stand-in `world` fixture is imported from the kill tests, and each test names it as its argument
from __future__ import annotations

import asyncio
from datetime import UTC
from unittest.mock import AsyncMock, MagicMock

import pytest

from ddp_sync import status_report
from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines import inflight_fargate_jobs as ifj
from ddp_sync.pipelines import openstates_archive as arch
from ddp_sync.pipelines import run_kill
from ddp_sync.pipelines import scraper_triggered_legbot as stl
from ddp_sync.services import run_pause
from tests.test_sync_274_kill_any_run import (  # noqa: F401 -- the stand-in world and its fixture
    CFG,
    _start,
    _until,
    world,
)


@pytest.fixture(autouse=True)
def _fresh_pause():
    run_pause._reset_for_tests()
    stl._NO_RESUME_SEEN = False
    yield
    run_pause._reset_for_tests()
    stl._NO_RESUME_SEEN = False


@pytest.mark.asyncio
async def test_a_pause_stops_the_next_session_entry_and_resume_goes_on(world):
    world.entry_seconds = 0.1
    task = _start("mi", [str(i) for i in range(6)])
    await _until(lambda: len(world.started.get("mi", [])) >= 2)
    await run_pause.pause("ramon", "rebuild")
    await asyncio.sleep(0.25)  # the entry in flight finishes (0.1 s); no further one starts
    held_at = len(world.started["mi"])
    await asyncio.sleep(0.3)
    assert len(world.started["mi"]) == held_at and held_at <= 3 and not task.done()
    assert world.inflight() == {}  # the entry in flight was not cancelled: it finished and cleared its own record
    assert run_pause.pause_state()["pipelines_waiting"] == ["mi scrape"]
    await run_pause.resume()
    result = await task
    assert result["success"] is True and len(world.started["mi"]) == 6 and world.archived == ["mi"]
    assert "pipelines_waiting" not in run_pause.pause_state()


@pytest.mark.asyncio
async def test_a_paused_pipeline_can_still_be_killed(world):
    task = _start("mi", [str(i) for i in range(50)])
    await _until(lambda: len(world.started.get("mi", [])) >= 1)
    await run_pause.pause("ramon", "rebuild")
    await _until(lambda: run_pause.pause_state().get("pipelines_waiting"))
    answer = await run_kill.kill_run("mi", "ramon", "enough")
    result = await task
    assert answer["pipeline"] == "ended" and result["cancelled"] is True and "mi" not in world.locks_held
    assert run_pause.pause_state().get("pipelines_waiting") is None  # the waiter left cleanly


@pytest.mark.asyncio
async def test_an_archive_does_not_start_or_retry_while_paused(monkeypatch):
    started = []

    async def fake_job(j, config, **kwargs):
        started.append(j)
        return {"success": True}

    monkeypatch.setattr(arch, "run_single_archive_job", fake_job)
    monkeypatch.setattr(arch, "enrolled", lambda *a, **k: ["mi"])
    monkeypatch.setattr(arch, "_scrape_root", lambda cfg: "/x")
    await run_pause.pause("ramon", "rebuild")
    task = asyncio.create_task(arch._archive_with_retry("mi", {"enabled": True}))
    await asyncio.sleep(0.1)
    assert started == [] and run_pause.pause_state()["pipelines_waiting"] == ["mi archive"]
    await run_pause.resume()
    assert await task == (True, 1) and started == ["mi"]


@pytest.mark.asyncio
async def test_a_waiting_step_sends_the_stale_pause_reminder(world, monkeypatch):
    monkeypatch.setattr(run_pause, "GATE_CHECK_SECONDS", 0.02)
    calls = []

    async def fake_alert():
        calls.append(1)

    monkeypatch.setattr(run_pause, "alert_if_stale", fake_alert)
    await run_pause.pause("ramon", "rebuild")
    task = _start("mi", ["1", "2"])
    await _until(lambda: len(calls) >= 2)  # no LegBot run exists: the reminder came from the waiting pipeline itself
    await run_pause.resume()
    await task


def _records():
    ifj.record_started("mi-aaaaaaaaaaaa", "mi", "session=1", "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/aaa", CFG, "/x",
                       remaining_sessions=["2", "3"])
    ifj.record_load_started("mi-aaaaaaaaaaaa", "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/load")
    ifj.record_archive_started("tx-archive-bbbbbbbbbbbb", "tx", "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/arch", CFG, "t", 1)
    ifj.record_unmatched_voters_started("tx-unmatched-cccccccccccc", "tx", "arn:aws:ecs:us-east-1:1:task/scrapers-cluster/uv", CFG)


def _count_resumes(monkeypatch):
    resumed = []

    async def fake(run_id, record):
        resumed.append(run_id)
        return {"success": True}

    monkeypatch.setattr(cst, "_resume_and_continue", fake)
    monkeypatch.setattr(arch, "resume_inflight_archive_job", fake)
    import ddp_sync.pipelines.unmatched_voter_alert as uva

    monkeypatch.setattr(uva, "resume_inflight_unmatched_voters_job", fake)
    return resumed


@pytest.mark.asyncio
async def test_without_the_marker_every_in_flight_job_is_resumed_as_before(world, monkeypatch):
    _records()
    resumed = _count_resumes(monkeypatch)
    await asyncio.gather(*cst.reconcile_inflight_fargate_jobs())
    assert sorted(resumed) == ["mi-aaaaaaaaaaaa", "tx-archive-bbbbbbbbbbbb", "tx-unmatched-cccccccccccc"]
    assert world.stopped == []


@pytest.mark.asyncio
async def test_with_the_marker_nothing_is_resumed_the_tasks_are_stopped_and_the_records_cleared(world, monkeypatch):
    _records()
    resumed = _count_resumes(monkeypatch)
    stl._NO_RESUME_SEEN = True
    await asyncio.gather(*cst.reconcile_inflight_fargate_jobs())
    assert resumed == [] and world.inflight() == {}
    assert sorted(s.rsplit("/", 1)[-1] for _c, s in world.stopped) == ["aaa", "arch", "load", "uv"]  # every task, the load task too
    assert world.status["openstates_scrape_mi"]["status"] == "cancelled" and world.status["openstates_scrape_mi"]["cancelled_by"] == "no-resume"
    assert world.status["openstates_archive_tx"]["status"] == "cancelled"
    assert "openstates_scrape_tx" not in world.status  # the unmatched-voter check is not a scrape


@pytest.mark.asyncio
async def test_the_startup_sweep_remembers_that_it_saw_the_marker(monkeypatch):
    client = MagicMock()
    client.get = AsyncMock(return_value="2026-12-18T00:00:00")  # the marker is there
    client.delete = AsyncMock()

    async def scan_iter(**kwargs):
        if False:
            yield None

    client.scan_iter = scan_iter
    store = MagicMock()
    store._client = client
    import ddp_sync.services.redis_store as rs

    monkeypatch.setattr(rs, "get_redis_store", lambda: store)
    monkeypatch.setattr(stl, "get_settings", lambda: MagicMock(legbot_session_resume_max=2, legbot_session_resume_planned_pause_minutes=15, legbot_session_resume_progress_bills=25))
    await stl.stop_previous_process_session_runs()
    assert stl.no_resume_seen() is True
    client.delete.assert_any_call(stl.NO_RESUME_KEY)


def test_the_wording_says_all_task_types():
    state = {"state": "paused", "held": 0, "waiting": 0, "paused_by": "ramon", "paused_at": "2026-12-18T20:00:00+00:00",
             "reason": "rebuild", "pipelines_waiting": ["mi scrape", "tx archive"]}
    from datetime import datetime

    text = "\n".join(status_report._pause_lines(state, datetime(2026, 12, 18, 20, 5, tzinfo=UTC)))
    assert "scrape/archive steps waiting for the resume: mi scrape, tx archive" in text and "START of each scrape session entry" in text


@pytest.mark.asyncio
async def test_the_marker_stays_until_the_in_flight_jobs_are_ended(world, monkeypatch):
    """pm-review: a crash between the LegBot sweep and the in-flight cleanup must not lose the operator's intent."""
    _records()
    client = MagicMock()
    async def get(key):
        return "2026-12-18T00:00:00" if key == stl.NO_RESUME_KEY else None  # only the do-not-resume marker is set

    client.get = get
    client.delete = AsyncMock()

    async def scan_iter(**kwargs):
        if False:
            yield None

    client.scan_iter = scan_iter
    store = MagicMock()
    store._client = client
    import ddp_sync.services.redis_store as rs

    monkeypatch.setattr(rs, "get_redis_store", lambda: store)
    monkeypatch.setattr(stl, "get_settings", lambda: MagicMock(legbot_session_resume_max=2, legbot_session_resume_planned_pause_minutes=15, legbot_session_resume_progress_bills=25))
    await stl.stop_previous_process_session_runs()
    assert stl.no_resume_seen() is True
    client.delete.assert_not_called()  # in-flight jobs exist: the marker is still there
    await asyncio.gather(*cst.reconcile_inflight_fargate_jobs())
    client.delete.assert_any_call(stl.NO_RESUME_KEY)  # consumed only after every job was ended


@pytest.mark.asyncio
async def test_a_failed_stop_keeps_that_jobs_record_alerts_and_keeps_the_marker(world, monkeypatch):
    _records()
    _count_resumes(monkeypatch)
    stl._NO_RESUME_SEEN = True
    ecs = MagicMock()

    def stop_task(cluster, task, reason):
        if task.endswith("/arch"):
            raise RuntimeError("AccessDenied")
        world.stopped.append((cluster, task))

    ecs.stop_task.side_effect = stop_task
    monkeypatch.setattr(run_kill, "_ecs_client", lambda: ecs)
    alerts, consumed = [], []
    monkeypatch.setattr(cst, "post_alert", lambda text, **kw: alerts.append(text))
    monkeypatch.setattr(stl, "consume_no_resume_marker", AsyncMock(side_effect=lambda store: consumed.append(1)))
    await asyncio.gather(*cst.reconcile_inflight_fargate_jobs())
    assert set(world.inflight()) == {"tx-archive-bbbbbbbbbbbb"}  # only the job whose task could not be stopped is kept
    assert len(alerts) == 1 and "tx-archive-bbbbbbbbbbbb" in alerts[0]
    assert consumed == []  # the marker stays for the next start-up
    assert "openstates_archive_tx" not in world.status  # no false 'cancelled'


@pytest.mark.asyncio
async def test_a_resume_while_a_waiting_step_sends_the_reminder_goes_through(monkeypatch):
    """pm-review: resume arrives after the gate's wait timed out but while the reminder is still being sent."""
    monkeypatch.setattr(run_pause, "GATE_CHECK_SECONDS", 0.02)
    in_alert = asyncio.Event()

    async def slow_alert():
        in_alert.set()
        await asyncio.sleep(0.2)

    monkeypatch.setattr(run_pause, "alert_if_stale", slow_alert)
    await run_pause.pause("ramon", "rebuild")
    step = asyncio.create_task(run_pause.gate("mi scrape"))
    await asyncio.wait_for(in_alert.wait(), 2)
    await run_pause.resume()  # the waiter is already cancelled by the timeout: it is skipped, nothing raises
    await asyncio.wait_for(step, 2)
    assert run_pause.pause_state().get("pipelines_waiting") is None


def test_start_up_sweeps_the_legbot_runs_before_it_reconciles_the_in_flight_jobs_and_waits_for_the_cleanup():
    """The order the marker handling depends on, pinned (app.py's lifespan): the LegBot sweep (which reads the marker), then the
    in-flight reconcile, then, for a no-resume start-up, a bounded wait for its cleanup."""
    import pathlib

    text = (pathlib.Path(__file__).parents[1] / "src" / "ddp_sync" / "app.py").read_text()
    sweep = text.index("await stop_previous_process_session_runs()")
    reconcile = text.index("reconciled = reconcile_inflight_fargate_jobs()")
    wait = text.index("await asyncio.wait(reconciled, timeout=120)")
    assert sweep < reconcile < wait
