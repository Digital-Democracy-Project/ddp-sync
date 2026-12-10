"""Tests for services/local_openstates_client.py's bill-enumeration helper
(ddp-infra PLAN-bill-concept-polling.md §0.4) and its bill_changelog archived-
inputs lookup (ddp-infra's diff-endpoint fix, 2026-07-30) -- get_archived_bill_text
itself is already exercised indirectly via test_bill_artifact_generation.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from ddp_sync.services.local_openstates_client import (
    CandidateListError,
    TextSourceUnreachable,
    find_bill,
    get_archived_bill_text,
    get_archived_changelog_inputs,
    get_archived_version_transitions,
    get_bill_version_document_text,
    get_current_version_identity,
    list_current_session_bill_candidates,
    resolve_touched_sessions,
)
from ddp_sync.services.openstates_route import NoOpenStatesRoute


@dataclass
class _FakeSettings:
    local_openstates_api_base: str = "http://localhost:8002"
    cams_api_token: str = "cams"
    rds_openstates_api_base: str = ""
    rds_openstates_api_key: str = ""
    local_openstates_api_key: str = "test-key"


def _patch_async_client(mock_client):
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=mock_client)
    cm.__aexit__ = AsyncMock(return_value=False)
    return patch("ddp_sync.services.local_openstates_client.httpx.AsyncClient", return_value=cm)


def _patch_current_session(session_code):
    """session_code: one identifier, None (unknown) or a list (several current sessions)."""
    codes = session_code if isinstance(session_code, list) else ([session_code] if session_code else [])
    return patch(
        "ddp_sync.ingestion.sources.openstates.OpenStatesSource.get_current_session_identifiers",
        new=AsyncMock(return_value=codes),
    )


@pytest.mark.asyncio
async def test_returns_empty_list_when_limit_is_zero():
    result = await list_current_session_bill_candidates("fl", limit=0)
    assert result == []


@pytest.mark.asyncio
async def test_returns_empty_list_when_no_current_session_resolved():
    with _patch_current_session(None):
        result = await list_current_session_bill_candidates("fl", limit=10)
    assert result == []


@pytest.mark.asyncio
async def test_happy_path_returns_gov_id_session_and_live_url():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "results": [
            {
                "id": "ocd-bill/11111111-0000-0000-0000-000000000001",
                "identifier": "SJR 1",
                "sources": [{"url": "https://flsenate.gov/bill/1.pdf"}],
            },
            {
                "id": "ocd-bill/22222222-0000-0000-0000-000000000002",
                "identifier": "HB 219",
                "sources": [{"url": "https://flsenate.gov/bill/2.pdf"}],
            },
        ]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("fl", limit=10)

    assert result == [
        {
            "gov_id": "SJR 1",
            "bill_openstates_id": "11111111-0000-0000-0000-000000000001",
            "session_code": "2026",
            "live_url_fallback": "https://flsenate.gov/bill/1.pdf",
        },
        {
            "gov_id": "HB 219",
            "bill_openstates_id": "22222222-0000-0000-0000-000000000002",
            "session_code": "2026",
            "live_url_fallback": "https://flsenate.gov/bill/2.pdf",
        },
    ]
    call = mock_client.get.await_args
    assert call.args[0] == "http://localhost:8002/bills"
    # Real bug fix, 2026-08-01: api-v3's jurisdiction filter is
    # case-sensitive for 2-letter codes (routes through the `us` package's
    # lookup(abbr=...)) -- lowercase "fl" silently matched nothing, live.
    assert call.kwargs["params"]["jurisdiction"] == "FL"
    assert call.kwargs["params"]["session"] == "2026"


@pytest.mark.asyncio
async def test_only_real_bill_types_are_candidates():
    """SYNC-165: a report or an order is not a candidate; a bill and a resolution are.
    Which labels are bill types is api-v3's rule (`bill_types_only`, OPEN-519), so the
    fake api-v3 below applies its own answer (`_is_bill_type`) only when asked, on
    every page."""
    bills = [
        ("H 1", "bill", True),
        ("H 2", "report", False),
        ("S 3", "order", False),
        ("S 4", "resolution", True),
    ]

    def page(params):
        rows = [b for b in bills if params.get("bill_types_only") != "true" or b[2]]
        start = (int(params["page"]) - 1) * 1
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "results": [
                {"id": f"ocd-bill/{ident}", "identifier": ident, "classification": [label]}
                for ident, label, _is_bill_type in rows[start:start + 1]
            ],
            "pagination": {"max_page": len(rows)},
        }
        return response

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=lambda url, params, headers: page(params))
    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), patch(
        "ddp_sync.services.local_openstates_client._API_V3_MAX_PER_PAGE", 1
    ), _patch_async_client(mock_client), _patch_current_session("194th"):
        result = await list_current_session_bill_candidates("ma", limit=None)

    assert [c["gov_id"] for c in result] == ["H 1", "S 4"]
    assert all(
        call.kwargs["params"]["bill_types_only"] == "true"
        for call in mock_client.get.await_args_list
    )


@pytest.mark.asyncio
async def test_gov_id_is_the_short_identifier_not_the_uuid_regression():
    """Regression test for the 2026-07-30 live-testing bug: gov_id must
    always fit ConceptStatementSet.gov_id's max_length=20 -- a bare
    OpenStates UUID (36 characters) never does, and every real dispatch
    through the old code failed this exact way, every time."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "results": [{
            "id": "ocd-bill/a3afb726-fac4-41e7-b428-0cae1f4ddada",
            "identifier": "SJR 2F",
            "sources": [{"url": "https://flsenate.gov/bill/x.pdf"}],
        }]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026F"):
        result = await list_current_session_bill_candidates("fl", limit=10)

    assert len(result[0]["gov_id"]) <= 20
    assert result[0]["gov_id"] == "SJR 2F"
    assert result[0]["bill_openstates_id"] == "a3afb726-fac4-41e7-b428-0cae1f4ddada"


@pytest.mark.asyncio
async def test_truncates_to_limit():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "results": [
            {"id": f"ocd-bill/{n}", "identifier": f"HB {n}", "sources": [{"url": f"https://x/{n}"}]}
            for n in range(5)
        ]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("fl", limit=2)

    assert len(result) == 2


@pytest.mark.asyncio
async def test_explicit_session_code_skips_current_session_resolution():
    """Step 1's own real need (session-targeted, not just 'current') --
    supplying session_code bypasses get_current_session_identifiers entirely,
    and that value is what's sent as the session query param and stamped
    on every returned candidate."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "results": [{
            "id": "ocd-bill/a3afb726-fac4-41e7-b428-0cae1f4ddada",
            "identifier": "SJR 2F",
            "sources": [{"url": "https://flsenate.gov/bill/x.pdf"}],
        }]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), patch(
        "ddp_sync.ingestion.sources.openstates.OpenStatesSource.get_current_session_identifiers",
        new=AsyncMock(side_effect=AssertionError("should not be called when session_code is supplied")),
    ):
        result = await list_current_session_bill_candidates("fl", session_code="2026F", limit=10)

    assert result[0]["session_code"] == "2026F"
    assert mock_client.get.await_args.kwargs["params"]["session"] == "2026F"


@pytest.mark.asyncio
async def test_pagination_collects_across_pages_up_to_limit():
    """Real bug fix, 2026-08-01: per_page=limit used to be sent as a single
    request's page size -- silently under-covering any session with more
    bills than `limit`. This asserts a real multi-page loop happens,
    capped at the API's own max per_page (20)."""
    page_1 = MagicMock()
    page_1.status_code = 200
    page_1.json.return_value = {
        "results": [
            {"id": f"ocd-bill/{n}", "identifier": f"HB {n}", "sources": []}
            for n in range(20)
        ],
        "pagination": {"per_page": 20, "page": 1, "max_page": 2, "total_items": 25},
    }
    page_2 = MagicMock()
    page_2.status_code = 200
    page_2.json.return_value = {
        "results": [
            {"id": f"ocd-bill/{n}", "identifier": f"HB {n}", "sources": []}
            for n in range(20, 25)
        ],
        "pagination": {"per_page": 20, "page": 2, "max_page": 2, "total_items": 25},
    }
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[page_1, page_2])

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("fl", limit=25)

    assert len(result) == 25
    assert mock_client.get.await_count == 2
    first_call_params = mock_client.get.await_args_list[0].kwargs["params"]
    second_call_params = mock_client.get.await_args_list[1].kwargs["params"]
    assert first_call_params["per_page"] == "20"
    assert first_call_params["page"] == "1"
    assert second_call_params["page"] == "2"


