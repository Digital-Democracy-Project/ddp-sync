"""SYNC-211: a background LegBot session run survives a ddp-sync restart. Its request is saved in its Redis record; at
start-up the run is started AGAIN from that request (same run id) instead of being marked `lost`, up to a cap, unless an
operator asked for the restart to stop it. Nothing in memory is restored: the broker's coverage check and work list are the
progress record, so a run started again works only what is left."""

from __future__ import annotations

import asyncio
import json
import urllib.error
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync import cli, status_report
from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes import health as health_routes
from ddp_sync.api.routes.triggers import router as trigger_router
from ddp_sync.config import SyncSettings, _resume_max
from ddp_sync.pipelines import scraper_triggered_legbot as stl
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.services import redis_store as rs_module
from ddp_sync.services.redis_store import RedisStore
from tests.test_sync_179_restart_stops_session_runs import _Fake

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")

PREFIX = RedisStore.LEGBOT_SESSION_RUN_PREFIX


def _request(**over):
    base = dict(artifact_types=["bill_summary", "bill_pros_cons"], include_org_research=False, limit=None,
                include_concept_statements=True, include_policy_statement=True, retry_failed=False, dry_run=False,
                bill_candidates=[{"gov_id": "HB 1", "bill_openstates_id": "ocd-bill/1", "session_code": "2026"}],
                require_trigger_enabled=False, environment=None)
    base.update(over)
    return stl.session_run_request(**base)


def _run(run_id="legbot-session-a", iso2="FL", session="2026", *, status="running", resume_count=0, request="default"):
    now = datetime.now(UTC).isoformat()
    return {"run_id": run_id, "status": status, "jurisdiction_iso2": iso2, "session_code": session,
            "accepted_at": "2026-11-29T20:00:00+00:00", "updated_at": now, "finished_at": None, "error": None,
            "result": None, "request": _request() if request == "default" else request, "resume_count": resume_count}


@pytest.fixture
def redis(monkeypatch):
    store = RedisStore()
    fake = _Fake()
    store._client = fake
    monkeypatch.setattr(rs_module, "_redis_store", store)
    monkeypatch.setattr(stl, "get_settings", lambda: SyncSettings(legbot_scrape_completion_trigger_enabled=True))
    return fake


def _put(fake, record):
    fake.store[f"{PREFIX}{record['run_id']}"] = json.dumps(record).encode()


def _saved(fake, run_id):
    return json.loads(fake.store[f"{PREFIX}{run_id}"])


async def _restart(started=None):
    """A start-up with the run function stood in (or the real one when `started` is None), then wait for what it started."""
    if started is None:
        counts = await stl.stop_previous_process_session_runs()
    else:
        with patch.object(stl, "run_session_pipeline_in_background", new=started):
            counts = await stl.stop_previous_process_session_runs()
    if stl._RESUMED_RUN_TASKS:
        await asyncio.gather(*list(stl._RESUMED_RUN_TASKS))
    return counts


# --- the request that is saved ----------------------------------------------------------------------------------------


def test_the_saved_request_holds_what_was_asked_and_no_address_or_token():
    request = _request(environment="prod")
    assert request["artifact_types"] == ["bill_summary", "bill_pros_cons"] and request["environment"] == "prod"
    assert request["include_policy_statement"] is True and request["resumable"] is True
    assert not ({"broker_api_token", "broker_api_base", "token"} & set(request))


def test_a_dry_run_is_saved_as_not_resumable():
    request = _request(dry_run=True)
    assert request["resumable"] is False and "dry run" in request["not_resumable_because"]


