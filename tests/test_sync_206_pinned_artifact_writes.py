"""SYNC-206 (part 3 of SYNC-205): every bill artifact write carries LegBot's pin (model_version, prompt_version, prompt_hash),
the "leave them unset" rule is retired, and the "redo older versions" run walks the broker's stale list state by state,
only when asked, writing over each row and never replacing a good row with a failed one."""

from __future__ import annotations

import pathlib
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.triggers import router
from ddp_sync.pipelines import bill_artifact_redo as redo
from ddp_sync.pipelines.bill_artifact_generation import (
    _write_changelog_answer,
    generate_and_store_bill_artifact,
)
from ddp_sync.services import broker_client
from ddp_sync.services.broker_client import BrokerClientError, list_stale_bill_artifacts
from ddp_sync.services.legbot_client import LegBotDispatchError, get_prompt_pins

GEN = "ddp_sync.pipelines.bill_artifact_generation"
PIN = {"model_version": "mlx-worker:gemma-4", "prompt_version": "3", "prompt_hash": "abc123def456"}
NO_PIN = {"model_version": None, "prompt_version": None, "prompt_hash": None}
COMMON = {"bill_openstates_id": "8d71a94e-0000-0000-0000-000000000001", "jurisdiction": "FL", "session_code": "2026",
              "version_date": "2026-01-05", "version_note": "Introduced"}


def _pins_of(write_kwargs: dict) -> dict:
    return {key: write_kwargs[key] for key in PIN}


@pytest.fixture(autouse=True)
def no_redo_left_reserved():
    redo._active_run = None
    yield
    redo._active_run = None


@pytest.fixture(autouse=True)
def archived_text():
    with patch(f"{GEN}.get_archived_bill_text", new=AsyncMock(return_value="ARCHIVED TEXT")):
        yield


# --- every write carries the pin ----------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_complete_artifact_write_carries_the_pin_from_the_answer():
    answer = {"text": "A summary.", "insufficient_information": False, **PIN}
    with patch(f"{GEN}.dispatch_bill_question", new=AsyncMock(return_value={"answer": answer, "backend": "mlx"})), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 1})) as write:
        await generate_and_store_bill_artifact(**COMMON, artifact_type="bill_summary")
    assert _pins_of(write.await_args.kwargs) == PIN


@pytest.mark.asyncio
async def test_a_failed_artifact_write_carries_the_pin_too():
    answer = {"insufficient_information": True, "reason": "x", **PIN}
    with patch(f"{GEN}.dispatch_bill_question", new=AsyncMock(return_value={"answer": answer, "backend": "mlx"})), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 1})) as write:
        result = await generate_and_store_bill_artifact(**COMMON, artifact_type="bill_summary")
    assert result["status"] == "failed"
    assert _pins_of(write.await_args.kwargs) == PIN


@pytest.mark.asyncio
async def test_an_answer_without_a_pin_writes_none_so_the_row_reads_as_legacy():
    answer = {"text": "A summary.", "insufficient_information": False}  # a LegBot that predates AGENTS-282
    with patch(f"{GEN}.dispatch_bill_question", new=AsyncMock(return_value={"answer": answer, "backend": "mlx"})), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 1})) as write:
        await generate_and_store_bill_artifact(**COMMON, artifact_type="bill_summary")
    assert _pins_of(write.await_args.kwargs) == NO_PIN


_CHANGELOG = {"model_name": "mlx", "bill_openstates_id": "abc", "jurisdiction": "FL", "session_code": "2026",
                  "version_date": "2026-02-01", "version_note": "Amended", "old_version_date": "2026-01-05",
                  "old_version_note": "Introduced", "target_artifact_id": 7, "broker_api_base": None, "broker_api_token": None}


def _changelog_answer(**extra):
    return {"insufficient_information": False, "summary": "Changed a date.", "substantive_changes": [],
            "technical_changes": [], "removed": [], "added": [], **extra}


@pytest.mark.asyncio
async def test_a_changelog_write_carries_the_pin():
    with patch(f"{GEN}._bill_changelog_content_from_answer", return_value="changelog text"), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 7})) as write:
        await _write_changelog_answer(answer=_changelog_answer(**PIN), **_CHANGELOG)
    assert _pins_of(write.await_args.kwargs) == PIN


