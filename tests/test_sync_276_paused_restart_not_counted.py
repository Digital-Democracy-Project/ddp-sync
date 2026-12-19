"""SYNC-276: a restart while ddp-sync is PAUSED does not count against a LegBot session run's resume cap; an unpaused restart counts
exactly as under SYNC-211."""

from __future__ import annotations

import inspect
import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync import status_report
from ddp_sync.config import SyncSettings
from ddp_sync.pipelines import scraper_triggered_legbot as stl
from ddp_sync.services import redis_store as rs_module
from ddp_sync.services import run_pause
from ddp_sync.services.redis_store import RedisStore
from tests.test_sync_179_restart_stops_session_runs import _Fake
from tests.test_sync_211_resume_session_runs import (
    _put,
    _request,
    _restart,
    _run,
    _saved,
    _status_data,
)

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")

RUN = "legbot-session-a"


@pytest.fixture(autouse=True)
def _no_pause():
    run_pause._reset_for_tests()
    yield
    run_pause._reset_for_tests()


@pytest.fixture
def redis(monkeypatch):
    store = RedisStore()
    fake = _Fake()
    store._client = fake
    monkeypatch.setattr(rs_module, "_redis_store", store)
    monkeypatch.setattr(stl, "get_settings", lambda: SyncSettings(legbot_scrape_completion_trigger_enabled=True))
    return fake


async def _pause_then_restart(fake, started=None):
    """The real order: the saved pause is restored first (as `app.lifespan` does), then the scan."""
    fake.store[run_pause.PAUSE_KEY] = json.dumps(
        {"paused_by": "ramon", "paused_at": datetime.now(UTC).isoformat(), "reason": "deploy"}).encode()
    run_pause._reset_for_tests()  # a fresh process: nothing in memory
    assert await run_pause.restore() is True
    return await _restart(started or AsyncMock())


@pytest.mark.asyncio
async def test_three_paused_restarts_in_a_row_leave_the_count_at_zero_and_the_run_is_never_lost(redis):
    _put(redis, _run())
    for n in (1, 2, 3):  # on main the third restart marks it lost
        counts = await _pause_then_restart(redis)
        assert counts["resumed"] == 1 and counts["runs"] == 0
        saved = _saved(redis, RUN)
        assert saved["status"] == "running" and saved["resume_count"] == 0 and saved["paused_resume_count"] == n


@pytest.mark.asyncio
async def test_a_paused_restart_resumes_a_run_already_at_its_limit_with_the_count_unchanged(redis):
    _put(redis, _run(resume_count=2))
    assert (await _pause_then_restart(redis))["resumed"] == 1
    assert _saved(redis, RUN)["resume_count"] == 2


@pytest.mark.asyncio
async def test_unpaused_restarts_still_reach_the_limit_and_the_run_is_lost_with_one_alert(redis):
    _put(redis, _run())
    started = AsyncMock()
    with patch.object(stl, "post_alert", return_value=True) as alert:
        for _ in range(2):
            assert (await _restart(started))["resumed"] == 1
        assert _saved(redis, RUN)["resume_count"] == 2
        assert (await _restart(started))["resumed"] == 0
    saved = _saved(redis, RUN)
    assert saved["status"] == "lost" and saved["resume_refused"] == "resume_cap_reached" and saved.get("paused_resume_count", 0) == 0
    alert.assert_called_once()


@pytest.mark.asyncio
async def test_a_paused_and_an_unpaused_restart_mix_only_the_unpaused_one_counts(redis):
    _put(redis, _run())
    await _pause_then_restart(redis)
    run_pause._reset_for_tests()
    redis.store.pop(run_pause.PAUSE_KEY)  # resumed, then an unpaused restart
    await _restart(AsyncMock())
    saved = _saved(redis, RUN)
    assert saved["resume_count"] == 1 and saved["paused_resume_count"] == 1


@pytest.mark.asyncio
async def test_the_do_not_resume_marker_still_stops_a_run_while_paused(redis):
    _put(redis, _run())
    redis.store[stl.NO_RESUME_KEY] = b"1"
    counts = await _pause_then_restart(redis)
    assert counts["resumed"] == 0 and _saved(redis, RUN)["resume_refused"] == "do_not_resume_marker"


@pytest.mark.asyncio
async def test_a_dry_run_and_a_not_resumable_run_are_still_not_resumed_while_paused(redis):
    _put(redis, _run(request=_request(dry_run=True)))
    assert (await _pause_then_restart(redis))["resumed"] == 0
    assert "dry run" in _saved(redis, RUN)["resume_refused"]


@pytest.mark.asyncio
async def test_resuming_off_still_applies_while_paused(redis, monkeypatch):
    monkeypatch.setattr(stl, "get_settings", lambda: SyncSettings(legbot_session_resume_max=0))
    _put(redis, _run())
    assert (await _pause_then_restart(redis))["resumed"] == 0
    assert _saved(redis, RUN)["resume_refused"] == "resuming_is_off"


@pytest.mark.asyncio
async def test_the_pause_is_restored_before_the_scan_in_the_lifespan_and_the_late_redis_path():
    from ddp_sync import app

    life = inspect.getsource(app.lifespan)
    assert life.index("run_pause.restore()") < life.index("stop_previous_process_session_runs()")
    late = inspect.getsource(rs_module.reconnect_until_available)
    assert late.index("run_pause.restore()") < late.index("stop_previous_process_session_runs()")


def test_status_shows_counted_and_while_paused_resumes():
    record = _run("a", resume_count=0)
    record["paused_resume_count"] = 3
    assert "resumed 3 time(s) after a restart (counted 0 of 2; 3 while paused)" in status_report.format_text(_status_data([record]))
    mixed = _run("b", resume_count=1)
    mixed["paused_resume_count"] = 1
    assert "resumed 2 time(s) after a restart (counted 1 of 2; 1 while paused)" in status_report.format_text(_status_data([mixed]))
    assert "after a restart" not in status_report.format_text(_status_data([_run("c")]))
