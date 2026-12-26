"""SYNC-172 follow-up: `openstates_scrape.timing.<state>.scheduled_skip` holds ONE state's scheduled run on purpose.

Why it exists: a scheduled Minnesota run must not fire until the vote-import fix (OPEN-1784) is live (prod report 66c6a0b1: a
re-import deleted 199 Senate vote events), and manifest `status: paused` would also drop the state from the broker's hourly check,
the polls, the "new data" signal and the coverage list. The key lives in `timing` (the one per-state map allowed, SYNC-157),
the code names no state, the manifest is never touched, and a manual trigger never reads it. A temp file stands in for
sync_schedule.yaml and a temp manifest for ddp-open-states; the REAL file supplies the Minnesota entry.
"""

from __future__ import annotations

import importlib.util
import os
import pathlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync import status_report
from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.triggers import router
from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.scheduler import DEFAULT_CONFIG_PATH, UpdateScheduler
from ddp_sync.services import jurisdiction_enrollment as je

REAL = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text())["openstates_scrape"]
SKIP = "held for a test"
ENTRY = {"floor": "weekly", "day": "tuesday", "start_utc": "13:00"}


def _write(path, timing):
    block = {"enabled": True, "timing": timing, "dynamic_cadence": {"enabled": True, "review_time_utc": "00:30", "startup_review_delay_s": 300}}
    path.write_text(yaml.safe_dump({"openstates_scrape": block}))
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + _write.n * 1_000_000))  # a rewrite must look changed
    _write.n += 1


_write.n = 1


def _manifest(tmp_path, monkeypatch, **statuses):
    je._cache.clear()
    je._logged.clear()
    monkeypatch.delenv(je.MODE_ENV, raising=False)
    entry = lambda s: {"status": s, "archive": {"enabled": True, "scheduled": True}, "enrollment": {"cloud_path": True}}
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump({c: entry(s) for c, s in statuses.items()}))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))


@pytest.fixture
def env(tmp_path, monkeypatch):
    """aa and bb are live and scheduled; mm is live with scheduled_skip; the file is a temp copy."""
    _manifest(tmp_path, monkeypatch, aa="live", bb="live", mm="live")
    cfg = tmp_path / "sync_schedule.yaml"
    _write(cfg, {"aa": dict(ENTRY), "bb": {**ENTRY, "day": "monday"}, "mm": {**ENTRY, "scheduled_skip": SKIP}})
    return cfg


def _sched(cfg) -> UpdateScheduler:
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    sched = UpdateScheduler(settings=settings, config_path=cfg)
    sched._register_openstates_scrape_jobs(None)
    return sched


def _ids(sched):
    return {j.id for j in sched.scheduler.get_jobs() if j.id.startswith("openstates_scrape_")}


def _warnings(logs, event):
    return [e for e in logs if e["event"] == event and e["log_level"] == "warning"]


def test_registration_gives_a_skipped_state_no_job_and_the_others_theirs(env):
    sched = _sched(env)
    assert _ids(sched) == {"openstates_scrape_aa", "openstates_scrape_bb"}
    assert sched._scheduled_skipped.keys() == {"mm"} and SKIP in sched._scheduled_skipped["mm"]


def test_no_key_an_empty_key_or_false_is_todays_behaviour(env):
    for value in (None, "", False, 0):
        _write(env, {"aa": dict(ENTRY), "bb": dict(ENTRY), "mm": {**ENTRY, "scheduled_skip": value}})
        sched = _sched(env)
        assert _ids(sched) == {"openstates_scrape_aa", "openstates_scrape_bb", "openstates_scrape_mm"}, value
        assert sched._scheduled_skipped == {}
    _write(env, {"aa": dict(ENTRY), "bb": dict(ENTRY), "mm": dict(ENTRY)})  # key absent
    assert _ids(_sched(env)) == {"openstates_scrape_aa", "openstates_scrape_bb", "openstates_scrape_mm"}


def test_true_with_no_reason_also_skips_and_says_no_reason_given(env):
    _write(env, {"aa": dict(ENTRY), "mm": {**ENTRY, "scheduled_skip": True}})  # bb has no entry: the default
    sched = _sched(env)
    assert _ids(sched) == {"openstates_scrape_aa", "openstates_scrape_bb"} and "no reason given" in sched._scheduled_skipped["mm"]


@pytest.mark.parametrize("value, said", [("   ", "no reason given"), (1, "unsupported value 1"), (["x"], "unsupported value ['x']"),
                                         ("false", "false")])