@pytest.mark.asyncio
async def test_a_failed_changelog_write_carries_the_pin():
    answer = {"insufficient_information": True, "reason": "no diff", **PIN}
    with patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 7})) as write:
        result = await _write_changelog_answer(answer=answer, **_CHANGELOG)
    assert result["status"] == "failed"
    assert _pins_of(write.await_args.kwargs) == PIN


def test_every_artifact_write_that_has_an_answer_passes_the_pin():
    """A write site added later without the pin would leave a row that reads as legacy forever: every write_bill_artifact
    call in the generation module that sets model_name (the ones with an answer in hand) must spread _pin_fields(answer)."""
    source = (pathlib.Path(__file__).resolve().parent.parent / "src/ddp_sync/pipelines/bill_artifact_generation.py").read_text()
    calls = source.split("write_bill_artifact(")[1:]
    with_answer = [call.split("\n        )")[0] for call in calls if "model_name=model_name" in call.split(")\n")[0] + call[:900]]
    assert len(with_answer) >= 6
    missing = [c[:80] for c in with_answer if "_pin_fields(answer)" not in c]
    assert missing == [], f"write_bill_artifact calls with an answer but no pin: {missing}"


# --- the broker client sends what it is given (the old "never send" guards, reversed) -------------------------------------


@pytest.mark.asyncio
async def test_write_bill_artifact_sends_the_pins_it_is_given():
    client = AsyncMock()
    response = MagicMock(status_code=201)
    response.json.return_value = {"id": 1, "created": True}
    client.post = AsyncMock(return_value=response)
    settings = MagicMock(ddp_broker_api_base="http://b", ddp_broker_api_token="t")
    with patch("ddp_sync.services.broker_client.get_settings", return_value=settings), \
            patch("ddp_sync.services.broker_client.httpx.AsyncClient") as cls:
        cls.return_value.__aenter__.return_value = client
        await broker_client.write_bill_artifact(
            bill_openstates_id="abc", jurisdiction="FL", session_code="2026", version_date="d", version_note="n",
            artifact_type="bill_summary", content="x", **PIN)
    payload = client.post.await_args.kwargs["json"]
    assert {key: payload[key] for key in PIN} == PIN


# --- broker stale list and LegBot pins clients -----------------------------------------------------------------------------


def _http(status=200, body=None):
    client = AsyncMock()
    response = MagicMock(status_code=status, text="boom")
    response.json.return_value = body
    client.get = AsyncMock(return_value=response)
    return client


def _broker_settings():
    return MagicMock(ddp_broker_api_base="http://broker", ddp_broker_api_token="tok")


@pytest.mark.asyncio
async def test_list_stale_bill_artifacts_sends_the_current_version_and_the_narrowing():
    client = _http(body={"results": [{"id": 1}], "next_after": None})
    with patch("ddp_sync.services.broker_client.get_settings", return_value=_broker_settings()), \
            patch("ddp_sync.services.broker_client.httpx.AsyncClient") as cls:
        cls.return_value.__aenter__.return_value = client
        out = await list_stale_bill_artifacts(artifact_type="bill_changelog", prompt_version="2", jurisdiction="VA",
                                              session_code="2026", after=5, limit=50)
    assert out == {"results": [{"id": 1}], "next_after": None}
    call = client.get.await_args
    assert call.args[0] == "http://broker/api/bill-artifacts/stale/"
    assert call.kwargs["params"] == {"artifact_type": "bill_changelog", "prompt_version": "2", "jurisdiction": "VA",
                                     "after": 5, "limit": 50, "session": "2026"}
    assert call.kwargs["headers"] == {"Authorization": "Bearer tok"}


@pytest.mark.asyncio
async def test_list_stale_bill_artifacts_raises_on_a_rejection_and_when_unreachable():
    with patch("ddp_sync.services.broker_client.get_settings", return_value=_broker_settings()), \
            patch("ddp_sync.services.broker_client.httpx.AsyncClient") as cls:
        cls.return_value.__aenter__.return_value = _http(status=404)
        with pytest.raises(BrokerClientError, match="404"):
            await list_stale_bill_artifacts(artifact_type="bill_summary", prompt_version="1", jurisdiction="FL")
        unreachable = AsyncMock()
        unreachable.get = AsyncMock(side_effect=httpx.ConnectError("down"))
        cls.return_value.__aenter__.return_value = unreachable
        with pytest.raises(BrokerClientError, match="unreachable"):
            await list_stale_bill_artifacts(artifact_type="bill_summary", prompt_version="1", jurisdiction="FL")


