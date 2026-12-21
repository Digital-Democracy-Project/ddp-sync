"""SYNC-288: the one-bill LegBot route and a bill whose current version identity cannot be read.

1. The route removes a leading `ocd-bill/` from `bill_openstates_id` (api-v3's own form of the id): the version lookup adds it itself, so
   `ocd-bill/ocd-bill/<uuid>` was a 404 that every type then reported as failed, with no error.
2. A bill with no readable version ends with a non-empty `error` ("no_version_identity: <why>") in the run result AND in the background record.
3. A dry run does the same read and agrees with the real run.
4. The types go to `artifacts_unresolved`, never `artifacts_failed` (real dispatch failures only).
5. The session walk is exactly as before (no new field, no error, types still in `artifacts_failed`).
"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ddp_sync.config import SyncSettings
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.pipelines.session_pipeline_runner import (
    run_legbot_pipeline,
    run_single_bill_full,
)
from ddp_sync.services import activity
from ddp_sync.services.local_openstates_client import (
    BillLightRead,
    get_current_version_identity,
)
from tests.test_local_openstates_client import _FakeSettings, _patch_async_client
from tests.test_sync_280_one_bill_background import _get, _post, _store
from tests.test_trigger_legbot_analyze_bill_full import (
    _RUN_RESULT,
    _VALID_PAYLOAD,
    _configured_settings,
    _make_authed_client,
)

_RUNNER = "ddp_sync.pipelines.session_pipeline_runner"
UUID = "8d71a94e-0000-0000-0000-000000000001"
_VERSION = {"version_date": "2026-06-01", "version_note": "Introduced", "bill_title": "A bill",
            "chamber_classification": "lower", "jurisdiction_classification": "state"}
_BILL = {"bill_openstates_id": UUID, "jurisdiction_iso2": "SC", "session_code": "126", "gov_id": "H3732", "bill_source": "https://example.org/x",
         "include_org_research": False, "include_concept_statements": False, "retry_failed": False}


@pytest.fixture(autouse=True)
def _clean_activity():
    activity._reset_for_tests()
    yield
    activity._reset_for_tests()


def _no_version(why="api-v3 status 404"):
    async def lookup(bill_id, why=None, _reason=why):
        if why is not None:
            why["reason"] = _reason
    return lookup


def _patches(lookup, generate=None):
    generate = generate or AsyncMock(return_value={"status": "complete"})
    return (patch(f"{_RUNNER}.get_current_version_identity", new=lookup),
            patch(f"{_RUNNER}.get_bill_artifacts", new=AsyncMock(return_value=None)),
            patch(f"{_RUNNER}.get_bill_light_read", new=AsyncMock(return_value=BillLightRead(None, None))),
            patch(f"{_RUNNER}.generate_and_store_bill_artifact", new=generate),
            patch(f"{_RUNNER}.get_archived_bill_text", new=AsyncMock(return_value="text " * 200)),
            patch(f"{_RUNNER}.ensure_bill_exists", new=AsyncMock()))


async def _single(lookup, generate=None, **kwargs):
    gen = generate or AsyncMock(return_value={"status": "complete"})
    p = _patches(lookup, gen)
    with p[0], p[1], p[2], p[3], p[4], p[5]:
        return await run_single_bill_full(**{**_BILL, "artifact_types": ["bill_summary", "bill_pros_cons"], **kwargs}), gen


# --- 1. the id --------------------------------------------------------------------------------------------------------------------------

def _route_post(client, payload):
    run = AsyncMock(return_value=dict(_RUN_RESULT))
    with patch("ddp_sync.api.routes.triggers.get_settings", return_value=_configured_settings()), \
            patch("ddp_sync.pipelines.session_pipeline_runner.run_single_bill_full", new=run):
        response = client.post("/trigger/legbot-analyze-bill-full", json=payload, headers={"X-DDP-Environment": "dev"})
    return response, run


def test_a_prefixed_bill_id_reaches_the_run_as_the_bare_uuid():
    response, run = _route_post(_make_authed_client(), {**_VALID_PAYLOAD, "bill_openstates_id": f"ocd-bill/{UUID}"})
    assert response.status_code == 200
    assert run.await_args.kwargs["bill_openstates_id"] == UUID


def test_a_bare_uuid_reaches_the_run_unchanged():
    response, run = _route_post(_make_authed_client(), {**_VALID_PAYLOAD, "bill_openstates_id": UUID})
    assert response.status_code == 200
    assert run.await_args.kwargs["bill_openstates_id"] == UUID


def test_only_a_leading_prefix_is_removed():
    odd = f"x-ocd-bill/{UUID}"
    _, run = _route_post(_make_authed_client(), {**_VALID_PAYLOAD, "bill_openstates_id": odd})
    assert run.await_args.kwargs["bill_openstates_id"] == odd


def test_a_background_record_keeps_the_stripped_id():
    client, (store, runs) = _make_authed_client(), _store()
    run = AsyncMock(return_value=dict(_RUN_RESULT))
    response = _post(client, store, run, run_id="run-0123456789", bill_openstates_id=f"ocd-bill/{UUID}")
    assert response.status_code == 202
    assert run.await_args.kwargs["bill_openstates_id"] == UUID
    assert next(iter(runs.values()))["request"]["bill_openstates_id"] == UUID


@pytest.mark.asyncio
async def test_the_url_api_v3_is_asked_has_one_prefix_for_a_prefixed_request():
    """End to end from the route's strip to the real lookup's URL: `/bills/ocd-bill/<uuid>`, never `ocd-bill/ocd-bill/`."""
    seen = []

    async def get(url, **kwargs):
        seen.append(url)
        r = MagicMock(status_code=404)
        return r

    client_mock = AsyncMock()
    client_mock.get = get

    async def run(**kwargs):
        with patch("ddp_sync.services.local_openstates_client.get_settings", return_value=_FakeSettings()), _patch_async_client(client_mock):
            await get_current_version_identity(kwargs["bill_openstates_id"])
        return dict(_RUN_RESULT)

    _route_post_run = patch("ddp_sync.pipelines.session_pipeline_runner.run_single_bill_full", new=run)
    with patch("ddp_sync.api.routes.triggers.get_settings", return_value=_configured_settings()), _route_post_run:
        _make_authed_client().post("/trigger/legbot-analyze-bill-full", json={**_VALID_PAYLOAD, "bill_openstates_id": f"ocd-bill/{UUID}"},
                                   headers={"X-DDP-Environment": "dev"})
    assert len(seen) == 1 and seen[0].endswith(f"/bills/ocd-bill/{UUID}") and "ocd-bill/ocd-bill" not in seen[0]


# --- the reason ---------------------------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_the_lookup_says_why_it_found_nothing():
    for status, expected in ((404, "api-v3 status 404"), (500, "api-v3 status 500")):
        client_mock = AsyncMock()
        client_mock.get = AsyncMock(return_value=MagicMock(status_code=status))
        why: dict = {}
        with patch("ddp_sync.services.local_openstates_client.get_settings", return_value=_FakeSettings()), _patch_async_client(client_mock):
            assert await get_current_version_identity(UUID, why=why) is None
        assert why == {"reason": expected}


# --- 2, 3, 4: the one-bill run ------------------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_an_unresolved_bill_carries_an_error_and_its_types_are_unresolved_not_failed():
    result, generate = await _single(_no_version())
    assert result["error"] == "no_version_identity: api-v3 status 404"
    assert result["artifacts_unresolved"] == ["bill_summary", "bill_pros_cons"]
    assert result["artifacts_failed"] == [] and result["artifacts_generated"] == []
    generate.assert_not_awaited()  # nothing was dispatched


@pytest.mark.asyncio
async def test_a_dry_run_agrees_with_the_real_run_on_the_same_404():
    real, _ = await _single(_no_version())
    dry, generate = await _single(_no_version(), dry_run=True)
    for key in ("error", "artifacts_unresolved", "artifacts_failed", "artifacts_generated"):
        assert dry[key] == real[key]
    generate.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_dry_run_does_not_say_research_would_run_for_an_unresolved_bill():
    with patch(f"{_RUNNER}.get_bill_organization_positions_status", new=AsyncMock(return_value={"has_rows": False, "row_count": 0})):
        dry, _ = await _single(_no_version(), dry_run=True, include_org_research=True)
    assert dry["org_research_dispatched"] is False and dry["org_research_skipped_reason"] == "no_current_version_resolved"
    assert dry["error"].startswith("no_version_identity")


@pytest.mark.asyncio
async def test_research_alone_for_an_unresolved_bill_also_ends_with_the_error():
    with patch(f"{_RUNNER}.get_bill_organization_positions_status", new=AsyncMock(return_value={"has_rows": False, "row_count": 0})):
        result, _ = await _single(_no_version(), artifact_types=[], include_org_research=True)
    assert result["error"].startswith("no_version_identity") and result["artifacts_unresolved"] == []


@pytest.mark.asyncio
async def test_a_real_dispatch_failure_still_lands_in_artifacts_failed():
    result, _ = await _single(AsyncMock(return_value=_VERSION), generate=AsyncMock(side_effect=RuntimeError("boom")))
    assert result["artifacts_failed"] == ["bill_summary", "bill_pros_cons"]
    assert result["artifacts_unresolved"] == [] and not result.get("error")


@pytest.mark.asyncio
async def test_a_bill_with_a_version_is_unchanged():
    result, generate = await _single(AsyncMock(return_value=_VERSION))
    assert result["artifacts_generated"] == ["bill_summary", "bill_pros_cons"]
    assert result["artifacts_unresolved"] == [] and result["artifacts_failed"] == [] and not result.get("error")
    assert generate.await_count == 2


# --- the background record ----------------------------------------------------------------------------------------------------------------

def test_the_background_record_carries_the_error_of_an_unresolved_bill():
    client, (store, _runs) = _make_authed_client(), _store()
    unresolved = {**_RUN_RESULT, "error": "no_version_identity: api-v3 status 404", "artifacts_unresolved": ["bill_summary"]}
    _post(client, store, AsyncMock(return_value=unresolved), run_id="run-0123456789")
    body = _get(client, store).json()
    assert body["status"] == "completed" and body["error"] == "no_version_identity: api-v3 status 404"
    assert body["result"]["artifacts_unresolved"] == ["bill_summary"]


def test_the_background_record_of_a_normal_bill_has_no_error():
    client, (store, _runs) = _make_authed_client(), _store()
    _post(client, store, AsyncMock(return_value=dict(_RUN_RESULT)), run_id="run-0123456789")
    assert _get(client, store).json()["error"] is None


# --- 5. the session walk ------------------------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_the_session_walk_is_exactly_as_before_for_a_bill_with_no_version():
    candidate = {"gov_id": "HB1", "bill_openstates_id": UUID, "session_code": "126", "live_url_fallback": "https://example.org/1"}
    spr._legbot_line = None
    spr._check_line = None
    p = _patches(AsyncMock(return_value=None))
    with patch(f"{_RUNNER}.list_current_session_bill_candidates", new=AsyncMock(return_value=[candidate])), \
            p[0] as lookup, p[1], p[2], p[3], p[4], p[5], \
            patch(f"{_RUNNER}.get_settings", return_value=SyncSettings(replica_freshness_check_enabled=False)):
        summary = await run_legbot_pipeline("sc", "126", ["bill_summary", "bill_pros_cons"], False, limit=10,
                                            include_concept_statements=False, retry_failed=False)
    bill = summary["results"][0]
    assert bill["artifacts_failed"] == ["bill_summary", "bill_pros_cons"]
    assert "artifacts_unresolved" not in bill and not bill.get("error")
    assert summary["artifacts_failed"] == 2
    lookup.assert_awaited_once_with(UUID)  # the walk never asks for the reason


def test_a_bare_prefix_with_nothing_after_it_is_a_400_not_a_lookup():
    """pm-review: stripping must not turn `ocd-bill/` into an empty id that is looked up; the run refuses it (400) before any read."""
    with patch("ddp_sync.api.routes.triggers.get_settings", return_value=_configured_settings()):
        response = _make_authed_client().post("/trigger/legbot-analyze-bill-full", json={**_VALID_PAYLOAD, "bill_openstates_id": "ocd-bill/"},
                                              headers={"X-DDP-Environment": "dev"})
    assert response.status_code == 400 and "bill_openstates_id" in response.json()["detail"]
