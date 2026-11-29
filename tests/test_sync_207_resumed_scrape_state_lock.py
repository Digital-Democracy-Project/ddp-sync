"""SYNC-207: a scrape/load job resumed after a ddp-sync restart holds its state's pipeline lock until it ends or fails.
Startup clears every lock, so before this a resumed Florida run was unprotected from its own weekly slot (found
2026-11-29, prod restart-resume test). Redis, ECS and the alerts are fakes; nothing leaves the process."""

from __future__ import annotations

import asyncio
import fnmatch
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
import yaml

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines import inflight_fargate_jobs as ifj
from ddp_sync.pipelines import openstates_archive as oa
from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.services import jurisdiction_enrollment as je
from ddp_sync.services import redis_store
from tests.test_cloud_scrape_trigger import FakeRedisClient
from tests.test_sync_153_archive_after_scrape_only import FakeRedis, _post_scrape

pytestmark = pytest.mark.asyncio

FL_KEY = "ddp:pipeline_lock:fl"


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    je._cache.clear()
    je._logged.clear()
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump({
        "fl": {"status": "live", "archive": {"enabled": True}},
        "va": {"status": "live", "archive": {"enabled": True}},
        "ma": {"status": "live", "archive": {"enabled": True}},
    }))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))
    store, locks = FakeRedisClient(), FakeRedis()
    with (
        patch.object(ifj, "_client", store),
        patch("ddp_sync.services.redis_store.get_redis_store", return_value=SimpleNamespace(_client=locks)),
        patch.object(oa, "_load_archive_config_for_scrape_trigger", return_value={"enabled": True}),
        patch("ddp_sync.pipelines.openstates_scrape._alert_scrape_failure") as alert,
        patch.object(cst.boto3, "client"),
    ):
        yield SimpleNamespace(store=store, locks=locks, alert=alert)


def orphan(env, state="fl", n=1):
    run_id = f"{state}-{n:012x}"
    rec = {"jurisdiction": state, "session_arg": "2026", "task_arn": f"arn:aws:ecs:us-east-1:1:task/ddp-scrapers/{n}",
           "fargate_cfg": {}, "openstates_root": "/x"}
    env.store.hset(ifj.INFLIGHT_KEY, run_id, json.dumps(rec))
    return run_id


def finishing(during):
    """`_finish_after_launch` as a resumed run reaches it: notes what the world looks like while it runs."""
    def fake(*args, **kwargs):
        during()
        return {"success": True}
    return patch.object(cst, "_finish_after_launch", side_effect=fake)


async def startup_then_reconcile(env):
    """What `app.lifespan` does: clear every lock, then resume what the last process left in flight."""
    await redis_store.clear_state_locks()
    await asyncio.gather(*cst.reconcile_inflight_fargate_jobs())


async def test_a_resumed_run_holds_its_states_lock_named_for_the_run_and_a_trigger_is_refused(env):
    env.locks.data[FL_KEY] = "left-by-the-dead-process"
    env.locks.data["ddp:pipeline_lock:ma"] = "also-stale"          # no orphaned job: cleared, as before
    run_id = orphan(env, "fl")
    seen = {}

    def during():
        seen["owner"] = env.locks.data.get(FL_KEY)
        seen["ma"] = env.locks.data.get("ddp:pipeline_lock:ma")
        seen["ttl"] = env.locks.ttl.get(FL_KEY)
        seen["scheduled"] = asyncio.run(_scheduled_run("fl"))
        seen["manual"] = _post_scrape("fl")[0].status_code

    with finishing(during):
        await startup_then_reconcile(env)
    assert seen["owner"] == f"resumed:{run_id}"
    assert seen["ma"] is None                                         # a state with no orphaned job is not held
    assert seen["scheduled"] == "busy" and seen["manual"] == 409
    assert seen["ttl"] > 24 * 3600                                    # the pipeline's own long TTL, not a hand-off one


async def _scheduled_run(state):
    try:
        await scrape.run_state_pipeline(state, {}, {"enabled": True})
    except scrape.PipelineBusy:
        return "busy"
    return "ran"


async def test_the_lock_is_released_when_the_resumed_run_ends(env):
    orphan(env, "fl")
    with finishing(lambda: None):
        await startup_then_reconcile(env)
    assert FL_KEY not in env.locks.data and env.store.hgetall(ifj.INFLIGHT_KEY) == {}


async def test_the_lock_is_released_when_the_resumed_run_fails(env):
    orphan(env, "fl")
    with patch.object(cst, "_finish_after_launch", side_effect=RuntimeError("ecs throttled")):
        await startup_then_reconcile(env)
    env.alert.assert_called_once()                                    # the failure was reported, as before
    assert FL_KEY not in env.locks.data


async def test_stale_locks_of_states_without_an_orphaned_job_are_cleared_and_nothing_is_taken(env):
    env.locks.data.update({FL_KEY: "stale", "ddp:pipeline_lock:va": "stale"})
    await startup_then_reconcile(env)                                 # nothing in flight
    assert env.locks.data == {}


async def test_each_state_with_an_orphaned_job_gets_its_own_lock(env):
    ids = {s: orphan(env, s, n) for n, s in enumerate(("fl", "va", "ma"), 1)}
    seen = {}
    with finishing(lambda: seen.update(dict(env.locks.data))):
        await startup_then_reconcile(env)
    assert seen == {f"ddp:pipeline_lock:{s}": f"resumed:{r}" for s, r in ids.items()}
    assert env.locks.data == {}


async def test_a_lock_another_run_already_holds_is_neither_taken_nor_released(env):
    orphan(env, "fl")
    seen = {}
    with finishing(lambda: seen.update(owner=env.locks.data.get(FL_KEY))):
        await redis_store.clear_state_locks()
        env.locks.data[FL_KEY] = "someone-else"                       # a run took it in the gap after the clear
        await asyncio.gather(*cst.reconcile_inflight_fargate_jobs())
    assert seen["owner"] == "someone-else" and env.locks.data[FL_KEY] == "someone-else"


async def test_status_shows_the_resumed_run_as_the_lock_owner(env):
    from ddp_sync import status_report

    orphan(env, "fl")
    out = {}

    def during():
        async def read():
            keys = {p: [k for k in env.locks.data if fnmatch.fnmatchcase(k, p)] for p, _ in status_report.LOCK_PATTERNS}
            return await status_report._locks(env.locks_with_ttl, keys)
        out["locks"] = asyncio.run(read())

    env.locks_with_ttl = SimpleNamespace(ttl=AsyncMock(return_value=3600), get=AsyncMock(side_effect=lambda k: env.locks.data.get(k)))
    with finishing(during):
        await startup_then_reconcile(env)
    (lock,) = out["locks"]
    assert lock["key"] == FL_KEY and lock["owner"].startswith("resumed:fl-")


async def test_redis_down_the_resume_still_runs(env):
    orphan(env, "fl")
    with (
        patch("ddp_sync.services.redis_store.get_redis_store", return_value=SimpleNamespace(_client=None)),
        finishing(lambda: None) as fin,
    ):
        await asyncio.gather(*cst.reconcile_inflight_fargate_jobs())
    assert fin.call_count == 1