def test_an_unusual_value_fails_closed_and_the_reason_says_what_it_was(env, value, said):
    """A safety hold must not lapse on a typo: any truthy value holds the state (a string is always a reason, even "false";
    to release, delete the key or write false), and the reason line shows what was read."""
    _write(env, {"aa": dict(ENTRY), "mm": {**ENTRY, "scheduled_skip": value}})
    sched = _sched(env)
    assert "openstates_scrape_mm" not in _ids(sched) and said in sched._scheduled_skipped["mm"]


def test_registration_logs_one_loud_warning_per_skipped_state(env):
    with structlog.testing.capture_logs() as logs:
        _sched(env)
    w = _warnings(logs, "scheduled_scrape_skipped_by_config")
    assert len(w) == 1 and w[0]["state"] == "mm" and w[0]["reason"] == "scheduled_skip" and SKIP in w[0]["detail"]


@pytest.mark.asyncio
async def test_the_cadence_review_leaves_a_skipped_state_without_a_job_even_when_it_would_go_nightly(env):
    sched = _sched(env)
    store = MagicMock()
    store.get_scrape_cadence = AsyncMock(side_effect=lambda j: "nightly")  # a stored override for every state, mm included
    store.get_run_history = AsyncMock(return_value=[])
    store.set_scrape_cadence = AsyncMock(return_value=True)
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store), \
            structlog.testing.capture_logs() as logs:
        result = await sched._run_cadence_review()
    assert result["success"]
    assert _ids(sched) == {"openstates_scrape_aa", "openstates_scrape_bb"}  # re-registered nightly, mm still absent
    assert "day_of_week" not in str(sched.scheduler.get_job("openstates_scrape_aa").trigger)
    w = _warnings(logs, "scheduled_scrape_skipped_by_config")
    assert w and all(x["state"] == "mm" for x in w) and any(x.get("at") == "cadence_review" for x in w)


@pytest.mark.asyncio
async def test_a_job_a_state_already_had_is_removed_when_the_key_is_added_and_comes_back_when_it_is_removed(env, tmp_path):
    _write(env, {"aa": dict(ENTRY), "bb": dict(ENTRY), "mm": dict(ENTRY)})
    sched = _sched(env)
    assert "openstates_scrape_mm" in _ids(sched)
    _write(env, {"aa": dict(ENTRY), "bb": dict(ENTRY), "mm": {**ENTRY, "scheduled_skip": SKIP}})
    changed = await sched._reload_sync_schedule()  # SYNC-232: the running service re-reads the file, no restart
    assert "openstates_scrape_mm" not in _ids(sched) and "openstates_scrape_mm" in changed
    assert sched._scheduled_skipped.keys() == {"mm"}  # what /schedule reports follows the file
    _write(env, {"aa": dict(ENTRY), "bb": dict(ENTRY), "mm": dict(ENTRY)})  # the way back: delete the key
    changed = await sched._reload_sync_schedule()
    assert "openstates_scrape_mm" in _ids(sched) and "openstates_scrape_mm" in changed
    assert sched._scheduled_skipped == {}


@pytest.mark.asyncio
async def test_an_unchanged_skipped_state_does_not_re_register_every_minute(env):
    sched = _sched(env)
    with patch.object(sched, "_register_openstates_scrape_jobs") as reg:
        for _ in range(3):
            assert await sched._reload_sync_schedule() == []
    reg.assert_not_called()


def test_a_listed_state_the_manifest_does_not_scrape_warns_and_does_not_crash(env, tmp_path, monkeypatch):
    _manifest(tmp_path, monkeypatch, aa="live", bb="live", mm="paused")  # mm is no longer scraped
    with structlog.testing.capture_logs() as logs:
        sched = _sched(env)
    assert _ids(sched) == {"openstates_scrape_aa", "openstates_scrape_bb"}
    w = _warnings(logs, "scheduled_skip_ignored_state_not_scraped")
    assert [x["state"] for x in w] == ["mm"] and sched._scheduled_skipped == {}
    _write(env, {"aa": dict(ENTRY), "zz": {**ENTRY, "scheduled_skip": SKIP}})  # not in the manifest at all
    with structlog.testing.capture_logs() as logs:
        assert _ids(_sched(env)) == {"openstates_scrape_aa", "openstates_scrape_bb"}
    assert [x["state"] for x in _warnings(logs, "scheduled_skip_ignored_state_not_scraped")] == ["zz"]


