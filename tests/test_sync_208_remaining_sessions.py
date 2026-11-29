"""SYNC-208: the in-flight Fargate record also holds the sessions still to run, so after a restart the resumed job carries
on with them (prod note a524e61: Florida's other 10 sessions and Virginia 2026S1 were dropped; the record held only the
running session).

The real `run_state_pipeline` and the real in-flight record writer are used; the collection/load, the archive, bookkeeping
and Redis are faked.
"""

from __future__ import annotations

import contextlib
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ddp_sync import status_report
from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines import inflight_fargate_jobs as inflight
from ddp_sync.pipelines import openstates_scrape as scrape
from tests.test_cloud_scrape_trigger import FakeEcsClient, FakeRedisClient, FakeSubprocessResult, _fargate_config

SESSIONS = ["2026", "2025A chamber=lower", "2025B"]


@contextlib.asynccontextmanager
async def _held(jurisdiction, ttl_s, token=None):
    yield True


def _pipeline_patches(started):
    """Everything `run_state_pipeline` calls except itself; `_run_scrape` notes each session it is asked to start."""

    async def fake_run_scrape(jurisdiction, session_arg, root, timeout_s, config):
        started.append((session_arg, cst.REMAINING_SESSIONS.get()))
        return {"success": True, "jurisdiction": jurisdiction}

    return (
        patch("ddp_sync.services.redis_store.state_lock", _held),
        patch.object(scrape, "_run_scrape", new=fake_run_scrape),
        patch.object(scrape, "_check_sustained_blocking", new=AsyncMock()),
        patch.object(scrape, "_maybe_signal_broker_bill_events", new=AsyncMock()),
        patch.object(scrape, "_maybe_signal_broker_scorecard_refresh", new=AsyncMock()),
        patch.object(scrape, "maybe_alert_unmatched_voters", new=AsyncMock()),
        patch.object(scrape, "_write_flow_status", new=AsyncMock()),
        patch("ddp_sync.pipelines.openstates_archive.archive_with_retry", new=AsyncMock(return_value=True)),
    )


def _enter(stack, patches):
    for p in patches:
        stack.enter_context(p)


# ---- 1. the record holds the remaining sessions, in order ---------------------------------------------------------


def test_record_started_holds_the_remaining_sessions_in_order_and_the_full_flag():
    with patch.object(inflight, "_client", FakeRedisClient()):
        inflight.record_started("fl-1", "fl", "session=2026", "arn:task/a", {}, "/root", remaining_sessions=SESSIONS[1:], full=True)
        record = inflight.list_inflight()["fl-1"]
    assert record["remaining_sessions"] == ["2025A chamber=lower", "2025B"]
    assert record["full"] is True


def test_a_run_with_no_sessions_after_this_one_writes_the_record_it_always_did():
    with patch.object(inflight, "_client", FakeRedisClient()):
        inflight.record_started("mi-1", "mi", None, "arn:task/a", {}, "/root")
        inflight.record_started("fl-2", "fl", "session=2025B", "arn:task/b", {}, "/root", remaining_sessions=[], full=False)
        records = inflight.list_inflight()
    assert "remaining_sessions" not in records["mi-1"] and "remaining_sessions" not in records["fl-2"]
    assert "full" not in records["mi-1"]


@pytest.mark.asyncio
async def test_the_pipeline_writes_each_sessions_record_with_the_sessions_after_it():
    """End to end through the real pipeline and the real `run_cloud_scrape`: what is written while the task runs."""
    written = []

    def fake_wait(task_arn, fargate_cfg, ecs_client, **_kw):
        written.append(dict(inflight.list_inflight()))
        return 0, ""

    def fake_launch(jurisdiction, session_arg, run_id, cfg, client):
        return True, f"arn:task/{session_arg}", ""

    async def real_run_scrape(jurisdiction, session_arg, root, timeout_s, config):
        return await cst.run_in_cloud_scrape_slot(jurisdiction, cst.run_cloud_scrape, jurisdiction, session_arg, root, config)

    with contextlib.ExitStack() as stack:
        _enter(stack, _pipeline_patches([]))
        stack.enter_context(patch.object(scrape, "_run_scrape", new=real_run_scrape))
        stack.enter_context(patch.object(inflight, "_client", FakeRedisClient()))
        stack.enter_context(patch.object(cst, "_launch_fargate_task", fake_launch))
        stack.enter_context(patch.object(cst, "_wait_for_task_stop", fake_wait))
        stack.enter_context(patch.object(cst, "_fargate_config", return_value=_fargate_config()["cloud_path"]["fargate"]))
        stack.enter_context(patch.object(cst, "resolve_rds_database_url", return_value=("postgresql://rds/x", "")))
        stack.enter_context(patch.object(cst, "_run_load", return_value=(True, "")))
        stack.enter_context(patch("boto3.client", return_value=FakeEcsClient()))
        await scrape.run_state_pipeline("fl", {}, {"enabled": True}, sessions=SESSIONS, full=True)

    records = [next(iter(w.values())) for w in written]
    assert [r["session_arg"] for r in records] == ["session=2026", "session=2025A chamber=lower", "session=2025B"]
    assert [r.get("remaining_sessions") for r in records] == [SESSIONS[1:], SESSIONS[2:], None]
    assert [r.get("full") for r in records] == [True, True, None]


# ---- 2. a resumed job continues with them, in order, after its own session loaded ------------------------------------