def test_a_bill_list_over_the_bound_is_not_kept_and_the_run_is_not_resumable():
    big = [{"gov_id": f"HB {i}", "bill_openstates_id": f"o{i}", "session_code": "2026"}
           for i in range(stl.RESUME_MAX_BILL_CANDIDATES + 1)]
    request = _request(bill_candidates=big)
    assert request["bill_candidates"] is None and request["resumable"] is False
    assert str(stl.RESUME_MAX_BILL_CANDIDATES) in request["not_resumable_because"]
    assert _request(bill_candidates=big[:stl.RESUME_MAX_BILL_CANDIDATES])["resumable"] is True  # the bound itself fits


def _route_client():
    app = FastAPI()
    app.include_router(trigger_router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    return TestClient(app)


def test_the_route_saves_the_request_with_the_record_and_never_a_token_or_address():
    runs: dict[str, dict] = {}
    rs = MagicMock()
    rs._client = _Fake()

    async def set_run(run_id, data):
        runs[run_id] = json.loads(json.dumps(data))

    rs.set_legbot_session_run = set_run
    settings = SyncSettings(ondemand_broker_api_base_dev="http://dev-broker.example:8080",
                            ondemand_broker_api_token_dev="dev-secret-token")
    payload = {"jurisdiction_iso2": "fl", "session_code": "2026F", "artifact_types": ["bill_summary"],
               "include_org_research": False, "include_concept_statements": False, "retry_failed": False, "limit": 10,
               "background": True}
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=rs), \
            patch("ddp_sync.api.routes.triggers.get_settings", return_value=settings), \
            patch.object(stl, "run_session_pipeline_in_background", new=AsyncMock()) as run:
        response = _route_client().post("/trigger/bill-artifact-generation", json=payload,
                                        headers={"X-DDP-Environment": "dev"})
    assert response.status_code == 202
    saved = runs[response.json()["run_id"]]
    assert saved["request"]["environment"] == "dev" and saved["request"]["artifact_types"] == ["bill_summary"]
    assert saved["resume_count"] == 0 and saved["request"]["resumable"] is True
    text = json.dumps(saved)
    assert "dev-secret-token" not in text and "dev-broker.example" not in text
    assert run.await_args.kwargs["record"]["request"] == saved["request"]  # the same record goes to the run
    assert run.await_args.kwargs["broker_api_token"] == "dev-secret-token"  # the run itself still gets the real target


def test_a_dry_run_through_the_route_is_saved_as_not_resumable():
    runs: dict[str, dict] = {}
    rs = MagicMock()
    rs._client = _Fake()

    async def set_run(run_id, data):
        runs[run_id] = json.loads(json.dumps(data))

    rs.set_legbot_session_run = set_run
    payload = {"jurisdiction_iso2": "fl", "session_code": "2026F", "artifact_types": ["bill_summary"],
               "include_org_research": False, "include_concept_statements": False, "retry_failed": False, "limit": 10,
               "background": True, "dry_run": True}
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=rs), \
            patch.object(stl, "run_session_pipeline_in_background", new=AsyncMock()):
        response = _route_client().post("/trigger/bill-artifact-generation", json=payload)
    assert runs[response.json()["run_id"]]["request"]["resumable"] is False


# --- start-up: resume or lost -------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_run_with_a_saved_request_is_started_again_with_the_same_run_id_and_its_request(redis):
    _put(redis, _run())
    redis.store[stl._lock_key("FL", "2026")] = b"old-process"
    started = AsyncMock()
    counts = await _restart(started)
    assert counts == {"runs": 0, "locks": 1, "resumed": 1}
    started.assert_awaited_once()
    assert started.await_args.args == ("legbot-session-a", "FL", "2026")
    kwargs = started.await_args.kwargs
    assert kwargs["artifact_types"] == ["bill_summary", "bill_pros_cons"] and kwargs["include_policy_statement"] is True
    assert kwargs["include_concept_statements"] is True and kwargs["dry_run"] is False
    assert kwargs["bill_candidates"] == [{"gov_id": "HB 1", "bill_openstates_id": "ocd-bill/1", "session_code": "2026"}]
    assert kwargs["require_trigger_enabled"] is False
    record = kwargs["record"]
    assert record["status"] == "running" and record["resume_count"] == 1 and record["resumed_at"]
    assert record["finished_at"] is None and record["error"] is None
    assert _saved(redis, "legbot-session-a")["resume_count"] == 1  # and it is saved before the run starts
    assert stl._lock_key("FL", "2026") not in redis.store  # the old lock is gone; the run takes its own again


