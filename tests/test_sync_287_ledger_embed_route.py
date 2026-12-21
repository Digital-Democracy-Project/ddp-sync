"""SYNC-287: the capped, dry-run-by-default ledger embed route (`run_ledger_embed` and
POST /trigger/knowledge-base-ledger-embed/{jurisdiction}). No network, no paid call: every embedder, Redis and api-v3 read is a fake."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from structlog.testing import capture_logs

from ddp_sync.config import SyncSettings
from ddp_sync.pipelines import knowledge_base_embedding as kb
from tests import sync157_manifest
from tests.test_knowledge_base_embedding import (
    OCD,
    U1,
    U2,
    _embedder,
    _ledger_bill,
    _ledger_of,
    _settings,
    _vector_store,
)

pytestmark = pytest.mark.asyncio

C = "ddp_sync.pipelines.knowledge_base_embedding"
IDS = [f"0b1c2d3e-0000-0000-0000-0000000000{n:02d}" for n in range(1, 31)]
ONE_BILL_USD = kb.estimate_usd(320)  # every `_text(n)` below is 320 characters


@pytest.fixture(autouse=True)
def _manifest(tmp_path, monkeypatch):
    sync157_manifest.use(tmp_path, monkeypatch)


def _text(n: int) -> str:
    return f"{n:02d}" + "t" * 318


def _bills(count: int, *, text_of=_text):
    return [_ledger_bill(IDS[n], (100 + n, text_of(n), U1)) for n in range(count)]


async def _run(redis, emb, bills, *, max_usd, ledger=None, allowed_sessions=None, in_sessions=None):
    by_id = {b["id"].removeprefix("ocd-bill/"): b for b in bills}
    fetch = AsyncMock(side_effect=lambda i, **kw: by_id.get(i))
    patches = [
        patch(f"{C}.local_openstates_client.list_embedding_ledger",
              AsyncMock(return_value=(ledger if ledger is not None else _ledger_of(bills), True))),
        patch(f"{C}.local_openstates_client.fetch_bill_for_embedding", fetch),
        patch(f"{C}.get_redis_store", return_value=redis),
    ]
    if in_sessions is not None:
        patches.append(patch(f"{C}.bills_in_sessions", AsyncMock(return_value=in_sessions)))
    with capture_logs() as logs:
        for p in patches:
            p.start()
        try:
            summary = await kb.run_ledger_embed(
                "fl", settings=_settings(), api_base="http://api", allowed_sessions=allowed_sessions,
                max_usd=max_usd, run_id="r1", plan={"status": "ok"}, embedder=emb,
            )
        finally:
            for p in patches:
                p.stop()
    return summary, fetch, logs


def _done(logs):
    return next(entry for entry in logs if entry["event"] == "knowledge_base_ledger_embed_done")


# --- (a) the cap ----------------------------------------------------------------------------------------------


async def test_the_running_spend_stops_the_run_before_the_bill_that_would_pass_the_cap():
    emb, redis, pipe = _embedder()
    bills = _bills(5)
    summary, _, logs = await _run(redis, emb, bills, max_usd=ONE_BILL_USD * 2.5)
    assert summary["stopped_reason"] == "cap_reached"
    assert len(pipe.calls) == 2 and summary["documents_embedded"] == 2  # bills 3, 4 and 5 are NOT embedded
    assert set(redis.versions) == {IDS[0], IDS[1]}
    assert summary["estimated_usd_spent"] <= ONE_BILL_USD * 2.5
    assert summary["bills_not_reached"] == 3
    assert _done(logs)["stopped_reason"] == "cap_reached"


async def test_a_cap_that_fits_everything_finishes_with_done():
    emb, redis, pipe = _embedder()
    summary, _, _ = await _run(redis, emb, _bills(3), max_usd=1.0)
    assert summary["stopped_reason"] == "done" and len(pipe.calls) == 3


async def test_a_run_whose_first_bill_is_over_the_cap_embeds_nothing():
    emb, redis, pipe = _embedder()
    summary, _, _ = await _run(redis, emb, _bills(2), max_usd=ONE_BILL_USD / 2)
    assert summary["stopped_reason"] == "cap_reached" and pipe.calls == [] and redis.versions == {}


def test_a_plan_whose_estimate_is_above_the_cap_refuses_the_start_and_one_at_the_cap_does_not():
    plan = {"status": "ok", "estimate": {"usd": 2.5}}
    assert kb.ledger_embed_refusal(plan, 2.49) == "estimate_over_cap"
    assert kb.ledger_embed_refusal(plan, 2.5) is None
    assert kb.ledger_embed_refusal({"status": "ok"}, 0.01) is None  # nothing to embed: no estimate
    assert kb.ledger_embed_refusal({"status": "error", "error": "ledger_unavailable"}, 99) == "plan_error:ledger_unavailable"


async def test_too_many_failed_bills_stop_the_run():
    emb, redis, pipe = _embedder()
    bills = _bills(25)
    pipe.fail_keys = {f"bill-text:{b['id'].removeprefix('ocd-bill/')}:{100 + n}" for n, b in enumerate(bills)}
    summary, _, _ = await _run(redis, emb, bills, max_usd=1.0)
    assert summary["stopped_reason"] == "failed_bills_limit"
    assert summary["bills_failed"] == kb.LEDGER_EMBED_MAX_FAILED_BILLS < 25


async def test_a_failed_bill_still_counts_against_the_cap_because_it_may_have_been_paid_for():
    emb, redis, pipe = _embedder()
    bills = _bills(3)
    pipe.fail_keys = {f"bill-text:{IDS[0]}:100"}  # the first bill fails after the embedding call: nothing recorded, money possibly spent
    summary, _, _ = await _run(redis, emb, bills, max_usd=ONE_BILL_USD * 2.5)
    assert summary["stopped_reason"] == "cap_reached" and summary["bills_failed"] == 1
    assert set(redis.versions) == {IDS[1]}  # bill 3 was NOT tried: two bills' worth was already charged
    assert summary["estimated_usd_spent"] == pytest.approx(ONE_BILL_USD * 2, abs=1e-6)


async def test_a_bill_that_raises_inside_embed_bill_still_counts_against_the_cap():
    emb, redis, pipe = _embedder()
    real = emb.embed_bill
    calls = []

    async def flaky(ocd, j, bill, **kw):
        calls.append(ocd)
        if len(calls) == 1:
            raise RuntimeError("redis blip after the upsert")
        return await real(ocd, j, bill, **kw)

    emb.embed_bill = flaky
    summary, _, _ = await _run(redis, emb, _bills(3), max_usd=ONE_BILL_USD * 2.5)
    assert calls == [IDS[0], IDS[1]] and summary["stopped_reason"] == "cap_reached" and summary["bills_failed"] == 1


# --- (b) orphans are never deleted ------------------------------------------------------------------------------


async def test_orphans_are_never_deleted_whatever_the_config_says():
    emb, redis, pipe = _embedder()
    bill = _ledger_bill(OCD, (11, _text(1), U1))
    redis.versions[OCD] = {"schema": kb.CACHE_SCHEMA, "documents": {  # 11 unstamped (so the bill is read); 99 is not on the ledger
        "11": {"text_hash": kb.content_hash(_text(1)), "chunks": 1},
        "99": {"text_hash": "h", "chunks": 3}}}
    vs = _vector_store()
    with patch("ddp_sync.services.vector_store.VectorStoreService", return_value=vs):
        summary, _, _ = await _run(redis, emb, [bill], max_usd=1.0)
    vs.delete.assert_not_awaited()
    assert "99" in redis.versions[OCD]["documents"]  # still recorded
    assert summary["orphans_seen"] == 1 and summary["orphans_deleted"] == 0 and summary["stopped_reason"] == "done"


def test_the_run_function_has_no_orphan_setting_to_turn_on():
    import inspect

    assert "delete_orphans" not in inspect.signature(kb.run_ledger_embed).parameters


# --- (c) excluded sessions ----------------------------------------------------------------------------------------


async def test_a_bill_of_an_excluded_session_is_never_embedded():
    emb, redis, pipe = _embedder()
    bills = _bills(2)
    summary, fetch, _ = await _run(redis, emb, bills, max_usd=1.0, allowed_sessions=["2027"], in_sessions={IDS[0]})
    assert [c.args[0] for c in fetch.await_args_list] == [IDS[0]]
    assert set(redis.versions) == {IDS[0]} and len(pipe.calls) == 1


async def test_an_unreadable_session_scope_embeds_nothing():
    emb, redis, pipe = _embedder()
    with patch(f"{C}.bills_in_sessions", AsyncMock(return_value=None)):
        summary = await kb.run_ledger_embed(
            "fl", settings=_settings(), api_base="http://api", allowed_sessions=["2027"], max_usd=1.0, run_id="r",
            embedder=emb)
    assert summary["stopped_reason"] == "error" and pipe.calls == []


# --- (e) exactly the missing and the changed -----------------------------------------------------------------------


async def test_it_embeds_exactly_the_missing_and_the_changed_documents_and_none_of_the_unchanged():
    emb, redis, pipe = _embedder()
    new_bill = _ledger_bill(IDS[0], (100, _text(0), U1))
    changed = _ledger_bill(IDS[1], (101, _text(1), U2))
    same = _ledger_bill(IDS[2], (102, _text(2), U1))
    await emb.embed_bill(IDS[1], "fl", _ledger_bill(IDS[1], (101, "old text " * 40, U1)))  # recorded with other text
    await emb.embed_bill(IDS[2], "fl", same)
    pipe.calls.clear()
    summary, fetch, _ = await _run(redis, emb, [new_bill, changed, same], max_usd=1.0)
    assert sorted(pipe.keys) == sorted([f"bill-text:{IDS[0]}:100", f"bill-text:{IDS[1]}:101"])
    assert [c.args[0] for c in fetch.await_args_list] == [IDS[0], IDS[1]]  # the unchanged bill is not even read
    assert (summary["documents_new"], summary["documents_reembedded"], summary["documents_embedded"]) == (1, 1, 2)


async def test_a_changed_stamp_with_the_same_text_costs_nothing_and_is_counted_unchanged():
    emb, redis, pipe = _embedder()
    await emb.embed_bill(IDS[0], "fl", _ledger_bill(IDS[0], (100, _text(0), U1)))
    pipe.calls.clear()
    summary, _, _ = await _run(redis, emb, [_ledger_bill(IDS[0], (100, _text(0), U2))], max_usd=ONE_BILL_USD / 100)
    assert pipe.calls == [] and summary["bills_skipped_unchanged"] == 1 and summary["stopped_reason"] == "done"
    assert summary["estimated_usd_spent"] == 0


# --- (g) resume -------------------------------------------------------------------------------------------------------


async def test_a_second_call_after_a_cap_stop_continues_without_re_embedding_the_done_documents():
    emb, redis, pipe = _embedder()
    bills = _bills(4)
    first, _, _ = await _run(redis, emb, bills, max_usd=ONE_BILL_USD * 2.5)
    assert first["stopped_reason"] == "cap_reached" and len(pipe.calls) == 2
    second, fetch, _ = await _run(redis, emb, bills, max_usd=1.0)
    assert second["stopped_reason"] == "done"
    assert [c.args[0] for c in fetch.await_args_list] == [IDS[2], IDS[3]]  # the done bills drop out of the ledger findings
    assert sorted(pipe.keys) == sorted(f"bill-text:{IDS[n]}:{100 + n}" for n in range(4))
    assert len(pipe.keys) == len(set(pipe.keys)) == 4  # nothing twice


# --- (h) the log lines ----------------------------------------------------------------------------------------------


async def test_the_run_writes_a_start_line_and_a_done_line_with_every_field():
    emb, redis, _ = _embedder()
    summary, _, logs = await _run(redis, emb, _bills(1), max_usd=1.0)
    start = next(entry for entry in logs if entry["event"] == "knowledge_base_ledger_embed_start")
    assert start["run_id"] == "r1" and start["max_usd"] == 1.0 and start["plan"] == {"status": "ok"}
    done = _done(logs)
    for field in ("run_id", "jurisdiction", "execute", "max_usd", "estimated_usd_spent", "documents_embedded",
                  "documents_new", "documents_reembedded", "bills_skipped_unchanged", "bills_failed",
                  "orphans_seen", "orphans_deleted", "stopped_reason"):
        assert field in done, field
    assert done["execute"] is True and done["documents_new"] == 1 and done["stopped_reason"] == "done"
    assert done["log_level"] == "info"


async def test_an_unreadable_ledger_ends_the_run_with_an_error_and_embeds_nothing():
    emb, redis, pipe = _embedder()
    with patch(f"{C}.local_openstates_client.list_embedding_ledger", AsyncMock(return_value=None)), \
         patch(f"{C}.get_redis_store", return_value=redis):
        summary = await kb.run_ledger_embed("fl", settings=_settings(), api_base="http://api", allowed_sessions=None,
                                            max_usd=1.0, run_id="r", embedder=emb)
    assert summary["stopped_reason"] == "error" and summary["error"] == "ledger_unavailable" and pipe.calls == []


# --- the route (202 at once; the plan and the run happen afterwards, SYNC-280's record) -----------------------------------


class _LockClient:
    """Enough of a Redis client for `acquire_state_lock` / `release_state_lock` / `extend_state_lock`."""

    def __init__(self):
        self.keys: dict[str, str] = {}

    async def set(self, key, value, nx=False, ex=None):
        if nx and key in self.keys:
            return None
        self.keys[key] = value
        return True

    async def eval(self, script, numkeys, key, token, *rest):
        from ddp_sync.services import redis_store

        if self.keys.get(key) != token:
            return 0
        if script == redis_store._RELEASE_SCRIPT:
            del self.keys[key]
        return 1


class _Store:
    """The lock client plus the run-record methods the route and the background run use."""

    def __init__(self, lock=None, available=True):
        self._client = lock if lock is not None else _LockClient()
        self.is_available = available
        self.records: dict[str, dict] = {}

    async def create_legbot_session_run(self, run_id, data):
        if run_id in self.records:
            return False
        self.records[run_id] = dict(data)
        return True

    async def set_legbot_session_run(self, run_id, data):
        self.records[run_id] = dict(data)

    async def get_legbot_session_run(self, run_id):
        return self.records.get(run_id)


OK_PLAN = {"status": "ok", "unrecorded": 2, "missing_documents": 3, "changed_documents": 1, "estimate": {"usd": 0.5}}
BASE = "/trigger/knowledge-base-ledger-embed/FL"


def _env(*, plan=None, store=None, settings=None):
    """The patches every route test needs; returns (ExitStack, store, plan_mock, run_mock)."""
    import contextlib

    settings = settings or SyncSettings(
        knowledge_base_index_name="ddp-knowledge-base",
        local_openstates_api_base="http://local", local_openstates_api_key="lk",
        rds_openstates_api_base="http://rds", rds_openstates_api_key="rk")
    sched = MagicMock()
    sched._sync_config = {"openstates_archive": {"knowledge_base_embedding": {"delete_orphans": True}}}
    store = store or _Store()
    plan_mock = AsyncMock(side_effect=plan) if isinstance(plan, Exception) else AsyncMock(return_value=plan or OK_PLAN)
    run_mock = AsyncMock(return_value={"stopped_reason": "done", "documents_embedded": 3})
    stack = contextlib.ExitStack()
    for p in (patch("ddp_sync.scheduler.get_scheduler", return_value=sched),
              patch("ddp_sync.config.get_settings", return_value=settings),
              patch("ddp_sync.pipelines.openstates_archive._mac_capable", return_value=True),
              patch("ddp_sync.services.redis_store.get_redis_store", return_value=store),
              patch(f"{C}.plan_reconcile", new=plan_mock),
              patch(f"{C}.run_ledger_embed", new=run_mock)):
        stack.enter_context(p)
    return stack, store, plan_mock, run_mock


def _client():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from ddp_sync.api.auth import api_key_auth
    from ddp_sync.api.routes.triggers import router

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    return TestClient(app)


def _post(path, *, plan=None, store=None, settings=None):
    """POST, let the background task finish (TestClient does), and return (response, store, plan mock, run mock)."""
    stack, store, plan_mock, run_mock = _env(plan=plan, store=store, settings=settings)
    with stack:
        resp = _client().post(path)
    return resp, store, plan_mock, run_mock


def _record(store, resp):
    return store.records[f"kb-ledger-embed-{resp.json()['run_id']}"]


async def test_a_missing_or_invalid_max_usd_is_a_422_and_nothing_is_planned_or_run():
    for query in ("", "?execute=true", "?max_usd=0", "?max_usd=-1", "?max_usd=abc", "?max_usd=nan", "?max_usd=inf"):
        resp, store, plan, run = _post(BASE + query)
        assert resp.status_code == 422, query
        plan.assert_not_awaited()
        run.assert_not_awaited()
        assert store._client.keys == {} and store.records == {}


async def test_the_route_answers_202_before_any_plan_is_made():
    """The plan of a big state can take many minutes: the request must not wait for it (a direct call, so the task is not run yet)."""
    from fastapi import BackgroundTasks

    from ddp_sync.api.routes.triggers import trigger_knowledge_base_ledger_embed

    stack, store, plan, run = _env()
    tasks = BackgroundTasks()
    with stack:
        answer = await trigger_knowledge_base_ledger_embed("FL", tasks, max_usd=5.0, execute=False, token="t")
        assert answer["status"] == "accepted" and answer["run_id"].startswith("fl-kb-ledger-embed-dry-")
        plan.assert_not_awaited()  # nothing planned while the request is answered
        assert store.records[f"kb-ledger-embed-{answer['run_id']}"]["status"] == "queued"
        await tasks()
    plan.assert_awaited_once()
    assert store.records[f"kb-ledger-embed-{answer['run_id']}"]["status"] == "completed"


async def test_the_default_is_a_dry_run_whose_plan_is_read_from_the_run_record_and_nothing_is_embedded():
    resp, store, plan, run = _post(BASE + "?max_usd=5")
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["status"] == "accepted" and body["execute"] is False
    record = _record(store, resp)
    assert record["status"] == "completed" and record["result"]["plan"]["estimate"]["usd"] == 0.5
    assert record["result"]["would_embed"] == {"bills": 2, "new_documents": 3, "changed_documents": 1, "estimated_usd": 0.5}
    assert "run" not in record["result"]
    run.assert_not_awaited()
    assert store._client.keys == {}  # a dry run takes no lock
    kwargs = plan.await_args.kwargs
    assert kwargs["use_ledger"] is True and kwargs["delete_orphans"] is False  # not the yaml's delete_orphans: true
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store):
        got = _client().get(f"{BASE.rsplit('/', 1)[0]}/{body['run_id']}")
    assert got.status_code == 200 and got.json()["result"]["would_embed"]["bills"] == 2
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store):
        assert _client().get(f"{BASE.rsplit('/', 1)[0]}/no-such-run").status_code == 404


async def test_execute_plans_runs_with_the_cap_and_the_sessions_and_frees_the_lock_afterwards():
    resp, store, plan, run = _post(BASE + "?max_usd=5&execute=true")
    assert resp.status_code == 202, resp.text
    assert resp.json()["run_id"].startswith("fl-kb-ledger-embed-run-")
    args, kwargs = run.await_args
    assert args == ("fl",) and kwargs["max_usd"] == 5.0 and kwargs["api_base"] == "http://local"
    assert kwargs["allowed_sessions"] is None  # the real manifest lists none for fl: every session
    record = _record(store, resp)
    assert record["status"] == "completed" and record["result"]["run"]["documents_embedded"] == 3
    assert store._client.keys == {}  # released when the run ended


async def test_a_run_that_stopped_early_is_partial_with_the_reason():
    stack, store, plan, run = _env()
    run.return_value = {"stopped_reason": "cap_reached"}
    with stack:
        resp = _client().post(BASE + "?max_usd=5&execute=true")
    record = _record(store, resp)
    assert record["status"] == "partial" and record["error"] == "cap_reached"


async def test_a_plan_above_the_cap_is_refused_in_the_record_before_anything_runs_and_the_lock_is_given_back():
    resp, store, plan, run = _post(BASE + "?max_usd=0.4&execute=true")
    assert resp.status_code == 202
    record = _record(store, resp)
    assert record["status"] == "failed" and record["error"] == "estimate_over_cap" and record["result"]["plan"]["status"] == "ok"
    run.assert_not_awaited()
    assert store._client.keys == {}
    resp, store, plan, run = _post(BASE + "?max_usd=5&execute=true", plan={"status": "error", "error": "ledger_unavailable"})
    assert _record(store, resp)["error"] == "plan_error:ledger_unavailable"
    run.assert_not_awaited()
    assert store._client.keys == {}


async def test_a_planning_failure_is_in_the_record_and_leaves_no_lock():
    for query in ("?max_usd=5", "?max_usd=5&execute=true"):
        resp, store, plan, run = _post(BASE + query, plan=RuntimeError("boom"))
        record = _record(store, resp)
        assert record["status"] == "failed" and record["error"] == "pipeline_error" and "boom" in record["detail"]
        run.assert_not_awaited()
        assert store._client.keys == {}


async def test_a_second_call_while_the_state_is_locked_is_a_409_and_a_dry_run_is_not():
    from ddp_sync.services.redis_store import acquire_state_lock

    lock = _LockClient()
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=MagicMock(_client=lock)):
        assert await acquire_state_lock("fl", 100, owner="the-archive-or-the-first-run")
    resp, store, plan, run = _post(BASE + "?max_usd=5&execute=true", store=_Store(lock))
    assert resp.status_code == 409
    plan.assert_not_awaited()
    run.assert_not_awaited()
    assert store.records == {}
    assert next(iter(lock.keys.values())) == "the-archive-or-the-first-run"  # the holder's lock is untouched
    resp, *_ = _post(BASE + "?max_usd=5", store=_Store(lock))
    assert resp.status_code == 202


async def test_without_redis_the_route_is_a_503_and_takes_no_lock():
    resp, store, plan, run = _post(BASE + "?max_usd=5&execute=true", store=_Store(available=False))
    assert resp.status_code == 503 and store._client.keys == {}
    plan.assert_not_awaited()


async def test_a_record_that_cannot_be_written_gives_the_lock_back():
    store = _Store()
    store.create_legbot_session_run = AsyncMock(return_value=False)
    resp, store, plan, run = _post(BASE + "?max_usd=5&execute=true", store=store)
    assert resp.status_code == 503 and store._client.keys == {}
    plan.assert_not_awaited()


async def test_the_route_refuses_what_it_cannot_run():
    resp, *_ = _post("/trigger/knowledge-base-ledger-embed/ca?max_usd=5")
    assert resp.status_code == 404
    resp, *_ = _post(BASE + "?max_usd=5", settings=SyncSettings())
    assert resp.status_code == 503


async def test_the_routes_need_the_same_api_key_as_their_siblings():
    from ddp_sync.api.auth import api_key_auth
    from ddp_sync.api.routes.triggers import router

    def requires_key(method, path):
        route = next(r for r in router.routes if getattr(r, "path", "") == path and method in r.methods)
        return any(d.call is api_key_auth for d in route.dependant.dependencies)

    assert requires_key("POST", "/trigger/knowledge-base-ledger-embed/{jurisdiction}")
    assert requires_key("GET", "/trigger/knowledge-base-ledger-embed/{run_id}")
    assert requires_key("POST", "/trigger/knowledge-base-reconcile/{jurisdiction}")


async def test_the_state_lock_is_held_for_the_whole_run_and_not_for_a_dry_run():
    held_during = {}
    stack, store, plan, run = _env()

    async def run_seen(*a, **kw):
        held_during["run"] = dict(store._client.keys)
        return {"stopped_reason": "done"}

    async def plan_seen(*a, **kw):
        held_during["plan"] = dict(store._client.keys)
        return OK_PLAN

    run.side_effect, plan.side_effect = run_seen, plan_seen
    with stack:
        _client().post(BASE + "?max_usd=5&execute=true")
        assert held_during["plan"] and held_during["run"]  # the lock covers the plan and the run
        held_during.clear()
        _client().post(BASE + "?max_usd=5")
    assert held_during["plan"] == {}


async def test_a_dry_run_is_told_when_the_plan_failed_but_not_when_it_is_dear():
    resp, store, plan, run = _post(BASE + "?max_usd=5", plan={"status": "error", "error": "ledger_unavailable"})
    assert _record(store, resp)["status"] == "failed" and _record(store, resp)["error"] == "plan_error:ledger_unavailable"
    resp, store, plan, run = _post(BASE + "?max_usd=0.4")  # the estimate (0.5) is above the cap: information, not a failure
    assert _record(store, resp)["status"] == "completed" and _record(store, resp)["result"]["would_embed"]["estimated_usd"] == 0.5


async def test_a_failed_first_record_save_still_ends_in_a_final_record_attempt_and_gives_the_lock_back():
    stack, store, plan, run = _env()
    real = store.set_legbot_session_run
    calls = []

    async def flaky(run_id, data):
        calls.append(data["status"])
        if len(calls) == 1:
            raise RuntimeError("redis blip")
        await real(run_id, data)

    store.set_legbot_session_run = flaky
    with stack:
        resp = _client().post(BASE + "?max_usd=5&execute=true")
    assert resp.status_code == 202
    assert store._client.keys == {}  # the hand-off lock was released, not left for its 15-minute TTL
    plan.assert_not_awaited()
    assert _record(store, resp)["status"] == "failed" and _record(store, resp)["error"] == "pipeline_error"


async def test_a_hand_off_lock_that_expired_before_the_task_started_is_state_busy_and_another_owners_lock_is_kept():
    stack, store, plan, run = _env()
    with stack:
        from fastapi import BackgroundTasks

        from ddp_sync.api.routes.triggers import trigger_knowledge_base_ledger_embed

        tasks = BackgroundTasks()
        answer = await trigger_knowledge_base_ledger_embed("FL", tasks, max_usd=5.0, execute=True, token="t")
        assert answer["status"] == "accepted"
        store._client.keys.clear()  # the 15-minute hand-off TTL ran out ...
        store._client.keys["ddp:pipeline_lock:fl"] = "someone-else"  # ... and another run took the state
        await tasks()
    assert _record(store, MagicMock(json=lambda: answer))["error"] == "state_busy"
    plan.assert_not_awaited()
    run.assert_not_awaited()
    assert list(store._client.keys.values()) == ["someone-else"]
