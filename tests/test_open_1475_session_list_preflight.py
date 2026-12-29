"""OPEN-1475: the weekly read-only pre-flight of the scrapers' session lists (pipelines/session_list_preflight.py).

The check itself is ddp-open-states' `cloud_session_list_check.py` (its own tests there, with core's real guard). Here: the launch
(collection task definition, never the database one, no login), what is alerted (a state with an unlisted session: state and
sessions named; a clean run: nothing; an empty list or no active session: reported; a pre-flight that did not run: reported),
and the schedule row (checked in on as in the live file, SYNC-313; needs the host flag AND the yaml row, Saturday, picked up by the reload). ECS, S3, Slack are
fakes: nothing here reaches the network."""

from __future__ import annotations

import io
import json
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import yaml

from ddp_sync.pipelines import session_list_preflight as slp
from ddp_sync.scheduler import DEFAULT_CONFIG_PATH, UpdateScheduler
from ddp_sync.services import jurisdiction_enrollment as je
from tests.test_openstates_archive_fargate import (
    _FARGATE_CFG,
    FakeEcsClient,
    _run_task_ok,
    _stopped,
)

ARN = "arn:aws:ecs:us-east-1:1:task/ddp-scrapers/abc"
RUN = "session-list-check-fixed"
KEY = f"working-tier/session-list-check/{RUN}/session-list-check.json"
CFG = {"cloud_path": {"fargate": {**_FARGATE_CFG, "memory_bucket": "bkt", "memory_prefix": "prod"}}}
MS_TEXT = ("Session(s) 2026 Second Extraordinary Session, 2025 First Extraordinary Session were reported by Mississippi.get_session_list() "
           "but were not found in Mississippi.legislative_sessions or Mississippi.ignored_scraped_sessions.")


class FakeS3:
    def __init__(self):
        self.objects = {}

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            raise RuntimeError("NoSuchKey")
        return {"Body": io.BytesIO(self.objects[Key])}


def doc(states, run_id=RUN):
    return {"run_id": run_id, "states": states}


@pytest.fixture
def env():
    s3, flow, alert = FakeS3(), AsyncMock(), MagicMock()
    with patch("ddp_sync.pipelines.openstates_scrape._write_flow_status", flow), \
            patch.object(slp, "post_alert", alert), \
            patch("ddp_sync.pipelines.cloud_scrape_trigger._s3_client", return_value=s3), \
            patch("ddp_sync.services.jurisdiction_enrollment.manifest_codes", return_value=["fl", "ms", "ut"]) as codes, \
            patch.object(slp, "new_run_id", return_value=RUN), \
            patch("boto3.client") as boto:
        yield SimpleNamespace(s3=s3, flow=flow, alert=alert, boto=boto, codes=codes)


def stage(env, states):
    env.s3.objects[KEY] = json.dumps(doc(states)).encode()


def ecs_for(env, describe, run_task=None):
    ecs = FakeEcsClient(run_task_response=run_task or _run_task_ok(ARN), describe_responses=describe)
    env.boto.return_value = ecs
    return ecs


# --- the launch -------------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_launch_is_on_the_collection_definition_with_no_login_and_the_manifest_live_states(env):
    ecs = ecs_for(env, [_stopped(0)])
    stage(env, {s: {"status": "clean"} for s in ("fl", "ms", "ut")})
    await slp.run_session_list_preflight_job(CFG)

    assert env.codes.call_args.args[0] == "live"  # who is checked is the manifest's, not a list here
    (call,) = ecs.run_task_calls
    assert call["taskDefinition"] == "ddp-scrapers"  # NOT ddp-scrapers-db: a check with no database must not receive the login
    override = call["overrides"]["containerOverrides"][0]
    assert override["command"] == [RUN, "fl,ms,ut"]
    envs = {e["name"]: e["value"] for e in override["environment"]}
    assert envs["RUNNER_SCRIPT"] == "cloud_session_list_check.py" and "DATABASE_URL" not in envs