@pytest.mark.asyncio
async def test_no_limit_pages_until_the_api_reports_the_last_page():
    """SYNC-103: limit=None means every bill in the session, however many pages that is --
    including past the old 10,000-bill default. Three pages here, no bill dropped."""
    def _page(number, start, stop):
        r = MagicMock()
        r.status_code = 200
        r.json.return_value = {
            "results": [{"id": f"ocd-bill/{n}", "identifier": f"HB {n}", "sources": []} for n in range(start, stop)],
            "pagination": {"per_page": 20, "page": number, "max_page": 3, "total_items": 45},
        }
        return r

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[_page(1, 0, 20), _page(2, 20, 40), _page(3, 40, 45)])

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("ma", limit=None)

    assert [c["gov_id"] for c in result] == [f"HB {n}" for n in range(45)]
    assert mock_client.get.await_count == 3
    # one fixed page size for every page (the SYNC-23 rule), at the API's own maximum
    assert {c.kwargs["params"]["per_page"] for c in mock_client.get.await_args_list} == {"20"}


@pytest.mark.asyncio
async def test_a_numeric_limit_still_stops_at_the_limit():
    """The cap is unchanged when one is set: only None removed it."""
    page = MagicMock()
    page.status_code = 200
    page.json.return_value = {
        "results": [{"id": f"ocd-bill/{n}", "identifier": f"HB {n}", "sources": []} for n in range(20)],
        "pagination": {"per_page": 20, "page": 1, "max_page": 50, "total_items": 1000},
    }
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=page)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("ma", limit=5)

    assert len(result) == 5
    assert mock_client.get.await_count == 1


@pytest.mark.asyncio
async def test_per_page_never_exceeds_api_max_even_when_limit_is_larger():
    """api-v3 itself rejects per_page > 20 (confirmed live) -- this must
    never be sent even when the caller's limit is much larger."""
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"results": [], "pagination": {"max_page": 1}}
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        await list_current_session_bill_candidates("fl", limit=500)

    assert mock_client.get.await_args.kwargs["params"]["per_page"] == "20"


@pytest.mark.asyncio
async def test_per_page_stays_fixed_across_pages_regression():
    """SYNC-23 real bug, found live 2026-08-18: per_page used to be
    recomputed each iteration as `limit - len(candidates)`, shrinking on
    later pages (e.g. 20 then 5 for limit=25). api-v3 computes each
    request's offset as (page - 1) * per_page and max_page from that same
    request's per_page (api-v3/api/pagination.py) -- varying per_page while
    treating `page` as a stable cursor breaks that offset math and
    re-fetches bills already collected on an earlier page as if they were
    new. per_page must be decided once and held fixed for every page."""
    page_1 = MagicMock()
    page_1.status_code = 200
    page_1.json.return_value = {
        "results": [
            {"id": f"ocd-bill/{n}", "identifier": f"HB {n}", "sources": []}
            for n in range(20)
        ],
        "pagination": {"per_page": 20, "page": 1, "max_page": 2, "total_items": 22},
    }
    page_2 = MagicMock()
    page_2.status_code = 200
    page_2.json.return_value = {
        "results": [
            {"id": f"ocd-bill/{n}", "identifier": f"HB {n}", "sources": []}
            for n in range(20, 22)
        ],
        "pagination": {"per_page": 20, "page": 2, "max_page": 2, "total_items": 22},
    }
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[page_1, page_2])

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("fl", limit=25)

    first_call_params = mock_client.get.await_args_list[0].kwargs["params"]
    second_call_params = mock_client.get.await_args_list[1].kwargs["params"]
    assert first_call_params["per_page"] == "20"
    assert second_call_params["per_page"] == "20"
    assert len(result) == 22


def _duplicate_across_pages_fixture():
    """22 real distinct bills (ids "0".."21") -- total_items=22, per_page=20
    genuinely yields max_page=ceil(22/20)=2 per api-v3's own formula
    (api-v3/api/pagination.py), so page 1 legitimately returns a full 20
    items (ids 0-19).

    Page 2's own LIMIT/OFFSET query re-runs api-v3's ORDER BY independently
    of page 1's -- with no secondary tiebreaker key on a tied sort value,
    that query has no guarantee of picking up exactly "whatever's left" from
    page 1's perspective. This simulates the real, worse consequence of that
    instability: page 2 returns id "19" again (a tie re-surfacing an
    already-seen bill) and id "21", but never returns id "20" at all -- a
    real, distinct bill that existed (it's counted in total_items=22) but
    was silently displaced by the tie and never appears in either page's
    results. Dedup can only drop the visible duplicate ("19" appearing
    twice); it cannot recover "20", which this client never even saw."""
    page_1 = MagicMock()
    page_1.status_code = 200
    page_1.json.return_value = {
        "results": [
            {"id": f"ocd-bill/{n}", "identifier": f"HB {n}", "sources": []}
            for n in range(20)
        ],
        "pagination": {"per_page": 20, "page": 1, "max_page": 2, "total_items": 22},
    }
    page_2 = MagicMock()
    page_2.status_code = 200
    page_2.json.return_value = {
        "results": [
            {"id": "ocd-bill/19", "identifier": "HB 19", "sources": []},
            {"id": "ocd-bill/21", "identifier": "HB 21", "sources": []},
        ],
        "pagination": {"per_page": 20, "page": 2, "max_page": 2, "total_items": 22},
    }
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[page_1, page_2])
    return mock_client


@pytest.mark.asyncio
async def test_duplicate_bill_across_pages_is_deduplicated_regression():
    """SYNC-23, found live 2026-08-18: a real run against FL's 2026E session
    (limit=25) came back with 25 entries for only 20 real unique bills -- 5
    gov_ids each appearing twice. The repeated bill_openstates_id must only
    appear once in the returned candidate list.

    This also makes the residual risk explicit rather than hiding it: 22
    real distinct bills exist (see _duplicate_across_pages_fixture), but the
    same instability that produces the visible duplicate ("19") also
    silently displaces a genuinely distinct bill ("20") that this client
    never observes at all -- so the result has 21 candidates, not the 22
    that actually exist. Dedup fixes the duplicate; it cannot fix a bill it
    was never shown. That gap is exactly why the new warning log below
    matters -- it's the only signal this happened at all."""
    mock_client = _duplicate_across_pages_fixture()

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("fl", limit=25)

    bill_openstates_ids = [c["bill_openstates_id"] for c in result]
    assert bill_openstates_ids.count("19") == 1
    assert "20" not in bill_openstates_ids  # displaced -- never recoverable client-side
    assert len(result) == 21  # 22 real bills exist; only 21 were ever observed
    assert set(bill_openstates_ids) == {str(n) for n in range(20)} | {"21"}