@pytest.mark.asyncio
async def test_a_queued_run_with_a_saved_request_is_resumed_too(redis):
    _put(redis, _run(status="queued"))
    started = AsyncMock()
    assert (await _restart(started))["resumed"] == 1
    assert started.await_args.kwargs["record"]["status"] == "running"


@pytest.mark.asyncio
async def test_the_broker_target_is_looked_up_again_and_never_saved(redis):
    _put(redis, _run(request=_request(environment="prod")))
    started = AsyncMock()
    with patch("ddp_sync.api.routes.triggers._resolve_batch_broker_target",
               return_value=("https://prod-broker.example", "prod-secret-token")) as resolve:
        await _restart(started)
    resolve.assert_called_once_with("prod")
    assert started.await_args.kwargs["broker_api_base"] == "https://prod-broker.example"
    assert started.await_args.kwargs["broker_api_token"] == "prod-secret-token"
    stored = redis.store[f"{PREFIX}legbot-session-a"].decode()
    assert "prod-secret-token" not in stored and "prod-broker.example" not in stored


@pytest.mark.asyncio
async def test_a_run_whose_broker_target_cannot_be_found_again_is_lost_with_the_reason(redis):
    from fastapi import HTTPException

    _put(redis, _run(request=_request(environment="prod")))
    started = AsyncMock()
    with patch("ddp_sync.api.routes.triggers._resolve_batch_broker_target",
               side_effect=HTTPException(status_code=503, detail="ONDEMAND_BROKER_API_BASE_PROD is not configured")):
        counts = await _restart(started)
    started.assert_not_awaited()
    record = _saved(redis, "legbot-session-a")
    assert record["status"] == "lost" and record["resume_refused"].startswith("cannot_resume: ONDEMAND_BROKER_API_BASE_PROD")
    assert counts["runs"] == 1 and counts["resumed"] == 0


@pytest.mark.asyncio
async def test_the_cap_is_the_number_of_resumes_per_run_and_the_next_restart_marks_it_lost_with_one_alert(redis):
    _put(redis, _run("under", resume_count=1))
    _put(redis, _run("at-cap", resume_count=2))
    started = AsyncMock()
    with patch.object(stl, "post_alert", return_value=True) as alert:
        counts = await _restart(started)
    assert [c.args[0] for c in started.await_args_list] == ["under"]  # resumed a second time: still allowed
    assert _saved(redis, "under")["resume_count"] == 2
    capped = _saved(redis, "at-cap")
    assert capped["status"] == "lost" and capped["resume_refused"] == "resume_cap_reached"
    assert capped["error"] == stl.RESTART_STOPPED_ERROR and capped["resume_count"] == 2
    assert counts == {"runs": 1, "locks": 0, "resumed": 1}
    alert.assert_called_once()
    assert alert.call_args.kwargs["source"] == "legbot_session.resume_cap"
    assert alert.call_args.kwargs["dedupe_key"] == "legbot_session_resume_cap:at-cap"
    assert "at-cap" in alert.call_args.args[0] and "marked lost" in alert.call_args.args[0]


@pytest.mark.asyncio
async def test_a_failing_alert_never_breaks_startup(redis):
    _put(redis, _run("at-cap", resume_count=2))
    with patch.object(stl, "post_alert", side_effect=RuntimeError("slack down")):
        counts = await _restart(AsyncMock())
    assert counts["runs"] == 1 and _saved(redis, "at-cap")["status"] == "lost"