def test_the_schedule_output_lists_the_skipped_state_with_its_reason(env):
    sched = _sched(env)
    jobs = [SimpleNamespace(id=j.id, name=j.name, next_run_time=None, trigger=j.trigger) for j in sched.scheduler.get_jobs()]
    live = SimpleNamespace(scheduler=SimpleNamespace(running=True, get_jobs=lambda: jobs),
                           _openstates_cadence=sched._openstates_cadence, _scheduled_skipped=sched._scheduled_skipped)
    with patch("ddp_sync.scheduler.get_scheduler", return_value=live):
        out = status_report.scheduled_jobs()
    assert out["scheduled_skipped"].keys() == {"mm"} and SKIP in out["scheduled_skipped"]["mm"]
    assert not any(j["id"] == "openstates_scrape_mm" for j in out["jobs"])


def _job_report():
    spec = importlib.util.spec_from_file_location("job_report", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "scheduled_state_jobs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_job_report_names_the_skipped_state_as_held_on_purpose(env, monkeypatch):
    monkeypatch.setattr("ddp_sync.scheduler.DEFAULT_CONFIG_PATH", env)
    lines, unexpected = _job_report().report(allow_held=("mm",))
    assert any(x.startswith("held mm ") and "skipped on purpose" in x and SKIP in x for x in lines)
    assert not any(x.startswith("scheduled mm") for x in lines) and unexpected == []
    assert _job_report().report()[1] == ["mm"]  # not named in --allow-held: exit status 1


def test_a_skipped_state_is_not_drift_for_the_daily_drift_check(env, tmp_path):
    config = yaml.safe_load(env.read_text())
    assert je.config_disagreements(config, str(tmp_path)) == []  # mm keeps its timing entry and the manifest still scrapes it


def _post(target, config):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    scheduler = SimpleNamespace(_sync_config={"openstates_scrape": config, "openstates_archive": {}})
    with (
        patch("ddp_sync.scheduler.get_scheduler", return_value=scheduler),
        patch("ddp_sync.api.routes.triggers._run_state_pipeline_in_background", new=AsyncMock()) as pipeline,
        patch("ddp_sync.pipelines.openstates_scrape.people_check_refusal", new=AsyncMock(return_value=None)),
        patch("ddp_sync.services.redis_store.acquire_state_lock", new=AsyncMock(return_value="tok")),
    ):
        resp = TestClient(app).post(f"/trigger/openstates-scrape/{target}")
    return resp, pipeline


def test_a_manual_trigger_of_a_skipped_state_still_runs_it(env):
    config = yaml.safe_load(env.read_text())["openstates_scrape"]
    assert scrape.scheduled_skip_reason(config, "mm")
    resp, pipeline = _post("mm", config)
    assert resp.status_code == 202 and resp.json() == {"status": "started", "target": "mm"}
    pipeline.assert_awaited_once()


def test_the_real_file_holds_no_state_and_schedules_every_timed_state_including_massachusetts_and_minnesota(tmp_path, monkeypatch):
    """SYNC-285 (Ramon at prod, 2026-12-21: "Release both"): the ma and mn holds are gone; the mechanism (tests above) is not."""
    assert {j for j, e in REAL["timing"].items() if isinstance(e, dict) and e.get("scheduled_skip")} == set()
    _manifest(tmp_path, monkeypatch, **{("us" if j == "usa" else j): "live" for j in REAL["timing"]})
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    sched = UpdateScheduler(settings=settings, config_path=DEFAULT_CONFIG_PATH)
    sched._register_openstates_scrape_jobs(None)
    assert _ids(sched) == {f"openstates_scrape_{j}" for j in REAL["timing"]}
    assert sched._scheduled_skipped == {}
    # the scheduled set grew by exactly ma and mn: 52 timed states, 50 of them scheduled on main before this change
    assert len(_ids(sched)) == 52 and len(_ids(sched) - {"openstates_scrape_ma", "openstates_scrape_mn"}) == 50
    # the slots the file gives them: ma Monday 12:00 UTC (weekly floor), mn Tuesday 13:00 UTC (weekly floor)
    for j, dow, hour in (("ma", "mon", "12"), ("mn", "tue", "13")):
        f = {x.name: str(x) for x in sched.scheduler.get_job(f"openstates_scrape_{j}").trigger.fields}
        assert (f["day_of_week"], f["hour"], f["minute"]) == (dow, hour, "0")