@pytest.mark.asyncio
async def test_dropped_duplicates_are_logged_for_observability():
    """A dedup that silently returns fewer than `limit` unique candidates,
    with no other signal that api-v3's pagination produced an overlap,
    would be invisible in production -- this must log so the team can tell
    whether the residual sort-tie case (including a genuinely displaced
    bill, per the test above) is actually occurring live."""
    mock_client = _duplicate_across_pages_fixture()

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"), patch(
        "ddp_sync.services.local_openstates_client.logger"
    ) as mock_logger:
        await list_current_session_bill_candidates("fl", limit=25)

    mock_logger.warning.assert_any_call(
        "list_current_session_bill_candidates dropped duplicate "
        "candidates across pages",
        jurisdiction_iso2="fl",
        session_code="2026",
        duplicates_dropped=1,
        unique_candidates=21,
        requested_limit=25,
        pages_fetched=2,
        api_reported_total_items=22,
        api_reported_max_page=2,
    )


@pytest.mark.asyncio
async def test_underfills_limit_even_when_enough_unique_bills_exist_regression():
    """Sharper than the displaced-bill test above: here total_items(25)
    equals `limit`(25) exactly, so enough real, distinct bills exist to
    fully satisfy the request -- yet a page-2 duplicate still causes the
    returned list to fall short of `limit`. Page 1 returns a full 20 (ids
    0-19); page 2, at max_page (ceil(25/20)=2), returns only 5 more items
    (ids 20-23 plus a repeat of id 19) -- one real bill (id 24) is
    displaced by the tie and never observed, so the result has 24 unique
    candidates, not the 25 that actually exist and that `limit` asked for."""
    page_1 = MagicMock()
    page_1.status_code = 200
    page_1.json.return_value = {
        "results": [
            {"id": f"ocd-bill/{n}", "identifier": f"HB {n}", "sources": []}
            for n in range(20)
        ],
        "pagination": {"per_page": 20, "page": 1, "max_page": 2, "total_items": 25},
    }
    page_2 = MagicMock()
    page_2.status_code = 200
    page_2.json.return_value = {
        "results": [
            {"id": "ocd-bill/19", "identifier": "HB 19", "sources": []},
            {"id": "ocd-bill/20", "identifier": "HB 20", "sources": []},
            {"id": "ocd-bill/21", "identifier": "HB 21", "sources": []},
            {"id": "ocd-bill/22", "identifier": "HB 22", "sources": []},
            {"id": "ocd-bill/23", "identifier": "HB 23", "sources": []},
        ],
        "pagination": {"per_page": 20, "page": 2, "max_page": 2, "total_items": 25},
    }
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[page_1, page_2])

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("fl", limit=25)

    bill_openstates_ids = [c["bill_openstates_id"] for c in result]
    assert len(result) == 24  # 25 real bills exist and were asked for; only 24 observed
    assert "24" not in bill_openstates_ids  # displaced -- never fetched at all
    assert bill_openstates_ids.count("19") == 1


@pytest.mark.asyncio
async def test_missing_sources_yields_empty_live_url_fallback_not_a_crash():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "results": [{
            "id": "ocd-bill/33333333-0000-0000-0000-000000000003",
            "identifier": "SB 42",
            "sources": [],
        }]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("fl", limit=10)

    assert result == [{
        "gov_id": "SB 42",
        "bill_openstates_id": "33333333-0000-0000-0000-000000000003",
        "session_code": "2026",
        "live_url_fallback": "",
    }]


@pytest.mark.asyncio
async def test_bill_missing_identifier_is_skipped_not_crashed():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "results": [
            {"id": "ocd-bill/44444444-0000-0000-0000-000000000004", "sources": []},
            {
                "id": "ocd-bill/55555555-0000-0000-0000-000000000005",
                "identifier": "HB 55",
                "sources": [],
            },
        ]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        result = await list_current_session_bill_candidates("fl", limit=10)

    assert len(result) == 1
    assert result[0]["gov_id"] == "HB 55"


@pytest.mark.asyncio
async def test_unreachable_api_v3_raises_instead_of_returning_an_empty_list():
    # SYNC-244: [] read as "nothing to do" and a dry run said bills_considered 0.
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=httpx.ConnectError("connection refused"))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        with pytest.raises(CandidateListError):
            await list_current_session_bill_candidates("fl", limit=10)


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [401, 403, 404, 500])
async def test_rejecting_api_v3_raises_instead_of_returning_an_empty_list(status):
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = status
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        with pytest.raises(CandidateListError):
            await list_current_session_bill_candidates("fl", limit=10)


@pytest.mark.asyncio
async def test_a_failure_on_a_later_page_raises_and_does_not_return_the_partial_list():
    ok = MagicMock()
    ok.status_code = 200
    ok.json = MagicMock(return_value={
        "results": [{"id": "ocd-bill/1", "identifier": "HB 1", "sources": []}],
        "pagination": {"max_page": 2, "total_items": 21},
    })
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[ok, httpx.ReadTimeout("slow")])

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        with pytest.raises(CandidateListError):
            await list_current_session_bill_candidates("fl", limit=None)


@pytest.mark.asyncio
async def test_a_non_json_bill_list_raises():
    response = MagicMock()
    response.status_code = 200
    response.json = MagicMock(side_effect=ValueError("not json"))
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client), _patch_current_session("2026"):
        with pytest.raises(CandidateListError):
            await list_current_session_bill_candidates("fl", limit=10)


@pytest.mark.asyncio
async def test_no_api_v3_configured_raises_instead_of_returning_an_empty_list():
    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(local_openstates_api_base=""),
    ), _patch_current_session("2026"), patch("ddp_sync.slack_alerts.post_alert"):
        with pytest.raises(NoOpenStatesRoute):
            await list_current_session_bill_candidates("fl", limit=10)


# SYNC-244: the EC2 host has no CAMS token and an RDS-backed api-v3; `local_openstates_api_base` there is the
# container's own localhost. The lookup and the per-bill readers must read the route's base and key, never localhost.
_EC2_RDS = "http://rds-api-v3.internal:8002"


def _ec2_settings():
    return _FakeSettings(cams_api_token="", rds_openstates_api_base=_EC2_RDS, rds_openstates_api_key="rds-key")


def _empty_list_response():
    response = MagicMock()
    response.status_code = 200
    response.json = MagicMock(return_value={"results": [], "pagination": {"max_page": 1}})
    return response


@pytest.mark.asyncio
async def test_the_candidate_lookup_on_ec2_reads_the_rds_api_v3_not_localhost():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_empty_list_response())

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings", return_value=_ec2_settings(),
    ), _patch_async_client(mock_client), _patch_current_session("2027"):
        await list_current_session_bill_candidates("ar", limit=10)

    url = mock_client.get.call_args.args[0]
    assert url == f"{_EC2_RDS}/bills"
    assert "localhost" not in url
    assert mock_client.get.call_args.kwargs["headers"] == {"x-api-key": "rds-key"}


@pytest.mark.asyncio
async def test_the_candidate_lookup_on_the_mac_still_reads_the_local_api_v3():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_empty_list_response())
    mac = _FakeSettings(cams_api_token="cams", rds_openstates_api_base=_EC2_RDS, rds_openstates_api_key="rds-key")

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings", return_value=mac,
    ), _patch_async_client(mock_client), _patch_current_session("2027"):
        await list_current_session_bill_candidates("ar", limit=10)

    assert mock_client.get.call_args.args[0] == "http://localhost:8002/bills"
    assert mock_client.get.call_args.kwargs["headers"] == {"x-api-key": "test-key"}