@pytest.mark.asyncio
async def test_get_prompt_pins_reads_cams_and_refuses_a_cams_without_pins():
    settings = MagicMock(cams_base_url="http://cams", cams_api_token="ct")
    pins = {"summary_500char": {"prompt_version": "3", "prompt_hash": "h"}}
    with patch("ddp_sync.services.legbot_client.get_settings", return_value=settings), \
            patch("ddp_sync.services.legbot_client.httpx.AsyncClient") as cls:
        client = _http(body={"pins": pins})
        cls.return_value.__aenter__.return_value = client
        assert await get_prompt_pins() == pins
        assert client.get.await_args.args[0] == "http://cams/api/v1/legbot/prompt-pins"
        cls.return_value.__aenter__.return_value = _http(body={"detail": "x"})
        with pytest.raises(LegBotDispatchError, match="predates AGENTS-282"):
            await get_prompt_pins()
        cls.return_value.__aenter__.return_value = _http(status=404, body={})
        with pytest.raises(LegBotDispatchError, match="404"):
            await get_prompt_pins()


# --- a redo never replaces a good row with a failed one ------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_with_write_failed_row_false_a_declined_answer_leaves_the_old_row_alone():
    answer = {"insufficient_information": True, "reason": "x", **PIN}
    with patch(f"{GEN}.dispatch_bill_question", new=AsyncMock(return_value={"answer": answer, "backend": "mlx"})), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        result = await generate_and_store_bill_artifact(
            **COMMON, artifact_type="bill_summary", target_artifact_id=9, write_failed_row=False)
    assert result == {"status": "failed", "kept_existing_row": True}
    write.assert_not_awaited()


@pytest.mark.asyncio
async def test_with_write_failed_row_false_a_declined_changelog_leaves_the_old_row_alone():
    answer = {"insufficient_information": True, "reason": "no diff", **PIN}
    with patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        result = await _write_changelog_answer(answer=answer, write_failed_row=False, **_CHANGELOG)
    assert result == {"status": "failed", "kept_existing_row": True}
    write.assert_not_awaited()


@pytest.mark.asyncio
async def test_the_recovery_record_remembers_not_to_write_a_failed_row():
    stored = []

    class Store:
        async def set_legbot_task(self, task_id, data):
            stored.append(data)

        async def delete_legbot_task(self, task_id):
            pass

    async def fake_dispatch(*, old_bill_source, diff_source, on_task_created):
        await on_task_created("task-1")
        return {"answer": _changelog_answer(), "backend": "mlx"}

    with patch(f"{GEN}.get_redis_store", return_value=Store()), patch(f"{GEN}.dispatch_bill_changelog", new=fake_dispatch), \
            patch(f"{GEN}._write_changelog_answer", new=AsyncMock(return_value={"status": "complete"})) as write:
        await GEN_dispatch(write_failed_row=False)
    assert stored[0]["write_failed_row"] is False
    assert write.await_args.kwargs["write_failed_row"] is False


async def GEN_dispatch(**extra):
    from ddp_sync.pipelines.bill_artifact_generation import (
        _dispatch_and_write_changelog,
    )

    return await _dispatch_and_write_changelog(
        bill_openstates_id="abc", jurisdiction="FL", session_code="2026", version_date="2026-02-01",
        version_note="Amended", old_bill_source="old", diff_source="diff", old_version_date="2026-01-05",
        old_version_note="Introduced", target_artifact_id=7, broker_api_base=None, broker_api_token=None, **extra)


# --- the redo run -------------------------------------------------------------------------------------------------------------


def _row(i, why="legacy", note="Introduced", date="2026-01-05"):
    return {"id": i, "why": why, "jurisdiction": "VA", "session": "2026", "gov_id": f"HB {i}",
            "bill_openstates_id": f"bill-{i}", "version_date": date, "version_note": note}


