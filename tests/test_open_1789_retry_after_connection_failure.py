"""OPEN-1789: a SCHEDULED state scrape that ends on a connection failure (the collection never reached the source site) is
tried ONCE more later. One generic rule: no test, config line or module names a state (aa and bb are stand-ins).

Redis, ECS, CloudWatch Logs and the alerts are fakes; the scheduler is the real UpdateScheduler (not started) and a temp file
stands in for sync_schedule.yaml. Nothing leaves the process.
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog
import yaml

from ddp_sync import status_report
from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.pipelines import scrape_retry
from ddp_sync.scheduler import UpdateScheduler
from ddp_sync.services import jurisdiction_enrollment as je
from tests.test_cloud_scrape_trigger import (
    FakeEcsClient,
    FakeSubprocessResult,
    _fargate_config,
    _stopped_response,
)
from tests.test_sync_153_archive_after_scrape_only import FakeRedis

DAY = "2026-12-21"
CONNECT = {"success": False, "error": "exit_code_1", "connection_failure": True, "jurisdiction": "aa"}
OTHER = {"success": False, "error": "exit_code_1", "jurisdiction": "aa"}  # failed, but not on a connection failure
OK = {"success": True, "jurisdiction": "aa"}


class Redis(FakeRedis):
    """FakeRedis plus the three calls the retry record uses (get, set with keepttl)."""

    async def set(self, key, value, nx=False, ex=None, keepttl=False):
        if nx and key in self.data:
            return None
        self.data[key] = value
        if not keepttl:
            self.ttl[key] = ex
        return True

    async def get(self, key):
        return self.data.get(key)


def _failed(*results, archived=None):
    return scrape.PipelineFailed("aa", list(results), archived)


def _write(path, timing, **block):
    path.write_text(yaml.safe_dump({"openstates_scrape": {"enabled": True, "timing": timing, **block}}))


def _start_in(hours):
    t = datetime.now(UTC) + timedelta(hours=hours)
    return f"{t:%H:%M}"


@pytest.fixture
def redis():
    r = Redis()
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=SimpleNamespace(_client=r)):
        yield r


@pytest.fixture
def alerts():
    with patch("ddp_sync.slack_alerts.post_alert") as post:
        yield post


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    je._cache.clear()
    je._logged.clear()
    monkeypatch.delenv(je.MODE_ENV, raising=False)
    entry = {"status": "live", "archive": {"enabled": True, "scheduled": True}, "enrollment": {"cloud_path": True}}
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump({"aa": entry, "mm": entry}))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))
    return tmp_path


def _sched(tmp_path, *, aa_start_hours=18, **block) -> UpdateScheduler:
    """aa: nightly, next run about `aa_start_hours` from now. mm: held by scheduled_skip."""
    cfg = tmp_path / "sync_schedule.yaml"
    _write(cfg, {"aa": {"floor": "nightly", "start_utc": _start_in(aa_start_hours)},
                 "mm": {"floor": "nightly", "start_utc": "03:00", "scheduled_skip": "held for a test"}}, **block)
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    sched = UpdateScheduler(settings=settings, config_path=cfg)
    sched._register_openstates_scrape_jobs(None)
    return sched


def _retry_jobs(sched):
    return [j for j in sched.scheduler.get_jobs() if j.id.startswith("scrape_retry_")]


def _events(logs, event):
    return [e for e in logs if e["event"] == event]


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------- the rule (the signature and the run)

def test_only_a_run_whose_every_session_failed_on_a_connection_failure_and_loaded_nothing_counts():
    assert scrape_retry.is_connection_failure_run([CONNECT], None)
    assert scrape_retry.is_connection_failure_run([CONNECT, CONNECT], None)
    assert not scrape_retry.is_connection_failure_run([OTHER], None)                # a data/parse/load failure
    assert not scrape_retry.is_connection_failure_run([CONNECT, OTHER], None)       # one session failed another way
    assert not scrape_retry.is_connection_failure_run([CONNECT, OK], None)          # a session loaded something
    assert not scrape_retry.is_connection_failure_run([CONNECT], False)             # an archive ran: data was collected
    assert not scrape_retry.is_connection_failure_run([], None)
    assert not scrape_retry.is_connection_failure_run([{**CONNECT, "success": True}], None)


def test_the_markers_name_connection_failures_only():
    for text in ("requests.exceptions.ConnectTimeout: HTTPSConnectionPool(host='x', port=443)",
                 "urllib3.exceptions.ConnectTimeoutError: Connection to x timed out. (connect timeout=15)",
                 "httpx.ConnectTimeout", "NewConnectionError('Failed to establish a new connection: [Errno 111]')"):
        assert scrape_retry.log_shows_connection_failure(text), text
    for text in ("ReadTimeout: read timeout=60", "HTTPError: 503 Server Error", "ValueError: bad bill number", "", None):
        assert not scrape_retry.log_shows_connection_failure(text), text


def test_the_settings_default_on_and_ignore_a_bad_delay():
    assert scrape_retry.retry_settings(None) == (True, 720)
    assert scrape_retry.retry_settings({"retry_after_connection_failure": {"enabled": False}}) == (False, 720)
    assert scrape_retry.retry_settings({"retry_after_connection_failure": {"delay_minutes": 90}}) == (True, 90)
    for bad in (0, -5, "soon", 1.5, True):
        assert scrape_retry.retry_settings({"retry_after_connection_failure": {"delay_minutes": bad}}) == (True, 720)


# ---------------------------------------------------------------- the signature, from the collection task's own log

def _collection(exit_code, log_text=None, log_error=None):
    ecs = FakeEcsClient(run_task_response={"tasks": [{"taskArn": "arn:aws:ecs:r:1:task/c/abc"}], "failures": []},
                        describe_responses=[_stopped_response(exit_code=exit_code)])
    logs = MagicMock()
    if log_error:
        logs.get_log_events.side_effect = log_error
    else:
        logs.get_log_events.return_value = {"events": [{"timestamp": 1, "message": m} for m in (log_text or "").splitlines()]}
    with (patch("ddp_sync.pipelines.cloud_scrape_trigger.resolve_rds_database_url", return_value=("postgresql://rds/x", "")),
          patch("ddp_sync.pipelines.cloud_scrape_trigger.time.sleep"),
          patch("ddp_sync.pipelines.cloud_scrape_trigger._newest_log_line_s", return_value=None),
          patch("ddp_sync.pipelines.openstates_scrape._alert_scrape_failure")):
        result = cst.run_cloud_scrape("aa", None, "/x", _fargate_config(), ecs_client=ecs, logs_client=logs,
                                      subprocess_runner=lambda cmd, env: FakeSubprocessResult(returncode=0))
    return result, logs


def test_a_collection_that_exits_1_on_a_connect_timeout_is_flagged():
    result, logs = _collection(1, "scrape start\nrequests.exceptions.ConnectTimeout: connect timeout=15\nERROR: aa scrape failed, exit 1")
    assert result["success"] is False and result["connection_failure"] is True
    assert logs.get_log_events.call_args.kwargs["startFromHead"] is False  # the log's END, one read


def test_other_collection_failures_are_not_flagged():
    for exit_code, text in ((1, "HTTPError: 503 Server Error"),                                  # a source error
                            (1, "ConnectTimeout ... waf block detected"),                        # a block, whatever else it says
                            (1, ""),                                                              # nothing in the log
                            (90, "ConnectTimeout")):                                              # the collector's do-not-retry exit
        result, logs = _collection(exit_code, text)
        assert result["success"] is False and "connection_failure" not in result, (exit_code, text)
        if exit_code == 90:
            logs.get_log_events.assert_not_called()  # the log is not even read for it


def test_an_unreadable_log_is_never_read_as_a_connection_failure():
    result, _ = _collection(1, log_error=RuntimeError("AccessDenied"))
    assert result["success"] is False and "connection_failure" not in result


# ---------------------------------------------------------------- the scheduled run schedules ONE retry

def test_a_scheduled_connection_failure_schedules_one_retry_at_the_configured_delay(manifest, redis, alerts):
    before = datetime.now(UTC)
    with patch.object(scrape, "run_state_pipeline", AsyncMock(side_effect=_failed(CONNECT))):  # the job captures it when registered
        sched = _sched(manifest, retry_after_connection_failure={"enabled": True, "delay_minutes": 90})
    wrapper = sched.scheduler.get_job("openstates_scrape_aa").func
    with structlog.testing.capture_logs() as logs, pytest.raises(scrape.PipelineFailed):  # the run's own failure still propagates
        _run(wrapper())
    [job] = _retry_jobs(sched)
    assert job.id == "scrape_retry_aa" and job.kwargs == {"state": "aa", "day": job.kwargs["day"]}
    due = job.trigger.run_date
    assert timedelta(minutes=89) < due - before < timedelta(minutes=91)
    [record] = [json.loads(v) for k, v in redis.data.items() if k.startswith("ddp:sync:scrape_retry:aa:")]
    assert record["status"] == "pending" and record["attempt"] == 1 and record["due_at"] == due.isoformat()
    assert next(iter(redis.ttl.values())) == 48 * 3600
    assert len(_events(logs, "scrape_retry_scheduled")) == 1
    [(args, kwargs)] = [c for c in alerts.call_args_list]
    assert "tried once more" in args[0] and f"{due:%H:%M} UTC" in args[0] and kwargs["source"] == "openstates_scrape.retry"


def test_the_retry_survives_the_reload_and_the_cadence_review(manifest, redis, alerts):
    """Its job id must not start with `openstates_scrape_`: every re-registration removes those that are not a wanted state."""
    sched = _sched(manifest)
    _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    assert [j.id for j in _retry_jobs(sched)] == ["scrape_retry_aa"]
    sched._register_openstates_scrape_jobs({})  # what the cadence review and the SYNC-232 reload call
    assert [j.id for j in _retry_jobs(sched)] == ["scrape_retry_aa"]


def test_a_run_that_finished_schedules_nothing(manifest, redis, alerts):
    with patch.object(scrape, "run_state_pipeline", AsyncMock(return_value={"success": True})):
        sched = _sched(manifest)
    wrapper = sched.scheduler.get_job("openstates_scrape_aa").func
    _run(wrapper())
    assert _retry_jobs(sched) == [] and redis.data == {}


@pytest.mark.parametrize("failed", [
    _failed(OTHER),                    # failed on data, a load or a WAF block
    _failed(CONNECT, OTHER),           # one session failed another way
    _failed(CONNECT, OK),              # one session already loaded
    _failed(CONNECT, archived=False),  # the archive ran (so data was collected)
])
def test_a_failure_that_is_not_a_connection_failure_schedules_nothing(manifest, redis, alerts, failed):
    sched = _sched(manifest)
    with structlog.testing.capture_logs() as logs:
        _run(sched._maybe_schedule_scrape_retry("aa", DAY, failed, sched._sync_config["openstates_scrape"]))
    assert _retry_jobs(sched) == [] and redis.data == {}
    assert _events(logs, "scrape_retry_skipped")[0]["reason"] == "not_a_connection_failure"


def test_a_second_failure_is_final_and_a_repeat_of_the_same_day_adds_nothing(manifest, redis, alerts):
    sched = _sched(manifest)
    cfg = sched._sync_config["openstates_scrape"]
    _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), cfg))
    assert len(_retry_jobs(sched)) == 1
    # the retry runs and fails on a connection failure again: no third attempt, an alert says so
    with patch.object(scrape, "run_state_pipeline", AsyncMock(side_effect=_failed(CONNECT))), structlog.testing.capture_logs() as logs:
        _run(sched._run_scrape_retry("aa", DAY))
    assert len(_events(logs, "scrape_retry_failed_again")) == 1
    assert _retry_jobs(sched) == [] or all(j.kwargs["day"] == DAY for j in _retry_jobs(sched))
    assert json.loads(redis.data[scrape_retry.record_key("aa", DAY)])["status"] == "failed"
    assert "retry failed too" in alerts.call_args.args[0]
    # the same scheduled day failing again (a restart re-firing the job, a second trigger): the record says it was used
    sched.scheduler.remove_job("scrape_retry_aa")
    with structlog.testing.capture_logs() as logs:
        _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), cfg))
    assert _retry_jobs(sched) == []
    assert _events(logs, "scrape_retry_skipped")[0]["reason"] == "already_attempted"


def test_no_retry_without_a_record_store(manifest, alerts):
    sched = _sched(manifest)
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=SimpleNamespace(_client=None)), \
            structlog.testing.capture_logs() as logs:
        _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    assert _retry_jobs(sched) == [] and _events(logs, "scrape_retry_skipped")[0]["reason"] == "redis_unavailable"


def test_the_off_switch(manifest, redis, alerts):
    sched = _sched(manifest, retry_after_connection_failure={"enabled": False})
    with structlog.testing.capture_logs() as logs:
        _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    assert _retry_jobs(sched) == [] and redis.data == {} and _events(logs, "scrape_retry_skipped")[0]["reason"] == "disabled"


# ---------------------------------------------------------------- the next scheduled run, the lock, a held state

def test_a_retry_that_would_land_after_the_next_scheduled_run_is_dropped(manifest, redis, alerts):
    sched = _sched(manifest, aa_start_hours=12, retry_after_connection_failure={"delay_minutes": 13 * 60})
    with structlog.testing.capture_logs() as logs:
        _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    assert _retry_jobs(sched) == []
    assert redis.data == {}  # nothing was used up: the record is only written for a retry that is scheduled
    assert _events(logs, "scrape_retry_skipped")[0]["reason"] == "next_run_sooner"
    sched2 = _sched(manifest, aa_start_hours=12, retry_after_connection_failure={"delay_minutes": 11 * 60})
    _run(sched2._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched2._sync_config["openstates_scrape"]))
    assert len(_retry_jobs(sched2)) == 1


def test_a_state_held_by_scheduled_skip_gets_no_retry(manifest, redis, alerts):
    sched = _sched(manifest)
    assert "mm" in sched._scheduled_skipped
    with structlog.testing.capture_logs() as logs:
        _run(sched._maybe_schedule_scrape_retry("mm", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    assert _retry_jobs(sched) == [] and redis.data == {}
    assert _events(logs, "scrape_retry_skipped")[0]["reason"] == "state_not_scheduled"


def test_a_hold_added_after_the_retry_was_scheduled_stops_it(manifest, redis, alerts):
    sched = _sched(manifest)
    _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    sched._scheduled_skipped["aa"] = "held later"  # what a re-registration does when scheduled_skip is added
    with patch.object(scrape, "run_state_pipeline", AsyncMock()) as run, structlog.testing.capture_logs() as logs:
        _run(sched._run_scrape_retry("aa", DAY))
    run.assert_not_awaited()
    assert _events(logs, "scrape_retry_skipped")[0]["reason"] == "state_not_scheduled"


def test_the_retry_never_runs_while_another_run_of_the_state_holds_the_lock(manifest, redis, alerts):
    sched = _sched(manifest)
    _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    redis.data["ddp:pipeline_lock:aa"] = "another-run"
    body = AsyncMock(return_value={"success": True})
    with patch.object(scrape, "_run_state_pipeline_locked", body), structlog.testing.capture_logs() as logs:
        _run(sched._run_scrape_retry("aa", DAY))
    body.assert_not_awaited()
    assert _events(logs, "scrape_retry_skipped")[0]["reason"] == "state_lock_held"
    assert json.loads(redis.data[scrape_retry.record_key("aa", DAY)])["status"] == "skipped"
    assert redis.data["ddp:pipeline_lock:aa"] == "another-run"  # the other run's lock is untouched


def test_the_retry_runs_the_normal_pipeline_under_the_lock_when_nothing_holds_it(manifest, redis, alerts):
    sched = _sched(manifest)
    _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    body = AsyncMock(return_value={"success": True})
    with patch.object(scrape, "_run_state_pipeline_locked", body), structlog.testing.capture_logs() as logs:
        _run(sched._run_scrape_retry("aa", DAY))
    body.assert_awaited_once()
    assert len(_events(logs, "scrape_retry_started")) == 1
    assert json.loads(redis.data[scrape_retry.record_key("aa", DAY)])["status"] == "done"
    assert "ddp:pipeline_lock:aa" not in redis.data  # released


# ---------------------------------------------------------------- a restart

def test_a_restart_puts_a_pending_retry_back_once_and_never_re_fires_a_started_one(manifest, redis, alerts):
    first = _sched(manifest)
    _run(first._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), first._sync_config["openstates_scrape"]))
    due = first.scheduler.get_job("scrape_retry_aa").trigger.run_date
    second = _sched(manifest)  # the new process: nothing in memory
    assert _retry_jobs(second) == []
    _run(second._restore_scrape_retries())
    _run(second._restore_scrape_retries())  # twice: still one job, not two
    [job] = _retry_jobs(second)
    assert job.trigger.run_date == due
    # the failing run's own record also blocks a second claim after the restart
    with structlog.testing.capture_logs() as logs:
        _run(second._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), second._sync_config["openstates_scrape"]))
    assert _events(logs, "scrape_retry_skipped")[0]["reason"] == "already_attempted"
    # a retry already started is not restored
    _run(scrape_retry.update("aa", DAY, status="started"))
    third = _sched(manifest)
    _run(third._restore_scrape_retries())
    assert _retry_jobs(third) == []


def test_an_overdue_pending_retry_is_restored_a_minute_from_now_not_in_the_past(manifest, redis, alerts):
    _run(scrape_retry.claim("aa", DAY, datetime.now(UTC) - timedelta(hours=3), datetime.now(UTC) - timedelta(hours=15)))
    sched = _sched(manifest)
    _run(sched._restore_scrape_retries())
    [job] = _retry_jobs(sched)
    assert datetime.now(UTC) < job.trigger.run_date < datetime.now(UTC) + timedelta(minutes=2)


def test_the_restore_is_registered_at_start_up_only(manifest, redis):
    sched = _sched(manifest)
    assert sched.scheduler.get_job("scrape_retries_restore") is not None
    sched.scheduler.remove_job("scrape_retries_restore")
    sched._register_openstates_scrape_jobs({})
    assert sched.scheduler.get_job("scrape_retries_restore") is None


# ---------------------------------------------------------------- what the schedule output shows

def test_the_schedule_and_status_output_list_the_pending_retry(manifest, redis, alerts):
    sched = _sched(manifest, retry_after_connection_failure={"delay_minutes": 90})
    _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    jobs = [SimpleNamespace(id=j.id, name=j.name, next_run_time=None, trigger=j.trigger) for j in sched.scheduler.get_jobs()]
    live = SimpleNamespace(scheduler=SimpleNamespace(running=True, get_jobs=lambda: jobs),
                           _openstates_cadence=sched._openstates_cadence, _scheduled_skipped=sched._scheduled_skipped,
                           pending_scrape_retries=sched.pending_scrape_retries)
    with patch("ddp_sync.scheduler.get_scheduler", return_value=live):
        out = status_report.scheduled_jobs()
    [retry] = out["scrape_retries"]
    assert retry["state"] == "aa" and retry["day"] == DAY and retry["attempt"] == 1 and retry["max_attempts"] == 1 and retry["due_at"]
    assert {"jobs", "openstates_cadence", "scheduled_skipped"} <= out.keys()  # the old shape is intact
    text = status_report.format_text({"scheduled": out, "pause": {"state": "running"}})
    assert "retry of aa's scrape after a connection failure (attempt 1 of 1" in text
    with patch("ddp_sync.scheduler.get_scheduler", return_value=SimpleNamespace(
            scheduler=SimpleNamespace(running=True, get_jobs=list), _openstates_cadence={}, _scheduled_skipped={})):
        assert status_report.scheduled_jobs()["scrape_retries"] == []  # a scheduler with no such method still answers


# ---------------------------------------------------------------- the retry runs at most once, and not after a regular run

def test_a_retry_that_fires_twice_runs_once(manifest, redis, alerts):
    """A restored job and a surviving one, or a firing after a crash: only the pending -> started move lets a run begin."""
    sched = _sched(manifest)
    _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    body = AsyncMock(return_value={"success": True})
    with patch.object(scrape, "_run_state_pipeline_locked", body), structlog.testing.capture_logs() as logs:
        _run(sched._run_scrape_retry("aa", DAY))
        _run(sched._run_scrape_retry("aa", DAY))
    assert body.await_count == 1
    assert [e["reason"] for e in _events(logs, "scrape_retry_skipped")] == ["not_pending"]


def test_a_retry_whose_record_cannot_be_confirmed_does_not_run(manifest, redis, alerts):
    sched = _sched(manifest)
    _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), sched._sync_config["openstates_scrape"]))
    body = AsyncMock(return_value={"success": True})
    with patch.object(scrape, "_run_state_pipeline_locked", body), patch.object(Redis, "set", side_effect=ConnectionError("down")), \
            structlog.testing.capture_logs() as logs:
        _run(sched._run_scrape_retry("aa", DAY))
    body.assert_not_awaited()
    assert _events(logs, "scrape_retry_skipped")[0]["reason"] == "not_pending"
    _run(scrape_retry.update("aa", "1999-01-01", status="x"))  # no record at all: nothing to run for
    with patch.object(scrape, "_run_state_pipeline_locked", body):
        _run(sched._run_scrape_retry("aa", "1999-01-01"))
    body.assert_not_awaited()


def test_a_retry_is_dropped_when_a_regular_run_came_due_since_it_was_scheduled(manifest, redis, alerts):
    sched = _sched(manifest)
    cfg = sched._sync_config["openstates_scrape"]
    _run(sched._maybe_schedule_scrape_retry("aa", DAY, _failed(CONNECT), cfg))
    # the record says it was scheduled 30 h ago: a nightly run was due in between (what a reload / cadence change can cause)
    key = scrape_retry.record_key("aa", DAY)
    redis.data[key] = json.dumps({**json.loads(redis.data[key]), "scheduled_at": (datetime.now(UTC) - timedelta(hours=30)).isoformat()})
    body = AsyncMock(return_value={"success": True})
    with patch.object(scrape, "_run_state_pipeline_locked", body), structlog.testing.capture_logs() as logs:
        _run(sched._run_scrape_retry("aa", DAY))
    body.assert_not_awaited()
    assert _events(logs, "scrape_retry_skipped")[0]["reason"] == "superseded_by_scheduled_run"
    assert json.loads(redis.data[key])["status"] == "skipped"