@pytest.mark.asyncio
async def test_the_per_bill_readers_on_ec2_read_the_rds_api_v3_not_localhost():
    readers = [
        get_archived_bill_text,
        get_current_version_identity,
        get_archived_changelog_inputs,
        get_archived_version_transitions,
        lambda bill_id: get_bill_version_document_text(bill_id, version_note="n", version_date="d", source_url="u"),
        lambda bill_id: find_bill("ar", "2027", "HB 1"),
    ]
    for reader in readers:
        mock_client = AsyncMock()
        response = MagicMock()
        response.status_code = 404
        mock_client.get = AsyncMock(return_value=response)
        with patch(
            "ddp_sync.services.local_openstates_client.get_settings", return_value=_ec2_settings(),
        ), _patch_async_client(mock_client):
            await reader("abc")
        call = mock_client.get.call_args
        assert call is not None, reader
        assert call.args[0].startswith(f"{_EC2_RDS}/bills/"), reader
        assert call.kwargs["headers"] == {"x-api-key": "rds-key"}, reader


# ---------------------------------------------------------------------------
# get_archived_bill_text
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_archived_bill_text_picks_latest_not_first_with_raw_text():
    """Regression guard for the bill_changelog diff-endpoint fix (2026-07-30): api-v3
    attaches raw_text to both the latest version AND the one immediately before it, so
    this must pick the *last* entry (api-v3's own guaranteed latest, SYNC-16/OPEN-92)
    rather than the first non-empty raw_text encountered -- which would be the
    *previous* version's text here, since it's listed first."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    # Previous version listed first, latest last -- the real api-v3 ordering contract.
    response.json.return_value = {
        "versions": [
            {
                "note": "Introduced",
                "date": "2026-01-01",
                "links": [{"url": "https://x/introduced.pdf", "raw_text": "Old text of the introduced version."}],
            },
            {
                "note": "Engrossed",
                "date": "2026-02-01",
                "links": [{"url": "https://x/engrossed.pdf", "raw_text": "New text of the engrossed version."}],
            },
        ]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_bill_text("some-uuid")

    assert result == "New text of the engrossed version."


# ---------------------------------------------------------------------------
# get_bill_version_document_text
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_bill_version_document_text_matches_exact_natural_key():
    """OPEN-275: unlike get_archived_bill_text (always 'whatever local thinks is latest'), this
    must find the SPECIFIC version RDS already resolved as latest, even when a newer-dated
    version also exists locally -- unrestricted to the last array entry."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "versions": [
            {
                "note": "Introduced",
                "date": "2026-01-01",
                "links": [{"url": "https://x/introduced.pdf", "raw_text": "Old text of the introduced version."}],
            },
            {
                "note": "Engrossed",
                "date": "2026-02-01",
                "links": [{"url": "https://x/engrossed.pdf", "raw_text": "New text of the engrossed version."}],
            },
        ]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_bill_version_document_text(
            "some-uuid",
            version_note="Introduced",
            version_date="2026-01-01",
            source_url="https://x/introduced.pdf",
        )

    assert result == "Old text of the introduced version."


@pytest.mark.asyncio
async def test_bill_version_document_text_none_when_natural_key_not_found():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "versions": [
            {
                "note": "Introduced",
                "date": "2026-01-01",
                "links": [{"url": "https://x/introduced.pdf", "raw_text": "Old text of the introduced version."}],
            },
        ]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_bill_version_document_text(
            "some-uuid",
            version_note="Engrossed",
            version_date="2026-02-01",
            source_url="https://x/engrossed.pdf",
        )

    assert result is None


@pytest.mark.asyncio
async def test_bill_version_document_text_none_when_matching_version_has_no_raw_text_yet():
    """The version/link natural key matches, but raw_text is empty -- not yet replicated/archived
    for this specific link, not a bug in the matching itself."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "versions": [
            {
                "note": "Engrossed",
                "date": "2026-02-01",
                "links": [{"url": "https://x/engrossed.pdf", "raw_text": None}],
            },
        ]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_bill_version_document_text(
            "some-uuid",
            version_note="Engrossed",
            version_date="2026-02-01",
            source_url="https://x/engrossed.pdf",
        )

    assert result is None


@pytest.mark.asyncio
async def test_bill_version_document_text_none_on_unreachable_api():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=httpx.RequestError("boom"))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_bill_version_document_text(
            "some-uuid",
            version_note="Engrossed",
            version_date="2026-02-01",
            source_url="https://x/engrossed.pdf",
        )

    assert result is None


# ---------------------------------------------------------------------------
# get_archived_changelog_inputs
# ---------------------------------------------------------------------------

def _versions_response(*, introduced_raw_text=None, engrossed_raw_text=None, engrossed_diff=None):
    """A two-version api-v3 bill-detail response, in the order api-v3 itself now
    guarantees (SYNC-16/OPEN-92): correctly stage-ordered, latest last --
    get_archived_changelog_inputs trusts versions[-1]/versions[-2] directly rather
    than re-deriving order itself."""
    engrossed = {
        "note": "Engrossed",
        "date": "2026-02-01",
        "links": [{"url": "https://x/engrossed.pdf", "media_type": "application/pdf"}],
    }
    if engrossed_raw_text is not None:
        engrossed["links"][0]["raw_text"] = engrossed_raw_text
    if engrossed_diff is not None:
        engrossed["diff_from_previous_version"] = engrossed_diff

    introduced = {
        "note": "Introduced",
        "date": "2026-01-01",
        "links": [{"url": "https://x/introduced.pdf", "media_type": "application/pdf"}],
    }
    if introduced_raw_text is not None:
        introduced["links"][0]["raw_text"] = introduced_raw_text

    return {"versions": [introduced, engrossed]}


@pytest.mark.asyncio
async def test_changelog_inputs_happy_path():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = _versions_response(
        introduced_raw_text="Archived introduced text of the bill.",
        engrossed_raw_text="Archived engrossed text of the bill.",
        engrossed_diff="--- Introduced\n+++ Engrossed\n@@ -1 +1 @@\n-old\n+new\n",
    )
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_changelog_inputs("a3afb726-fac4-41e7-b428-0cae1f4ddada")

    versions = result.pop("versions")
    assert result == {
        "old_bill_source": "Archived introduced text of the bill.",
        "diff_source": "--- Introduced\n+++ Engrossed\n@@ -1 +1 @@\n-old\n+new\n",
        "old_version_date": "2026-01-01",
        "old_version_note": "Introduced",
        "latest_version_date": "2026-02-01",
        "latest_version_note": "Engrossed",
    }
    # SYNC-30: the raw versions list is passed straight through, unfiltered
    # and untransformed -- exactly what _versions_response built.
    assert [v["note"] for v in versions] == ["Introduced", "Engrossed"]
    call = mock_client.get.await_args
    assert call.args[0] == (
        "http://localhost:8002/bills/ocd-bill/a3afb726-fac4-41e7-b428-0cae1f4ddada"
    )


@pytest.mark.asyncio
async def test_changelog_inputs_returns_full_history_for_a_three_version_bill():
    """SYNC-30: a bill with 3+ real versions (matching FL SB 2506E's real
    Filed -> e1 -> er shape) must still resolve the diff pair as
    versions[-2]/versions[-1] only -- that resolution is unchanged -- while
    the returned `versions` list carries the bill's FULL history, including
    the oldest version neither old_bill_source nor diff_source ever touch."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "versions": [
            {"note": "Filed", "date": "2025-12-01", "links": []},
            {
                "note": "Introduced",
                "date": "2026-01-01",
                "links": [{"url": "https://x/introduced.pdf", "raw_text": "Archived introduced text of the bill."}],
            },
            {
                "note": "Engrossed",
                "date": "2026-02-01",
                "links": [{"url": "https://x/engrossed.pdf", "raw_text": "Archived engrossed text of the bill."}],
                "diff_from_previous_version": "--- Introduced\n+++ Engrossed\n@@ -1 +1 @@\n-old\n+new\n",
            },
        ]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_changelog_inputs("a3afb726-fac4-41e7-b428-0cae1f4ddada")

    # Diff pair is still just the immediately-previous version, not "Filed".
    assert result["old_version_note"] == "Introduced"
    assert result["latest_version_note"] == "Engrossed"
    assert result["old_bill_source"] == "Archived introduced text of the bill."
    # But the full history -- including "Filed" -- is there for a caller's
    # own backfill to use.
    assert [v["note"] for v in result["versions"]] == ["Filed", "Introduced", "Engrossed"]