class RedoWorld:
    """The four collaborators of run_bill_artifact_redo, patched in its own namespace."""

    def __init__(self, pages, generate_status="complete", current="3"):
        self.pages = list(pages)
        self.list = AsyncMock(side_effect=lambda **kw: self.pages.pop(0))
        self.pins = AsyncMock(return_value={"summary_500char": {"prompt_version": current, "prompt_hash": "h"},
                                            "bill_changelog": {"prompt_version": current, "prompt_hash": "h"}})
        self.generate = AsyncMock(return_value={"status": generate_status})
        self.changelog = AsyncMock(return_value={"status": "complete"})
        self.transitions = AsyncMock(return_value={"transitions": [{
            "new_version_note": "Introduced", "new_version_date": "2026-01-05", "old_bill_source": "old",
            "diff_source": "diff", "old_version_date": "2025-12-01", "old_version_note": "Filed"}]})

    def __enter__(self):
        self._patches = [
            patch.object(redo, "list_stale_bill_artifacts", self.list), patch.object(redo, "get_prompt_pins", self.pins),
            patch.object(redo, "generate_and_store_bill_artifact", self.generate),
            patch.object(redo, "_dispatch_and_write_changelog", self.changelog),
            patch.object(redo, "get_archived_version_transitions", self.transitions)]
        for p in self._patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self._patches:
            p.stop()


def _page(rows, next_after=None):
    return {"results": rows, "next_after": next_after}


@pytest.mark.asyncio
async def test_a_dry_run_lists_and_counts_and_calls_legbot_for_nothing():
    with RedoWorld([_page([_row(1), _row(2, why="prompt")])]) as world:
        out = await redo.run_bill_artifact_redo(jurisdiction_iso2="va", artifact_type="bill_summary", dry_run=True)
    assert (out["listed"], out["by_why"], out["redone"], out["dry_run"]) == (2, {"legacy": 1, "prompt": 1}, 0, True)
    world.generate.assert_not_awaited()
    assert world.list.await_args.kwargs["prompt_version"] == "3"  # the CURRENT version, from LegBot's pins
    assert world.list.await_args.kwargs["jurisdiction"] == "VA"


@pytest.mark.asyncio
async def test_a_real_run_writes_over_each_listed_row_and_follows_the_cursor():
    with RedoWorld([_page([_row(1), _row(2)], next_after=2), _page([_row(3)])]) as world:
        out = await redo.run_bill_artifact_redo(jurisdiction_iso2="VA", artifact_type="bill_summary", dry_run=False,
                                                session_code="2026")
    assert (out["listed"], out["redone"], out["failed"], out["stopped_early"]) == (3, 3, 0, False)
    assert sorted(c.kwargs["target_artifact_id"] for c in world.generate.await_args_list) == [1, 2, 3]
    assert all(c.kwargs["write_failed_row"] is False for c in world.generate.await_args_list)
    first = world.generate.await_args_list[0].kwargs
    assert (first["jurisdiction"], first["session_code"], first["artifact_type"]) == ("VA", "2026", "bill_summary")
    assert [c.kwargs["after"] for c in world.list.await_args_list] == [0, 2]


@pytest.mark.asyncio
async def test_limit_caps_how_many_rows_are_listed_and_redone():
    with RedoWorld([_page([_row(1), _row(2)], next_after=2)]) as world:
        out = await redo.run_bill_artifact_redo(jurisdiction_iso2="VA", artifact_type="bill_summary", dry_run=False,
                                                limit=2)
    assert (out["listed"], out["redone"]) == (2, 2)
    assert world.list.await_count == 1 and world.list.await_args.kwargs["limit"] == 2


@pytest.mark.asyncio
async def test_a_row_legbot_cannot_answer_now_counts_as_failed_and_the_run_goes_on():
    """A declined answer ("failed", the old row kept) is a normal outcome, not an outage: five in a row never stop the run
    (only LegBot or broker EXCEPTIONS count toward the three-in-a-row stop)."""
    with RedoWorld([_page([_row(i) for i in range(1, 6)])], generate_status="failed") as world:
        out = await redo.run_bill_artifact_redo(jurisdiction_iso2="VA", artifact_type="bill_summary", dry_run=False)
    assert (out["redone"], out["failed"], out["stopped_early"]) == (0, 5, False)
    assert world.generate.await_count == 5