# --- what is alerted --------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_state_with_an_unlisted_session_alerts_naming_the_state_and_the_sessions(env):
    ecs_for(env, [_stopped(1)])  # exit 1: some state not clean, the result is still written
    stage(env, {"fl": {"status": "clean"}, "ut": {"status": "clean"}, "ms": {"status": "mismatch", "message": MS_TEXT}})
    out = await slp.run_session_list_preflight_job(CFG)

    (call,) = env.alert.call_args_list
    text = call.args[0]
    assert "MS" in text and "2026 Second Extraordinary Session" in text and "2025 First Extraordinary Session" in text
    assert "- FL:" not in text and "- UT:" not in text  # clean states are not named
    assert call.kwargs["source"] == "session_list_preflight" and call.kwargs["dedupe_key"]
    assert out == {"success": False, "states_not_ok": ["ms"], "alerted": True}
    assert env.flow.await_args.args[1]["status"] == "attention"


@pytest.mark.asyncio
async def test_a_clean_run_sends_no_alert(env):
    ecs_for(env, [_stopped(0)])
    stage(env, {s: {"status": "clean"} for s in ("fl", "ms", "ut")})
    out = await slp.run_session_list_preflight_job(CFG)
    assert not env.alert.called
    assert out["success"] is True and env.flow.await_args.args[1]["status"] == "completed"


@pytest.mark.asyncio
async def test_an_empty_list_no_active_session_and_an_unreadable_site_are_all_reported(env):
    ecs_for(env, [_stopped(1)])
    stage(env, {"fl": {"status": "mismatch", "message": "no sessions from Florida.get_session_list()"},
                "ms": {"status": "mismatch", "message": "No active sessions on Mississippi"},
                "ut": {"status": "unreadable", "message": "ConnectionError"}})
    await slp.run_session_list_preflight_job(CFG)
    text = env.alert.call_args.args[0]
    assert "FL" in text and "no sessions from Florida" in text
    assert "MS" in text and "No active sessions on Mississippi" in text
    assert "UT" in text and "could not be read" in text and "ConnectionError" in text


@pytest.mark.asyncio
async def test_a_state_missing_from_the_result_is_not_called_clean(env):
    ecs_for(env, [_stopped(0)])
    stage(env, {"fl": {"status": "clean"}, "ms": {"status": "clean"}})  # ut absent
    await slp.run_session_list_preflight_job(CFG)
    assert "UT" in env.alert.call_args.args[0]


@pytest.mark.asyncio
async def test_a_pre_flight_that_did_not_run_is_alerted_not_silent(env):
    ecs_for(env, [], run_task={"tasks": [], "failures": [{"arn": ARN, "reason": "MISSING"}]})
    out = await slp.run_session_list_preflight_job(CFG)
    assert out["success"] is False
    assert "did not run" in env.alert.call_args.args[0] and "task did not start" in env.alert.call_args.args[0]


@pytest.mark.asyncio
async def test_a_task_that_exits_2_or_leaves_no_result_is_alerted(env):
    ecs_for(env, [_stopped(2)])
    await slp.run_session_list_preflight_job(CFG)
    assert "did not run" in env.alert.call_args.args[0]
    env.alert.reset_mock()
    ecs_for(env, [_stopped(0)])  # exit 0 but no object in S3
    await slp.run_session_list_preflight_job(CFG)
    assert "cannot read the task's result" in env.alert.call_args.args[0]


@pytest.mark.asyncio
async def test_another_runs_result_is_refused(env):
    ecs_for(env, [_stopped(0)])
    env.s3.objects[KEY] = json.dumps(doc({"fl": {"status": "clean"}}, run_id="other")).encode()
    await slp.run_session_list_preflight_job(CFG)
    assert "not this run's" in env.alert.call_args.args[0]