@pytest.mark.asyncio
async def test_changelog_inputs_none_when_fewer_than_two_versions():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "versions": [{"note": "Introduced", "date": "2026-01-01", "links": []}]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_changelog_inputs("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_changelog_inputs_none_when_latest_has_no_diff():
    """Latest version exists and even has raw_text, but no diff_from_previous_version --
    e.g. archive_bill_versions() hasn't computed it yet, or this bill predates that
    2026-07-20 pipeline change."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = _versions_response(
        introduced_raw_text="Archived introduced text of the bill.",
        engrossed_raw_text="Archived engrossed text of the bill.",
        engrossed_diff=None,
    )
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_changelog_inputs("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_changelog_inputs_none_when_previous_has_no_raw_text():
    """Latest has a diff, but the previous version's own raw_text isn't archived --
    old_bill_source would be missing, so this must fall back rather than dispatch with
    an empty/missing prior text."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = _versions_response(
        introduced_raw_text=None,
        engrossed_raw_text="Archived engrossed text of the bill.",
        engrossed_diff="--- Introduced\n+++ Engrossed\n@@ -1 +1 @@\n-old\n+new\n",
    )
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_changelog_inputs("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_changelog_inputs_none_on_unreachable_local_api():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=httpx.ConnectError("connection refused"))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_changelog_inputs("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_changelog_inputs_none_on_error_status():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 404
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_changelog_inputs("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_changelog_inputs_none_on_non_json_response():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.side_effect = ValueError("not json")
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_changelog_inputs("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_changelog_inputs_none_when_no_local_api_base_configured():
    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(local_openstates_api_base=""),
    ):
        result = await get_archived_changelog_inputs("some-uuid")

    assert result is None


# ---------------------------------------------------------------------------
# get_archived_version_transitions (SYNC-44)
# ---------------------------------------------------------------------------

def _three_version_response(*, engrossed_diff="present", enrolled_diff="present"):
    """Filed -> Introduced -> Engrossed, in api-v3's own guaranteed order
    (unknown-stage first, then chronological -- here, no unknown-stage
    entries, so this is just chronological). Only Introduced and Engrossed
    carry a diff_from_previous_version -- Filed is the earliest version and
    has nothing to diff against, matching what api-v3 itself would return.
    """
    # current_document_id / diff_baseline_id as api-v3 returns them (SYNC-158): each stored diff
    # names the document it was taken against.
    filed = {
        "note": "Filed", "date": "2025-12-01", "current_document_id": 1,
        "links": [{"url": "https://x/filed.pdf", "raw_text": "Archived filed text of the bill."}],
    }
    introduced = {
        "note": "Introduced", "date": "2026-01-01", "current_document_id": 2,
        "links": [{"url": "https://x/introduced.pdf", "raw_text": "Archived introduced text of the bill."}],
    }
    if engrossed_diff is not None:
        introduced["diff_from_previous_version"] = (
            "--- Filed\n+++ Introduced\n@@ -1 +1 @@\n-a\n+b\n"
        )
        introduced["diff_baseline_id"] = 1
    engrossed = {
        "note": "Engrossed", "date": "2026-02-01", "current_document_id": 3,
        "links": [{"url": "https://x/engrossed.pdf", "raw_text": "Archived engrossed text of the bill."}],
    }
    if enrolled_diff is not None:
        engrossed["diff_from_previous_version"] = (
            "--- Introduced\n+++ Engrossed\n@@ -1 +1 @@\n-old\n+new\n"
        )
        engrossed["diff_baseline_id"] = 2
    return {"versions": [filed, introduced, engrossed]}


@pytest.mark.asyncio
async def test_version_transitions_walks_every_hop_not_just_the_last():
    """SYNC-44's whole point: a 3-version bill must resolve BOTH transitions
    (Filed->Introduced and Introduced->Engrossed), not just the last one
    get_archived_changelog_inputs would have picked."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = _three_version_response()
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_version_transitions("a3afb726-fac4-41e7-b428-0cae1f4ddada")

    transitions = result["transitions"]
    assert [t["new_version_note"] for t in transitions] == ["Introduced", "Engrossed"]
    assert transitions[0]["old_version_note"] == "Filed"
    assert transitions[0]["old_bill_source"] == "Archived filed text of the bill."
    assert transitions[1]["old_version_note"] == "Introduced"
    assert transitions[1]["old_bill_source"] == "Archived introduced text of the bill."
    # Oldest-transition-first -- api-v3's own array order, walked forward.
    assert transitions[0]["new_version_date"] < transitions[1]["new_version_date"]
    assert [v["note"] for v in result["versions"]] == ["Filed", "Introduced", "Engrossed"]


@pytest.mark.asyncio
async def test_version_transitions_skips_a_hop_with_no_diff_yet():
    """A transition api-v3 hasn't computed/archived a diff for yet (still
    unclassifiable, or its predecessor's text just isn't archived) is
    skipped, not treated as an error -- self-correcting on a later run, per
    this function's own docstring. Only the second hop has a diff here."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = _three_version_response(engrossed_diff=None)
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_version_transitions("some-uuid")

    assert [t["new_version_note"] for t in result["transitions"]] == ["Engrossed"]


@pytest.mark.asyncio
async def test_version_transitions_none_when_no_hop_has_a_diff():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = _three_version_response(engrossed_diff=None, enrolled_diff=None)
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_version_transitions("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_version_transitions_none_for_a_single_version_bill():
    """AC4: a bill's earliest (and here, only) version has nothing to diff
    against -- not a failure, just nothing available yet."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "versions": [{"note": "Introduced", "date": "2026-01-01", "links": []}]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_version_transitions("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_version_transitions_skips_a_hop_missing_old_raw_text():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "versions": [
            {"note": "Filed", "date": "2025-12-01", "links": []},  # no raw_text archived
            {
                "note": "Introduced", "date": "2026-01-01",
                "links": [{"url": "https://x/introduced.pdf", "raw_text": "Archived introduced text of the bill."}],
                "diff_from_previous_version": "--- Filed\n+++ Introduced\n@@ -1 +1 @@\n-a\n+b\n",
            },
        ]
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_version_transitions("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_version_transitions_none_on_unreachable_local_api():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=httpx.ConnectError("connection refused"))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_version_transitions("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_version_transitions_none_when_no_local_api_base_configured():
    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(local_openstates_api_base=""),
    ):
        result = await get_archived_version_transitions("some-uuid")

    assert result is None


# ---------------------------------------------------------------------------
# SYNC-110: a transition's old side is the version its diff was taken against
# ---------------------------------------------------------------------------

_DIFF = "--- \n+++ \n@@ -1 +1 @@\n-a\n+b"


def _ver(note, *, diff=None, text=True, media_type=None, date="", base=None):
    """One entry of api-v3's `versions` array. `diff=None` omits the key, as
    api-v3 does (response_model_exclude_none); `diff=""` is kept ("identical").
    Each version's document id is its note (`current_document_id`); `base` names
    the note of the version whose document the diff was taken against
    (`diff_baseline_id`, SYNC-158)."""
    link = {"url": f"https://x/{note}"}
    if media_type is not None:
        link["media_type"] = media_type
    if text:
        link["raw_text"] = f"the full archived text of {note}"
    version = {"note": note, "date": date, "links": [link], "current_document_id": f"doc:{note}"}
    if diff is not None:
        version["diff_from_previous_version"] = diff
    if base is not None:
        version["diff_baseline_id"] = f"doc:{base}"
    return version


async def _transitions_for(versions):
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"versions": versions}
    mock_client.get = AsyncMock(return_value=response)
    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_archived_version_transitions("some-uuid")
    return None if result is None else [
        (t["old_version_note"], t["new_version_note"], t["old_bill_source"])
        for t in result["transitions"]
    ]


# SYNC-158: the old side is the version whose document the stored diff names (`diff_baseline_id`).


@pytest.mark.asyncio
async def test_old_side_is_the_document_the_diff_names_not_the_previous_entry():
    """Utah: an excluded short document (no diff) sits between two real drafts. The
    later draft's diff names the earlier real draft, so that is its old side -- not the
    excerpt right before it in the array."""
    result = await _transitions_for([
        _ver("Introduced"),
        _ver("Substitute #1", diff=_DIFF, base="Introduced"),
        _ver("House Amendment 1"),            # excluded: no diff, never named as a baseline
        _ver("Substitute #2", diff=_DIFF, base="Substitute #1"),
    ])
    assert result == [
        ("Introduced", "Substitute #1", "the full archived text of Introduced"),
        ("Substitute #1", "Substitute #2", "the full archived text of Substitute #1"),
    ]


@pytest.mark.asyncio
async def test_the_named_document_wins_even_where_the_old_inference_would_differ():
    """The stored id is the answer, not a guess: a diff that names the first draft is shown
    against it even though a later draft with its own diff sits in between (the old
    "nearest earlier version with a diff" rule would have picked Substitute #1)."""
    result = await _transitions_for([
        _ver("Introduced"),
        _ver("Substitute #1", diff=_DIFF, base="Introduced"),
        _ver("Substitute #2", diff=_DIFF, base="Introduced"),
    ])
    assert result == [
        ("Introduced", "Substitute #1", "the full archived text of Introduced"),
        ("Introduced", "Substitute #2", "the full archived text of Introduced"),
    ]


@pytest.mark.asyncio
async def test_an_empty_diff_is_a_transition_and_can_be_a_baseline():
    """`""` means the text was identical to its baseline (SYNC-240, reversing SYNC-110's "nothing to say"): a real hop,
    whose changelog says plainly that the law text did not change; the next version's diff can still name it."""
    result = await _transitions_for([
        _ver("Introduced"),
        _ver("Substitute #1", diff="", base="Introduced"),
        _ver("House Amendment 1"),
        _ver("Substitute #2", diff=_DIFF, base="Substitute #1"),
    ])
    assert result == [("Introduced", "Substitute #1", "the full archived text of Introduced"),
                      ("Substitute #1", "Substitute #2", "the full archived text of Substitute #1")]


@pytest.mark.asyncio
async def test_a_baseline_without_link_text_is_never_used():
    """api-v3 gives unknown-stage versions no link-level raw_text (only archived_raw_text),
    so a diff naming one has no old text to show and is skipped."""
    unknown = _ver("Mystery note", text=False)
    unknown["archived_raw_text"] = "text api-v3 keeps outside the links"
    result = await _transitions_for([
        unknown,
        _ver("Introduced"),
        _ver("Substitute #1", diff=_DIFF, base="Mystery note"),
    ])
    assert result is None


@pytest.mark.asyncio
async def test_a_baseline_document_api_v3_did_not_return_skips_the_transition():
    """The archiver diffed against a document api-v3 returns for no version (here the
    Introduced PDF, while api-v3 returned its XML): the true old text is not available,
    so the transition is skipped rather than shown against other text."""
    introduced = _ver("Introduced", media_type="text/xml")
    introduced["links"].append({"url": "https://x/Introduced.pdf", "media_type": "application/pdf"})
    newer = _ver("Substitute #1", diff=_DIFF, media_type="application/pdf")
    newer["diff_baseline_id"] = "doc:Introduced PDF"
    assert await _transitions_for([introduced, newer]) is None


@pytest.mark.asyncio
async def test_a_diff_with_no_baseline_id_is_skipped():
    """No id, no guess (every stored diff carries one: 0 without, all states, 2026-11-17)."""
    assert await _transitions_for([_ver("Introduced"), _ver("Substitute #1", diff=_DIFF)]) is None


@pytest.mark.asyncio
async def test_massachusetts_chapter_law_against_the_bill_pdf_is_kept():
    """Massachusetts' chapter law (HTML) is compared with the bill's PDF (OPEN-223), and the
    stored id names that PDF, so the pair is shown -- media types no longer matter."""
    result = await _transitions_for([
        _ver("Bill Text", media_type="application/pdf"),
        _ver("Chapter Law Text (Enacted)", diff=_DIFF, media_type="text/html", base="Bill Text"),
    ])
    assert result == [("Bill Text", "Chapter Law Text (Enacted)", "the full archived text of Bill Text")]


@pytest.mark.asyncio
async def test_a_version_never_names_itself():
    newer = _ver("Substitute #1", diff=_DIFF, base="Substitute #1")
    assert await _transitions_for([_ver("Introduced"), newer]) is None


@pytest.mark.asyncio
async def test_a_version_never_names_itself_even_through_another_entry_with_its_document():
    """Compared by document, not by list entry: another entry carrying the same document
    cannot stand in as the baseline."""
    newer = _ver("Substitute #1", diff=_DIFF, base="Substitute #1")
    duplicate = _ver("Substitute #1")
    assert await _transitions_for([_ver("Introduced"), duplicate, newer]) is None


@pytest.mark.asyncio
async def test_current_version_identity_picks_latest_and_title():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "title": "Save our Homes from Excessive Property Taxes",
        # api-v3 now guarantees this ordering itself (latest last, SYNC-16/OPEN-92) --
        # get_current_version_identity trusts versions[-1] directly.
        "versions": [
            {"note": "Introduced", "date": "2026-01-01", "links": []},
            {"note": "Engrossed", "date": "2026-02-01", "links": []},
        ],
        # SYNC-21: read for chamber_classification/jurisdiction_classification below.
        "from_organization": {"classification": "lower", "id": "org-1", "name": "House"},
        "jurisdiction": {"classification": "state", "name": "Florida"},
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_current_version_identity("some-uuid")

    assert result == {
        "version_date": "2026-02-01",
        "version_note": "Engrossed",
        "bill_title": "Save our Homes from Excessive Property Taxes",
        "chamber_classification": "lower",
        "jurisdiction_classification": "state",
    }


@pytest.mark.asyncio
async def test_current_version_identity_classification_keys_default_empty_when_absent():
    """SYNC-21: chamber_classification/jurisdiction_classification are
    additive keys -- a response that doesn't have from_organization/
    jurisdiction at all (shouldn't happen in practice, but this function
    never raises on a missing field) must still return the two keys as
    empty strings, not omit them or raise a KeyError/AttributeError."""
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "title": "A bill",
        "versions": [{"note": "Introduced", "date": "2026-01-01", "links": []}],
    }
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_current_version_identity("some-uuid")

    assert result["chamber_classification"] == ""
    assert result["jurisdiction_classification"] == ""


@pytest.mark.asyncio
async def test_current_version_identity_none_when_no_versions():
    mock_client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"title": "A bill", "versions": []}
    mock_client.get = AsyncMock(return_value=response)

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_current_version_identity("some-uuid")

    assert result is None


@pytest.mark.asyncio
async def test_current_version_identity_none_on_unreachable_api():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=httpx.RequestError("boom"))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await get_current_version_identity("some-uuid")

    assert result is None