@pytest.mark.asyncio
async def test_a_cap_of_zero_turns_resuming_off(redis, monkeypatch):
    monkeypatch.setattr(stl, "get_settings", lambda: SyncSettings(legbot_session_resume_max=0))
    _put(redis, _run())
    started = AsyncMock()
    counts = await _restart(started)
    started.assert_not_awaited()
    assert counts["resumed"] == 0 and _saved(redis, "legbot-session-a")["resume_refused"] == "resuming_is_off"


@pytest.mark.asyncio
async def test_a_raised_cap_allows_more_resumes(redis, monkeypatch):
    monkeypatch.setattr(stl, "get_settings", lambda: SyncSettings(legbot_session_resume_max=5))
    _put(redis, _run(resume_count=4))
    started = AsyncMock()
    assert (await _restart(started))["resumed"] == 1


# --- the do-not-resume marker --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_marker_stops_every_run_from_coming_back_and_is_read_once(redis):
    store = rs_module.get_redis_store()
    assert await stl.set_no_resume_marker(store) is True
    assert stl.NO_RESUME_KEY in redis.store
    _put(redis, _run("a"))
    _put(redis, _run("b", iso2="NE", session="109"))
    started = AsyncMock()
    counts = await _restart(started)
    started.assert_not_awaited()
    assert counts == {"runs": 2, "locks": 0, "resumed": 0}
    for run_id in ("a", "b"):
        record = _saved(redis, run_id)
        assert record["status"] == "lost" and record["resume_refused"] == "do_not_resume_marker"
    assert stl.NO_RESUME_KEY not in redis.store  # read once: the NEXT restart resumes again
    _put(redis, _run("c"))
    started = AsyncMock()
    assert (await _restart(started))["resumed"] == 1


@pytest.mark.asyncio
async def test_a_marker_is_kept_when_the_scan_fails_part_way_and_still_holds_at_the_next_start_up(redis):
    """pm-review: the marker is forgotten only after every record was dealt with. Redis failing mid-scan leaves a run `running`
    and the operator's wish in place, so the NEXT start-up still does not bring that run back."""
    store = rs_module.get_redis_store()
    await stl.set_no_resume_marker(store)
    _put(redis, _run("first"))
    _put(redis, _run("second", iso2="NE", session="109"))
    original = redis.get
    failing = {"on": True}

    async def get(key):
        if failing["on"] and key.endswith("second"):
            raise ConnectionError("redis hiccup mid-scan")
        return await original(key)

    redis.get = get
    started = AsyncMock()
    counts = await _restart(started)
    started.assert_not_awaited()  # nothing was resumed against the marker
    assert stl.NO_RESUME_KEY in redis.store  # kept: the scan did not finish
    assert counts["runs"] == 1 and _saved(redis, "second")["status"] == "running"  # the one it could not reach
    failing["on"] = False
    counts = await _restart(started)
    started.assert_not_awaited()
    assert _saved(redis, "second")["status"] == "lost" and _saved(redis, "second")["resume_refused"] == "do_not_resume_marker"
    assert stl.NO_RESUME_KEY not in redis.store  # and now, after a clean scan, it is forgotten


@pytest.mark.asyncio
async def test_the_marker_is_forgotten_after_a_clean_start_up_even_when_there_was_no_run(redis):
    await stl.set_no_resume_marker(rs_module.get_redis_store())
    await _restart(AsyncMock())
    assert stl.NO_RESUME_KEY not in redis.store


