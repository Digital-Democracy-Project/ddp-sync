"""SYNC-276: a PLANNED ddp-sync restart (a clean shutdown after `ddp-sync pause`) does not count against a LegBot session run's
resume cap, and a run that made progress since its last start has its count reset; a run that stalls still counts (SYNC-211)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync import status_report
from ddp_sync.config import SyncSettings, _load_from_env, _whole_number_setting
from ddp_sync.pipelines import scraper_triggered_legbot as stl
from ddp_sync.services import activity, run_pause
from ddp_sync.services import redis_store as rs_module
from ddp_sync.services.redis_store import RedisStore
from tests.test_sync_179_restart_stops_session_runs import _Fake
from tests.test_sync_211_resume_session_runs import (
    _put,
    _restart,
    _run,
    _saved,
    _status_data,
)

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")


@pytest.fixture
def redis(monkeypatch):
    store = RedisStore()
    fake = _Fake()
    store._client = fake
    monkeypatch.setattr(rs_module, "_redis_store", store)
    monkeypatch.setattr(stl, "get_settings", lambda: SyncSettings(legbot_scrape_completion_trigger_enabled=True))
    return fake


def _pause(fake, minutes_ago: float):
    at = datetime.now(UTC) - timedelta(minutes=minutes_ago)
    fake.store[run_pause.PAUSE_KEY] = json.dumps({"paused_by": "ramon", "paused_at": at.isoformat(), "reason": "deploy"}).encode()


def _clean(fake):
    fake.store[stl.CLEAN_SHUTDOWN_KEY] = b"2026-12-19T00:00:00+00:00"


@pytest.mark.asyncio
async def test_three_planned_restarts_in_a_row_never_count_and_the_run_is_never_lost(redis):
    _put(redis, _run())
    for n in (1, 2, 3):  # the old code marks it lost at the third
        _pause(redis, 2)
        _clean(redis)
        started = AsyncMock()
        counts = await _restart(started)
        assert counts["resumed"] == 1 and counts["runs"] == 0
        saved = _saved(redis, "legbot-session-a")
        assert saved["status"] == "running" and saved["resume_count"] == 0 and saved["planned_resume_count"] == n


@pytest.mark.asyncio
async def test_a_planned_restart_resumes_a_run_that_is_already_at_its_cap(redis):
    _put(redis, _run(resume_count=2))
    _pause(redis, 1)
    _clean(redis)
    assert (await _restart(AsyncMock()))["resumed"] == 1
    assert _saved(redis, "legbot-session-a")["resume_count"] == 2


@pytest.mark.asyncio
async def test_the_clean_shutdown_marker_is_read_once(redis):
    _put(redis, _run())
    _pause(redis, 1)
    _clean(redis)
    await _restart(AsyncMock())
    assert stl.CLEAN_SHUTDOWN_KEY not in redis.store
    await _restart(AsyncMock())  # the next restart, pause still set but no clean shutdown: counted
    assert _saved(redis, "legbot-session-a")["resume_count"] == 1


@pytest.mark.asyncio
async def test_a_pause_older_than_the_window_is_not_planned_so_a_crash_loop_under_an_old_pause_still_counts(redis):
    _put(redis, _run(resume_count=2))
    _pause(redis, 16)
    _clean(redis)
    with patch.object(stl, "post_alert", return_value=True):
        counts = await _restart(AsyncMock())
    assert counts["resumed"] == 0 and _saved(redis, "legbot-session-a")["resume_refused"] == "resume_cap_reached"


@pytest.mark.asyncio
async def test_no_clean_shutdown_marker_means_a_crash_and_it_is_counted(redis):
    _put(redis, _run(resume_count=1))
    _pause(redis, 1)  # a pause, but the process did not end cleanly
    await _restart(AsyncMock())
    saved = _saved(redis, "legbot-session-a")
    assert saved["resume_count"] == 2 and saved.get("planned_resume_count", 0) == 0


@pytest.mark.asyncio
async def test_a_clean_shutdown_with_no_pause_is_counted(redis):
    _put(redis, _run())
    _clean(redis)
    await _restart(AsyncMock())
    assert _saved(redis, "legbot-session-a")["resume_count"] == 1


@pytest.mark.asyncio
async def test_an_unreadable_pause_record_is_not_planned(redis):
    _put(redis, _run())
    redis.store[run_pause.PAUSE_KEY] = b"not json"
    _clean(redis)
    await _restart(AsyncMock())
    assert _saved(redis, "legbot-session-a")["resume_count"] == 1


@pytest.mark.asyncio
async def test_a_planned_window_of_zero_turns_the_rule_off(redis, monkeypatch):
    monkeypatch.setattr(stl, "get_settings", lambda: SyncSettings(legbot_session_resume_planned_pause_minutes=0))
    _put(redis, _run())
    _pause(redis, 1)
    _clean(redis)
    await _restart(AsyncMock())
    assert _saved(redis, "legbot-session-a")["resume_count"] == 1


@pytest.mark.asyncio
async def test_the_do_not_resume_marker_still_stops_a_run_in_a_planned_restart(redis):
    _put(redis, _run())
    _pause(redis, 1)
    _clean(redis)
    redis.store[stl.NO_RESUME_KEY] = b"1"
    counts = await _restart(AsyncMock())
    assert counts["resumed"] == 0 and _saved(redis, "legbot-session-a")["resume_refused"] == "do_not_resume_marker"


@pytest.mark.asyncio
async def test_a_dry_run_is_still_not_resumed_in_a_planned_restart(redis):
    _put(redis, _run(request=stl.session_run_request(
        artifact_types=["bill_summary"], include_org_research=False, limit=None, include_concept_statements=False,
        include_policy_statement=False, retry_failed=False, dry_run=True, bill_candidates=None,
        require_trigger_enabled=False, environment=None)))
    _pause(redis, 1)
    _clean(redis)
    assert (await _restart(AsyncMock()))["resumed"] == 0


# --- progress credit ------------------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_run_that_finished_enough_bills_since_its_last_start_has_its_count_reset(redis):
    record = _run(resume_count=2)
    record["progress_bills"] = 25
    _put(redis, record)  # an unplanned restart (crash), at the cap, but it was working
    assert (await _restart(AsyncMock()))["resumed"] == 1
    saved = _saved(redis, "legbot-session-a")
    assert saved["resume_count"] == 1 and saved["progress_bills"] == 0  # reset to 0, then this restart counts


@pytest.mark.asyncio
async def test_progress_just_under_the_bar_is_not_credited(redis):
    record = _run(resume_count=2)
    record["progress_bills"] = 24
    _put(redis, record)
    with patch.object(stl, "post_alert", return_value=True):
        counts = await _restart(AsyncMock())
    assert counts["resumed"] == 0 and _saved(redis, "legbot-session-a")["resume_refused"] == "resume_cap_reached"


@pytest.mark.asyncio
async def test_a_run_that_stalls_between_restarts_still_hits_the_cap_with_one_alert(redis):
    """The SYNC-211 crash loop (a run that keeps taking ddp-sync down and does no work): resumed twice, lost the third time."""
    _put(redis, _run())
    started = AsyncMock()
    with patch.object(stl, "post_alert", return_value=True) as alert:
        for _ in range(2):
            assert (await _restart(started))["resumed"] == 1
        assert _saved(redis, "legbot-session-a")["resume_count"] == 2
        assert (await _restart(started))["resumed"] == 0
    saved = _saved(redis, "legbot-session-a")
    assert saved["status"] == "lost" and saved["resume_refused"] == "resume_cap_reached"
    alert.assert_called_once()


@pytest.mark.asyncio
async def test_a_progress_credit_of_zero_turns_it_off(redis, monkeypatch):
    monkeypatch.setattr(stl, "get_settings", lambda: SyncSettings(legbot_session_resume_progress_bills=0))
    record = _run(resume_count=2)
    record["progress_bills"] = 500
    _put(redis, record)
    with patch.object(stl, "post_alert", return_value=True):
        assert (await _restart(AsyncMock()))["resumed"] == 0


def test_the_heartbeat_counter_counts_generated_and_declined_bills_not_skipped_or_failed():
    activity._reset_for_tests()
    activity.start("inner", "LegBot session pipeline", started_by="trigger", jurisdiction="FL", session="2026")
    for outcome in ["generated"] * 3 + ["declined"] * 2 + ["skipped"] * 40 + ["failed"] * 5:
        activity.bill_finished("inner", "HB 1", outcome)
    assert stl._bills_worked("FL", "2026") == 5
    assert stl._bills_worked("FL", "2027") is None and stl._bills_worked("NC", "2026") is None
    activity._reset_for_tests()


# --- the clean-shutdown marker ----------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_lifespan_shutdown_writes_the_marker_with_a_one_hour_expiry():
    class Client:
        def __init__(self):
            self.calls = []

        async def set(self, key, value, ex=None):
            self.calls.append((key, ex))

    store = RedisStore()
    store._client = Client()
    assert await stl.write_clean_shutdown_marker(store) is True
    assert store._client.calls == [(stl.CLEAN_SHUTDOWN_KEY, 3600)]
    store._client = None
    assert await stl.write_clean_shutdown_marker(store) is False  # no Redis: no marker, never raises


def test_app_shutdown_writes_the_marker_after_the_scheduler_stops_and_before_redis_disconnects():
    import inspect

    from ddp_sync import app

    src = inspect.getsource(app.lifespan)
    assert src.index("scheduler.stop()") < src.index("write_clean_shutdown_marker(redis_store)") < src.index("redis_store.disconnect()")


# --- status -------------------------------------------------------------------------------------------------------------------


def test_status_shows_counted_and_planned_resumes():
    record = _run("a", resume_count=0)
    record["planned_resume_count"] = 2
    text = status_report.format_text(_status_data([record]))
    assert "resumed 2 time(s) after a restart (counted 0 of 2; 2 planned)" in text
    mixed = _run("b", resume_count=1)
    mixed["planned_resume_count"] = 1
    assert "resumed 2 time(s) after a restart (counted 1 of 2; 1 planned)" in status_report.format_text(_status_data([mixed]))
    assert "after a restart" not in status_report.format_text(_status_data([_run("c")]))


# --- settings ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("raw,expected", [(None, 15), ("", 15), (" ", 15), ("30", 30), ("0", 0), ("-1", 15), ("x", 15), ("1.5", 15)])
def test_the_new_settings_fail_safe(raw, expected):
    assert _whole_number_setting(raw, "X", 15) == expected


def test_the_new_settings_default_and_read_the_environment(monkeypatch):
    assert SyncSettings().legbot_session_resume_planned_pause_minutes == 15
    assert SyncSettings().legbot_session_resume_progress_bills == 25
    monkeypatch.delenv("LEGBOT_SESSION_RESUME_PLANNED_PAUSE_MINUTES", raising=False)
    monkeypatch.delenv("LEGBOT_SESSION_RESUME_PROGRESS_BILLS", raising=False)
    env = _load_from_env()
    assert env["legbot_session_resume_planned_pause_minutes"] == 15 and env["legbot_session_resume_progress_bills"] == 25
    monkeypatch.setenv("LEGBOT_SESSION_RESUME_PLANNED_PAUSE_MINUTES", "20")
    monkeypatch.setenv("LEGBOT_SESSION_RESUME_PROGRESS_BILLS", "50")
    env = _load_from_env()
    assert env["legbot_session_resume_planned_pause_minutes"] == 20 and env["legbot_session_resume_progress_bills"] == 50
    assert SyncSettings().legbot_session_resume_max == 2  # the cap itself is unchanged


@pytest.mark.asyncio
async def test_the_heartbeat_saves_the_bills_worked_since_this_start_in_the_record(redis, monkeypatch):
    import asyncio

    monkeypatch.setattr(stl, "SESSION_RUN_HEARTBEAT_SECONDS", 0.01)
    activity._reset_for_tests()

    async def pipeline(*args, **kwargs):
        activity.start("inner", "LegBot session pipeline", started_by="trigger", jurisdiction="FL", session="2026")
        for _ in range(7):
            activity.bill_finished("inner", "HB 1", "generated")
        await asyncio.sleep(0.1)
        return {"success": True}

    monkeypatch.setattr(stl, "trigger_scraper_session_pipeline", pipeline)
    seen = []
    real = RedisStore.set_legbot_session_run

    async def spy(self, run_id, record):
        seen.append(record.get("progress_bills"))
        return await real(self, run_id, record)

    monkeypatch.setattr(RedisStore, "set_legbot_session_run", spy)
    await stl.run_session_pipeline_in_background("legbot-session-a", "FL", "2026", record=_run())
    assert 7 in seen
    activity._reset_for_tests()


@pytest.mark.asyncio
async def test_a_start_up_that_dies_mid_scan_leaves_no_marker_so_the_next_restart_is_counted(redis):
    _put(redis, _run(resume_count=2))
    _pause(redis, 1)
    _clean(redis)
    with patch.object(RedisStore, "set_legbot_session_run", side_effect=RuntimeError("boom")):  # the scan fails part-way
        await _restart(AsyncMock())
    assert _saved(redis, "legbot-session-a")["status"] == "running"  # nothing was written: the run is still waiting
    assert stl.CLEAN_SHUTDOWN_KEY not in redis.store
    with patch.object(stl, "post_alert", return_value=True):
        assert (await _restart(AsyncMock()))["resumed"] == 0  # no marker left: the run at its cap is stopped, not excused again


@pytest.mark.asyncio
async def test_progress_credit_is_used_once_an_immediate_second_restart_with_no_new_progress_is_counted(redis):
    record = _run(resume_count=2)
    record["progress_bills"] = 40
    _put(redis, record)
    started = AsyncMock()
    await _restart(started)
    assert _saved(redis, "legbot-session-a")["resume_count"] == 1 and _saved(redis, "legbot-session-a")["progress_bills"] == 0
    await _restart(started)  # crashed before any heartbeat: no new progress
    assert _saved(redis, "legbot-session-a")["resume_count"] == 2
    with patch.object(stl, "post_alert", return_value=True):
        assert (await _restart(started))["resumed"] == 0