# --- SYNC-50: resolve_touched_sessions() -------------------------------------------------


def _response(status_code=200, json_value=None, raises_on_json=False):
    response = MagicMock()
    response.status_code = status_code
    if raises_on_json:
        response.json.side_effect = ValueError("not json")
    else:
        response.json.return_value = json_value or {}
    return response


@pytest.mark.asyncio
async def test_resolve_touched_sessions_happy_path_dedupes_one_session():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [
            {"session": "2026"},
            {"session": "2026"},
        ],
        "pagination": {"max_page": 1},
    }))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result == ["2026"]
    call = mock_client.get.await_args
    assert call.args[0] == "http://localhost:8002/bills"
    # Same real case-sensitivity fix list_current_session_bill_candidates already needed.
    assert call.kwargs["params"]["jurisdiction"] == "VA"
    assert call.kwargs["params"]["updated_since"] == "2026-01-01T00:00:00+00:00"


@pytest.mark.asyncio
async def test_resolve_touched_sessions_since_param_override_reaches_the_query_string():
    """SYNC-65: since_param lets a caller (the archive-completion hook) send
    document_updated_since instead of updated_since -- archive_bill_versions()
    never touches Bill.updated_at, only the BillVersionDocument row's own
    updated_at, so the archive hook needs a different api-v3 filter entirely,
    not just a different `since` value under the same key."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [{"session": "2026"}],
        "pagination": {"max_page": 1},
    }))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va",
            since=datetime(2026, 1, 1, tzinfo=timezone.utc),
            max_bills_scanned=500,
            since_param="document_updated_since",
        )

    assert result == ["2026"]
    call = mock_client.get.await_args
    params = call.kwargs["params"]
    assert params["document_updated_since"] == "2026-01-01T00:00:00+00:00"
    assert "updated_since" not in params


@pytest.mark.asyncio
async def test_resolve_touched_sessions_finds_multiple_sessions_same_jurisdiction():
    """The whole reason this function exists: VA/UT can have two sessions
    simultaneously active, and a real scrape run can touch bills in both."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [
            {"session": "2026"},
            {"session": "2027"},
            {"session": "2026"},
        ],
        "pagination": {"max_page": 1},
    }))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result == ["2026", "2027"]  # first-seen order, deduped