def _record(**extra):
    return {"jurisdiction": "fl", "session_arg": "session=2026", "task_arn": "arn:task/a", "fargate_cfg": {},
            "openstates_root": "/root", **extra}


@pytest.mark.asyncio
async def test_remaining_sessions_start_in_order_after_the_resumed_one_finished():
    events = []
    started = []

    def fake_resume(run_id, record, **_kw):
        events.append("resumed session loaded")
        return {"success": True}

    scheduler = MagicMock(_sync_config={"openstates_scrape": {"x": 1}, "openstates_archive": {"enabled": True}})
    record = _record(remaining_sessions=SESSIONS[1:], full=True)
    with contextlib.ExitStack() as stack:
        _enter(stack, _pipeline_patches(started))
        stack.enter_context(patch.object(cst, "resume_inflight_fargate_job", fake_resume))
        stack.enter_context(patch("ddp_sync.scheduler.get_scheduler", return_value=scheduler))
        real = scrape.run_state_pipeline
        seen = {}

        async def spy(*args, **kwargs):
            events.append("continuation started")
            seen.update(args=args, kwargs=kwargs)
            return await real(*args, **kwargs)

        stack.enter_context(patch.object(scrape, "run_state_pipeline", spy))
        result = await cst._resume_and_continue("fl-1", record)

    assert result == {"success": True}
    assert events == ["resumed session loaded", "continuation started"]
    assert seen["args"] == ("fl", {"x": 1}, {"enabled": True})
    assert seen["kwargs"] == {"sessions": ["2025A chamber=lower", "2025B"], "full": True}
    assert [s for s, _ in started] == ["session=2025A chamber=lower", "session=2025B"]  # in order, each once
    assert cst.REMAINING_SESSIONS.get() == ()  # nothing leaked into the caller's context


@pytest.mark.asyncio
@pytest.mark.parametrize("record", [_record(), _record(remaining_sessions=[]), _record(remaining_sessions=None)])
async def test_a_record_without_remaining_sessions_resumes_as_before(record):
    pipeline = AsyncMock()
    with (
        patch.object(cst, "resume_inflight_fargate_job", lambda *a, **k: {"success": True}),
        patch.object(scrape, "run_state_pipeline", pipeline),
    ):
        assert await cst._resume_and_continue("fl-1", record) == {"success": True}
    pipeline.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_failed_resumed_session_stops_the_continuation_and_says_what_was_not_run():
    pipeline = AsyncMock()
    alerts = []
    failed = {"success": False, "error": "load_failed: boom"}
    with (
        patch.object(cst, "resume_inflight_fargate_job", lambda *a, **k: failed),
        patch.object(scrape, "run_state_pipeline", pipeline),
        patch.object(scrape, "_alert_scrape_failure", lambda label, error, duration: alerts.append((label, error))),
    ):
        result = await cst._resume_and_continue("fl-1", _record(remaining_sessions=SESSIONS[1:]))
    assert result is failed
    pipeline.assert_not_awaited()
    assert len(alerts) == 1
    assert "load_failed: boom" in alerts[0][1] and "2025A chamber=lower" in alerts[0][1] and "2025B" in alerts[0][1]


@pytest.mark.asyncio
async def test_a_continuation_that_cannot_start_alerts_and_never_raises():
    alerts = []
    busy = AsyncMock(side_effect=scrape.PipelineBusy("fl"))
    with (
        patch.object(cst, "resume_inflight_fargate_job", lambda *a, **k: {"success": True}),
        patch.object(scrape, "run_state_pipeline", busy),
        patch("ddp_sync.scheduler.get_scheduler", return_value=None),
        patch.object(scrape, "_alert_scrape_failure", lambda label, error, duration: alerts.append(error)),
    ):
        assert await cst._resume_and_continue("fl-1", _record(remaining_sessions=["2025B"])) == {"success": True}
    assert len(alerts) == 1 and "2025B" in alerts[0] and "already in progress" in alerts[0]


@pytest.mark.asyncio
async def test_reconcile_resumes_through_the_continuation():
    seen = []

    async def fake(run_id, record):
        seen.append(run_id)
        return {"success": True}

    with (
        patch.object(inflight, "list_inflight", return_value={"fl-1": _record(remaining_sessions=["2025B"])}),
        patch.object(cst, "_resume_and_continue", fake),
    ):
        import asyncio

        await asyncio.gather(*cst.reconcile_inflight_fargate_jobs())
    assert seen == ["fl-1"]


# ---- 3. status ----------------------------------------------------------------------------------------------------


def test_status_lists_the_pending_sessions_and_an_old_record_shows_none():
    recs = {"fl-1": _record(remaining_sessions=SESSIONS[1:]), "va-1": {"jurisdiction": "va", "task_arn": "arn:task/b"}}
    with patch.object(inflight, "list_inflight", return_value=recs):
        jobs = status_report._fargate_jobs()
    assert jobs[0]["pending_sessions"] == ["2025A chamber=lower", "2025B"]
    assert jobs[1]["pending_sessions"] == []
    text = status_report.format_text({"generated_at": "2026-11-29T00:00:00+00:00", "running": [], "background_session_runs": [],
                                      "sync_tasks": [], "legbot_tasks": [], "fargate_jobs": jobs, "locks": [], "recent": [],
                                      "unreadable": []})
    assert "then, in order: 2025A chamber=lower, 2025B" in text
    assert text.count("then, in order") == 1