@pytest.mark.asyncio
async def test_the_run_stops_after_three_errors_in_a_row():
    rows = [_row(i) for i in range(1, 7)]
    with RedoWorld([_page(rows)]) as world:
        world.generate.side_effect = LegBotDispatchError("CAMS down")
        out = await redo.run_bill_artifact_redo(jurisdiction_iso2="VA", artifact_type="bill_summary", dry_run=False)
    assert out["stopped_early"] is True
    assert world.generate.await_count == 3  # the other three never started
    assert out["failed"] == 3 and out["failures"][0]["error"].startswith("LegBotDispatchError")


@pytest.mark.asyncio
async def test_a_changelog_redo_finds_the_transition_by_version_and_passes_the_old_version():
    with RedoWorld([_page([_row(1)])]) as world:
        out = await redo.run_bill_artifact_redo(jurisdiction_iso2="VA", artifact_type="bill_changelog", dry_run=False)
    assert out["redone"] == 1
    kwargs = world.changelog.await_args.kwargs
    assert (kwargs["old_version_note"], kwargs["old_bill_source"], kwargs["target_artifact_id"]) == ("Filed", "old", 1)
    assert kwargs["write_failed_row"] is False
    world.generate.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_changelog_row_whose_transition_is_gone_is_skipped_not_guessed():
    with RedoWorld([_page([_row(1, note="Enrolled")])]) as world:
        out = await redo.run_bill_artifact_redo(jurisdiction_iso2="VA", artifact_type="bill_changelog", dry_run=False)
    assert (out["skipped"], out["redone"]) == (1, 0)
    world.changelog.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("kwargs", [
    {"artifact_type": "bill_nonsense", "jurisdiction_iso2": "VA"},
    {"artifact_type": "bill_summary", "jurisdiction_iso2": ""},
    {"artifact_type": "bill_summary", "jurisdiction_iso2": "VA", "limit": 0},
])
async def test_bad_arguments_are_refused_before_anything_is_read(kwargs):
    with RedoWorld([]) as world, pytest.raises(ValueError):
        await redo.run_bill_artifact_redo(dry_run=True, **kwargs)
    world.pins.assert_not_awaited()
    world.list.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_run_that_cannot_start_still_leaves_a_failed_result_to_read():
    """The trigger answers 202 before the run starts: when CAMS cannot give the pins, GET by run_id must say why, not 404."""
    with RedoWorld([]) as world:
        world.pins.side_effect = LegBotDispatchError("CAMS unreachable")
        with pytest.raises(LegBotDispatchError):
            await redo.run_bill_artifact_redo(jurisdiction_iso2="VA", artifact_type="bill_summary", dry_run=False,
                                              run_id="bill-artifact-redo-pinsdown")
    result = redo.run_result("bill-artifact-redo-pinsdown")
    assert result["finished"] is True and "CAMS unreachable" in result["error"] and result["current_prompt_version"] is None


@pytest.mark.asyncio
async def test_a_cursor_that_does_not_advance_stops_the_run_instead_of_looping():
    stuck = _page([_row(1)], next_after=1)  # next_after 1 after a page that began at 0, then again 1 after 1
    with RedoWorld([stuck, stuck, stuck, stuck]) as world, pytest.raises(BrokerClientError, match="did not advance"):
        await redo.run_bill_artifact_redo(jurisdiction_iso2="VA", artifact_type="bill_summary", dry_run=True)
    assert world.list.await_count == 2


@pytest.mark.asyncio
async def test_a_cams_without_a_current_version_for_the_type_starts_nothing():
    with RedoWorld([]) as world:
        world.pins.return_value = {}
        with pytest.raises(LegBotDispatchError):
            await redo.run_bill_artifact_redo(jurisdiction_iso2="VA", artifact_type="bill_summary", dry_run=False)
    world.list.assert_not_awaited()


def test_the_redo_types_are_the_artifact_types_ddp_sync_generates_plus_the_changelog():
    from typing import get_args

    from ddp_sync.api.routes.triggers import BillArtifactRedoRequest

    assert set(get_args(BillArtifactRedoRequest.model_fields["artifact_type"].annotation)) == set(redo.REDO_ARTIFACT_TYPES)