@pytest.mark.asyncio
async def test_resolve_touched_sessions_paginates_across_pages():
    mock_client = AsyncMock()
    page1 = _response(json_value={
        "results": [{"session": "2026"}],
        "pagination": {"max_page": 2},
    })
    page2 = _response(json_value={
        "results": [{"session": "2027"}],
        "pagination": {"max_page": 2},
    })
    mock_client.get = AsyncMock(side_effect=[page1, page2])

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result == ["2026", "2027"]
    assert mock_client.get.await_count == 2


@pytest.mark.asyncio
async def test_resolve_touched_sessions_stops_at_max_bills_scanned():
    """Confirms the safety bound actually bounds the scan -- a second page
    exists (max_page=2) but must never be fetched once the cap is hit."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [{"session": "2026"}, {"session": "2026"}],
        "pagination": {"max_page": 2},
    }))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=2
        )

    assert result == ["2026"]
    assert mock_client.get.await_count == 1


@pytest.mark.asyncio
async def test_resolve_touched_sessions_warns_when_cap_truncates_a_real_remaining_page():
    """pm-review round 1: the cap silently stopping mid-scan could omit a genuinely
    distinct session sitting on a later page -- a real gap, not fixable by raising the
    cap (any fixed cap has the same failure mode at some size). Surfaced instead via a
    warning naming exactly what was and wasn't scanned, so it's observable rather than
    a silent miss."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [{"session": "2026"}, {"session": "2026"}],
        "pagination": {"max_page": 2},
    }))

    with (
        patch(
            "ddp_sync.services.local_openstates_client.get_settings",
            return_value=_FakeSettings(),
        ),
        patch("ddp_sync.services.local_openstates_client.logger") as mock_logger,
        _patch_async_client(mock_client),
    ):
        await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=2
        )

    assert mock_logger.warning.call_count == 1
    call = mock_logger.warning.call_args
    assert "cap" in call.args[0]
    assert call.kwargs["max_page_seen"] == 2
    assert call.kwargs["next_page_not_scanned"] == 2


@pytest.mark.asyncio
async def test_resolve_touched_sessions_does_not_warn_when_scan_completes_naturally():
    """The same warning must not fire when every page was actually scanned --
    only when the cap cut the scan off with real pages still unread."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [{"session": "2026"}],
        "pagination": {"max_page": 1},
    }))

    with (
        patch(
            "ddp_sync.services.local_openstates_client.get_settings",
            return_value=_FakeSettings(),
        ),
        patch("ddp_sync.services.local_openstates_client.logger") as mock_logger,
        _patch_async_client(mock_client),
    ):
        await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    mock_logger.warning.assert_not_called()


@pytest.mark.asyncio
async def test_resolve_touched_sessions_zero_max_bills_scanned_makes_no_request():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock()

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=0
        )

    assert result == []
    mock_client.get.assert_not_awaited()


@pytest.mark.asyncio
async def test_resolve_touched_sessions_none_on_unreachable_api_after_retries_exhausted():
    """SYNC-66: a connection failure that never recovers must come back as None, not
    [] -- [] means "genuinely resolved, nothing touched," which this isn't. Also
    confirms the retry actually happens (SYNC-66's second fix item) before giving up."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=httpx.RequestError("boom"))

    with (
        patch(
            "ddp_sync.services.local_openstates_client.get_settings",
            return_value=_FakeSettings(),
        ),
        patch(
            "ddp_sync.services.local_openstates_client.asyncio.sleep",
            new_callable=AsyncMock,
        ),
        _patch_async_client(mock_client),
    ):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result is None
    assert mock_client.get.await_count == 3  # _RESOLVE_SESSIONS_MAX_ATTEMPTS


@pytest.mark.asyncio
async def test_resolve_touched_sessions_recovers_if_a_retry_succeeds():
    """The exact real-world case this ticket was filed from: a transient connection
    hiccup on the first attempt, then a normal, successful response moments later."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(
        side_effect=[
            httpx.RequestError("boom"),
            _response(json_value={
                "results": [{"session": "119"}],
                "pagination": {"max_page": 1},
            }),
        ]
    )

    with (
        patch(
            "ddp_sync.services.local_openstates_client.get_settings",
            return_value=_FakeSettings(),
        ),
        patch(
            "ddp_sync.services.local_openstates_client.asyncio.sleep",
            new_callable=AsyncMock,
        ) as mock_sleep,
        _patch_async_client(mock_client),
    ):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result == ["119"]
    assert mock_client.get.await_count == 2
    mock_sleep.assert_awaited_once()


@pytest.mark.asyncio
async def test_resolve_touched_sessions_none_on_error_status():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(status_code=500))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result is None


@pytest.mark.asyncio
async def test_resolve_touched_sessions_none_on_non_json_response():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(raises_on_json=True))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result is None


@pytest.mark.asyncio
async def test_resolve_touched_sessions_none_on_non_dict_json_body():
    """pm-review (SYNC-66): valid JSON that isn't a dict at all (a bare list here)
    would otherwise crash on data.get(...), despite the docstring's own promise
    that this function never raises."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value=["unexpected"]))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result is None


@pytest.mark.asyncio
async def test_resolve_touched_sessions_none_on_non_list_results_field():
    """pm-review (SYNC-66): a dict body whose "results" field isn't a list would
    otherwise crash on len(results)/iteration -- same never-raises contract."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": "not-a-list",
        "pagination": {"max_page": 1},
    }))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result is None


@pytest.mark.asyncio
async def test_resolve_touched_sessions_skips_non_dict_result_entries():
    """A single malformed entry inside an otherwise well-formed results list must
    be skipped, not crash the whole resolution -- real sessions on either side of
    it still count."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [{"session": "119"}, "garbage", {"session": "120"}],
        "pagination": {"max_page": 1},
    }))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result == ["119", "120"]


