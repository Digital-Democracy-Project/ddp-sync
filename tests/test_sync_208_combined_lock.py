"""SYNC-208 with SYNC-207: a resumed job with remaining sessions. The resume holds the state's lock (SYNC-207) for the
resumed session only; it is released before the continuation, because `run_state_pipeline` takes the same lock itself
and would refuse it (`PipelineBusy`) while it was held, dropping every remaining session. Redis is the SYNC-207 test
file's fake lock store; the collection/load, the archive and the alerts are fakes."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines import inflight_fargate_jobs as ifj
from ddp_sync.pipelines import openstates_scrape as scrape
from tests.test_sync_207_resumed_scrape_state_lock import (  # noqa: F401 -- `env` is the autouse fixture
    FL_KEY,
    env,
    orphan,
    startup_then_reconcile,
)

pytestmark = pytest.mark.asyncio

REMAINING = ["2025A chamber=lower", "2025B"]


def with_remaining(env, run_id):
    import json

    rec = json.loads(env.store.hget(ifj.INFLIGHT_KEY, run_id))
    rec["remaining_sessions"] = REMAINING
    env.store.hset(ifj.INFLIGHT_KEY, run_id, json.dumps(rec))


def pipeline_world(env, seen):
    """The pipeline's collaborators; `_run_scrape` notes the session and who holds the state's lock while it runs."""

    async def fake_run_scrape(jurisdiction, session_arg, root, timeout_s, config):
        seen.append((session_arg, env.locks.data.get(FL_KEY)))
        return {"success": True, "jurisdiction": jurisdiction}

    return (
        patch.object(scrape, "_run_scrape", new=fake_run_scrape),
        patch.object(scrape, "_check_sustained_blocking", new=AsyncMock()),
        patch.object(scrape, "_maybe_signal_broker_bill_events", new=AsyncMock()),
        patch.object(scrape, "_maybe_signal_broker_scorecard_refresh", new=AsyncMock()),
        patch.object(scrape, "maybe_alert_unmatched_voters", new=AsyncMock()),
        patch.object(scrape, "_write_flow_status", new=AsyncMock()),
        patch("ddp_sync.pipelines.openstates_archive.archive_with_retry", new=AsyncMock(return_value=True)),
        patch("ddp_sync.scheduler.get_scheduler", return_value=SimpleNamespace(_sync_config={})),
    )


async def run(env, seen, first_result):
    during = []

    def fake_finish(*args, **kwargs):
        during.append(env.locks.data.get(FL_KEY))
        return first_result

    patches = pipeline_world(env, seen)
    with patch.object(cst, "_finish_after_launch", side_effect=fake_finish):
        for p in patches:
            p.start()
        try:
            await startup_then_reconcile(env)
        finally:
            for p in patches:
                p.stop()
    return during


async def test_the_resume_holds_the_lock_then_releases_it_and_the_continuation_runs_under_its_own(env):
    run_id = orphan(env, "fl")
    with_remaining(env, run_id)
    seen = []

    during = await run(env, seen, {"success": True})

    assert during == [f"resumed:{run_id}"]  # SYNC-207: the resumed session ran under the lock named for the run
    assert [s for s, _ in seen] == ["session=2025A chamber=lower", "session=2025B"]  # in order, not refused
    holders = {holder for _, holder in seen}
    assert len(holders) == 1 and holders != {None} and not next(iter(holders)).startswith("resumed:")  # the pipeline's own
    assert FL_KEY not in env.locks.data  # free at the end
    env.alert.assert_not_called()  # no "could not run" (PipelineBusy)


async def test_a_failed_resumed_session_releases_the_lock_starts_nothing_and_alerts_once(env):
    run_id = orphan(env, "fl")
    with_remaining(env, run_id)
    seen = []

    during = await run(env, seen, {"success": False, "error": "load_failed: boom"})

    assert during == [f"resumed:{run_id}"]
    assert seen == []  # nothing continued
    assert FL_KEY not in env.locks.data  # the lock was released
    assert env.alert.call_count == 1
    assert "load_failed: boom" in env.alert.call_args.args[1] and "2025B" in env.alert.call_args.args[1]