@pytest.mark.asyncio
async def test_one_records_bad_counter_does_not_stop_the_other_runs_being_dealt_with(redis):
    bad = _run("bad")
    bad["resume_count"] = "not a number"
    _put(redis, bad)
    _put(redis, _run("good"))
    started = AsyncMock()
    counts = await _restart(started)
    assert _saved(redis, "bad")["status"] == "lost" and _saved(redis, "bad")["resume_refused"] == "resume_count_unreadable"
    assert [c.args[0] for c in started.await_args_list] == ["good"]
    assert counts == {"runs": 1, "locks": 0, "resumed": 1}


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["jurisdiction_iso2", "session_code"])
async def test_a_record_missing_the_state_or_session_is_lost_not_a_crash(redis, field):
    broken = _run("broken")
    broken[field] = ""
    _put(redis, broken)
    _put(redis, _run("good"))
    started = AsyncMock()
    counts = await _restart(started)
    assert _saved(redis, "broken")["resume_refused"] == "incomplete_record"
    assert [c.args[0] for c in started.await_args_list] == ["good"] and counts["resumed"] == 1


@pytest.mark.asyncio
async def test_start_up_never_raises_when_a_resumed_run_cannot_be_launched_and_the_record_does_not_say_running(redis):
    """pm-review round 2: a run whose task could not be created is marked lost with the reason (not left `running` with no run);
    the other runs are still started."""
    _put(redis, _run("fails"))
    _put(redis, _run("works"))

    def launch(run_id, *args, **kwargs):
        if run_id == "fails":
            raise RuntimeError("cannot build the coroutine")
        return AsyncMock()(run_id, *args, **kwargs)

    counts = await _restart(MagicMock(side_effect=launch))  # does not raise
    failed = _saved(redis, "fails")
    assert failed["status"] == "lost" and failed["resume_refused"].startswith("cannot_start: cannot build the coroutine")
    assert failed["error"] == stl.RESTART_STOPPED_ERROR and failed["finished_at"]
    assert counts == {"runs": 1, "locks": 0, "resumed": 1}  # only the run that really started counts as resumed
    assert _saved(redis, "works")["status"] == "running"


@pytest.mark.asyncio
async def test_a_coroutine_whose_task_cannot_be_created_is_closed(redis):
    _put(redis, _run())
    closed = []

    class Coroutine:
        def close(self):
            closed.append(True)

    with patch.object(stl.asyncio, "create_task", side_effect=RuntimeError("no running loop")):
        counts = await _restart(MagicMock(return_value=Coroutine()))
    assert closed == [True] and counts == {"runs": 1, "locks": 0, "resumed": 0}
    assert _saved(redis, "legbot-session-a")["status"] == "lost"


@pytest.mark.asyncio
async def test_the_marker_can_be_withdrawn(redis):
    store = rs_module.get_redis_store()
    await stl.set_no_resume_marker(store)
    assert await stl.clear_no_resume_marker(store) is True
    _put(redis, _run())
    assert (await _restart(AsyncMock()))["resumed"] == 1


@pytest.mark.asyncio
async def test_a_marker_that_cannot_be_read_means_do_not_resume(redis):
    original = redis.get

    async def get(key):
        if key == stl.NO_RESUME_KEY:
            raise ConnectionError("redis hiccup")
        return await original(key)

    redis.get = get
    _put(redis, _run())
    started = AsyncMock()
    counts = await _restart(started)
    started.assert_not_awaited()
    assert counts["resumed"] == 0 and _saved(redis, "legbot-session-a")["resume_refused"] == "do_not_resume_marker"


@pytest.mark.asyncio
async def test_the_marker_is_not_set_when_there_is_no_redis():
    assert await stl.set_no_resume_marker(RedisStore()) is False
    assert await stl.clear_no_resume_marker(RedisStore()) is False