@pytest.mark.asyncio
async def test_resolve_touched_sessions_partial_results_survive_a_later_page_failure():
    """A failure is only ambiguous with "genuinely nothing touched" when nothing has
    been found yet. Once an earlier page already found a real session, a later
    page's failure must still return that real, partial data -- not None, which
    would discard a session we already know for certain was touched."""
    mock_client = AsyncMock()
    page1 = _response(json_value={
        "results": [{"session": "119"}],
        "pagination": {"max_page": 2},
    })
    mock_client.get = AsyncMock(
        side_effect=[page1, httpx.RequestError("boom"), httpx.RequestError("boom"),
                     httpx.RequestError("boom")]
    )

    with (
        patch(
            "ddp_sync.services.local_openstates_client.get_settings",
            return_value=_FakeSettings(),
        ),
        patch(
            "ddp_sync.services.local_openstates_client.asyncio.sleep",
            new_callable=AsyncMock,
        ),
        _patch_async_client(mock_client),
    ):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result == ["119"]


@pytest.mark.asyncio
async def test_resolve_touched_sessions_empty_when_no_local_api_base_configured():
    """Deliberately still [], not None -- there's no ambiguity here at all (this is a
    static "nothing configured for this call" state, not a live resolution attempt
    that failed), so it stays the existing "nothing to do" contract."""
    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(local_openstates_api_base=""),
    ):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result == []


@pytest.mark.asyncio
async def test_resolve_touched_sessions_ignores_bills_with_no_session_field():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [{"session": ""}, {}, {"session": "2026"}],
        "pagination": {"max_page": 1},
    }))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    assert result == ["2026"]


# --- SYNC-59: api_base/api_key overrides (OPEN-193's cloud-owned scrape path) ------------


@pytest.mark.asyncio
async def test_resolve_touched_sessions_api_base_override_reaches_that_url_not_local():
    """SYNC-59: the cloud-owned scrape path's data lands in RDS, not the Mac's
    local Postgres -- an explicit api_base override must be the URL this actually
    reads from, not settings.local_openstates_api_base."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [{"session": "2026S1"}],
        "pagination": {"max_page": 1},
    }))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500,
            api_base="http://rds-api-v3.internal:8002", api_key="rds-key",
        )

    assert result == ["2026S1"]
    call = mock_client.get.await_args
    assert call.args[0] == "http://rds-api-v3.internal:8002/bills"
    assert call.kwargs["headers"] == {"x-api-key": "rds-key"}  # SYNC-68: a header, never the url
    assert "apikey" not in call.kwargs["params"]


@pytest.mark.asyncio
async def test_resolve_touched_sessions_no_override_still_uses_local_settings():
    """Omitting api_base/api_key (SYNC-50's original callers, unchanged) must
    preserve the exact original behavior -- settings.local_openstates_api_base."""
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_response(json_value={
        "results": [],
        "pagination": {"max_page": 1},
    }))

    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ), _patch_async_client(mock_client):
        await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500
        )

    call = mock_client.get.await_args
    assert call.args[0] == "http://localhost:8002/bills"
    assert call.kwargs["headers"] == {"x-api-key": "test-key"}  # SYNC-68: a header, never the url
    assert "apikey" not in call.kwargs["params"]


@pytest.mark.asyncio
async def test_resolve_touched_sessions_empty_when_override_api_base_is_empty_string():
    """An explicitly empty override (settings.rds_openstates_api_base's own
    unconfigured default) must behave exactly like no local api-v3 configured --
    a safe no-op, not a fall-through to the local settings value."""
    with patch(
        "ddp_sync.services.local_openstates_client.get_settings",
        return_value=_FakeSettings(),
    ):
        result = await resolve_touched_sessions(
            "va", since=datetime(2026, 1, 1, tzinfo=timezone.utc), max_bills_scanned=500,
            api_base="",
        )

    assert result == []


# ---------------------------------------------------------------------------
# SYNC-259: "the source did not answer" is told apart from "the source answered, no text"
# ---------------------------------------------------------------------------

def _client_returning(status_code=None, error=None, payload=None):
    mock_client = AsyncMock()
    if error is not None:
        mock_client.get = AsyncMock(side_effect=error)
    else:
        response = MagicMock()
        response.status_code = status_code
        response.json.return_value = payload if payload is not None else {}
        mock_client.get = AsyncMock(return_value=response)
    return mock_client


async def _read(fn, client, **kwargs):
    with patch("ddp_sync.services.local_openstates_client.get_settings", return_value=_FakeSettings()), \
         _patch_async_client(client):
        return await fn("a3afb726-fac4-41e7-b428-0cae1f4ddada", **kwargs)


@pytest.mark.asyncio
@pytest.mark.parametrize("fn", [get_archived_bill_text, get_archived_version_transitions])
@pytest.mark.parametrize("error", [httpx.ConnectError("refused"), httpx.ReadTimeout("slow"),
                                    httpx.RemoteProtocolError("Server disconnected")])
async def test_strict_read_raises_when_api_v3_does_not_answer(fn, error):
    with pytest.raises(TextSourceUnreachable):
        await _read(fn, _client_returning(error=error), raise_if_unreachable=True)
    assert await _read(fn, _client_returning(error=error)) is None  # default: unchanged


@pytest.mark.asyncio
@pytest.mark.parametrize("fn", [get_archived_bill_text, get_archived_version_transitions])
async def test_strict_read_raises_on_a_5xx(fn):
    with pytest.raises(TextSourceUnreachable):
        await _read(fn, _client_returning(status_code=503), raise_if_unreachable=True)
    assert await _read(fn, _client_returning(status_code=503)) is None  # default: unchanged


@pytest.mark.asyncio
@pytest.mark.parametrize("fn", [get_archived_bill_text, get_archived_version_transitions])
@pytest.mark.parametrize("status", [404, 401])
async def test_strict_read_does_not_raise_when_the_source_answered_without_text(fn, status):
    assert await _read(fn, _client_returning(status_code=status), raise_if_unreachable=True) is None


@pytest.mark.asyncio
async def test_strict_read_returns_none_for_an_answered_bill_with_no_versions():
    client = _client_returning(status_code=200, payload={"versions": []})
    assert await _read(get_archived_bill_text, client, raise_if_unreachable=True) is None
