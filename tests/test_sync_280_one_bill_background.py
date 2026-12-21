"""SYNC-280: the one-bill LegBot route's background mode (`background: true`): 202 at once, a record in Redis under the caller's run id, a repeat of
the same run id is ONE run, the record is read back by GET. The default (synchronous) answer is unchanged (its own tests: test_trigger_legbot_analyze_bill_full)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from tests.test_trigger_legbot_analyze_bill_full import (
    _RUN_RESULT,
    _VALID_PAYLOAD,
    _configured_settings,
    _make_authed_client,
)

HEADERS = {"X-DDP-Environment": "dev"}
RUN = "run-0123456789"


def _store(available=True):
    """The store with real async run-record methods backed by a dict (the same helper shape the session-run tests use)."""
    store, runs = MagicMock(), {}
    store.is_available = available

    async def set_run(run_id, data):
        runs[run_id] = dict(data)

    async def get_run(run_id):
        return runs.get(run_id)

    async def create_run(run_id, data):  # the atomic create-if-absent (SET NX): False when the id is taken
        if run_id in runs:
            return False
        runs[run_id] = dict(data)
        return True

    store.set_legbot_session_run, store.get_legbot_session_run, store.create_legbot_session_run = set_run, get_run, create_run
    return store, runs


def _post(client, store, run_mock, **extra):
    with patch("ddp_sync.api.routes.triggers.get_settings", return_value=_configured_settings()), \
            patch("ddp_sync.services.redis_store.get_redis_store", return_value=store), \
            patch("ddp_sync.pipelines.session_pipeline_runner.run_single_bill_full", new=run_mock):
        return client.post("/trigger/legbot-analyze-bill-full", json={**_VALID_PAYLOAD, "background": True, **extra}, headers=HEADERS)


def _get(client, store, run_id=RUN):
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store):
        return client.get(f"/trigger/legbot-analyze-bill-full/{run_id}")


def test_background_answers_202_at_once_and_the_record_reads_back_completed_with_the_result():
    client, (store, runs) = _make_authed_client(), _store()
    run = AsyncMock(return_value=dict(_RUN_RESULT))
    response = _post(client, store, run, run_id=RUN)
    assert response.status_code == 202
    assert response.json() == {"status": "accepted", "run_id": RUN}
    run.assert_awaited_once()  # the TestClient runs the background task before returning
    body = _get(client, store).json()
    assert body["status"] == "completed" and body["error"] is None and body["finished_at"]
    assert body["result"]["gov_id"] == "SB123" and body["result"]["artifacts_generated"] == ["bill_summary"]
    assert body["request"]["gov_id"] == "SB123" and "broker_api_token" not in str(body)  # no token or address in the record
    assert list(runs) == ["legbot-bill-" + RUN]  # kept apart from a session run's records


def test_a_repeat_of_the_same_run_id_is_the_run_it_already_has_not_a_second_run():
    client, (store, _runs) = _make_authed_client(), _store()
    first = AsyncMock(return_value=dict(_RUN_RESULT))
    _post(client, store, first, run_id=RUN)
    second = AsyncMock(return_value=dict(_RUN_RESULT))
    response = _post(client, store, second, run_id=RUN)
    assert response.status_code == 202
    assert response.json() == {"status": "accepted", "run_id": RUN, "already_known": True}
    second.assert_not_awaited()


def test_two_requests_racing_for_the_same_run_id_start_the_run_once():
    """Both pass any earlier look: the atomic create lets exactly one through (the loser is told it is already known)."""
    client, (store, runs) = _make_authed_client(), _store()
    real_create = store.create_legbot_session_run
    calls = []

    async def racing_create(run_id, data):
        calls.append(run_id)
        if len(calls) == 1:  # the other request wins the create between this one's look and its write
            runs[run_id] = {"run_id": RUN, "status": "queued", "updated_at": datetime.now(timezone.utc).isoformat()}
        return await real_create(run_id, data)

    store.create_legbot_session_run = racing_create
    run = AsyncMock(return_value=dict(_RUN_RESULT))
    response = _post(client, store, run, run_id=RUN)
    assert response.status_code == 202 and response.json().get("already_known") is True
    run.assert_not_awaited()


def test_a_run_id_is_made_here_when_the_caller_sends_none():
    client, (store, _runs) = _make_authed_client(), _store()
    response = _post(client, store, AsyncMock(return_value=dict(_RUN_RESULT)))
    assert response.status_code == 202 and response.json()["run_id"].startswith("bill-")


def test_background_without_redis_is_a_503_and_runs_nothing():
    client, (store, _runs) = _make_authed_client(), _store(available=False)
    run = AsyncMock(return_value=dict(_RUN_RESULT))
    assert _post(client, store, run, run_id=RUN).status_code == 503
    run.assert_not_awaited()


def test_a_run_the_pipeline_refuses_is_a_failed_record_invalid_request_not_an_http_status():
    client, (store, _runs) = _make_authed_client(), _store()
    assert _post(client, store, AsyncMock(side_effect=ValueError("nothing to do")), run_id=RUN).status_code == 202
    body = _get(client, store).json()
    assert (body["status"], body["error"], body["detail"]) == ("failed", "invalid_request", "nothing to do")


def test_an_unexpected_error_is_a_failed_record_pipeline_error():
    client, (store, _runs) = _make_authed_client(), _store()
    _post(client, store, AsyncMock(side_effect=RuntimeError("boom")), run_id=RUN)
    body = _get(client, store).json()
    assert (body["status"], body["error"]) == ("failed", "pipeline_error") and "RuntimeError: boom" in body["detail"]


def test_a_cancelled_run_reads_back_cancelled_not_running_and_the_cancel_is_not_swallowed():
    import asyncio

    from ddp_sync.pipelines.single_bill_background import new_bill_run_record, run_single_bill_in_background, storage_id

    store, runs = _store()

    async def go():
        started = asyncio.Event()

        async def slow(**kwargs):
            started.set()
            await asyncio.sleep(30)

        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store), \
                patch("ddp_sync.pipelines.session_pipeline_runner.run_single_bill_full", new=slow):
            task = asyncio.create_task(run_single_bill_in_background(RUN, new_bill_run_record(RUN, {})))
            await started.wait()
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                return True
        return False

    assert asyncio.run(go()) is True  # the cancel propagated
    record = runs[storage_id(RUN)]
    assert record["status"] == "cancelled" and record["finished_at"]


def test_an_unknown_run_id_is_a_404():
    client, (store, _runs) = _make_authed_client(), _store()
    assert _get(client, store, "run-neverheard").status_code == 404


def test_a_run_whose_heartbeat_stopped_reads_back_lost():
    client, (store, runs) = _make_authed_client(), _store()
    old = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    runs["legbot-bill-" + RUN] = {"run_id": RUN, "status": "running", "updated_at": old, "error": None, "result": None}
    body = _get(client, store).json()
    assert body["status"] == "lost" and "restarted" in body["error"]


def test_the_default_is_still_synchronous_and_a_session_run_id_cannot_be_read_through_this_route():
    client, (store, runs) = _make_authed_client(), _store()
    runs["legbot-session-abc"] = {"run_id": "legbot-session-abc", "status": "completed", "updated_at": datetime.now(timezone.utc).isoformat()}
    assert _get(client, store, "legbot-session-abc").status_code == 404  # stored under its own prefix here
    run = AsyncMock(return_value=dict(_RUN_RESULT))
    with patch("ddp_sync.api.routes.triggers.get_settings", return_value=_configured_settings()), \
            patch("ddp_sync.pipelines.session_pipeline_runner.run_single_bill_full", new=run):
        response = client.post("/trigger/legbot-analyze-bill-full", json=_VALID_PAYLOAD, headers=HEADERS)
    assert response.status_code == 200 and response.json()["gov_id"] == "SB123"  # the full result, as always


def test_the_store_creates_a_run_record_only_when_none_exists_one_atomic_set_nx():
    import asyncio
    from types import SimpleNamespace

    from ddp_sync.services.redis_store import RedisStore

    seen = {}

    async def fake_set(key, value, ex=None, nx=False):
        seen.update(key=key, nx=nx, ex=ex)
        return None if seen.get("taken") else True

    rs = RedisStore()
    rs._client = SimpleNamespace(set=fake_set)
    assert asyncio.run(rs.create_legbot_session_run("legbot-bill-x", {"a": 1})) is True
    assert seen["nx"] is True and seen["key"].endswith("legbot-bill-x") and seen["ex"] == rs.LEGBOT_SESSION_RUN_TTL
    seen["taken"] = True
    assert asyncio.run(rs.create_legbot_session_run("legbot-bill-x", {"a": 1})) is False  # SET NX answers None when the key exists
    rs._client = None
    assert asyncio.run(rs.create_legbot_session_run("legbot-bill-x", {"a": 1})) is False  # no Redis: nothing was created