# --- what is never resumed -----------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_dry_run_and_an_oversized_list_are_marked_lost_with_their_reason(redis):
    _put(redis, _run("dry", request=_request(dry_run=True)))
    big = [{"gov_id": f"HB {i}", "bill_openstates_id": f"o{i}", "session_code": "2026"}
           for i in range(stl.RESUME_MAX_BILL_CANDIDATES + 1)]
    _put(redis, _run("big", request=_request(bill_candidates=big)))
    started = AsyncMock()
    counts = await _restart(started)
    started.assert_not_awaited()
    assert counts["runs"] == 2
    assert "dry run" in _saved(redis, "dry")["resume_refused"]
    assert "over" in _saved(redis, "big")["resume_refused"]


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["completed", "partial", "failed", "lost"])
async def test_a_finished_run_is_left_alone_even_with_a_saved_request(redis, status):
    _put(redis, _run(status=status))
    before = redis.store[f"{PREFIX}legbot-session-a"]
    started = AsyncMock()
    counts = await _restart(started)
    started.assert_not_awaited()
    assert redis.store[f"{PREFIX}legbot-session-a"] == before
    assert counts["runs"] == 0 and counts["resumed"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("request_value", [None, {"version": 99, "resumable": True}, {"resumable": True}])
async def test_a_record_with_no_usable_saved_request_is_lost_as_under_sync_179(redis, request_value):
    _put(redis, _run(request=request_value))
    started = AsyncMock()
    counts = await _restart(started)
    started.assert_not_awaited()
    record = _saved(redis, "legbot-session-a")
    assert record["status"] == "lost" and record["error"] == stl.RESTART_STOPPED_ERROR and "resume_refused" not in record
    assert counts["runs"] == 1


# --- a run that is started again really works only what is left ------------------------------------------------------------


_VERSION = {"version_date": "2026-06-01", "version_note": "c1", "bill_title": "T", "chamber_classification": "lower",
            "jurisdiction_classification": "state"}
_COVERED = {"artifacts": {"bill_summary": {"status": "complete"}}}


class _World:
    """The broker as the pipeline sees it: a bill with a complete summary is covered. `generate` writes one."""

    def __init__(self, bills=6, block=None):
        self.bills = [{"gov_id": f"HB {i}", "bill_openstates_id": f"HB-{i}", "session_code": "2026"} for i in range(bills)]
        self.covered: set[str] = set()
        self.generated: list[str] = []
        self.block = block  # bill id whose generation never finishes (the restart arrives while it is running)
        self.blocked = asyncio.Event()

    async def lister(self, jurisdiction, session_code, **kwargs):
        return self.bills

    async def coverage(self, *, jurisdiction, session_code, gov_id, **kwargs):
        return _COVERED if gov_id in self.covered else None

    async def generate(self, *, bill_openstates_id, **kwargs):
        self.generated.append(bill_openstates_id)
        if bill_openstates_id == self.block:
            self.blocked.set()
            await asyncio.sleep(3600)
        self.covered.add(bill_openstates_id.replace("HB-", "HB "))
        return {"id": 1, "status": "complete"}

    def patches(self):
        runner = "ddp_sync.pipelines.session_pipeline_runner"
        return [
            patch(f"{runner}.list_current_session_bill_candidates", new=self.lister),
            patch(f"{runner}.get_bill_artifacts", new=self.coverage),
            patch(f"{runner}.get_current_version_identity", new=AsyncMock(return_value=_VERSION)),
            patch(f"{runner}.get_archived_bill_text", new=AsyncMock(return_value=None)),
            patch(f"{runner}.generate_and_store_bill_artifact", new=self.generate),
            patch(f"{runner}.list_polled_bill_ids", new=AsyncMock(return_value=set())),
        ]


@pytest.mark.asyncio
async def test_a_resumed_run_finishes_under_its_own_run_id_and_redoes_no_covered_bill(redis, monkeypatch):
    """The whole path with the real functions: a run is cut off while bill 3 is being generated (bills 0 to 2 are written), ddp-sync
    restarts, and the run is started again from its saved request. Only bill 3 (in flight at the restart) and the bills that had
    not started are worked; the record ends `completed` under the SAME run id, with its request and resume_count kept."""
    settings = SyncSettings(legbot_scrape_completion_trigger_enabled=True, session_pipeline_concurrency=1)
    monkeypatch.setattr(stl, "get_settings", lambda: settings)
    monkeypatch.setattr(spr, "get_settings", lambda: settings)
    world = _World(bills=6, block="HB-3")
    request = _request(artifact_types=["bill_summary"], include_concept_statements=False, include_policy_statement=False,
                       bill_candidates=None)
    record = stl.new_session_run_record("legbot-session-e2e", "FL", "2026", request)
    await rs_module.get_redis_store().set_legbot_session_run("legbot-session-e2e", record)
    patches = world.patches()
    for p in patches:
        p.start()
    try:
        life_one = asyncio.create_task(stl.run_session_pipeline_in_background(
            "legbot-session-e2e", "FL", "2026", record=record, **stl._resume_kwargs(request)))
        await asyncio.wait_for(world.blocked.wait(), timeout=10)
        assert world.generated == ["HB-0", "HB-1", "HB-2", "HB-3"]
        life_one.cancel()  # the process goes away; Redis keeps the record, saying "running"
        with pytest.raises(asyncio.CancelledError):
            await life_one
        assert _saved(redis, "legbot-session-e2e")["status"] == "running"
        redis.store[stl._lock_key("FL", "2026")] = b"left-by-the-old-process"

        world.block = None  # the restarted process: nothing blocks any more
        world.generated.clear()
        counts = await _restart()
    finally:
        for p in patches:
            p.stop()
    assert counts["resumed"] == 1
    assert world.generated == ["HB-3", "HB-4", "HB-5"]  # bills 0 to 2 were covered: not worked again
    final = _saved(redis, "legbot-session-e2e")
    assert final["status"] == "completed" and final["run_id"] == "legbot-session-e2e"
    assert final["resume_count"] == 1 and final["resumed_at"] and final["request"]["artifact_types"] == ["bill_summary"]
    assert stl._lock_key("FL", "2026") not in redis.store  # the resumed run took the lock and released it


@pytest.mark.asyncio
async def test_a_run_not_resumed_keeps_the_request_in_its_final_record(redis):
    """The record the run writes at the end still carries the saved request (the background function starts from the record it
    was given, it does not make a new bare one)."""
    record = stl.new_session_run_record("r1", "FL", "2026", _request())
    with patch.object(stl, "trigger_scraper_session_pipeline",
                      new=AsyncMock(return_value={"success": True, "bills_processed": 1})):
        await stl.run_session_pipeline_in_background("r1", "FL", "2026", record=record)
    final = _saved(redis, "r1")
    assert final["status"] == "completed" and final["request"] == _request() and final["resume_count"] == 0


@pytest.mark.asyncio
async def test_the_record_read_straight_after_a_resume_says_running_not_lost(redis):
    """EC2's poller reads this record and only stops on a final status: a run just resumed must not read as `lost` (the old
    heartbeat could be older than SESSION_RUN_LOST_AFTER_SECONDS when the restart took long)."""
    old = _run()
    old["updated_at"] = "2026-11-29T00:00:00+00:00"  # the restart took hours
    _put(redis, old)
    await _restart(AsyncMock())
    assert stl.session_run_as_read(_saved(redis, "legbot-session-a"))["status"] == "running"


# --- ddp-sync status -------------------------------------------------------------------------------------------------------


def _status_data(records):
    return {"running": [], "background_session_runs": records, "sync_tasks": [], "fargate_jobs": [], "legbot_tasks": [],
            "locks": [], "recent": [], "scheduled": {"status": "ok", "jobs": []}}


def test_status_says_a_restart_would_start_a_resumable_run_again_and_not_one_that_cannot():
    resumable, spent, no_request = (_run("legbot-session-a"), _run("legbot-session-b", resume_count=2),
                                    _run("legbot-session-c", request=None))
    restart = status_report.restart_safety(_status_data([resumable, spent, no_request]))
    assert any("legbot-session-a" in text and "started again" in text for text in restart["would_resume"])
    assert not any("legbot-session-b" in text or "legbot-session-c" in text for text in restart["would_resume"])
    assert restart["safe"] is False  # the bills in flight are still interrupted


def test_status_shows_how_often_a_run_was_resumed_and_why_a_lost_one_was_not():
    running = _run("a", resume_count=1)
    lost = _run("b", status="lost")
    lost.update(error=stl.RESTART_STOPPED_ERROR, resume_refused="do_not_resume_marker", finished_at=running["updated_at"])
    text = status_report.format_text(_status_data([running, lost]))
    assert "resumed 1 time(s) after a restart" in text
    assert "[not resumed: do_not_resume_marker]" in text


# --- the command and its routes --------------------------------------------------------------------------------------------


def test_the_no_resume_command_posts_and_the_clear_flag_deletes(capsys):
    seen = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b'{"status": "set"}'

    def fake_urlopen(request, timeout=None):
        seen.append((request.get_method(), request.full_url, request.get_header("Authorization")))
        return Response()

    with patch("urllib.request.urlopen", new=fake_urlopen):
        assert cli.no_resume(url="http://sync.test", api_key="k") == 0
        assert cli.no_resume(clear=True, url="http://sync.test", api_key="k") == 0
    assert seen == [("POST", "http://sync.test/ddp-sync/v1/session-runs/no-resume", "Bearer k"),
                    ("DELETE", "http://sync.test/ddp-sync/v1/session-runs/no-resume", "Bearer k")]
    out = capsys.readouterr().out
    assert "will NOT resume" in out and "withdrawn" in out


def test_the_no_resume_command_says_nothing_was_changed_when_it_could_not_reach_the_service(capsys):
    with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("refused")):
        assert cli.no_resume(url="http://sync.test", api_key="k") == 1
    assert "Nothing was changed" in capsys.readouterr().err


