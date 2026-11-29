"""SYNC-210: a scrape ddp-sync resumes after a restart is followed by the pipeline's tail (broker signals, unmatched-voter
check, ONE archive) even when its record lists no remaining sessions (a one-session run, the last session of a longer
one, a record from older code). Prod note bde29e7, 2026-11-29: ms, mo, mt, hi, ok and md loaded and never archived.

The real `_resume_and_continue` and the real `run_state_pipeline` are used; the resume itself, the collection, the archive,
bookkeeping and Redis are faked.
"""

from __future__ import annotations

import contextlib
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines import openstates_scrape as scrape

LOADED = {"success": True, "jurisdiction": "ms session=2026"}


def _record(**extra):
    return {"jurisdiction": "ms", "session_arg": "session=2026", "task_arn": "arn:task/a", "fargate_cfg": {},
            "openstates_root": "/root", **extra}


def _env(stack, *, resume_result=LOADED):
    """Fake everything but the two functions under test. Returns a dict of what happened."""
    seen = {"scrapes": [], "lock": [], "order": [], "statuses": [], "histories": []}

    @contextlib.asynccontextmanager
    async def held(jurisdiction, ttl_s, token=None):
        seen["lock"].append("taken")
        try:
            yield True
        finally:
            seen["lock"].append("released")

    async def fake_scrape(jurisdiction, session_arg, root, timeout_s, config):
        seen["scrapes"].append(session_arg)
        return {"success": True, "jurisdiction": jurisdiction}

    async def archive(jurisdiction, archive_config):
        seen["order"].append(("archive", list(seen["lock"])))  # the lock must be held while it runs
        return True

    async def history(jurisdiction, results, config):
        seen["histories"].append(results)

    async def status(flow, record):
        seen["statuses"].append(record)

    def signal(name):
        async def _(*a, **k):
            seen["order"].append(name)
        return _

    scheduler = MagicMock(_sync_config={"openstates_scrape": {}, "openstates_archive": {"enabled": True}})
    for p in (
        patch("ddp_sync.services.redis_store.state_lock", held),
        patch.object(cst, "resume_inflight_fargate_job", lambda *a, **k: resume_result),
        patch.object(cst, "_resume_scrape_holding_state_lock", new=AsyncMock(return_value=resume_result)),
        patch("ddp_sync.scheduler.get_scheduler", return_value=scheduler),
        patch.object(scrape, "_run_scrape", new=fake_scrape),
        patch.object(scrape, "_record_scrape_history", new=history),
        patch.object(scrape, "_maybe_signal_broker_bill_events", new=signal("bill_signal")),
        patch.object(scrape, "_maybe_signal_broker_scorecard_refresh", new=signal("scorecard_signal")),
        patch.object(scrape, "maybe_alert_unmatched_voters", new=signal("unmatched_voters")),
        patch.object(scrape, "_write_flow_status", new=status),
        patch("ddp_sync.pipelines.openstates_archive.archive_with_retry", new=archive),
    ):
        stack.enter_context(p)
    return seen


@pytest.mark.asyncio
@pytest.mark.parametrize("record", [
    _record(),                               # older code, or a one-session run: no list at all
    _record(remaining_sessions=None),
    _record(remaining_sessions=[]),
])
async def test_a_resumed_record_with_no_sessions_left_still_runs_the_tail_once(record):
    with contextlib.ExitStack() as stack:
        seen = _env(stack)
        result = await cst._resume_and_continue("ms-1", record)
    assert result == LOADED
    assert seen["scrapes"] == []  # the session that loaded is NOT collected again
    # the same steps, in the same order, as a fresh run; exactly one archive, with the state's lock held
    assert seen["order"] == ["bill_signal", "scorecard_signal", "unmatched_voters", ("archive", ["taken"])]
    assert seen["lock"] == ["taken", "released"]
    # the resumed session is in the run's history and status record, so a restart does not hide it
    assert seen["histories"] == [[LOADED]]
    assert seen["statuses"][0]["status"] == "completed" and seen["statuses"][0]["results"] == [LOADED]


@pytest.mark.asyncio
async def test_a_failed_resumed_session_starts_nothing_more():
    failed = {"success": False, "error": "load_failed: boom"}
    with contextlib.ExitStack() as stack:
        seen = _env(stack, resume_result=failed)
        assert await cst._resume_and_continue("ms-1", _record()) is failed
    assert seen["order"] == [] and seen["scrapes"] == [] and seen["lock"] == []


@pytest.mark.asyncio
async def test_remaining_sessions_are_still_collected_then_one_archive():
    with contextlib.ExitStack() as stack:
        seen = _env(stack)
        await cst._resume_and_continue("ms-1", _record(remaining_sessions=["2025A", "2025B"]))
    assert seen["scrapes"] == ["session=2025A", "session=2025B"]
    assert [o for o in seen["order"] if isinstance(o, tuple)] == [("archive", ["taken"])]
    assert seen["histories"][0][0] == LOADED and len(seen["histories"][0]) == 3  # resumed + two new


@pytest.mark.asyncio
async def test_a_record_with_no_state_runs_nothing():
    with contextlib.ExitStack() as stack:
        seen = _env(stack)
        assert await cst._resume_and_continue("x-1", {"task_arn": "arn:task/a"}) == LOADED
    assert seen["order"] == [] and seen["lock"] == []


@pytest.mark.asyncio
async def test_a_fresh_run_with_an_empty_session_list_still_collects_once():
    """The new `prior_results` rule must not change a fresh run: no sessions still means one run with no session."""
    with contextlib.ExitStack() as stack:
        seen = _env(stack)
        await scrape.run_state_pipeline("ms", {}, {"enabled": True}, sessions=[])
    assert seen["scrapes"] == [None]