def test_nothing_schedules_or_chains_the_redo():
    """Never automatic (Ramon, SYNC-205: state by state, each with its own go): only the trigger route imports the run."""
    src = pathlib.Path(__file__).resolve().parent.parent / "src"
    users = sorted(str(p.relative_to(src)) for p in src.rglob("*.py")
                   if "bill_artifact_redo" in p.read_text() and p.name != "bill_artifact_redo.py")
    assert users == ["ddp_sync/api/routes/triggers.py"]


# --- the trigger routes -----------------------------------------------------------------------------------------------------


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "ok"
    return TestClient(app)


def test_the_route_needs_dry_run_chosen_every_time(client):
    response = client.post("/trigger/bill-artifact-redo", json={"jurisdiction_iso2": "VA", "artifact_type": "bill_summary"})
    assert response.status_code == 422


def test_the_route_starts_a_run_in_the_background_and_passes_the_request_on(client):
    with patch.object(redo, "run_bill_artifact_redo", new=AsyncMock(return_value={})) as run:
        response = client.post("/trigger/bill-artifact-redo", json={
            "jurisdiction_iso2": "va", "artifact_type": "bill_changelog", "dry_run": True, "session_code": "2026", "limit": 5})
    assert response.status_code == 202
    body = response.json()
    assert body["dry_run"] is True and body["run_id"].startswith("bill-artifact-redo-")
    kwargs = run.await_args.kwargs
    assert (kwargs["jurisdiction_iso2"], kwargs["artifact_type"], kwargs["dry_run"], kwargs["limit"]) == ("va", "bill_changelog", True, 5)
    assert kwargs["run_id"] == body["run_id"]


_REAL_BODY = {"jurisdiction_iso2": "VA", "artifact_type": "bill_summary", "dry_run": False}


def test_the_route_refuses_a_second_redo_while_one_is_reserved(client):
    assert redo.reserve("bill-artifact-redo-first")
    with patch.object(redo, "run_bill_artifact_redo", new=AsyncMock()) as run:
        response = client.post("/trigger/bill-artifact-redo", json=_REAL_BODY)
    assert response.status_code == 409
    run.assert_not_awaited()
    redo.release("bill-artifact-redo-first")


def test_a_reservation_is_taken_before_the_202_so_two_requests_cannot_both_be_admitted():
    assert redo.reserve("a") is True
    assert redo.reserve("b") is False  # the second request, arriving before the first run has even started
    redo.release("b")  # a stranger's release changes nothing
    assert redo.reserve("c") is False
    redo.release("a")
    assert redo.reserve("c") is True


def test_the_reservation_is_released_when_the_run_ends_or_fails(client):
    with patch.object(redo, "run_bill_artifact_redo", new=AsyncMock(return_value={})):
        assert client.post("/trigger/bill-artifact-redo", json=_REAL_BODY).status_code == 202
    assert redo._active_run is None
    with patch.object(redo, "run_bill_artifact_redo", new=AsyncMock(side_effect=RuntimeError("boom"))):
        assert client.post("/trigger/bill-artifact-redo", json=_REAL_BODY).status_code == 202
    assert redo._active_run is None
    with patch.object(redo, "run_bill_artifact_redo", new=AsyncMock(return_value={})):
        assert client.post("/trigger/bill-artifact-redo", json=_REAL_BODY).status_code == 202  # not stuck at 409


def test_an_unknown_artifact_type_is_refused(client):
    response = client.post("/trigger/bill-artifact-redo", json={
        "jurisdiction_iso2": "VA", "artifact_type": "qa_report", "dry_run": True})
    assert response.status_code == 422


def test_the_result_route_returns_a_run_and_404s_an_unknown_one(client):
    redo._RESULTS["bill-artifact-redo-x"] = {"run_id": "bill-artifact-redo-x", "listed": 4}
    try:
        assert client.get("/trigger/bill-artifact-redo/bill-artifact-redo-x").json()["listed"] == 4
        assert client.get("/trigger/bill-artifact-redo/nope").status_code == 404
    finally:
        redo._RESULTS.pop("bill-artifact-redo-x", None)