def test_the_no_resume_subcommand_and_its_flags_reach_the_command():
    with patch.object(cli, "no_resume", return_value=0) as command:
        assert cli.main(["no-resume"]) == 0
        assert cli.main(["no-resume", "--clear", "--url", "http://sync.test"]) == 0
    assert [(c.kwargs["clear"], c.kwargs["url"]) for c in command.call_args_list] == [(False, None), (True, "http://sync.test")]


def _health_client(store):
    app = FastAPI()
    app.include_router(health_routes.router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    return TestClient(app)


def test_the_routes_set_and_clear_the_marker_and_refuse_when_redis_is_missing():
    store = RedisStore()
    store._client = _Fake()
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store):
        client = _health_client(store)
        set_response = client.post("/session-runs/no-resume")
        assert set_response.status_code == 200 and set_response.json()["expires_in_seconds"] == stl.NO_RESUME_TTL_SECONDS
        assert stl.NO_RESUME_KEY in store._client.store
        assert client.delete("/session-runs/no-resume").json() == {"status": "cleared"}
        assert stl.NO_RESUME_KEY not in store._client.store
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=RedisStore()):
        client = _health_client(None)
        assert client.post("/session-runs/no-resume").status_code == 503  # never says "set" when it was not


# --- the setting ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("raw,expected", [(None, 2), ("", 2), ("  ", 2), ("3", 3), ("0", 0), ("-1", 2), ("two", 2), ("1.5", 2)])
def test_the_resume_cap_setting_fails_safe(raw, expected):
    assert _resume_max(raw) == expected


def test_the_resume_cap_defaults_to_two_and_reads_the_environment(monkeypatch):
    from ddp_sync.config import _load_from_env

    assert SyncSettings().legbot_session_resume_max == 2
    monkeypatch.delenv("LEGBOT_SESSION_RESUME_MAX", raising=False)
    assert _load_from_env()["legbot_session_resume_max"] == 2
    monkeypatch.setenv("LEGBOT_SESSION_RESUME_MAX", "4")
    assert _load_from_env()["legbot_session_resume_max"] == 4
    assert SimpleNamespace  # (kept for the fake settings used above)
