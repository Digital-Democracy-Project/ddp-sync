"""SYNC-232: a running scheduler re-reads sync_schedule.yaml, so a new timing entry or day takes effect without a restart.

The scheduler loaded the file once in __init__; the manifest-set check (SYNC-156) ran only inside the daily cadence review
and read that old copy, so a timing entry added after start-up (SYNC-223/231) never reached a running process (prod 12-03: no
jobs for mn, ak, sd). A temp file stands in for sync_schedule.yaml and a temp manifest for ddp-open-states.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
import yaml

from ddp_sync.scheduler import SCHEDULE_RELOAD_JOB_ID, UpdateScheduler
from ddp_sync.services import jurisdiction_enrollment as je

pytestmark = pytest.mark.asyncio


def _write(path, timing, **other):
    cfg = {"openstates_scrape": {"enabled": True, "timing": timing}, **other}
    path.write_text(yaml.safe_dump(cfg))
    # a rewrite within the same clock tick and size would look unchanged: move the mtime on every write
    st = path.stat()
    import os

    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + _write.n * 1_000_000))
    _write.n += 1


_write.n = 1


@pytest.fixture
def env(tmp_path, monkeypatch):
    je._cache.clear()
    je._logged.clear()
    monkeypatch.delenv(je.MODE_ENV, raising=False)
    entry = {"status": "scraping", "archive": {"enabled": True, "scheduled": True}, "enrollment": {"cloud_path": True}}
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump({"aa": entry, "bb": entry}))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))
    cfg = tmp_path / "sync_schedule.yaml"
    _write(cfg, {"aa": {"floor": "weekly", "day": "sunday", "start_utc": "02:00"}})  # bb is held: no entry yet
    return cfg


def _sched(cfg) -> UpdateScheduler:
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    sched = UpdateScheduler(settings=settings, config_path=cfg)
    sched._register_openstates_scrape_jobs(None)
    return sched


def _trigger(sched, state):
    job = sched.scheduler.get_job(f"openstates_scrape_{state}")
    if job is None:
        return None
    f = {x.name: str(x) for x in job.trigger.fields}
    return f["day_of_week"], f["hour"], f["minute"]


async def test_a_new_timing_entry_schedules_a_held_state_without_a_restart(env):
    sched = _sched(env)
    assert _trigger(sched, "aa") == ("sun", "2", "0") and _trigger(sched, "bb") is None  # held, as SYNC-223 says
    _write(env, {"aa": {"floor": "weekly", "day": "sunday", "start_utc": "02:00"},
                 "bb": {"floor": "weekly", "day": "tuesday", "start_utc": "12:00"}})
    changed = await sched._reload_sync_schedule()
    assert _trigger(sched, "bb") == ("tue", "12", "0")
    assert _trigger(sched, "aa") == ("sun", "2", "0")  # the state already scheduled keeps its trigger
    assert "openstates_scrape_bb" in changed


async def test_a_changed_day_moves_an_existing_state(env):
    sched = _sched(env)
    _write(env, {"aa": {"floor": "weekly", "day": "friday", "start_utc": "05:30"}})
    await sched._reload_sync_schedule()
    assert _trigger(sched, "aa") == ("fri", "5", "30")


async def test_an_unchanged_file_and_a_held_state_register_nothing_again(env):
    sched = _sched(env)
    with patch.object(sched, "_register_openstates_scrape_jobs") as reg:
        for _ in range(3):
            assert await sched._reload_sync_schedule() == []
    reg.assert_not_called()  # bb is held (no entry): it is not "missing", so no re-registration every minute


@pytest.mark.parametrize("bad", [
    "openstates_scrape: [unclosed\n  : :",                       # not YAML
    "just a string",                                              # not a mapping
    "{}",                                                         # no openstates_scrape block
    "openstates_scrape: {}",                                      # an empty one
])
async def test_a_bad_file_leaves_every_job_as_it_was_and_is_not_re_read_until_it_changes(env, bad):
    sched = _sched(env)
    before = {j.id: str(j.trigger) for j in sched.scheduler.get_jobs()}
    env.write_text(bad)
    with patch.object(sched, "_read_reloadable_blocks", wraps=sched._read_reloadable_blocks) as read:
        await sched._reload_sync_schedule()
        await sched._reload_sync_schedule()
    assert {j.id: str(j.trigger) for j in sched.scheduler.get_jobs()} == before
    assert read.call_count == 1  # logged once for this version of the file, not every minute
    _write(env, {"aa": {"floor": "weekly", "day": "monday", "start_utc": "03:00"}})  # fixed: picked up
    await sched._reload_sync_schedule()
    assert _trigger(sched, "aa") == ("mon", "3", "0")


async def test_a_removed_per_state_list_is_refused(env):
    sched = _sched(env)
    before = _trigger(sched, "aa")
    cfg = {"openstates_scrape": {"enabled": True, "timing": {"aa": {"floor": "weekly", "day": "monday", "start_utc": "03:00"}},
                                 "cloud_path": {"jurisdictions": ["aa"]}}}  # SYNC-157: a list that moved to the manifest
    env.write_text(yaml.safe_dump(cfg))
    await sched._reload_sync_schedule()
    assert _trigger(sched, "aa") == before


async def test_a_change_to_another_block_is_not_applied(env):
    sched = _sched(env)
    _write(env, {"aa": {"floor": "weekly", "day": "sunday", "start_utc": "02:00"}}, bill_sync={"sync_time_utc": "09:09"})
    with patch.object(sched, "_register_openstates_scrape_jobs") as reg:
        await sched._reload_sync_schedule()
    reg.assert_not_called()
    assert "bill_sync" not in sched._sync_config or sched._sync_config["bill_sync"].get("sync_time_utc") != "09:09"


async def test_a_pipeline_that_is_running_is_not_cancelled_by_a_reload(env):
    started, release, finished, calls = asyncio.Event(), asyncio.Event(), [], []

    async def fake_pipeline(jurisdiction, config, archive_config):
        calls.append(jurisdiction)
        started.set()
        await release.wait()
        finished.append(jurisdiction)
        return {"success": True}

    with patch("ddp_sync.pipelines.openstates_scrape.run_state_pipeline", fake_pipeline):
        sched = _sched(env)
        sched.scheduler.start()
        try:
            sched.scheduler.get_job("openstates_scrape_aa").modify(next_run_time=datetime.now(UTC))
            await asyncio.wait_for(started.wait(), 10)
            # the file changes AND the state is no longer scheduled on this day: its job is replaced in place
            _write(env, {"aa": {"floor": "weekly", "day": "friday", "start_utc": "05:30"}})
            await sched._reload_sync_schedule()
            assert _trigger(sched, "aa") == ("fri", "5", "30")
            assert finished == []  # still running
            # the replaced job comes due again while the first run is still going: it must not start a second one
            sched.scheduler.get_job("openstates_scrape_aa").modify(next_run_time=datetime.now(UTC))
            await asyncio.sleep(1.2)
            assert calls == ["aa"]  # one invocation only: max_instances is counted by job id, not by job object
            release.set()
            await asyncio.sleep(0.2)
            assert finished == ["aa"]  # it ran to the end, uncancelled
            assert _trigger(sched, "aa") == ("fri", "5", "30")  # and its future schedule is the new one
            assert [j.id for j in sched.scheduler.get_jobs() if j.id == "openstates_scrape_aa"] == ["openstates_scrape_aa"]
        finally:
            sched.scheduler.shutdown(wait=False)


async def test_the_reload_job_is_registered_by_start_with_its_own_id(env):
    sched = _sched(env)
    sched._register_sync_schedule_reload_job()
    job = sched.scheduler.get_job(SCHEDULE_RELOAD_JOB_ID)
    assert job is not None and job.max_instances == 1


async def test_a_file_that_changes_while_it_is_read_is_not_applied_and_the_final_version_is(env):
    sched = _sched(env)
    half = {"openstates_scrape": {"enabled": True, "timing": {}}}  # valid YAML, but a rewrite in progress: no entry for aa
    final = {"aa": {"floor": "weekly", "day": "friday", "start_utc": "05:30"}}
    real_load = yaml.safe_load
    _write(env, {})  # the writer has begun: the file now holds the half version

    def load_during_a_rewrite(stream):
        _write(env, final)  # the writer finishes while we read: the stamp moves under us
        return half

    with patch("ddp_sync.scheduler.yaml.safe_load", load_during_a_rewrite):
        await sched._reload_sync_schedule()
    assert _trigger(sched, "aa") == ("sun", "2", "0")  # the half-written content was NOT applied
    assert sched._config_stamp_loaded != sched._config_stamp()  # and the version was not marked done
    assert yaml.safe_load is real_load
    await sched._reload_sync_schedule()  # next tick reads the settled file
    assert _trigger(sched, "aa") == ("fri", "5", "30")


async def test_a_failed_registration_is_retried_at_the_next_tick(env):
    sched = _sched(env)
    _write(env, {"aa": {"floor": "weekly", "day": "friday", "start_utc": "05:30"}})
    with patch.object(sched, "_register_openstates_scrape_jobs", side_effect=RuntimeError("boom")):
        assert await sched._reload_sync_schedule() == []
    assert _trigger(sched, "aa") == ("sun", "2", "0") and sched._reload_pending  # nothing lost, nothing marked done
    await sched._reload_sync_schedule()
    assert _trigger(sched, "aa") == ("fri", "5", "30") and not sched._reload_pending


async def test_a_parse_error_caused_by_a_rewrite_in_progress_is_not_logged_or_committed(env):
    sched = _sched(env)
    final = {"aa": {"floor": "weekly", "day": "friday", "start_utc": "05:30"}}
    _write(env, {})

    def raise_during_a_rewrite(stream):
        _write(env, final)  # the stamp moves while the parser chokes on the half file
        raise yaml.YAMLError("half a file")

    with patch("ddp_sync.scheduler.yaml.safe_load", raise_during_a_rewrite), patch("ddp_sync.scheduler.logger") as log:
        await sched._reload_sync_schedule()
    log.error.assert_not_called()
    assert _trigger(sched, "aa") == ("sun", "2", "0") and sched._config_stamp_loaded != sched._config_stamp()
    await sched._reload_sync_schedule()
    assert _trigger(sched, "aa") == ("fri", "5", "30")


async def test_an_unreadable_manifest_keeps_the_reload_pending_until_it_can_be_read(env):
    sched = _sched(env)
    _write(env, {"aa": {"floor": "weekly", "day": "friday", "start_utc": "05:30"}})
    with patch("ddp_sync.pipelines.openstates_scrape.enrolled_scrape_states", return_value=None):
        await sched._reload_sync_schedule()
    assert sched._reload_pending and _trigger(sched, "aa") == ("sun", "2", "0")
    await sched._reload_sync_schedule()
    assert not sched._reload_pending and _trigger(sched, "aa") == ("fri", "5", "30")