@pytest.mark.asyncio
async def test_no_live_state_in_the_manifest_is_reported_not_clean(env):
    env.codes.return_value = []
    ecs = ecs_for(env, [_stopped(0)])
    await slp.run_session_list_preflight_job(CFG)
    assert not ecs.run_task_calls and "no live state" in env.alert.call_args.args[0]


def test_the_live_feature_reads_the_manifests_status(tmp_path):
    je._cache.clear()
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump({
        "ut": {"status": "live"}, "ia": {"status": "scraping"}, "us": {"status": "live"}, "pa": {"status": "probing"}}))
    assert je.manifest_codes("live", str(tmp_path)) == ["usa", "ut"]


# --- the schedule row -------------------------------------------------------------------------------------------------

@pytest.fixture
def cfg_env(tmp_path, monkeypatch):
    je._cache.clear()
    monkeypatch.delenv(je.MODE_ENV, raising=False)
    entry = {"status": "live", "archive": {"enabled": True, "scheduled": True}, "enrollment": {"cloud_path": True}}
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump({"aa": entry}))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))
    return tmp_path / "sync_schedule.yaml"


def write_cfg(path, row):
    cfg = {"openstates_scrape": {"enabled": True, "timing": {}, **({"session_list_preflight": row} if row is not None else {})}}
    path.write_text(yaml.safe_dump(cfg))
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + write_cfg.n * 1_000_000))
    write_cfg.n += 1


write_cfg.n = 1


def sched(path, host_flag):
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    settings.session_list_preflight_enabled = host_flag
    s = UpdateScheduler(settings=settings, config_path=path)
    s._register_session_list_preflight_job()
    return s


def fields(s):
    j = s.scheduler.get_job("session_list_preflight")
    return None if j is None else {f.name: str(f) for f in j.trigger.fields if f.name in ("day_of_week", "hour", "minute")}


def test_the_real_yaml_row_is_enabled_as_in_the_live_file_on_saturday_before_the_sunday_window():
    cfg = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text())["openstates_scrape"]["session_list_preflight"]
    assert cfg == {"enabled": True, "day_of_week": "sat", "sync_time_utc": "13:00"}


def test_the_real_yaml_row_registers_nothing_on_a_host_without_the_host_setting():
    assert fields(sched(DEFAULT_CONFIG_PATH, False)) is None
    assert fields(sched(DEFAULT_CONFIG_PATH, True)) == {"day_of_week": "sat", "hour": "13", "minute": "0"}


@pytest.mark.parametrize("host_flag, row, registered", [
    (True, {"enabled": True, "sync_time_utc": "09:15"}, True),
    (False, {"enabled": True}, False),   # the per-host flag is off: two hosts must not both launch and alert
    (True, {"enabled": False}, False),   # the shared yaml row is off
    (True, None, False),                 # no row at all
])
def test_the_job_needs_the_host_flag_and_the_yaml_row(cfg_env, host_flag, row, registered):
    write_cfg(cfg_env, row)
    f = fields(sched(cfg_env, host_flag))
    assert (f is not None) is registered
    if registered:
        assert f == {"day_of_week": "sat", "hour": "9", "minute": "15"}  # Saturday by default, never Sunday


@pytest.mark.asyncio
async def test_a_running_scheduler_picks_up_the_row_without_a_restart(cfg_env):
    write_cfg(cfg_env, {"enabled": False})
    s = sched(cfg_env, True)
    assert fields(s) is None
    write_cfg(cfg_env, {"enabled": True, "sync_time_utc": "10:00"})
    await s._reload_sync_schedule()
    assert fields(s)["hour"] == "10"


@pytest.mark.asyncio
async def test_a_config_without_the_collection_task_definition_is_alerted_and_launches_nothing(env):
    cfg = {"cloud_path": {"fargate": {k: v for k, v in CFG["cloud_path"]["fargate"].items() if k != "task_definition"}}}
    ecs = ecs_for(env, [_stopped(0)])
    await slp.run_session_list_preflight_job(cfg)
    assert not ecs.run_task_calls and "did not run" in env.alert.call_args.args[0]
