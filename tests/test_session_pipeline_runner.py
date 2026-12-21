"""Tests for the session-targeted batch runner (ddp-infra's
PLAN-bill-document-provenance.md, "Step 1, scoped version", approved
2026-08-01 after 3 rounds of /pm-review).
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from ddp_sync.config import SyncSettings
from ddp_sync.pipelines import session_pipeline_runner
from ddp_sync.pipelines.session_pipeline_runner import (
    ALL_ARTIFACT_TYPES,
    run_legbot_pipeline,
    run_single_bill_full,
)
from ddp_sync.services.broker_client import BrokerClientError
from ddp_sync.services.legbot_client import LegBotDispatchError
from ddp_sync.services.local_openstates_client import TextSourceUnreachable

# SYNC-186: the LegBot gate reads the stand-in manifest (tests/conftest.py), not this host's checkout.
pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")


@pytest.fixture(autouse=True)
def _reset_session_pipeline_semaphore():
    """SYNC-72: get_session_pipeline_semaphore() is a process-wide singleton
    in production (the whole point -- one real event loop for the life of
    the process), but pytest-asyncio gives each test its own fresh event
    loop, and an asyncio.Semaphore is bound to whichever loop first uses it.
    Without resetting the module-level singleton between tests, the second
    test to touch it either raises "bound to a different event loop" or
    silently inherits the FIRST test's concurrency value instead of its own
    _patch_settings(n) -- both real failure modes hit while writing this
    fixture, not hypothetical. Reset before *and* after, so a test that
    creates the singleton doesn't leak it forward even if this fixture's own
    teardown ordering relative to other fixtures ever changes.
    """
    session_pipeline_runner._legbot_line = None
    session_pipeline_runner._check_line = None
    session_pipeline_runner._session_pipeline_active_holders = 0
    yield
    session_pipeline_runner._legbot_line = None
    session_pipeline_runner._check_line = None
    session_pipeline_runner._session_pipeline_active_holders = 0

_CANDIDATE = {
    "gov_id": "SJR 2F",
    "bill_openstates_id": "a3afb726-0000-0000-0000-000000000001",
    "session_code": "2026F",
    "live_url_fallback": "https://flsenate.gov/bill/2f.pdf",
}

_VERSION_IDENTITY = {
    "version_date": "2026-06-01",
    "version_note": "c1",
    "bill_title": "Save our Homes from Excessive Property Taxes",
    "chamber_classification": "lower",
    "jurisdiction_classification": "state",
}


def _patch_lister(candidates):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.list_current_session_bill_candidates",
        new=AsyncMock(return_value=candidates),
    )


def _patch_coverage(result):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(return_value=result),
    )


def _patch_org_status(result):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_organization_positions_status",
        new=AsyncMock(return_value=result),
    )


def _patch_concept_set(result=None, side_effect=None):
    """SYNC-85: the runner's dedup now reads every status via
    get_concept_statement_statuses. `result` keeps its old meaning (None =
    no set; a dict = an existing set, taken from its own "status" key) so
    existing call sites read unchanged; a list is passed through as-is."""
    if isinstance(result, dict):
        result = [result["status"]]
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_concept_statement_statuses",
        new=AsyncMock(
            return_value=[] if result is None else result,
            side_effect=side_effect,
        ),
    )


def _patch_version(result=_VERSION_IDENTITY):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_current_version_identity",
        new=AsyncMock(return_value=result),
    )


def _patch_archived_text(result=None):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_archived_bill_text",
        new=AsyncMock(return_value=result),
    )


def _patch_ensure(result=None, side_effect=None):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.ensure_bill_exists",
        new=AsyncMock(
            return_value=result if result is not None else {"bill_id": 1, "created": True},
            side_effect=side_effect,
        ),
    )


@pytest.fixture(autouse=True)
def _default_no_archived_text(monkeypatch):
    """SYNC-21: every pre-existing test in this file predates the new
    get_archived_bill_text-gated ensure_bill_exists call in _process_bill.
    Default every test here to "no archived text" (the common case for
    every jurisdiction but FL today) so `ensure` is never attempted unless a
    test explicitly overrides this via _patch_archived_text(...) -- keeps
    every pre-existing test's dispatch behavior unchanged, since a bill
    without archived text never triggers `ensure` per this ticket's own
    design (PLAN-local-openstates-migration.md §3.6)."""
    monkeypatch.setattr(
        "ddp_sync.pipelines.session_pipeline_runner.get_archived_bill_text",
        AsyncMock(return_value=None),
    )


# --- input validation --------------------------------------------------

@pytest.mark.asyncio
async def test_rejects_empty_jurisdiction():
    with pytest.raises(ValueError, match="jurisdiction_iso2"):
        await run_legbot_pipeline("", "2026F", ["bill_summary"], False, 10, include_concept_statements=False, retry_failed=False)


@pytest.mark.asyncio
async def test_rejects_empty_session_code():
    with pytest.raises(ValueError, match="session_code"):
        await run_legbot_pipeline("fl", "", ["bill_summary"], False, 10, include_concept_statements=False, retry_failed=False)


@pytest.mark.asyncio
async def test_rejects_non_positive_limit():
    with pytest.raises(ValueError, match="limit"):
        await run_legbot_pipeline("fl", "2026F", ["bill_summary"], False, 0, include_concept_statements=False, retry_failed=False)


@pytest.mark.asyncio
async def test_rejects_empty_artifact_types():
    with pytest.raises(ValueError, match="artifact_types"):
        await run_legbot_pipeline("fl", "2026F", [], False, 10, include_concept_statements=False, retry_failed=False)


@pytest.mark.asyncio
async def test_rejects_unrecognized_artifact_type():
    with pytest.raises(ValueError, match="Unrecognized"):
        await run_legbot_pipeline("fl", "2026F", ["not_a_real_type"], False, 10, include_concept_statements=False, retry_failed=False)


@pytest.mark.asyncio
async def test_bill_topics_is_a_recognized_artifact_type():
    """SYNC-1: bill_topics must be dispatchable through this real caller,
    not just accepted by generate_and_store_bill_artifact directly -- the
    gap the first implementation attempt (PR #39) missed. dry_run=True
    proves ALL_ARTIFACT_TYPES's own recognition check passes without
    ever needing a real LegBot/broker call."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_topics"], False, limit=10, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_topics"]


@pytest.mark.asyncio
async def test_none_of_the_required_args_have_defaults():
    """Round 2 of /pm-review's own point: every cost-relevant argument is a
    conscious choice, not just artifact_types/include_org_research but
    limit too -- and, since SYNC-31, include_concept_statements, the same
    real-dispatch-cost category as include_org_research."""
    import inspect
    sig = inspect.signature(run_legbot_pipeline)
    for name in (
        "artifact_types", "include_org_research", "include_concept_statements", "limit",
    ):
        assert sig.parameters[name].default is inspect.Parameter.empty


# --- truncation ----------------------------------------------------------

@pytest.mark.asyncio
async def test_truncated_is_true_when_more_candidates_exist_than_limit():
    candidates = [dict(_CANDIDATE, gov_id=f"HB {n}") for n in range(3)]
    with _patch_lister(candidates), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=2,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert result["truncated"] is True
    assert result["bills_considered"] == 2
    assert result["bills_processed"] == 2


@pytest.mark.asyncio
async def test_no_limit_asks_the_lister_for_no_limit_and_never_truncates():
    """SYNC-103: limit=None is 'every bill in the session'. The lister gets no limit (not
    None + 1), nothing is sliced, and truncated is False."""
    candidates = [dict(_CANDIDATE, gov_id=f"HB {n}") for n in range(3)]
    with _patch_lister(candidates) as lister, _patch_coverage(None), _patch_version():
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=None, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert lister.await_args.kwargs["limit"] is None
    assert result["bills_considered"] == 3
    assert result["truncated"] is False


@pytest.mark.asyncio
async def test_no_limit_considers_more_bills_than_the_old_10000_default():
    candidates = [dict(_CANDIDATE, gov_id=f"HB {n}") for n in range(10_001)]
    with _patch_lister(candidates), _patch_coverage(None), _patch_version():
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=None, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert result["bills_considered"] == 10_001
    assert result["truncated"] is False


@pytest.mark.asyncio
async def test_a_numeric_limit_still_asks_for_one_extra_to_detect_truncation():
    candidates = [dict(_CANDIDATE, gov_id=f"HB {n}") for n in range(3)]
    with _patch_lister(candidates) as lister, _patch_coverage(None), _patch_version():
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=2, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )
    assert lister.await_args.kwargs["limit"] == 3


@pytest.mark.asyncio
async def test_a_zero_or_negative_limit_is_still_rejected():
    for bad in (0, -1):
        with pytest.raises(ValueError, match="limit"):
            await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], False, limit=bad, dry_run=True,
                include_concept_statements=False,
                retry_failed=False,
            )


@pytest.mark.asyncio
async def test_truncated_is_false_when_exactly_limit_candidates_exist():
    candidates = [dict(_CANDIDATE, gov_id=f"HB {n}") for n in range(2)]
    with _patch_lister(candidates), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=2,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert result["truncated"] is False
    assert result["bills_considered"] == 2


@pytest.mark.asyncio
async def test_lister_called_with_limit_plus_one():
    with _patch_lister([]) as mock_lister:
        await run_legbot_pipeline("fl", "2026F", ["bill_summary"], False, limit=5, include_concept_statements=False, retry_failed=False)

    mock_lister.assert_awaited_once_with("fl", session_code="2026F", limit=6, listing_stats={})  # SYNC-283: the out-dict is passed


# --- bill_candidates (SYNC-63): explicit caller-supplied list, as an -------
# alternative to the session-wide scan -------------------------------------

@pytest.mark.asyncio
async def test_bill_candidates_bypasses_the_session_wide_scan():
    """The whole point -- when a caller supplies their own list, this must
    not also scan the session (that's the "not a session-wide scan"
    requirement, and calling the lister at all would waste a real
    request against the local api-v3 instance for no reason)."""
    candidates = _make_candidates(3)
    with _patch_lister([]) as mock_lister, _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=1,
            include_concept_statements=False, retry_failed=False,
            bill_candidates=candidates,
        )

    mock_lister.assert_not_awaited()
    assert result["bills_considered"] == 3


@pytest.mark.asyncio
async def test_bill_candidates_processes_every_entry_limit_does_not_truncate():
    """limit must not select/truncate bill_candidates -- every supplied
    entry is processed regardless of limit's value, and truncated is
    always False (there's no "more exist" to report for a caller-supplied,
    already-complete list)."""
    candidates = _make_candidates(5)
    with _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=1,
            include_concept_statements=False, retry_failed=False,
            bill_candidates=candidates,
        )

    assert result["bills_considered"] == 5
    assert result["bills_processed"] == 5
    assert result["truncated"] is False
    assert {r["gov_id"] for r in result["results"]} == {f"HB {i}" for i in range(5)}


@pytest.mark.asyncio
async def test_bill_candidates_still_validates_limit():
    """limit isn't used to select bill_candidates, but it's still a
    required, validated positional argument -- no new special case in this
    function's existing "every parameter is a conscious choice" posture."""
    with pytest.raises(ValueError, match="limit"):
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=0,
            include_concept_statements=False, retry_failed=False,
            bill_candidates=_make_candidates(2),
        )


@pytest.mark.asyncio
async def test_bill_candidates_missing_required_key_raises_before_any_dispatch():
    """A malformed caller-supplied list must fail loudly and early, not as
    a confusing KeyError deep inside _process_bill_inner for whichever
    entry the semaphore happens to reach first."""
    bad_candidates = [
        {"gov_id": "HB 1", "bill_openstates_id": "id-1"},
        {"gov_id": "HB 2"},  # missing bill_openstates_id
    ]
    with patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        with pytest.raises(ValueError, match="bill_openstates_id"):
            await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], False, limit=10,
                include_concept_statements=False, retry_failed=False,
                bill_candidates=bad_candidates,
            )

    mock_artifact.assert_not_awaited()


@pytest.mark.asyncio
async def test_bill_candidates_empty_string_value_raises_same_as_missing():
    """/pm-review: an empty gov_id/bill_openstates_id is exactly as
    useless downstream as an absent one -- must be rejected the same way,
    not silently accepted as "present"."""
    bad_candidates = [{"gov_id": "", "bill_openstates_id": "id-1"}]
    with patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        with pytest.raises(ValueError, match="non-empty"):
            await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], False, limit=10,
                include_concept_statements=False, retry_failed=False,
                bill_candidates=bad_candidates,
            )

    mock_artifact.assert_not_awaited()


@pytest.mark.asyncio
async def test_bill_candidates_non_dict_entry_raises_value_error_not_type_error():
    """/pm-review: a direct Python caller (bypassing the HTTP endpoint's
    own Pydantic validation) passing a non-dict entry must still get the
    documented ValueError, not a confusing TypeError from a bare
    `"gov_id" not in entry` membership check on e.g. None."""
    with patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        with pytest.raises(ValueError, match="must be dicts"):
            await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], False, limit=10,
                include_concept_statements=False, retry_failed=False,
                bill_candidates=[None],
            )

    mock_artifact.assert_not_awaited()


@pytest.mark.asyncio
async def test_bill_candidates_empty_list_is_a_valid_zero_bill_no_op():
    """Distinct from omitting bill_candidates entirely (None) -- an
    explicit empty list still bypasses the session scan and simply
    processes nothing, rather than being treated as invalid input."""
    with _patch_lister([]) as mock_lister:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=False, retry_failed=False,
            bill_candidates=[],
        )

    mock_lister.assert_not_awaited()
    assert result == {
        "bills_considered": 0, "bills_processed": 0, "bills_ensure_failed": 0, "truncated": False,
        "candidate_mode": "explicit_list", "candidate_stats": {"mode": "explicit_list"},  # SYNC-281
        "duration_seconds": result["duration_seconds"],
        "peak_memory_mb": result["peak_memory_mb"],
        "bills_skipped_empty": 0,
        "bills_changelog_not_possible": 0,  # SYNC-273
        "artifacts_declined": 0, "artifacts_failed": 0,  # SYNC-248
        "results": [],
    }


@pytest.mark.asyncio
async def test_bill_candidates_duplicate_bill_openstates_id_is_deduped():
    """/pm-review: the session-wide scan already dedups by
    bill_openstates_id (SYNC-23) -- a caller-supplied list needs the same
    protection, or two entries for the same bill would each run their own
    concurrent coverage check/dispatch for it."""
    candidates = [
        {"gov_id": "HB 1", "bill_openstates_id": "id-1"},
        {"gov_id": "HB 1 DUPLICATE", "bill_openstates_id": "id-1"},
        {"gov_id": "HB 2", "bill_openstates_id": "id-2"},
    ]
    with _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ) as mock_artifact:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=False, retry_failed=False,
            bill_candidates=candidates,
        )

    assert result["bills_considered"] == 2
    assert {r["gov_id"] for r in result["results"]} == {"HB 1", "HB 2"}
    assert mock_artifact.await_count == 2


@pytest.mark.asyncio
async def test_bill_candidates_coverage_aware_skip_still_applies():
    """A caller shouldn't have to pre-filter "already done" entries
    themselves -- the same coverage check every session-wide candidate
    goes through applies identically here."""
    candidates = _make_candidates(2)
    with _patch_coverage({"artifacts": {"bill_summary": {"status": "complete"}}}), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=False, retry_failed=False,
            bill_candidates=candidates,
        )

    mock_artifact.assert_not_awaited()
    for bill_result in result["results"]:
        assert bill_result["artifacts_skipped_present"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_bill_candidates_retry_failed_and_dry_run_work_the_same_way():
    candidates = _make_candidates(1)
    with _patch_coverage({"artifacts": {"bill_summary": {"status": "failed"}}}), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=False, retry_failed=True, dry_run=True,
            bill_candidates=candidates,
        )

    mock_artifact.assert_not_awaited()  # dry_run: nothing actually dispatched
    assert result["results"][0]["artifacts_generated"] == ["bill_summary"]  # retry_failed honored


@pytest.mark.asyncio
async def test_bill_candidates_concurrency_stays_bounded_regardless_of_list_size():
    """SYNC-63's own explicit AC: a large supplied list must not create
    that-many concurrent dispatches -- same semaphore-bounded loop as the
    session-wide scan, just fed a caller-supplied list instead. Uses the
    same tracking-coverage-check technique as this file's own pre-existing
    session-wide concurrency tests above, scaled to a 60-bill list against
    a bound of 4 (the ticket's own "50-100 bill identifiers" scale)."""
    candidates = _make_candidates(60)
    in_flight = {"count": 0}
    max_seen = {"value": 0}

    async def _tracking_coverage(*, jurisdiction, session_code, gov_id, broker_api_base=None, broker_api_token=None):
        in_flight["count"] += 1
        max_seen["value"] = max(max_seen["value"], in_flight["count"])
        await asyncio.sleep(0.01)
        in_flight["count"] -= 1
        return None

    with patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(side_effect=_tracking_coverage),
    ), _patch_version(), _patch_settings(4):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10, dry_run=True,
            include_concept_statements=False, retry_failed=False,
            bill_candidates=candidates,
        )

    assert max_seen["value"] == 4
    assert result["bills_considered"] == 60
    assert len(result["results"]) == 60


# --- dry_run ---------------------------------------------------------------

@pytest.mark.asyncio
async def test_dry_run_dispatches_nothing():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(),
    ) as mock_changelog, _patch_org_status({"has_rows": False, "row_count": 0}), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_organization_positions",
        new=AsyncMock(),
    ) as mock_org:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary", "bill_changelog"], True, limit=10, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_not_awaited()
    mock_changelog.assert_not_awaited()
    mock_org.assert_not_awaited()
    bill_result = result["results"][0]
    assert set(bill_result["artifacts_generated"]) == {"bill_summary", "bill_changelog"}
    assert bill_result["org_research_dispatched"] is True


# --- coverage-based skip/dispatch decisions ---------------------------------

@pytest.mark.asyncio
async def test_present_complete_row_is_skipped_not_regenerated():
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 3}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["artifacts_skipped_present"] == ["bill_summary"]
    assert bill_result["artifacts_generated"] == []


@pytest.mark.asyncio
async def test_previously_failed_row_is_skipped_not_retried():
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "failed"}}}
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["artifacts_skipped_failed_previously"] == ["bill_summary"]
    assert bill_result["artifacts_skipped_present"] == []


@pytest.mark.asyncio
async def test_missing_row_is_dispatched():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_awaited_once()
    call_kwargs = mock_artifact.await_args.kwargs
    assert call_kwargs["artifact_type"] == "bill_summary"
    assert call_kwargs["version_date"] == "2026-06-01"
    assert call_kwargs["version_note"] == "c1"
    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_summary"]


# --- SYNC-115: a rejected row counts as missing -------------------------------


@pytest.mark.asyncio
async def test_a_rejected_complete_row_is_dispatched_again():
    """BROKER-217 reports review_status. A row staff rejected is written again,
    with retry_failed off: a rejection is deliberate and needs no flag."""
    rejected = {"status": "complete", "review_status": "rejected"}
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": rejected}}
    ), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_awaited_once()
    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_summary"]
    assert bill_result["artifacts_skipped_present"] == []


@pytest.mark.asyncio
async def test_a_rejected_failed_row_is_dispatched_without_retry_failed():
    """The one deliberate exception to the failed branch: a rejection is a human
    decision, so it is rewritten even when retry_failed is off. A failed row that
    was NOT rejected is still skipped (test_previously_failed_row_is_skipped_not_retried)."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {
            "bill_summary": {"status": "failed", "review_status": "rejected"},
        }}
    ), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_awaited_once()
    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_summary"]
    assert bill_result["artifacts_skipped_failed_previously"] == []


@pytest.mark.asyncio
async def test_a_row_without_review_status_still_counts_as_present():
    """A broker that predates BROKER-217 omits the field: today's behaviour."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_not_awaited()
    assert result["results"][0]["artifacts_skipped_present"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_a_transition_holding_only_a_rejected_changelog_is_not_covered():
    """The Utah case: every later version holds a changelog, but one of them was
    rejected, so the bill is dispatched to the changelog function."""
    versions = _versions(("S 7026 Filed", False), ("S 7026 e1", True), ("S 7026 er", True))
    versions["versions"][1]["artifacts"]["bill_changelog"]["review_status"] = "rejected"
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 3, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(versions), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={"status": "complete"}),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_awaited_once()
    assert result["results"][0]["artifacts_skipped_present"] == []


@pytest.mark.asyncio
async def test_one_timed_out_changelog_transition_is_reported_failed_and_the_rest_written():
    """SYNC-177, through the batch runner with the real changelog function: the
    NC SB1041 shape (the middle of three transitions times out). The other two
    are written, and the per-bill result still lists bill_changelog under
    artifacts_failed, not artifacts_generated."""
    transitions = [
        {
            "old_bill_source": f"text {old}", "diff_source": f"diff {old}->{new}",
            "old_version_date": "", "old_version_note": old,
            "new_version_date": "", "new_version_note": new,
        }
        for old, new in (("Edition 1", "Edition 2"), ("Edition 2", "Edition 3"), ("Edition 3", "Ratified"))
    ]
    resolved = {
        "transitions": transitions,
        "versions": [{"date": "", "note": n} for n in ("Edition 1", "Edition 2", "Edition 3", "Ratified")],
    }

    async def _fake_dispatch(*, old_bill_source, diff_source, on_task_created=None):
        if old_bill_source == "text Edition 2":
            raise LegBotDispatchError("did not finish within its timeout window")
        return {
            "answer": {
                "insufficient_information": False, "sections_added": [], "sections_removed": [],
                "sections_modified": [], "policy_implications": "",
            },
            "backend": "mlx",
        }

    written = []

    async def _fake_write(**kwargs):
        written.append(kwargs["version_note"])
        return {"id": len(written), "created": True}

    gen = "ddp_sync.pipelines.bill_artifact_generation"
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(
        {**_VERSION_IDENTITY, "version_date": "", "version_note": "Ratified"}
    ), patch(f"{gen}.get_archived_version_transitions", new=AsyncMock(return_value=resolved)), patch(
        f"{gen}.get_bill_artifact_coverage_all_versions", new=AsyncMock(return_value=None),
    ), patch(
        "ddp_sync.pipelines.bill_version.BillVersionSyncService._backfill_missing_versions",
        new=AsyncMock(return_value=0),
    ), patch(f"{gen}.dispatch_bill_changelog", new=_fake_dispatch), patch(
        f"{gen}.write_bill_artifact", new=_fake_write,
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert written == ["Edition 2", "Ratified"]
    bill = result["results"][0]
    assert bill["artifacts_failed"] == ["bill_changelog"]
    assert bill["artifacts_generated"] == []
    assert bill["error"] is None


@pytest.mark.asyncio
async def test_bill_changelog_dispatches_via_the_changelog_function_not_the_artifact_one():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_not_awaited()
    mock_changelog.assert_awaited_once()
    assert "bill_source" not in mock_changelog.await_args.kwargs
    assert result["results"][0]["artifacts_generated"] == ["bill_changelog"]


@pytest.mark.asyncio
async def test_bill_changelog_dispatch_threads_gov_id_for_the_ac2_coverage_filter():
    """AC2/BROKER-130: generate_and_store_bill_changelog needs gov_id to look
    up coverage across every version of the bill (the outer coverage check
    right above is scoped to the current latest version only) -- this
    caller already has it from its own candidate listing."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 0}):
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert mock_changelog.await_args.kwargs["gov_id"] == _CANDIDATE["gov_id"]


# --- failure isolation -------------------------------------------------

@pytest.mark.asyncio
async def test_one_artifact_type_failure_does_not_abort_the_bill_or_batch():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(side_effect=[Exception("dispatch failed"), {"id": 2, "status": "complete"}]),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary", "bill_pros_cons"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["artifacts_failed"] == ["bill_summary"]
    assert bill_result["artifacts_generated"] == ["bill_pros_cons"]
    assert result["bills_processed"] == 1


@pytest.mark.asyncio
async def test_a_version_mismatch_exception_is_caught_the_same_as_any_other():
    """No bill_changelog-specific handling -- ArchivedVersionMismatchError is
    just one more exception the generic per-artifact isolation catches."""
    from ddp_sync.pipelines.bill_artifact_generation import ArchivedVersionMismatchError

    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(side_effect=ArchivedVersionMismatchError("stale version")),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert result["results"][0]["artifacts_failed"] == ["bill_changelog"]


@pytest.mark.asyncio
async def test_coverage_check_failure_is_isolated_to_that_bill():
    candidates = [_CANDIDATE, dict(_CANDIDATE, gov_id="HB 999", bill_openstates_id="other-uuid")]
    with _patch_lister(candidates), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(side_effect=[BrokerClientError("unreachable"), None]),
    ), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert result["bills_processed"] == 2
    assert result["results"][0]["error"] is not None
    assert result["results"][1]["error"] is None
    assert result["results"][1]["artifacts_generated"] == ["bill_summary"]


def _patch_freshness_enabled(
    enabled: bool,
    *,
    allowlist: frozenset[str] | None = frozenset({"FL"}),
    content_check_enabled: bool = True,
):
    import contextlib

    stack = contextlib.ExitStack()
    # SYNC-157: which states LegBot may read from the replica is the manifest's enrollment.legbot_replica only (the env
    # list is deleted); these freshness tests stand in the gate's answer for `allowlist`.
    if allowlist is not None:  # None: the real gate, reading the (test) manifest
        stack.enter_context(patch("ddp_sync.pipelines.session_pipeline_runner._legbot_allowed_codes",
                                  return_value={c.upper() for c in allowlist}))
    stack.enter_context(patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_settings",
        return_value=SimpleNamespace(
            replica_freshness_check_enabled=enabled,
            # OPEN-289 follow-up: independent of the master flag above -- defaults True so
            # every pre-existing test here (written before this flag existed) keeps
            # exercising the real freshness check unchanged. See its own dedicated test
            # below for content_check_enabled=False.
            replica_freshness_content_check_enabled=content_check_enabled,
            session_pipeline_concurrency=1,
            session_pipeline_check_concurrency=1,
        ),
    ))
    return stack


def _patch_freshness_check(is_fresh: bool, reason: str = "content_matches"):
    from ddp_sync.services.replica_freshness import FreshnessResult

    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.check_bill_version_freshness",
        new=AsyncMock(return_value=FreshnessResult(is_fresh, reason)),
    )


@pytest.mark.asyncio
async def test_replica_not_fresh_skips_the_bill_with_no_broker_writes():
    """OPEN-275: a not-fresh result must skip the whole bill (no coverage read, no dispatch, no
    broker write of any kind) -- writing even a 'failed' row here would get stuck forever unless
    a future run passes retry_failed=True (SYNC-42), which defeats the point of a transient,
    self-healing replication-lag skip."""
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(True), _patch_freshness_check(
        False, "row_not_yet_replicated_locally"
    ), _patch_coverage(None) as mock_coverage, patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_coverage.assert_not_awaited()
    mock_artifact.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["error"] == "replica_not_fresh: row_not_yet_replicated_locally"
    assert bill_result["artifacts_generated"] == []
    assert bill_result["artifacts_failed"] == []
    assert bill_result["artifacts_skipped_failed_previously"] == []


@pytest.mark.asyncio
async def test_replica_fresh_proceeds_normally():
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(True), _patch_freshness_check(
        True
    ), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["error"] is None
    assert bill_result["artifacts_generated"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_freshness_check_not_called_when_flag_is_off():
    """Default-off behavior (matches production today, before any real RDS replication exists):
    the check must not even be called, let alone gate anything."""
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(False), patch(
        "ddp_sync.pipelines.session_pipeline_runner.check_bill_version_freshness",
        new=AsyncMock(),
    ) as mock_freshness, _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_freshness.assert_not_awaited()
    assert result["results"][0]["artifacts_generated"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_content_check_disabled_skips_rds_query_but_allowlist_gate_still_applies():
    """OPEN-289 follow-up (2026-09-13): replica_freshness_content_check_enabled=False must
    skip the RDS content-hash round-trip (check_bill_version_freshness never called, bill
    proceeds as if fresh) while leaving the OPEN-276 allowlist gate fully intact -- a
    jurisdiction not on the allowlist must still be skipped, proving this flag only
    controls the content check, not the master replica_freshness_check_enabled switch or
    the trust decision it gates."""
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(
        True, allowlist=frozenset({"FL"}), content_check_enabled=False
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.check_bill_version_freshness",
        new=AsyncMock(),
    ) as mock_freshness, _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_freshness.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["error"] is None
    assert bill_result["artifacts_generated"] == ["bill_summary"]
    # pm-review: the bypass must leave a visible trace in the run's own output, not just the
    # process log -- a reader of the result shouldn't have to already know this flag exists.
    assert bill_result["replica_freshness_content_check_bypassed"] is True

    # Same flag combination, but a jurisdiction absent from the allowlist must still be
    # skipped -- proves the allowlist gate does not depend on the content check running.
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(
        True, allowlist=frozenset({"WA"}), content_check_enabled=False
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.check_bill_version_freshness",
        new=AsyncMock(),
    ) as mock_freshness_2, _patch_coverage(None) as mock_coverage:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_freshness_2.assert_not_awaited()
    mock_coverage.assert_not_awaited()
    assert result["results"][0]["error"] == "jurisdiction_not_on_rds_replica_allowlist: FL"


@pytest.mark.asyncio
async def test_jurisdiction_not_on_allowlist_skips_with_no_broker_writes_and_no_rds_query():
    """OPEN-276: a jurisdiction absent from the allowlist must skip with no broker write (same
    self-healing posture as a not-fresh result) AND must never reach the freshness check at all --
    there's no reason to pay an RDS round-trip for a jurisdiction dispatch won't trust regardless
    of what it finds."""
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(
        True, allowlist=frozenset({"WA"})
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.check_bill_version_freshness",
        new=AsyncMock(),
    ) as mock_freshness, _patch_coverage(None) as mock_coverage, patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_freshness.assert_not_awaited()
    mock_coverage.assert_not_awaited()
    mock_artifact.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["error"] == "jurisdiction_not_on_rds_replica_allowlist: FL"
    assert bill_result["artifacts_generated"] == []
    assert bill_result["artifacts_failed"] == []


@pytest.mark.asyncio
async def test_jurisdiction_allowlist_check_is_case_insensitive():
    """The allowlist is normalized to uppercase at both config-parse time and check time -- a
    lowercase candidate jurisdiction (as list_current_session_bill_candidates' own real caller
    convention actually passes, e.g. "fl") must still match an uppercase allowlist entry."""
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(
        True, allowlist=frozenset({"FL"})
    ), _patch_freshness_check(True), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert result["results"][0]["error"] is None
    assert result["results"][0]["artifacts_generated"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_allowlist_matching_normalizes_case_even_if_settings_were_not_normalized():
    """pm-review round 1: _load_from_env() already uppercases every entry, but the check itself
    must not silently rely on that -- a SyncSettings constructed directly (bypassing the env
    loader, e.g. in a test or an alternate config path) with lowercase entries must still match."""
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(
        True, allowlist=frozenset({"fl"})
    ), _patch_freshness_check(True), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert result["results"][0]["error"] is None
    assert result["results"][0]["artifacts_generated"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_allowlist_is_still_checked_when_freshness_flag_is_off():
    """SYNC-186: the allowlist (the manifest's `legbot_replica`) used to sit inside
    replica_freshness_check_enabled, so turning that check off sent every state to LegBot. It no
    longer does: with the flag off, a state off the list is still skipped with no broker read or
    write."""
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(
        False, allowlist=frozenset()
    ), _patch_coverage(None) as mock_coverage, patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_coverage.assert_not_awaited()
    mock_artifact.assert_not_awaited()
    assert result["results"][0]["error"] == "jurisdiction_not_on_rds_replica_allowlist: FL"


@pytest.mark.asyncio
async def test_missing_version_identity_fails_the_needed_artifacts_not_the_whole_bill():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(None), _patch_org_status(
        {"has_rows": True, "row_count": 0}
    ):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["artifacts_failed"] == ["bill_summary"]
    assert bill_result["error"] is None


# --- SYNC-24: a returned status="failed" row is a failure, not a success ---

@pytest.mark.asyncio
async def test_a_normally_returned_failed_status_is_not_counted_as_generated():
    """generate_and_store_bill_artifact returns normally (no exception) for a
    legitimate LegBot decline (e.g. insufficient_information) -- it still
    writes a real status="failed" BillArtifact row. Before SYNC-24,
    _process_bill only checked whether an exception was raised, so this
    silently landed in artifacts_generated. This is the exact SB2500E
    scenario from the ticket: real archived text, no exception, but the
    model correctly declined."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={
            "id": 1, "status": "failed", "failure_reason": "insufficient_information",
        }),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == []
    assert bill_result["artifacts_failed"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_a_normally_returned_complete_status_is_still_counted_as_generated():
    """The success path must keep working exactly as before -- a real
    status="complete" return still lands in artifacts_generated."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_summary"]
    assert bill_result["artifacts_failed"] == []


@pytest.mark.asyncio
async def test_a_normally_returned_not_applicable_status_is_neither_generated_nor_failed():
    """OPEN-297: generate_and_store_bill_artifact now also returns
    status="not_applicable" (no BillArtifact row written) when there's no
    archived bill text yet -- previously this status value was only ever
    reached via the bill_changelog branch (SYNC-44). The routing itself
    (the `elif status == "not_applicable"` branch below) is unchanged; this
    confirms it already does the right thing for the artifact branch too,
    without needing its own new caller-side handling."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"status": "not_applicable"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == []
    assert bill_result["artifacts_failed"] == []
    assert bill_result["artifacts_not_applicable"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_bill_with_no_archived_text_is_dispatched_again_on_a_later_run():
    """OPEN-297/OPEN-301 (pm-review): a routing-level test, deliberately
    composed with test_no_archived_text_skips_dispatch_and_write_entirely
    rather than exercising the real generator across two runs -- that
    sibling test already proves the "no archived text" branch writes
    nothing at all, which is the reason coverage stays empty between runs.
    This test's own job is narrower: given that unchanged (mocked) coverage
    condition, is generate_and_store_bill_artifact actually re-invoked the
    second time, not silently skipped by something in the dispatch loop?

    Runs the pipeline twice under identical `_patch_coverage(None)`
    conditions and confirms generate_and_store_bill_artifact is awaited
    both times, with retry_failed left at its real production default of
    False throughout -- a bill missing archived text is never stuck,
    without needing retry_failed=True the way an actual `failed` row would
    (SYNC-42).
    """
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"status": "not_applicable"}),
    ) as mock_generate, _patch_org_status({"has_rows": True, "row_count": 0}):
        first_run = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )
        second_run = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    for result in (first_run, second_run):
        assert result["results"][0]["artifacts_not_applicable"] == ["bill_summary"]
    assert mock_generate.await_count == 2


@pytest.mark.asyncio
async def test_bill_changelog_normally_returned_failed_status_is_not_counted_as_generated():
    """Same status-inspection fix applies to the bill_changelog branch, which
    dispatches via a separate function than every other artifact_type."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={
            "id": 1, "status": "failed", "failure_reason": "insufficient_information",
        }),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == []
    assert bill_result["artifacts_failed"] == ["bill_changelog"]


@pytest.mark.asyncio
async def test_bill_changelog_normally_returned_complete_status_is_still_counted_as_generated():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_changelog"]
    assert bill_result["artifacts_failed"] == []


@pytest.mark.asyncio
async def test_bill_changelog_requested_version_written_flag_does_not_affect_batch_counting():
    """SYNC-56: generate_and_store_bill_changelog now also carries
    requested_version_written -- a signal dispatch_and_record_bill_artifact's
    on-demand endpoint uses to resolve its own pending placeholder. This
    batch caller writes no such placeholder and must keep counting purely off
    `status`, ignoring the new key entirely -- confirmed here by including it
    (False) on a result that otherwise reports "complete"."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={
            "id": 1, "status": "complete", "requested_version_written": False,
        }),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_changelog"]
    assert bill_result["artifacts_failed"] == []


@pytest.mark.asyncio
async def test_a_raised_exception_and_a_normal_failed_status_are_both_captured_independently():
    """A thrown exception (a real dispatch outage) and a normally-returned
    status="failed" (a legitimate decline) both end up in artifacts_failed,
    but via entirely independent code paths -- proven here by triggering
    both for two different artifact_types on the same bill in one call."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(side_effect=[
            Exception("LegBot unreachable"),
            {"id": 2, "status": "failed", "failure_reason": "insufficient_information"},
        ]),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary", "bill_pros_cons"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert set(bill_result["artifacts_failed"]) == {"bill_summary", "bill_pros_cons"}
    assert bill_result["artifacts_generated"] == []


@pytest.mark.asyncio
async def test_run_legbot_pipeline_artifacts_generated_excludes_declined_bills():
    """Pipeline-level regression for AC #6: across a two-bill run, one bill's
    dispatch completes and the other's legitimately declines (no exception)
    -- run_legbot_pipeline's own per-bill results must not conflate the two,
    matching the ticket's own real dispatch (16 "generated", one of which
    -- SB2500E -- had actually declined)."""
    candidates = [_CANDIDATE, dict(_CANDIDATE, gov_id="SB2500E", bill_openstates_id="other-uuid")]
    with _patch_lister(candidates), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(side_effect=[
            {"id": 1, "status": "complete"},
            {"id": 2, "status": "failed", "failure_reason": "insufficient_information"},
        ]),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    completed_bill, declined_bill = result["results"]
    assert completed_bill["gov_id"] == "SJR 2F"
    assert completed_bill["artifacts_generated"] == ["bill_summary"]
    assert completed_bill["artifacts_failed"] == []
    assert declined_bill["gov_id"] == "SB2500E"
    assert declined_bill["artifacts_generated"] == []
    assert declined_bill["artifacts_failed"] == ["bill_summary"]


# --- SYNC-21: ensure_bill_exists gating (PLAN-local-openstates-migration.md §3.6) ---

@pytest.mark.asyncio
async def test_ensure_called_when_archived_text_exists_and_dispatch_proceeds():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
         _patch_archived_text("the actual bill text"), _patch_ensure() as mock_ensure, \
         patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_ensure.assert_awaited_once()
    call_kwargs = mock_ensure.await_args.kwargs
    assert call_kwargs["jurisdiction"] == "fl"
    assert call_kwargs["session_code"] == "2026F"
    assert call_kwargs["gov_id"] == "SJR 2F"
    assert call_kwargs["title"] == "Save our Homes from Excessive Property Taxes"
    assert call_kwargs["chamber_classification"] == "lower"
    assert call_kwargs["jurisdiction_classification"] == "state"
    assert call_kwargs["bill_openstates_id"] == "a3afb726-0000-0000-0000-000000000001"
    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_summary"]
    assert bill_result["error"] is None


@pytest.mark.asyncio
async def test_ensure_called_with_each_bills_own_openstates_id_not_a_stale_one():
    """SYNC-22 (PLAN-local-openstates-migration.md §3.6, BROKER-81's paired
    fix): ensure_bill_exists must be called with EACH candidate's own
    bill_openstates_id, never a hardcoded, stale, or leaked-from-a-previous-
    iteration value -- without this, ddp-broker-py has no way to backfill
    primary_openstates_id on the stub it creates/matches, so a later Voatz/
    Webflow curation pass can't match its own OpenStates lookup back to the
    stub and creates a duplicate Bill row instead of promoting this one.
    Two candidates in the same run (rather than one) is what actually rules
    out a loop-variable/closure bug that a single-candidate case can't
    catch."""
    candidate_a = {**_CANDIDATE, "gov_id": "SJR 2F", "bill_openstates_id": "aaaaaaaa-1111-1111-1111-111111111111"}
    candidate_b = {**_CANDIDATE, "gov_id": "HB 100", "bill_openstates_id": "bbbbbbbb-2222-2222-2222-222222222222"}
    with _patch_lister([candidate_a, candidate_b]), _patch_coverage(None), _patch_version(), \
         _patch_archived_text("the actual bill text"), _patch_ensure() as mock_ensure, \
         patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        await run_legbot_pipeline("fl", "2026F", ["bill_summary"], True, limit=10, include_concept_statements=False, retry_failed=False)

    assert mock_ensure.await_count == 2
    # Pair by gov_id (also passed on the same call) rather than just
    # comparing the two id sets -- this is what actually catches a swap
    # (each id correct in isolation, but attached to the wrong bill).
    ids_by_gov_id = {call.kwargs["gov_id"]: call.kwargs["bill_openstates_id"] for call in mock_ensure.await_args_list}
    assert ids_by_gov_id == {
        "SJR 2F": "aaaaaaaa-1111-1111-1111-111111111111",
        "HB 100": "bbbbbbbb-2222-2222-2222-222222222222",
    }


@pytest.mark.asyncio
async def test_ensure_not_called_when_no_archived_text_yet():
    """The sharpest version of the "don't stub a skipped bill" AC: version
    metadata resolves fine (the common case for every jurisdiction but FL
    today has this), but there's no archived text yet -- `ensure` must never
    be attempted, and dispatch must still proceed normally via the existing
    live-fetch fallback (this new gate doesn't block artifact dispatch
    itself, only the new `ensure` call)."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
         _patch_archived_text(None), _patch_ensure() as mock_ensure, \
         patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_ensure.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_summary"]
    assert bill_result["error"] is None


@pytest.mark.asyncio
async def test_ensure_not_called_when_bill_is_already_fully_covered():
    """A bill this run skips for any other ordinary reason (already fully
    covered, nothing needs dispatch, org research not requested) must never
    trigger `ensure` either -- version is never even resolved in that case,
    confirming this gate's placement doesn't create rows for bills the
    pipeline was never going to process anyway."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    ), _patch_archived_text("the actual bill text"), _patch_ensure() as mock_ensure:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_ensure.assert_not_awaited()
    assert result["results"][0]["artifacts_skipped_present"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_ensure_not_called_when_version_identity_fails():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(None), \
         _patch_archived_text("the actual bill text"), _patch_ensure() as mock_ensure, \
         _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_ensure.assert_not_awaited()
    assert result["results"][0]["artifacts_failed"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_ensure_never_called_under_dry_run():
    """dry_run's whole contract is zero side effects -- creating a real Bill
    row is a side effect, so `ensure` must be skipped under dry_run exactly
    like every other dispatch already is, even when archived text exists."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
         _patch_archived_text("the actual bill text"), _patch_ensure() as mock_ensure, \
         _patch_org_status({"has_rows": False, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_ensure.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_ensure_failure_prevents_dispatch_and_org_research_with_its_own_error_category():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
         _patch_archived_text("the actual bill text"), \
         _patch_ensure(side_effect=BrokerClientError("broker down")), \
         patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_organization_positions",
        new=AsyncMock(),
    ) as mock_org, _patch_org_status({"has_rows": False, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_not_awaited()
    mock_org.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["error"] == "ensure_failed: broker down"
    # Distinct from artifacts_failed -- a systemic ensure failure (the
    # broker endpoint down) must read differently from a per-artifact-type
    # dispatch failure.
    assert bill_result["artifacts_failed"] == []
    assert bill_result["artifacts_generated"] == []


# --- org research ------------------------------------------------------

@pytest.mark.asyncio
async def test_org_research_skipped_when_already_researched():
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    ), _patch_org_status({"has_rows": True, "row_count": 7}), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_organization_positions",
        new=AsyncMock(),
    ) as mock_org:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_org.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["org_research_dispatched"] is False
    assert bill_result["org_research_skipped_reason"] == "already_researched"


@pytest.mark.asyncio
async def test_org_research_dispatched_when_not_yet_researched():
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    ), _patch_version(), _patch_org_status({"has_rows": False, "row_count": 0}), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_organization_positions",
        new=AsyncMock(return_value=[{"org_name": "Sierra Club", "outcome": "written"}]),
    ) as mock_org:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_org.assert_awaited_once()
    call_kwargs = mock_org.await_args.kwargs
    assert call_kwargs["bill_title"] == _VERSION_IDENTITY["bill_title"]
    bill_result = result["results"][0]
    assert bill_result["org_research_dispatched"] is True
    assert bill_result["org_research_skipped_reason"] is None


@pytest.mark.asyncio
async def test_org_research_not_requested_is_never_checked():
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_organization_positions_status",
        new=AsyncMock(),
    ) as mock_status:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_status.assert_not_awaited()
    assert result["results"][0]["org_research_dispatched"] is False
    assert result["results"][0]["org_research_skipped_reason"] is None


# --- concept statements (SYNC-31) ---------------------------------------

@pytest.mark.asyncio
async def test_concept_statements_not_requested_is_never_checked():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_concept_statement_statuses",
        new=AsyncMock(),
    ) as mock_get_concept_set:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_get_concept_set.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["concept_statements_dispatched"] is False
    assert bill_result["concept_statements_skipped_reason"] is None
    # SYNC-52 (pm-review): concept_statements_failed means "an isolated concept-statements
    # failure was observed," not "an attempt was made" -- when nothing was even checked, it
    # must still default False rather than implying a failure happened.
    assert bill_result["concept_statements_failed"] is False


@pytest.mark.asyncio
async def test_concept_statements_skipped_when_already_published():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
         _patch_concept_set({"id": 7, "status": "published"}), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(),
    ) as mock_dispatch:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
        )

    mock_dispatch.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["concept_statements_dispatched"] is False
    assert bill_result["concept_statements_skipped_reason"] == "already_published"
    # SYNC-52: already-published is a benign skip, not a failure.
    assert bill_result["concept_statements_failed"] is False


@pytest.mark.asyncio
async def test_concept_statements_dispatched_when_not_yet_published():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
         _patch_concept_set(None), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(return_value={"id": 9, "status": "pending"}),
    ) as mock_dispatch:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
        )

    mock_dispatch.assert_awaited_once()
    call_kwargs = mock_dispatch.await_args.kwargs
    assert call_kwargs["gov_id"] == "SJR 2F"
    assert call_kwargs["bill_openstates_id"] == "a3afb726-0000-0000-0000-000000000001"
    assert call_kwargs["bill_source"] == _CANDIDATE["live_url_fallback"]
    bill_result = result["results"][0]
    assert bill_result["concept_statements_dispatched"] is True
    assert bill_result["concept_statements_skipped_reason"] is None
    # SYNC-52: a successful dispatch is obviously not a failure.
    assert bill_result["concept_statements_failed"] is False


@pytest.mark.asyncio
async def test_concept_statements_skipped_when_a_pending_set_exists():
    """SYNC-85: with review on, a set sits `pending` and the old published-
    only check never saw it, so every re-run wrote a duplicate."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
         _patch_concept_set(["pending"]), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(),
    ) as mock_dispatch:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
        )

    mock_dispatch.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["concept_statements_dispatched"] is False
    assert bill_result["concept_statements_skipped_reason"] == "already_exists_pending"
    assert bill_result["concept_statements_failed"] is False


@pytest.mark.asyncio
async def test_concept_statements_published_wins_over_pending_in_skip_reason():
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
         _patch_concept_set(["pending", "published"]), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(),
    ):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
        )

    assert result["results"][0]["concept_statements_skipped_reason"] == "already_published"


@pytest.mark.asyncio
async def test_concept_statements_regenerated_when_only_rejected_sets_exist():
    """SYNC-85: a rejected set means a reviewer said no; a fresh attempt is
    still wanted (confirmed by Ramon, 2026-09-29)."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
         _patch_concept_set(["rejected"]), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(return_value={"id": 9, "status": "pending"}),
    ) as mock_dispatch:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
        )

    mock_dispatch.assert_awaited_once()
    assert result["results"][0]["concept_statements_dispatched"] is True


@pytest.mark.asyncio
async def test_second_run_writes_no_new_concept_sets_when_first_run_sets_are_pending():
    """SYNC-85 headline: stateful fake broker, so run 1's pending set is what
    run 2's dedup sees -- not a canned return value."""
    broker_sets: dict[str, list[str]] = {}

    async def fake_statuses(*, gov_id, **_):
        return sorted(set(broker_sets.get(gov_id, [])))

    async def fake_create(*, gov_id, **_):
        broker_sets.setdefault(gov_id, []).append("pending")
        return {"id": len(broker_sets), "status": "pending"}

    async def run_once():
        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), patch(
            "ddp_sync.pipelines.session_pipeline_runner.get_concept_statement_statuses",
            new=AsyncMock(side_effect=fake_statuses),
        ), patch(
            "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
            new=AsyncMock(return_value={"id": 1, "status": "complete"}),
        ), patch(
            "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
            new=AsyncMock(side_effect=fake_create),
        ):
            return await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], False, limit=10,
                include_concept_statements=True,
                retry_failed=False,
            )

    first = await run_once()
    second = await run_once()

    assert first["results"][0]["concept_statements_dispatched"] is True
    assert second["results"][0]["concept_statements_dispatched"] is False
    assert second["results"][0]["concept_statements_skipped_reason"] == "already_exists_pending"
    assert sum(len(v) for v in broker_sets.values()) == 1


_ALREADY_COVERED = {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}


@pytest.mark.asyncio
async def test_concept_statements_no_row_created_is_not_a_failure():
    """insufficient_information (or no archived text at all) means
    dispatch_and_store_concept_statements returns None -- there is no
    "failed" ConceptStatementSet status to record, unlike every
    BillArtifact-backed artifact_type, so this must never land in
    artifacts_failed."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(_ALREADY_COVERED), \
         _patch_concept_set(None), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(return_value=None),
    ):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["concept_statements_dispatched"] is False
    assert bill_result["concept_statements_skipped_reason"] == "nothing_to_publish"
    assert bill_result["artifacts_failed"] == []
    # SYNC-52: a benign business-logic skip is not a failure -- concept_statements_failed
    # must stay False here even though nothing was dispatched.
    assert bill_result["concept_statements_failed"] is False


@pytest.mark.asyncio
async def test_concept_statements_dispatch_failure_is_isolated():
    with _patch_lister([_CANDIDATE]), _patch_coverage(_ALREADY_COVERED), \
         _patch_concept_set(None), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(side_effect=Exception("legbot dispatch failed")),
    ):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["concept_statements_dispatched"] is False
    assert "dispatch_failed" in bill_result["concept_statements_skipped_reason"]
    assert bill_result["error"] is None
    # SYNC-52: a real dispatch exception must be distinguishable from a benign skip
    # (test_concept_statements_no_row_created_is_not_a_failure, above) without parsing
    # concept_statements_skipped_reason's contents.
    assert bill_result["concept_statements_failed"] is True


@pytest.mark.asyncio
async def test_concept_statements_status_check_failure_is_isolated():
    with _patch_lister([_CANDIDATE]), _patch_coverage(_ALREADY_COVERED), \
         _patch_concept_set(side_effect=BrokerClientError("unreachable")):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
        )

    bill_result = result["results"][0]
    assert bill_result["concept_statements_dispatched"] is False
    assert "status_check_failed" in bill_result["concept_statements_skipped_reason"]
    # SYNC-52: same distinguishing signal for the status-check exception path.
    assert bill_result["concept_statements_failed"] is True


@pytest.mark.asyncio
async def test_concept_statements_dry_run_dispatches_nothing():
    with _patch_lister([_CANDIDATE]), _patch_coverage(_ALREADY_COVERED), \
         _patch_concept_set(None), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(),
    ) as mock_dispatch:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True, retry_failed=False, dry_run=True,
        )

    mock_dispatch.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["concept_statements_dispatched"] is True


@pytest.mark.asyncio
async def test_concept_statements_does_not_need_version_identity():
    """Unlike every BillArtifact-backed type/org research, ConceptStatementSet
    has no BillVersion FK at all -- dispatch must succeed even when
    get_current_version_identity resolves nothing (here, bill_summary's own
    dispatch fails for exactly that reason, while concept_statements
    dispatches successfully regardless)."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(None), \
         _patch_concept_set(None), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(return_value={"id": 9}),
    ) as mock_dispatch:
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
        )

    mock_dispatch.assert_awaited_once()
    bill_result = result["results"][0]
    assert bill_result["artifacts_failed"] == ["bill_summary"]
    assert bill_result["concept_statements_dispatched"] is True


@pytest.mark.asyncio
async def test_concept_statements_broker_override_threads_through():
    with _patch_lister([_CANDIDATE]), _patch_coverage(_ALREADY_COVERED), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_concept_statement_statuses",
        new=AsyncMock(return_value=[]),
    ) as mock_get_concept_set, patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(return_value={"id": 9}),
    ) as mock_dispatch:
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10,
            include_concept_statements=True,
            retry_failed=False,
            broker_api_base="http://dev-broker:8080",
            broker_api_token="dev-token",
        )

    assert mock_get_concept_set.await_args.kwargs["broker_api_base"] == "http://dev-broker:8080"
    assert mock_get_concept_set.await_args.kwargs["broker_api_token"] == "dev-token"
    assert mock_dispatch.await_args.kwargs["broker_api_base"] == "http://dev-broker:8080"
    assert mock_dispatch.await_args.kwargs["broker_api_token"] == "dev-token"


# --- run_single_bill_full (SYNC-15) ----------------------------------------
#
# The single-bill counterpart to run_legbot_pipeline -- one caller-specified
# bill instead of a jurisdiction/session-wide candidate listing. Reuses
# _process_bill directly, so its coverage-skip/dispatch/failure-isolation
# behavior is already covered above via run_legbot_pipeline's own tests;
# these tests focus on what's actually new: no candidate listing, the
# artifact_types=None default-to-all behavior, required-field validation,
# and broker_api_base/token threading.

_SINGLE_BILL_KWARGS = dict(
    bill_openstates_id=_CANDIDATE["bill_openstates_id"],
    jurisdiction_iso2="fl",
    session_code="2026F",
    gov_id=_CANDIDATE["gov_id"],
    bill_source=_CANDIDATE["live_url_fallback"],
    include_org_research=False,
    include_concept_statements=False,
    retry_failed=False,
)


@pytest.mark.asyncio
async def test_single_bill_rejects_empty_bill_openstates_id():
    with pytest.raises(ValueError, match="bill_openstates_id"):
        await run_single_bill_full(**{**_SINGLE_BILL_KWARGS, "bill_openstates_id": ""}, artifact_types=["bill_summary"])


@pytest.mark.asyncio
async def test_single_bill_rejects_empty_jurisdiction():
    with pytest.raises(ValueError, match="jurisdiction_iso2"):
        await run_single_bill_full(**{**_SINGLE_BILL_KWARGS, "jurisdiction_iso2": ""}, artifact_types=["bill_summary"])


@pytest.mark.asyncio
async def test_single_bill_rejects_empty_session_code():
    with pytest.raises(ValueError, match="session_code"):
        await run_single_bill_full(**{**_SINGLE_BILL_KWARGS, "session_code": ""}, artifact_types=["bill_summary"])


@pytest.mark.asyncio
async def test_single_bill_rejects_empty_gov_id():
    with pytest.raises(ValueError, match="gov_id"):
        await run_single_bill_full(**{**_SINGLE_BILL_KWARGS, "gov_id": ""}, artifact_types=["bill_summary"])


@pytest.mark.asyncio
async def test_single_bill_rejects_empty_bill_source():
    with pytest.raises(ValueError, match="bill_source"):
        await run_single_bill_full(**{**_SINGLE_BILL_KWARGS, "bill_source": ""}, artifact_types=["bill_summary"])


@pytest.mark.asyncio
async def test_single_bill_rejects_empty_artifact_types_list():
    """An explicit empty list is still rejected -- only None means 'all'."""
    with pytest.raises(ValueError, match="artifact_types"):
        await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=[])


@pytest.mark.asyncio
async def test_single_bill_rejects_unrecognized_artifact_type():
    with pytest.raises(ValueError, match="Unrecognized"):
        await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=["not_a_real_type"])


@pytest.mark.asyncio
async def test_single_bill_none_artifact_types_defaults_to_all_8():
    """The one real default in this module -- omitting artifact_types (None)
    means 'run everything', which is this function's whole reason to
    exist."""
    with _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ):
        result = await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=None, dry_run=True)

    assert set(result["artifacts_generated"]) == ALL_ARTIFACT_TYPES


@pytest.mark.asyncio
async def test_single_bill_never_lists_candidates():
    """The defining difference from run_legbot_pipeline: no
    jurisdiction/session-wide listing call at all -- the caller already
    knows exactly which bill they want."""
    with patch(
        "ddp_sync.pipelines.session_pipeline_runner.list_current_session_bill_candidates",
        new=AsyncMock(),
    ) as mock_lister, _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ):
        await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=["bill_summary"])

    mock_lister.assert_not_awaited()


@pytest.mark.asyncio
async def test_single_bill_dry_run_dispatches_nothing():
    with _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        result = await run_single_bill_full(
            **_SINGLE_BILL_KWARGS, artifact_types=["bill_summary"], dry_run=True
        )

    mock_artifact.assert_not_awaited()
    assert result["artifacts_generated"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_single_bill_already_present_artifact_is_skipped_not_regenerated():
    """This is not a force-regenerate mode -- reuses _process_bill's own
    coverage-check skip logic unchanged."""
    with _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact:
        result = await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=["bill_summary"])

    mock_artifact.assert_not_awaited()
    assert result["artifacts_skipped_present"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_single_bill_includes_org_research_when_requested():
    with _patch_coverage(None), _patch_version(), _patch_org_status(
        {"has_rows": False, "row_count": 0}
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_organization_positions",
        new=AsyncMock(return_value=[{"org_name": "Sierra Club", "outcome": "written"}]),
    ) as mock_org:
        result = await run_single_bill_full(
            **{**_SINGLE_BILL_KWARGS, "include_org_research": True},
            artifact_types=["bill_summary"],
        )

    mock_org.assert_awaited_once()
    assert result["org_research_dispatched"] is True


@pytest.mark.asyncio
async def test_single_bill_includes_concept_statements_when_requested():
    with _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    ), _patch_concept_set(None), patch(
        "ddp_sync.pipelines.session_pipeline_runner.dispatch_and_store_concept_statements",
        new=AsyncMock(return_value={"id": 9}),
    ) as mock_dispatch:
        result = await run_single_bill_full(
            **{**_SINGLE_BILL_KWARGS, "include_concept_statements": True},
            artifact_types=["bill_summary"],
        )

    mock_dispatch.assert_awaited_once()
    assert result["concept_statements_dispatched"] is True


@pytest.mark.asyncio
async def test_single_bill_result_includes_run_id():
    with _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ):
        result = await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=["bill_summary"])

    assert result["run_id"]
    assert isinstance(result["run_id"], str)


@pytest.mark.asyncio
async def test_single_bill_threads_broker_override_to_coverage_check_and_dispatch():
    """The whole point of adding broker_api_base/token here -- a dev-tagged
    caller's coverage check and its dispatch must land on the same broker
    instance, not the shared default."""
    with patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(return_value=None),
    ) as mock_coverage, _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ) as mock_artifact:
        await run_single_bill_full(
            **_SINGLE_BILL_KWARGS,
            artifact_types=["bill_summary"],
            broker_api_base="http://dev-broker:8080",
            broker_api_token="dev-token",
        )

    assert mock_coverage.await_args.kwargs["broker_api_base"] == "http://dev-broker:8080"
    assert mock_coverage.await_args.kwargs["broker_api_token"] == "dev-token"
    assert mock_artifact.await_args.kwargs["broker_api_base"] == "http://dev-broker:8080"
    assert mock_artifact.await_args.kwargs["broker_api_token"] == "dev-token"


@pytest.mark.asyncio
async def test_single_bill_broker_override_defaults_to_none_preserving_batch_behavior():
    """run_legbot_pipeline's own existing caller (SYNC-9) never passes these
    -- confirm the default stays None, i.e. unchanged behavior, when a
    caller doesn't opt in."""
    import inspect
    sig = inspect.signature(run_legbot_pipeline)
    assert sig.parameters["broker_api_base"].default is None
    assert sig.parameters["broker_api_token"].default is None


# --- bounded concurrency (2026-08-18) ---------------------------------------
#
# ddp-agents' AGENTS-33/34 shipped a demand-based, memory-gated MLX-LM/
# MLX-VLM instance pool specifically so CAMS can scale up under real
# concurrent load -- but a live run against FL's 2026F session confirmed
# run_legbot_pipeline drove exactly one _process_bill call at a time no
# matter how many bills or how much spare memory existed, so that pool could
# never actually be exercised by this real caller. These tests use a
# tracking coverage-check stub (the first await inside _process_bill) rather
# than trying to patch _process_bill itself, since it's a closure-captured
# call inside run_legbot_pipeline's own local _process_bill_bounded helper.

def _make_candidates(n: int) -> list[dict]:
    return [
        dict(_CANDIDATE, gov_id=f"HB {i}", bill_openstates_id=f"id-{i}")
        for i in range(n)
    ]


def _patch_settings(concurrency: int):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_settings",
        return_value=SimpleNamespace(
            session_pipeline_concurrency=concurrency,
            # SYNC-209: the light phase (the coverage check these tests count) stands in the check line, so its size is the
            # cap these tests measure; the LegBot slot itself is covered by test_sync_209_coverage_check_before_the_legbot_slot.py
            session_pipeline_check_concurrency=concurrency,
            # OPEN-275: these concurrency tests don't exercise the freshness check at all --
            # keep it off so _process_bill_inner takes its pre-existing path unchanged.
            replica_freshness_check_enabled=False,
        ),
    )


@pytest.mark.asyncio
async def test_bills_are_processed_with_real_concurrency_not_strictly_one_at_a_time():
    candidates = _make_candidates(4)
    in_flight = {"count": 0}
    max_seen = {"value": 0}

    async def _tracking_coverage(*, jurisdiction, session_code, gov_id, broker_api_base=None, broker_api_token=None):
        in_flight["count"] += 1
        max_seen["value"] = max(max_seen["value"], in_flight["count"])
        await asyncio.sleep(0.05)
        in_flight["count"] -= 1
        return None

    with _patch_lister(candidates), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(side_effect=_tracking_coverage),
    ), _patch_version(), _patch_settings(4):
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert max_seen["value"] > 1


@pytest.mark.asyncio
async def test_concurrency_is_capped_at_session_pipeline_concurrency():
    """6 candidates against a cap of 2 must never let more than 2
    _process_bill calls have their own coverage check in flight at once --
    proving the semaphore is a real cap, not just decoration."""
    candidates = _make_candidates(6)
    in_flight = {"count": 0}
    max_seen = {"value": 0}

    async def _tracking_coverage(*, jurisdiction, session_code, gov_id, broker_api_base=None, broker_api_token=None):
        in_flight["count"] += 1
        max_seen["value"] = max(max_seen["value"], in_flight["count"])
        await asyncio.sleep(0.05)
        in_flight["count"] -= 1
        return None

    with _patch_lister(candidates), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(side_effect=_tracking_coverage),
    ), _patch_version(), _patch_settings(2):
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert max_seen["value"] == 2


@pytest.mark.asyncio
async def test_semaphore_acquire_and_release_log_real_concurrent_holder_count():
    """SYNC-79: session_pipeline_semaphore_acquired/_releasing must report the
    actual number of bills concurrently holding the semaphore at that instant
    -- the missing signal that made a real summed-duration-vs-wall-clock
    anomaly (a 2026-09-27 MI run) unexplainable from logs alone. Reuses
    test_concurrency_is_capped_at_session_pipeline_concurrency's own
    tracking-coverage-stub setup, replaying the logged events IN ORDER to
    check every acquire/release transition (not just min/max), and asserting
    the module counter itself is back to zero once the run completes --
    /pm-review's own concern that a leaked increment could go unnoticed by a
    range-only assertion."""
    candidates = _make_candidates(6)

    async def _bill_with_model_work(candidate, **kwargs):
        # SYNC-209: the holder count is about LegBot slots, which a bill takes only when it has model work: this fake bill
        # asks for one the way _process_bill_inner does right before a real dispatch.
        await kwargs["bill_slot"].hold()
        await asyncio.sleep(0.05)
        return {"gov_id": candidate["gov_id"], "bill_openstates_id": candidate["bill_openstates_id"]}

    with _patch_lister(candidates), patch(
        "ddp_sync.pipelines.session_pipeline_runner._process_bill", new=_bill_with_model_work,
    ), _patch_settings(2), patch(
        "ddp_sync.pipelines.session_pipeline_runner.logger"
    ) as mock_logger:
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    running = 0
    max_seen = 0
    acquired_count = 0
    released_count = 0
    for call in mock_logger.info.call_args_list:
        if not call.args:
            continue
        name = call.args[0]
        if name == "session_pipeline_semaphore_acquired":
            running += 1
            acquired_count += 1
        elif name == "session_pipeline_semaphore_releasing":
            running -= 1
            released_count += 1
        else:
            continue
        # Every event's own logged active_holders must match the replayed
        # running total exactly -- not just fall within some plausible
        # range -- and the cap of 2 must never be exceeded or go negative.
        assert call.kwargs["active_holders"] == running
        assert call.kwargs["configured_concurrency"] == 2
        assert 0 <= running <= 2
        max_seen = max(max_seen, running)

    assert acquired_count == 6
    assert released_count == 6
    assert max_seen == 2, "never observed real concurrency reach the configured cap"
    assert running == 0, "acquire/release events were unbalanced"
    assert session_pipeline_runner._session_pipeline_active_holders == 0


@pytest.mark.asyncio
async def test_a_bills_own_failure_still_decrements_the_holder_counter():
    """SYNC-79 regression coverage for the leak /pm-review flagged: if the
    increment+acquire-log had lived OUTSIDE the try/finally (as this fix's
    first draft had it), an exception raised between them would propagate
    through the semaphore's own real release (unaffected, pre-existing
    behavior) while leaving this counter incremented forever. concurrency=1
    keeps this deterministic -- a single bill, no interleaving to reason
    about."""
    candidates = _make_candidates(1)

    async def _boom(*, jurisdiction, session_code, gov_id, broker_api_base=None, broker_api_token=None):
        raise RuntimeError("boom")

    with _patch_lister(candidates), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(side_effect=_boom),
    ), _patch_version(), _patch_settings(1):
        with pytest.raises(RuntimeError, match="boom"):
            await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], False, limit=10, dry_run=True,
                include_concept_statements=False,
                retry_failed=False,
            )

    assert session_pipeline_runner._session_pipeline_active_holders == 0


@pytest.mark.asyncio
async def test_two_concurrent_jurisdiction_runs_share_one_global_concurrency_budget():
    """SYNC-72: the actual regression this ticket exists to fix. Before it,
    every run_legbot_pipeline call built its own LOCAL asyncio.Semaphore --
    two calls in flight at once (e.g. two jurisdictions' scheduled batch
    jobs overlapping, exactly what happened live with US Congress + MI on
    2026-09-20) each got their own independent budget, for a real combined
    total of cap*2 bills in flight rather than cap.

    Runs two run_legbot_pipeline calls concurrently (via asyncio.gather,
    not sequentially) against a shared in-flight counter, with the
    concurrency cap set to 2. Before this fix, this would observe up to 4
    bills in flight at once (2 per call); after it, never more than 2
    across BOTH calls combined -- proving the semaphore is genuinely
    process-wide, not just re-verifying the single-call cap
    test_concurrency_is_capped_at_session_pipeline_concurrency already
    covers.
    """
    candidates = _make_candidates(6)
    in_flight = {"count": 0}
    max_seen = {"value": 0}

    async def _tracking_coverage(*, jurisdiction, session_code, gov_id, broker_api_base=None, broker_api_token=None):
        in_flight["count"] += 1
        max_seen["value"] = max(max_seen["value"], in_flight["count"])
        await asyncio.sleep(0.05)
        in_flight["count"] -= 1
        return None

    with _patch_lister(candidates), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(side_effect=_tracking_coverage),
    ), _patch_version(), _patch_settings(2):
        await asyncio.gather(
            run_legbot_pipeline(
                "us", "119", ["bill_summary"], False, limit=10, dry_run=True,
                include_concept_statements=False,
                retry_failed=False,
            ),
            run_legbot_pipeline(
                "mi", "2025-2026", ["bill_summary"], False, limit=10, dry_run=True,
                include_concept_statements=False,
                retry_failed=False,
            ),
        )

    assert max_seen["value"] == 2


@pytest.mark.asyncio
async def test_results_preserve_candidate_order_even_when_completion_order_differs():
    """asyncio.gather preserves input order regardless of completion order --
    give the FIRST candidate the LONGEST delay and the LAST candidate no
    delay at all, so a bug that returned results in completion order instead
    of candidate order would show up as a reversed list here."""
    candidates = _make_candidates(4)
    delays = {"HB 0": 0.09, "HB 1": 0.06, "HB 2": 0.03, "HB 3": 0.0}

    async def _staggered_coverage(*, jurisdiction, session_code, gov_id, broker_api_base=None, broker_api_token=None):
        await asyncio.sleep(delays[gov_id])
        return None

    with _patch_lister(candidates), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(side_effect=_staggered_coverage),
    ), _patch_version(), _patch_settings(4):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert [r["gov_id"] for r in result["results"]] == ["HB 0", "HB 1", "HB 2", "HB 3"]


@pytest.mark.asyncio
async def test_concurrency_of_one_is_effectively_sequential():
    """A cap of 1 is the pre-2026-08-18 behavior this change replaced --
    confirm it still works (falls back to strictly sequential) rather than
    the semaphore silently becoming a no-op at the boundary value."""
    candidates = _make_candidates(3)
    in_flight = {"count": 0}
    max_seen = {"value": 0}

    async def _tracking_coverage(*, jurisdiction, session_code, gov_id, broker_api_base=None, broker_api_token=None):
        in_flight["count"] += 1
        max_seen["value"] = max(max_seen["value"], in_flight["count"])
        await asyncio.sleep(0.01)
        in_flight["count"] -= 1
        return None

    with _patch_lister(candidates), patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts",
        new=AsyncMock(side_effect=_tracking_coverage),
    ), _patch_version(), _patch_settings(1):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], False, limit=10, dry_run=True,
            include_concept_statements=False,
            retry_failed=False,
        )

    assert max_seen["value"] == 1
    assert len(result["results"]) == 3


def test_session_pipeline_concurrency_defaults_to_one_not_four():
    """AGENTS-37 (2026-08-18): the first real dispatch under this setting's
    original default of 4 found LEGBOT_MLX_MAX_INSTANCES configured at 3
    (oversubscribing the pool from the first request) AND real concurrent
    MLX-LM throughput on that hardware degrading 20-50x under 3-way
    contention rather than parallelizing -- confirmed via dev ddp-broker-py
    itself landing zero new BillArtifact rows from that run. The safe
    out-of-the-box default is 1 (genuinely sequential, the pre-2026-08-18
    behavior) until real concurrent MLX-LM throughput is actually
    benchmarked and shown safe -- operators can still opt into a higher
    value via SESSION_PIPELINE_CONCURRENCY once that validation happens.
    """
    assert SyncSettings().session_pipeline_concurrency == 1


# --- SYNC-37: organisation research runs alongside the artifact set ------

def _patch_org_dispatch(side_effect=None, return_value=None):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner"
        ".generate_and_store_bill_organization_positions",
        new=AsyncMock(side_effect=side_effect, return_value=return_value),
    )


def _patch_artifact(side_effect=None, return_value=None):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(
            side_effect=side_effect,
            return_value=return_value if return_value is not None
            else {"id": 1, "status": "complete"},
        ),
    )


class TestConcurrentOrgResearch:
    """Organisation research used to sit between a bill's artifacts and its
    concept statements, blocking both.

    Traced live on the WA 2025-2026 run of 2026-08-27: eight artifacts five
    seconds apart, every one a warm cache hit, then ~45 seconds of nothing
    while the bill waited on a network call, then concept_statements paying a
    full re-read because the idle MLX worker had -- correctly -- been given to
    another bill. Six of seven full-artifact bills paid 2-3 prefills.
    """

    @pytest.mark.asyncio
    async def test_org_research_starts_before_the_artifact_loop_finishes(self):
        """The point of the ticket.

        A test that merely observed both finishing would pass on the old
        sequential code too, so the artifact dispatch below refuses to return
        until org research has demonstrably begun. On the old code this can
        never happen, and wait_for turns that into a failure rather than a
        hung suite.
        """
        org_started = asyncio.Event()

        async def _org(**kwargs):
            org_started.set()
            return None

        async def _artifact(**kwargs):
            await asyncio.wait_for(org_started.wait(), timeout=2)
            return {"id": 1, "status": "complete"}

        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_artifact(side_effect=_artifact), \
             _patch_org_status({"has_rows": False, "row_count": 0}), \
             _patch_org_dispatch(side_effect=_org):
            result = await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], True, limit=10,
                include_concept_statements=False,
                retry_failed=False,
            )

        bill_result = result["results"][0]
        assert bill_result["artifacts_generated"] == ["bill_summary"]
        assert bill_result["org_research_dispatched"] is True

    @pytest.mark.asyncio
    async def test_the_result_dict_keeps_its_shape_on_every_org_outcome(self):
        """AC3. Those three fields are assembled by a task now instead of
        inline, and downstream readers get them by name."""
        # Every branch _run_org_research can return through, not only the
        # common ones -- /pm-review's point being that a task assembling
        # these fields is only equivalent to inline assignment if *all* of
        # them still come out the same.
        cases = [
            ("already_researched",
             {"has_rows": True, "row_count": 3}, None, None, False,
             {"org_research_dispatched": False,
              "org_research_skipped_reason": "already_researched",
              "org_research_duration_seconds": None}),
            ("dispatched",
             {"has_rows": False, "row_count": 0}, None, None, False,
             {"org_research_dispatched": True, "org_research_skipped_reason": None}),
            ("dispatch_failed",
             {"has_rows": False, "row_count": 0}, RuntimeError("upstream exploded"),
             None, False,
             {"org_research_dispatched": False}),
            ("status_check_failed",
             BrokerClientError("broker down"), None, None, False,
             {"org_research_dispatched": False,
              "org_research_duration_seconds": None}),
            ("no_current_version_resolved",
             {"has_rows": False, "row_count": 0}, None, None, True,
             {"org_research_dispatched": False,
              "org_research_skipped_reason": "no_current_version_resolved",
              "org_research_duration_seconds": None}),
        ]
        for label, org_status, org_exc, _unused, no_version, expected in cases:
            status_patch = (
                patch("ddp_sync.pipelines.session_pipeline_runner"
                      ".get_bill_organization_positions_status",
                      new=AsyncMock(side_effect=org_status))
                if isinstance(org_status, Exception) else _patch_org_status(org_status)
            )
            with _patch_lister([_CANDIDATE]), _patch_coverage(None), \
                 _patch_version(None if no_version else _VERSION_IDENTITY), \
                 _patch_artifact(), status_patch, \
                 _patch_org_dispatch(side_effect=org_exc):
                result = await run_legbot_pipeline(
                    "fl", "2026F", ["bill_summary"], True, limit=10,
                    include_concept_statements=False,
                    retry_failed=False,
                )

            bill_result = result["results"][0]
            for key, value in expected.items():
                assert bill_result[key] == value, f"{key} in the {label} case"
            if label == "dispatch_failed":
                assert "upstream exploded" in bill_result["org_research_skipped_reason"]
            if label == "status_check_failed":
                assert "broker down" in bill_result["org_research_skipped_reason"]
            # A bill is never killed by its own organisation research.
            assert bill_result["error"] is None, f"error set in the {label} case"

    @pytest.mark.asyncio
    async def test_dry_run_reports_dispatched_without_dispatching(self):
        """The dry_run branch returns before touching anything real, and it
        is the one branch that reports dispatched=True having done nothing."""
        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_org_status({"has_rows": False, "row_count": 0}), \
             _patch_org_dispatch() as mock_org:
            result = await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], True, limit=10,
                include_concept_statements=False, retry_failed=False, dry_run=True,
            )

        mock_org.assert_not_awaited()
        bill_result = result["results"][0]
        assert bill_result["org_research_dispatched"] is True
        assert bill_result["org_research_skipped_reason"] is None
        assert bill_result["org_research_duration_seconds"] is None

    @pytest.mark.asyncio
    async def test_the_org_task_is_awaited_even_when_the_rest_of_the_bill_raises(self):
        """AC2, and the real hazard in making this a task.

        A task nobody awaits becomes an "exception was never retrieved"
        warning at collection time and a silently discarded result. Here the
        concept-statement step raises something its own handler does not
        catch, so the exception leaves _process_bill entirely -- and the org
        task still has to be cleaned up on the way out.
        """
        observed = []
        org_in_flight = asyncio.Event()

        async def _org(**kwargs):
            org_in_flight.set()
            try:
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                observed.append("cancelled")
                raise

        async def _artifact(**kwargs):
            # Makes the interleaving deterministic: the org task is genuinely
            # in flight, not merely created, by the time the bill blows up.
            await asyncio.wait_for(org_in_flight.wait(), timeout=2)
            return {"id": 1, "status": "complete"}

        before = asyncio.all_tasks()
        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_artifact(side_effect=_artifact), \
             _patch_org_status({"has_rows": False, "row_count": 0}), \
             _patch_org_dispatch(side_effect=_org), \
             _patch_concept_set(side_effect=RuntimeError("not a BrokerClientError")):
            with pytest.raises(RuntimeError, match="not a BrokerClientError"):
                await run_legbot_pipeline(
                    "fl", "2026F", ["bill_summary"], True, limit=10,
                    include_concept_statements=True,
                    retry_failed=False,
                )

        assert observed == ["cancelled"], "the org task outlived its bill"
        assert not (asyncio.all_tasks() - before), "a task was left running"

    @pytest.mark.asyncio
    async def test_cancelling_the_run_mid_bill_does_not_orphan_the_org_task(self):
        """AC2's other half. A run has been stopped mid-bill for real, twice,
        under memory pressure."""
        observed = []
        artifact_running = asyncio.Event()

        async def _org(**kwargs):
            try:
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                observed.append("cancelled")
                raise

        async def _artifact(**kwargs):
            artifact_running.set()
            await asyncio.sleep(30)
            return {"id": 1, "status": "complete"}

        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_artifact(side_effect=_artifact), \
             _patch_org_status({"has_rows": False, "row_count": 0}), \
             _patch_org_dispatch(side_effect=_org):
            run = asyncio.create_task(run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], True, limit=10,
                include_concept_statements=False,
                retry_failed=False,
            ))
            await asyncio.wait_for(artifact_running.wait(), timeout=2)
            run.cancel()
            with pytest.raises(asyncio.CancelledError):
                await run

        assert observed == ["cancelled"], "the org task survived the cancelled run"

    @pytest.mark.asyncio
    async def test_an_already_failed_org_task_still_has_its_exception_retrieved(self):
        """The case /pm-review caught, and the subtlest one here.

        `_run_org_research` catches BrokerClientError around its status
        lookup and broad Exception around the dispatch -- but an unexpected
        error from the status lookup itself (a transport error, a timeout,
        a malformed response) escapes. That was true of the old inline code
        too and still fails the bill the same way; what is new is that the
        failure now lands in a *task*.

        A task that has already finished with an exception is `done()`. A
        cleanup that only touches pending tasks skips it, nobody ever
        retrieves the exception, and asyncio reports "Task exception was
        never retrieved" at collection time with the result thrown away.
        """
        org_failed = asyncio.Event()

        async def _status(**kwargs):
            org_failed.set()
            raise TimeoutError("status lookup timed out")

        async def _artifact(**kwargs):
            # Guarantees the org task is already done-with-exception by the
            # time the bill's own failure happens.
            await asyncio.wait_for(org_failed.wait(), timeout=2)
            return {"id": 1, "status": "complete"}

        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_artifact(side_effect=_artifact), patch(
                 "ddp_sync.pipelines.session_pipeline_runner"
                 ".get_bill_organization_positions_status",
                 new=AsyncMock(side_effect=_status),
             ), _patch_concept_set(
                 side_effect=RuntimeError("the bill's own failure")
             ), patch(
                 "ddp_sync.pipelines.session_pipeline_runner.logger.warning"
             ) as mock_warning:
            # The bill's own failure is what propagates. The org task's
            # exception must not displace it.
            with pytest.raises(RuntimeError, match="the bill's own failure"):
                await run_legbot_pipeline(
                    "fl", "2026F", ["bill_summary"], True, limit=10,
                    include_concept_statements=True,
                    retry_failed=False,
                )

        # ...and it must not vanish either. Retrieving the exception is what
        # this log line proves happened: it is emitted from the same `await`
        # that consumes the task, so it cannot be present unless the already-
        # done task was actually awaited.
        events = [c.args[0] for c in mock_warning.call_args_list if c.args]
        assert "session_pipeline_org_research_task_failed" in events, (
            f"the org task's exception was never retrieved; warnings: {events}"
        )

    @pytest.mark.asyncio
    async def test_nothing_is_started_when_org_research_is_not_requested(self):
        """include_org_research=False must not create a task to clean up."""
        status = AsyncMock()
        org = AsyncMock()
        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_artifact(), patch(
                 "ddp_sync.pipelines.session_pipeline_runner"
                 ".get_bill_organization_positions_status", new=status,
             ), patch(
                 "ddp_sync.pipelines.session_pipeline_runner"
                 ".generate_and_store_bill_organization_positions", new=org,
             ):
            result = await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], False, limit=10,
                include_concept_statements=False,
                retry_failed=False,
            )

        status.assert_not_awaited()
        org.assert_not_awaited()
        assert result["results"][0]["org_research_dispatched"] is False


# --- SYNC-38: dispatch order is the pipeline's, not the caller's ---------

class TestCanonicalDispatchOrder:
    """Before this, ALL_ARTIFACT_TYPES was a frozenset and _process_bill
    dispatched in whatever order the caller's artifact_types list happened to
    use. That decided which artifact ran last, and therefore which bill's KV
    cache survived -- measured on VA 2026S1: concept_statements warm 3 times
    out of 20, against 90-100% for every type that ran before bill_changelog.
    """

    @staticmethod
    def _order_from(mock_artifact, mock_changelog):
        calls = [c.kwargs.get("artifact_type") for c in mock_artifact.await_args_list]
        # the changelog dispatches through its own function, so it carries no
        # artifact_type kwarg -- its position is what matters, and it is last
        # by construction if it was awaited at all.
        return calls, mock_changelog.await_count

    @pytest.mark.asyncio
    async def test_same_order_regardless_of_how_the_caller_sorts(self):
        """The point of the ticket."""
        seen = []
        for types in (
            ["bill_summary", "bill_changelog", "bill_topics", "bill_pros_cons"],
            ["bill_changelog", "bill_pros_cons", "bill_topics", "bill_summary"],
            ["bill_topics", "bill_summary", "bill_pros_cons", "bill_changelog"],
        ):
            with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
                 _patch_artifact(), _patch_org_status({"has_rows": True, "row_count": 1}), \
                 patch("ddp_sync.pipelines.session_pipeline_runner"
                       ".generate_and_store_bill_changelog",
                       new=AsyncMock(return_value={"id": 1, "status": "complete"})):
                from ddp_sync.pipelines import session_pipeline_runner as spr
                with patch.object(spr, "generate_and_store_bill_artifact",
                                  new=AsyncMock(return_value={"id": 1, "status": "complete"})) as ma:
                    await run_legbot_pipeline(
                        "fl", "2026F", types, True, limit=10,
                        include_concept_statements=False,
                        retry_failed=False,
                    )
                    seen.append([c.kwargs.get("artifact_type") for c in ma.await_args_list])

        assert seen[0] == seen[1] == seen[2], f"order followed the caller: {seen}"
        assert seen[0] == ["bill_summary", "bill_pros_cons", "bill_topics"], seen[0]

    @pytest.mark.asyncio
    async def test_changelog_is_dispatched_after_concept_statements(self):
        """The actual cache fix.

        bill_changelog builds a two-input prompt and so takes its own cache
        key. Running it before concept statements evicts the bill's cache and
        makes them pay a full prefill -- which is what the run measured.
        """
        order = []
        async def _changelog(**kw):
            order.append("changelog"); return {"id": 1, "status": "complete"}
        async def _concepts(**kw):
            order.append("concepts"); return {"id": 1}

        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_artifact(), _patch_org_status({"has_rows": True, "row_count": 1}), \
             _patch_concept_set(None), \
             patch("ddp_sync.pipelines.session_pipeline_runner"
                   ".generate_and_store_bill_changelog", new=AsyncMock(side_effect=_changelog)), \
             patch("ddp_sync.pipelines.session_pipeline_runner"
                   ".dispatch_and_store_concept_statements", new=AsyncMock(side_effect=_concepts)):
            await run_legbot_pipeline(
                "fl", "2026F", ["bill_changelog", "bill_summary"], True, limit=10,
                include_concept_statements=True,
                retry_failed=False,
            )

        assert order == ["concepts", "changelog"], (
            f"changelog must run after concept statements, got {order}"
        )

    def test_the_order_and_the_validation_set_cannot_drift(self):
        """A type recognised but never ordered would silently never dispatch,
        and .index() would raise on a type ordered but not recognised."""
        from ddp_sync.pipelines.session_pipeline_runner import (
            ALL_ARTIFACT_TYPES, ARTIFACT_DISPATCH_ORDER,
        )
        assert set(ARTIFACT_DISPATCH_ORDER) == ALL_ARTIFACT_TYPES
        assert len(ARTIFACT_DISPATCH_ORDER) == len(ALL_ARTIFACT_TYPES), "duplicate entry"
        assert ARTIFACT_DISPATCH_ORDER[-1] == "bill_changelog"

    @pytest.mark.asyncio
    async def test_a_caller_omitting_changelog_still_works(self):
        """own_cache_key is empty then -- phase 2 must simply do nothing."""
        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_artifact(), _patch_org_status({"has_rows": True, "row_count": 1}):
            result = await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary", "bill_topics"], True, limit=10,
                include_concept_statements=False,
                retry_failed=False,
            )
        assert result["results"][0]["artifacts_generated"] == ["bill_summary", "bill_topics"]

    @pytest.mark.asyncio
    async def test_a_contained_concept_failure_still_dispatches_changelog(self):
        """The failure-isolation question /pm-review raised.

        Moving changelog after the concept block couples the two. For every
        failure that block actually contains, phase 2 must still run. (The one
        escaping case ends the whole run -- see the comment on phase 2 for why
        that one does not get a try/finally.)
        """
        async def _run(concept_ctx, dispatch_ctx):
            ran = []
            async def _changelog(**kw):
                ran.append("changelog"); return {"id": 1, "status": "complete"}
            with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
                 _patch_artifact(), _patch_org_status({"has_rows": True, "row_count": 1}), \
                 concept_ctx, dispatch_ctx, \
                 patch("ddp_sync.pipelines.session_pipeline_runner"
                       ".generate_and_store_bill_changelog",
                       new=AsyncMock(side_effect=_changelog)):
                result = await run_legbot_pipeline(
                    "fl", "2026F", ["bill_changelog", "bill_summary"], True, limit=10,
                    include_concept_statements=True,
                    retry_failed=False,
                )
            return ran, result["results"][0]

        # (a) the status check fails with the error the block catches
        ran, bill = await _run(
            _patch_concept_set(side_effect=BrokerClientError("broker down")),
            patch("ddp_sync.pipelines.session_pipeline_runner"
                  ".dispatch_and_store_concept_statements", new=AsyncMock()),
        )
        assert ran == ["changelog"], "status_check_failed skipped changelog"
        assert "status_check_failed" in bill["concept_statements_skipped_reason"]

        # (b) the dispatch itself raises -- caught by the block's broad except
        ran, bill = await _run(
            _patch_concept_set(None),
            patch("ddp_sync.pipelines.session_pipeline_runner"
                  ".dispatch_and_store_concept_statements",
                  new=AsyncMock(side_effect=RuntimeError("dispatch blew up"))),
        )
        assert ran == ["changelog"], "a failed concept dispatch skipped changelog"
        assert "dispatch_failed" in bill["concept_statements_skipped_reason"]

    @pytest.mark.asyncio
    async def test_the_full_interleaving_in_one_assertion(self):
        """The phase contract, end to end, in the order a reader cares about."""
        order = []
        async def _artifact(**kw):
            order.append(kw["artifact_type"]); return {"id": 1, "status": "complete"}
        async def _changelog(**kw):
            order.append("bill_changelog"); return {"id": 1, "status": "complete"}
        async def _concepts(**kw):
            order.append("concept_statements"); return {"id": 1}

        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_org_status({"has_rows": True, "row_count": 1}), _patch_concept_set(None), \
             patch("ddp_sync.pipelines.session_pipeline_runner"
                   ".generate_and_store_bill_artifact", new=AsyncMock(side_effect=_artifact)), \
             patch("ddp_sync.pipelines.session_pipeline_runner"
                   ".generate_and_store_bill_changelog", new=AsyncMock(side_effect=_changelog)), \
             patch("ddp_sync.pipelines.session_pipeline_runner"
                   ".dispatch_and_store_concept_statements", new=AsyncMock(side_effect=_concepts)):
            await run_legbot_pipeline(
                # deliberately worst-case caller order: changelog first
                "fl", "2026F",
                ["bill_changelog", "bill_topics", "bill_summary", "bill_impact_analysis"],
                True, limit=10, include_concept_statements=True, retry_failed=False,
            )

        assert order == [
            "bill_summary", "bill_impact_analysis", "bill_topics",   # phase 1
            "concept_statements",                                     # between
            "bill_changelog",                                         # phase 2
        ], order

    @pytest.mark.asyncio
    async def test_dry_run_and_missing_version_behave_as_before(self):
        """continue -> return inside the closure: each invocation is one loop
        iteration, so both early-exit branches must record what they always
        did and move on to the next type."""
        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), \
             _patch_artifact(), _patch_org_status({"has_rows": True, "row_count": 1}):
            dry = await run_legbot_pipeline(
                "fl", "2026F", ["bill_changelog", "bill_summary", "bill_topics"], True,
                limit=10, include_concept_statements=False, retry_failed=False, dry_run=True,
            )
        assert dry["results"][0]["artifacts_generated"] == [
            "bill_summary", "bill_topics", "bill_changelog"
        ], "dry_run must still record every type, in canonical order"

        with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(None), \
             _patch_artifact(), _patch_org_status({"has_rows": True, "row_count": 1}):
            noversion = await run_legbot_pipeline(
                "fl", "2026F", ["bill_changelog", "bill_summary"], True,
                limit=10, include_concept_statements=False, retry_failed=False,
            )
        r = noversion["results"][0]
        assert r["artifacts_generated"] == []
        assert sorted(r["artifacts_failed"]) == ["bill_changelog", "bill_summary"]


# ---------------------------------------------------------------------------
# SYNC-42: retry_failed
#
# Before this flag, a BillArtifact recorded `failed` was skipped by every
# later run forever, with no way to override it -- so a failure caused by a
# bug, an outage or a prompt change since fixed could only be cleared by
# deleting rows in the broker by hand. Found when a dry run intended to
# verify the AGENTS-79 prompt fix reported gen=0 on all five bills, because
# the four artifacts it meant to re-test were exactly the failed ones.
#
# The hard constraint is that `complete` is never dispatched at any value of
# the flag. test_retry_failed_never_dispatches_complete is the test that
# guards it.
# ---------------------------------------------------------------------------

_MIXED_COVERAGE = {
    "bill_version_id": 2,
    "artifacts": {
        "bill_summary": {"status": "complete"},
        "bill_pros_cons": {"status": "failed"},
        "bill_topics": {"status": "failed"},
    },
}


@pytest.mark.asyncio
async def test_retry_failed_true_dispatches_the_failed_rows():
    """AC3: a failed artifact is dispatched and reported under
    artifacts_generated, not artifacts_skipped_failed_previously."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "failed"}}}
    ), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=True,
        )

    mock_artifact.assert_awaited_once()
    bill_result = result["results"][0]
    assert bill_result["artifacts_generated"] == ["bill_summary"]
    assert bill_result["artifacts_skipped_failed_previously"] == []
    assert bill_result["artifacts_skipped_present"] == []


@pytest.mark.asyncio
async def test_retry_failed_never_dispatches_complete():
    """AC4, the hard constraint. A bill carrying both complete and failed
    artifacts: retry_failed reaches the failed ones and must not touch the
    complete one, whose content may be approved and live on the public site.
    """
    dispatched = []

    async def _record(**kwargs):
        dispatched.append(kwargs["artifact_type"])
        return {"id": 1, "status": "complete"}

    with _patch_lister([_CANDIDATE]), _patch_coverage(_MIXED_COVERAGE), \
         _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(side_effect=_record),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary", "bill_pros_cons", "bill_topics"],
            True, limit=10,
            include_concept_statements=False,
            retry_failed=True,
        )

    assert "bill_summary" not in dispatched, "a complete artifact was re-dispatched"
    assert sorted(dispatched) == ["bill_pros_cons", "bill_topics"]
    bill_result = result["results"][0]
    assert bill_result["artifacts_skipped_present"] == ["bill_summary"]
    assert sorted(bill_result["artifacts_generated"]) == ["bill_pros_cons", "bill_topics"]


@pytest.mark.asyncio
async def test_retry_failed_false_leaves_the_skip_buckets_exactly_as_before():
    """AC2. Same mixed bill, flag off: the failed rows go back to their own
    bucket and nothing is dispatched at all. Read together with the test
    above, this is the byte-identical-when-false assertion -- and the rest of
    this file is the broader evidence, since every pre-existing test in it
    passes unchanged with retry_failed=False."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(_MIXED_COVERAGE), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary", "bill_pros_cons", "bill_topics"],
            True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_artifact.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["artifacts_skipped_present"] == ["bill_summary"]
    assert sorted(bill_result["artifacts_skipped_failed_previously"]) == [
        "bill_pros_cons", "bill_topics",
    ]
    assert bill_result["artifacts_generated"] == []


@pytest.mark.asyncio
async def test_dry_run_with_retry_failed_previews_exactly_what_would_dispatch():
    """AC5. The preview an operator runs first has to agree with the real
    run, or it is worse than no preview. Asserts the dry_run listing against
    the same mixed bill the real run above dispatches from."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(_MIXED_COVERAGE), \
         _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary", "bill_pros_cons", "bill_topics"],
            True, limit=10,
            include_concept_statements=False, retry_failed=True, dry_run=True,
        )

    mock_artifact.assert_not_awaited()
    bill_result = result["results"][0]
    # Exactly the set test_retry_failed_never_dispatches_complete really
    # dispatches -- same coverage fixture, same requested types.
    assert sorted(bill_result["artifacts_generated"]) == ["bill_pros_cons", "bill_topics"]
    assert bill_result["artifacts_skipped_present"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_retry_failed_does_not_reach_pending_or_processing():
    """The scope decision, pinned so it is a choice rather than an accident.
    pending/processing are stuck the same way failed was, but `failed` is
    terminal while a pending row may be genuinely in flight right now --
    retrying those needs an age threshold and a way to tell stuck from
    running, which is a different design and its own ticket."""
    coverage = {
        "bill_version_id": 2,
        "artifacts": {
            "bill_summary": {"status": "pending"},
            "bill_pros_cons": {"status": "processing"},
        },
    }
    with _patch_lister([_CANDIDATE]), _patch_coverage(coverage), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary", "bill_pros_cons"], True, limit=10,
            include_concept_statements=False,
            retry_failed=True,
        )

    mock_artifact.assert_not_awaited()
    bill_result = result["results"][0]
    assert sorted(bill_result["artifacts_skipped_present"]) == [
        "bill_pros_cons", "bill_summary",
    ]
    assert bill_result["artifacts_generated"] == []


# --- SYNC-45: bill_changelog coverage is per-transition, not per-bill --------


def _patch_all_versions(result=None, side_effect=None):
    return patch(
        "ddp_sync.pipelines.session_pipeline_runner."
        "get_bill_artifact_coverage_all_versions",
        new=AsyncMock(return_value=result, side_effect=side_effect),
    )


def _versions(*specs):
    """Build a BROKER-130 all-versions response. Each spec is (note, has_changelog),
    oldest-first, matching ddp-broker-py's own stage-aware ordering."""
    return {
        "versions": [
            {
                "bill_version_id": i + 1,
                "version_note": note,
                "artifacts": (
                    {"bill_changelog": {"status": "complete", "compare_version_id": i}}
                    if has
                    else {}
                ),
            }
            for i, (note, has) in enumerate(specs)
        ],
        "unclassified_versions": [],
    }


# The FL 2026E shape this ticket exists for: three versions, and only the newest
# transition (e1 -> er, a typesetting pass) ever got a changelog.
_FL_PARTIAL = _versions(("S 7026 Filed", False), ("S 7026 e1", False), ("S 7026 er", True))
_FL_COVERED = _versions(("S 7026 Filed", False), ("S 7026 e1", True), ("S 7026 er", True))


@pytest.mark.asyncio
async def test_changelog_on_latest_version_no_longer_hides_missing_transitions():
    """The bug. Six FL 2026E bills have a bill_changelog on their newest version
    and none on the substantive Filed -> e1 transition. get_bill_artifacts reports
    the latest version only, so the gate marked the type covered and never called
    generate_and_store_bill_changelog -- whose own per-transition filter (SYNC-44
    AC2) lives inside the function the gate had decided to skip."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(_FL_PARTIAL), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={"status": "complete"}),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_awaited_once()
    bill_result = result["results"][0]
    assert bill_result["artifacts_skipped_present"] == []


@pytest.mark.asyncio
async def test_every_transition_covered_is_still_not_dispatched():
    """AC2: no regression to the churn SYNC-44 fixed. The oldest version can never
    hold a changelog, so coverage means every version AFTER it has one."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(_FL_COVERED), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_not_awaited()
    assert result["results"][0]["artifacts_skipped_present"] == ["bill_changelog"]


@pytest.mark.asyncio
async def test_no_extra_read_when_the_latest_version_has_no_changelog():
    """The escalation is targeted: a bill that the cheap single-version check
    already routes to dispatch must not pay for the all-versions read at all."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {}}
    ), _patch_all_versions(_FL_PARTIAL) as mock_all, _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={"status": "complete"}),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_awaited_once()
    mock_all.assert_not_awaited()


@pytest.mark.asyncio
async def test_only_bill_changelog_escalates():
    """Every other artifact type is genuinely per-bill, so a present row means
    done and must not trigger the extra read."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    ), _patch_all_versions(_FL_PARTIAL) as mock_all, patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(),
    ) as mock_artifact, _patch_org_status({"has_rows": True, "row_count": 3}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_all.assert_not_awaited()
    mock_artifact.assert_not_awaited()
    assert result["results"][0]["artifacts_skipped_present"] == ["bill_summary"]


@pytest.mark.asyncio
async def test_a_broker_that_predates_broker_130_does_not_redispatch_everything():
    """get_bill_artifact_coverage_all_versions raises BrokerClientError when the
    broker silently ignores ?versions=all (its own documented contract). Treating
    "cannot tell" as "not covered" would re-offer every bill in the session on
    every run, which is worse than the bug being fixed -- so it degrades to
    today's behaviour instead. The prod broker's BROKER-130 status is unconfirmed,
    which is exactly why this path matters."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(side_effect=BrokerClientError("no versions key")), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_not_awaited()
    assert result["results"][0]["artifacts_skipped_present"] == ["bill_changelog"]


@pytest.mark.asyncio
async def test_a_single_version_bill_is_not_dispatched():
    """One version means no transition exists, so there is nothing a changelog
    could describe -- and the eleven single-version FL 2026E bills must stay
    untouched (this ticket's AC4)."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(_versions(("S 7026 Filed", False))), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_failed_changelog_row_still_belongs_to_retry_failed():
    """SYNC-42 owns `failed`; this change must not reach into it. A failed row
    takes the retry_failed branch before the escalation is considered, so no
    extra read happens and the existing skip bucket is unchanged."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "failed"}}}
    ), _patch_all_versions(_FL_PARTIAL) as mock_all, patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_all.assert_not_awaited()
    mock_changelog.assert_not_awaited()
    bill_result = result["results"][0]
    assert bill_result["artifacts_skipped_failed_previously"] == ["bill_changelog"]


@pytest.mark.asyncio
async def test_unclassified_versions_do_not_count_toward_coverage():
    """`unclassified_versions` are versions ddp-broker-py's classifier cannot
    place in the lineage. They are excluded from this check deliberately: an
    unplaceable version has no defined predecessor, so it cannot be the target of
    a transition, and counting it would make a partially-covered bill look done.
    The inner filter still consults them when skipping already-written work."""
    coverage = _FL_PARTIAL.copy()
    coverage["unclassified_versions"] = [
        {
            "bill_version_id": 99,
            "version_note": "???",
            "artifacts": {"bill_changelog": {"status": "complete"}},
        }
    ]
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(coverage), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={"status": "complete"}),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_awaited_once()


# --- SYNC-45 /pm-review round 1: the unclassified-position and status cases ---


def _with_unclassified(base, *notes_and_coverage):
    out = {
        "versions": [dict(v) for v in base["versions"]],
        "unclassified_versions": [
            {
                "bill_version_id": 900 + i,
                "version_note": note,
                "artifacts": (
                    {"bill_changelog": {"status": "complete"}} if has else {}
                ),
            }
            for i, (note, has) in enumerate(notes_and_coverage)
        ],
    }
    return out


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "unclassified",
    [
        pytest.param((("??? early", False),), id="unclassified-with-no-changelog"),
        pytest.param((("??? early", True),), id="unclassified-with-a-changelog"),
        pytest.param(
            (("??? one", False), ("??? two", True)), id="several-unclassified"
        ),
    ],
)
async def test_unclassified_versions_never_make_a_partial_bill_look_covered(unclassified):
    """Round 1's central objection: if an unclassified version could precede the
    oldest classified one, or be a transition target itself, then `versions[1:]`
    would skip a transition that genuinely needs generating and the fix would be
    inert for that bill.

    It cannot, and the reason is a contract rather than an observation.
    `get_archived_version_transitions` walks consecutive pairs of api-v3's array
    and keeps only pairs api-v3 attached a diff to; openstates-core gives an
    unknown-stage version `diff_from_previous_version=None` unconditionally. So an
    unclassified version is never a transition target, whatever position it holds
    or artifacts it carries.

    Pinned across all three positions the review named, and with the unclassified
    entry both carrying and not carrying a changelog, so no arrangement of them
    can flip the decision."""
    coverage = _with_unclassified(_FL_PARTIAL, *unclassified)
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(coverage), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(return_value={"status": "complete"}),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    # still partial -> still dispatched, regardless of the unclassified entries
    mock_changelog.assert_awaited_once()


@pytest.mark.asyncio
async def test_unclassified_entries_cannot_complete_an_otherwise_covered_bill():
    """The mirror of the case above: a fully covered bill stays covered, and an
    unclassified entry without a changelog must not drag it back into dispatch."""
    coverage = _with_unclassified(_FL_COVERED, ("??? early", False))
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(coverage), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_not_awaited()
    assert result["results"][0]["artifacts_skipped_present"] == ["bill_changelog"]


@pytest.mark.asyncio
@pytest.mark.parametrize("earlier_status", ["failed", "pending", "processing"])
async def test_coverage_is_presence_not_status_on_earlier_versions(earlier_status):
    """Documented limitation, pinned so it is a decision rather than an accident
    (round 1 raised it as a possible bypass of SYNC-42).

    Coverage is judged by artifact presence, ignoring status -- so a `failed`
    changelog on a NON-latest version reads as covered and is never retried, even
    under retry_failed. That rule is not chosen here: SYNC-44's inner filter
    already works this way (`"bill_changelog" in entry["artifacts"]`), and the two
    must agree. A stricter rule in this gate would dispatch a bill the inner
    filter then declines to act on -- every run, forever, with no progress.

    Fixing it properly means changing both together and deciding what a retry of
    one historical transition even means, which is SYNC-42's territory."""
    versions = _versions(("S 7026 Filed", False), ("S 7026 e1", False), ("S 7026 er", True))
    versions["versions"][1]["artifacts"] = {
        "bill_changelog": {"status": earlier_status, "compare_version_id": 1}
    }
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(versions), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        result = await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_not_awaited()
    assert result["results"][0]["artifacts_skipped_present"] == ["bill_changelog"]


@pytest.mark.asyncio
async def test_a_bill_with_no_classified_versions_at_all_is_not_dispatched():
    """Every version unclassifiable means no transition can exist. Guards the
    `len(versions) < 2` early return against an empty classified list rather than
    just a single-entry one."""
    with _patch_lister([_CANDIDATE]), _patch_coverage(
        {"bill_version_id": 2, "artifacts": {"bill_changelog": {"status": "complete"}}}
    ), _patch_all_versions(
        {"versions": [], "unclassified_versions": [
            {"bill_version_id": 1, "version_note": "???", "artifacts": {}}
        ]}
    ), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_changelog",
        new=AsyncMock(),
    ) as mock_changelog, _patch_org_status({"has_rows": True, "row_count": 3}):
        await run_legbot_pipeline(
            "fl", "2026F", ["bill_changelog"], True, limit=10,
            include_concept_statements=False,
            retry_failed=False,
        )

    mock_changelog.assert_not_awaited()


# --- SYNC-140: organization research alone, the version it used, request_id and redo --------------------------

_RESEARCH_KWARGS = {**_SINGLE_BILL_KWARGS, "include_org_research": True}


@pytest.mark.asyncio
async def test_single_bill_empty_artifact_types_with_research_runs_research_alone():
    with _patch_coverage(None), _patch_version(), _patch_org_status({"has_rows": False, "row_count": 0}), \
            _patch_org_dispatch() as mock_org, _patch_artifact() as mock_artifact:
        result = await run_single_bill_full(**_RESEARCH_KWARGS, artifact_types=[])

    mock_artifact.assert_not_awaited()  # no result type is regenerated
    mock_org.assert_awaited_once()
    assert result["org_research_dispatched"] is True
    assert (result["artifacts_generated"], result["artifacts_failed"], result["artifacts_skipped_present"]) == ([], [], [])


@pytest.mark.asyncio
async def test_single_bill_empty_artifact_types_without_research_is_refused_naming_the_condition():
    with pytest.raises(ValueError, match="unless include_org_research is true"):
        await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=[])


@pytest.mark.asyncio
async def test_research_reports_the_bill_version_it_used():
    with _patch_coverage(None), _patch_version(), _patch_org_status({"has_rows": False, "row_count": 0}), _patch_org_dispatch() as mock_org:
        result = await run_single_bill_full(**_RESEARCH_KWARGS, artifact_types=[])

    assert (result["org_research_version_date"], result["org_research_version_note"]) == ("2026-06-01", "c1")
    assert mock_org.await_args.kwargs["version_date"] == "2026-06-01"  # the same version the research was given


@pytest.mark.asyncio
async def test_a_dry_run_of_research_alone_reports_the_version_it_would_use_and_dispatches_nothing():
    with _patch_coverage(None), _patch_version(), _patch_org_status({"has_rows": False, "row_count": 0}), _patch_org_dispatch() as mock_org:
        result = await run_single_bill_full(**_RESEARCH_KWARGS, artifact_types=[], dry_run=True)

    mock_org.assert_not_awaited()
    assert result["org_research_dispatched"] is True and result["org_research_version_date"] == "2026-06-01"


@pytest.mark.asyncio
async def test_an_already_researched_bill_is_skipped_and_reports_no_version():
    """The gate is per bill and unchanged here: nothing was researched, so no version is claimed."""
    with _patch_coverage(None), _patch_version(), _patch_org_status({"has_rows": True, "row_count": 3}), _patch_org_dispatch() as mock_org:
        result = await run_single_bill_full(**_RESEARCH_KWARGS, artifact_types=[])

    mock_org.assert_not_awaited()
    assert result["org_research_skipped_reason"] == "already_researched"
    assert (result["org_research_version_date"], result["org_research_version_note"]) == (None, None)


_REDO = {"reason": "bill_information_wrong_or_missing", "note": "The bill was amended."}


@pytest.mark.asyncio
async def test_request_id_and_redo_reach_the_one_artifact_dispatch():
    with _patch_coverage(None), _patch_version(), _patch_artifact() as mock_artifact:
        await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=["bill_summary"], request_id="broker-redo:1", redo=_REDO)

    kwargs = mock_artifact.await_args.kwargs
    assert kwargs["request_id"] == "broker-redo:1" and kwargs["redo"] == _REDO


@pytest.mark.asyncio
async def test_a_request_id_alone_makes_a_plain_run_repeat_safe_without_a_redo_block():
    with _patch_coverage(None), _patch_version(), _patch_artifact() as mock_artifact:
        await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=["bill_summary"], request_id="broker-run:7")

    kwargs = mock_artifact.await_args.kwargs
    assert kwargs["request_id"] == "broker-run:7" and kwargs["redo"] is None


@pytest.mark.asyncio
async def test_without_a_request_id_the_artifact_dispatch_gets_neither_keyword():
    with _patch_coverage(None), _patch_version(), _patch_artifact() as mock_artifact:
        await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=["bill_summary"])

    assert "request_id" not in mock_artifact.await_args.kwargs and "redo" not in mock_artifact.await_args.kwargs


@pytest.mark.asyncio
@pytest.mark.parametrize("label, kwargs, match", [
    ("all types (None)", dict(artifact_types=None, request_id="r1"), "exactly one artifact type"),
    ("two types", dict(artifact_types=["bill_summary", "bill_pros_cons"], request_id="r1"), "exactly one artifact type"),
    ("research alone", dict(artifact_types=[], include_org_research=True, request_id="r1"), "exactly one artifact type"),
    ("changelog", dict(artifact_types=["bill_changelog"], request_id="r1"), "bill_changelog"),
    ("redo without an id", dict(artifact_types=["bill_summary"], redo=_REDO), "needs a request_id"),
])
async def test_a_request_id_or_redo_that_cannot_belong_to_one_task_is_refused_before_anything_runs(label, kwargs, match):
    with _patch_coverage(None), _patch_version(), _patch_artifact() as mock_artifact, _patch_org_dispatch() as mock_org:
        with pytest.raises(ValueError, match=match):
            await run_single_bill_full(**{**_SINGLE_BILL_KWARGS, **kwargs})

    mock_artifact.assert_not_awaited()
    mock_org.assert_not_awaited()


@pytest.mark.asyncio
async def test_retrying_the_same_request_after_it_was_written_dispatches_and_writes_nothing_more():
    """The retry that matters. The first call wrote a complete row, so the coverage check skips the type the second time:
    no second dispatch and no second write. (Two calls at the same moment are held apart by the caller: the broker allows
    one active request per bill and result type, BROKER-388.)"""
    present = {"bill_version_id": 2, "artifacts": {"bill_summary": {"status": "complete"}}}
    with patch(
        "ddp_sync.pipelines.session_pipeline_runner.get_bill_artifacts", new=AsyncMock(side_effect=[None, present]),
    ), _patch_version(), _patch_artifact() as mock_artifact:
        first = await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=["bill_summary"], request_id="broker-redo:5", redo=_REDO)
        second = await run_single_bill_full(**_SINGLE_BILL_KWARGS, artifact_types=["bill_summary"], request_id="broker-redo:5", redo=_REDO)

    assert mock_artifact.await_count == 1
    assert first["artifacts_generated"] == ["bill_summary"]
    assert second["artifacts_skipped_present"] == ["bill_summary"]



# --- SYNC-142: the LegBot gate reads each state's `legbot_replica` from the shared list -------------------------


def _shared_list(tmp_path, monkeypatch, *, legbot_true=(), mode="authoritative"):
    """A tiny shared list (ddp-open-states jurisdictions.yaml) at OPENSTATES_ROOT, as on a production host."""
    import yaml

    from ddp_sync.services import jurisdiction_enrollment as je

    je._cache.clear()
    je._logged.clear()
    codes = ["us", "fl", "wa", "va", "mi", "ut", "az", "ma", "nc", "al", "pa", "ne", "la"]
    manifest = {c: {"name": c, "status": "live", "tier": "secondary",
                    "enrollment": {"legbot_replica": c in legbot_true}} for c in codes}
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump(manifest))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))
    if mode:
        monkeypatch.setenv(je.MODE_ENV, mode)
    else:
        monkeypatch.delenv(je.MODE_ENV, raising=False)


def _env(*codes):
    """SYNC-157: the env list is deleted; a host's settings no longer carry one (codes are ignored, kept for readability)."""
    return SimpleNamespace()


NINE_LIVE = ("us", "fl", "wa", "va", "mi", "ut", "az", "ma", "nc")
MAC_ENV_LIST = ("mi", "ut", "fl", "va", "wa", "us", "ma", "az", "nc")  # what the Mac's env list holds today


def test_the_shared_list_is_the_switch_and_the_env_list_is_ignored_in_authoritative_mode(tmp_path, monkeypatch):
    _shared_list(tmp_path, monkeypatch, legbot_true=("fl", "us"))
    assert session_pipeline_runner._legbot_allowed_codes(_env("wa", "nc")) == {"FL", "US"}


def test_a_new_state_stays_off_until_a_human_sets_legbot_replica(tmp_path, monkeypatch):
    _shared_list(tmp_path, monkeypatch, legbot_true=NINE_LIVE)
    allowed = session_pipeline_runner._legbot_allowed_codes(_env())
    assert {"PA", "NE", "LA", "AL"}.isdisjoint(allowed)
    _shared_list(tmp_path, monkeypatch, legbot_true=(*NINE_LIVE, "pa"))   # the ONE human switch
    assert "PA" in session_pipeline_runner._legbot_allowed_codes(_env())


def test_the_nine_live_states_get_what_the_mac_env_list_gave_them(tmp_path, monkeypatch):
    """Mac: the same nine. EC2 (env unset) used to send nothing; it now follows the shared list (named in the PR)."""
    _shared_list(tmp_path, monkeypatch, legbot_true=NINE_LIVE)
    assert session_pipeline_runner._legbot_allowed_codes(_env(*MAC_ENV_LIST)) == {c.upper() for c in MAC_ENV_LIST}
    assert session_pipeline_runner._legbot_allowed_codes(_env()) == {c.upper() for c in MAC_ENV_LIST}


def test_massachusetts_legbot_true_with_routing_false_is_unchanged(tmp_path, monkeypatch):
    _shared_list(tmp_path, monkeypatch, legbot_true=("ma",))
    assert session_pipeline_runner._legbot_allowed_codes(_env()) == {"MA"}


def test_an_unreadable_shared_list_sends_nothing_when_the_host_sets_no_env_list(tmp_path, monkeypatch):
    from ddp_sync.services import jurisdiction_enrollment as je

    je._cache.clear()
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path / "nowhere"))
    monkeypatch.setenv(je.MODE_ENV, "authoritative")
    assert session_pipeline_runner._legbot_allowed_codes(_env()) == set()


def test_an_unreadable_shared_list_sends_nothing_and_alerts_once(tmp_path, monkeypatch):
    """SYNC-157: no env fallback any more. An unreadable shared list dispatches nothing and says so once."""
    from ddp_sync.services import jurisdiction_enrollment as je

    je._cache.clear()
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path / "nowhere"))
    monkeypatch.setattr(session_pipeline_runner, "_legbot_list_alerted", False)
    with patch("ddp_sync.slack_alerts.post_alert") as post:
        assert session_pipeline_runner._legbot_allowed_codes(_env("fl", "ut")) == set()
        assert session_pipeline_runner._legbot_allowed_codes(_env()) == set()
    assert post.call_count == 1 and "legbot_replica" in post.call_args.args[0]


def test_shadow_mode_no_longer_matters_the_shared_list_decides(tmp_path, monkeypatch):
    _shared_list(tmp_path, monkeypatch, legbot_true=("fl", "us"), mode=None)
    assert session_pipeline_runner._legbot_allowed_codes(_env("fl", "wa")) == {"FL", "US"}


@pytest.mark.asyncio
async def test_a_state_with_legbot_replica_false_is_skipped_with_no_write_through_the_real_gate(tmp_path, monkeypatch):
    """SYNC-142: the same skip as a state off the old list, driven by the shared list, with the env list SET to allow it."""
    _shared_list(tmp_path, monkeypatch, legbot_true=("wa",))   # fl is false in the shared list
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(True, allowlist=None), patch(
        "ddp_sync.pipelines.session_pipeline_runner.check_bill_version_freshness", new=AsyncMock()
    ) as mock_freshness, _patch_coverage(None) as mock_coverage, patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact", new=AsyncMock()
    ) as mock_artifact:
        result = await run_legbot_pipeline("fl", "2026F", ["bill_summary"], True, limit=10,
                                           include_concept_statements=False, retry_failed=False)
    mock_freshness.assert_not_awaited()
    mock_coverage.assert_not_awaited()
    mock_artifact.assert_not_awaited()
    assert result["results"][0]["error"] == "jurisdiction_not_on_rds_replica_allowlist: FL"


@pytest.mark.asyncio
async def test_a_state_with_legbot_replica_true_proceeds_even_with_no_env_list(tmp_path, monkeypatch):
    _shared_list(tmp_path, monkeypatch, legbot_true=("fl",))
    with _patch_lister([_CANDIDATE]), _patch_freshness_enabled(True, allowlist=None), _patch_freshness_check(
        True
    ), _patch_coverage(None), _patch_version(), patch(
        "ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
        new=AsyncMock(return_value={"id": 1, "status": "complete"}),
    ), _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline("fl", "2026F", ["bill_summary"], True, limit=10,
                                           include_concept_statements=False, retry_failed=False)
    assert result["results"][0]["error"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["unreachable", "rejected"])
async def test_a_dry_run_whose_api_v3_cannot_be_read_fails_and_never_reports_zero_considered(failure):
    """SYNC-244: through the REAL candidate lookup (only the HTTP call is faked). Before the fix an unreachable or
    rejecting api-v3 made the lookup return [] and the dry run answered bills_considered 0 in 0.04 s."""
    from ddp_sync.services.local_openstates_client import CandidateListError

    if failure == "unreachable":
        get = AsyncMock(side_effect=httpx.ConnectError("connection refused"))
    else:
        get = AsyncMock(return_value=MagicMock(status_code=403))
    client = AsyncMock()
    client.get = get
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=client)
    cm.__aexit__ = AsyncMock(return_value=False)
    settings = SimpleNamespace(local_openstates_api_base="http://localhost:8002", local_openstates_api_key="",
                               cams_api_token="cams", rds_openstates_api_base="", rds_openstates_api_key="")
    with patch("ddp_sync.services.local_openstates_client.get_settings", return_value=settings), patch(
        "ddp_sync.services.local_openstates_client.httpx.AsyncClient", return_value=cm
    ):
        with pytest.raises(CandidateListError):
            await run_legbot_pipeline(
                "fl", "2026F", ["bill_summary"], False, limit=10, dry_run=True,
                include_concept_statements=False, retry_failed=False,
            )


# ---------------------------------------------------------------------------
# SYNC-259: an unreachable text source fails the bill and the run says so
# ---------------------------------------------------------------------------

async def _run_with(generate_mock, archived_text=None, retry=False):
    with _patch_lister([_CANDIDATE]), _patch_coverage(None), _patch_version(), _patch_archived_text(archived_text), \
         _patch_ensure(), patch("ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
                                new=generate_mock), _patch_org_status({"has_rows": True, "row_count": 0}):
        return await run_legbot_pipeline(
            "fl", "2026F", ["bill_summary", "bill_topics"], False, limit=10,
            include_concept_statements=False, retry_failed=retry,
        )


@pytest.mark.asyncio
async def test_unreachable_text_source_fails_the_bill_and_is_counted_in_the_summary():
    result = await _run_with(AsyncMock(side_effect=TextSourceUnreachable("down")))
    bill = result["results"][0]
    assert bill["artifacts_failed"] == ["bill_summary", "bill_topics"]
    assert bill["artifacts_not_applicable"] == []
    assert bill["text_source_unreachable"] is True
    assert session_pipeline_runner._bill_outcome(bill) == "failed"
    assert result["bills_text_source_unreachable"] == 1
    assert result["status"] == "failed"  # every bill of the run failed for it


@pytest.mark.asyncio
async def test_all_not_applicable_while_the_text_is_present_is_flagged_and_failed():
    result = await _run_with(AsyncMock(return_value={"status": "not_applicable"}), archived_text="a real bill text that is long enough to read")
    bill = result["results"][0]
    assert bill["all_not_applicable_with_text"] is True
    assert session_pipeline_runner._bill_outcome(bill) == "failed"
    assert result["bills_all_not_applicable_with_text"] == 1
    assert result["status"] == "failed"


@pytest.mark.asyncio
async def test_all_not_applicable_for_a_bill_with_genuinely_no_text_is_unchanged():
    result = await _run_with(AsyncMock(return_value={"status": "not_applicable"}), archived_text=None)
    bill = result["results"][0]
    assert "all_not_applicable_with_text" not in bill and "text_source_unreachable" not in bill
    assert session_pipeline_runner._bill_outcome(bill) == "skipped"
    for key in ("status", "bills_text_source_unreachable", "bills_all_not_applicable_with_text"):
        assert key not in result  # a clean run's summary keeps its old shape


@pytest.mark.asyncio
async def test_one_failed_bill_of_two_makes_the_run_partial():
    other = {**_CANDIDATE, "gov_id": "HB 1", "bill_openstates_id": "a3afb726-0000-0000-0000-000000000002"}
    calls = {"n": 0}

    async def gen(**kwargs):
        calls["n"] += 1
        if kwargs["bill_openstates_id"] == _CANDIDATE["bill_openstates_id"]:
            raise TextSourceUnreachable("down")
        return {"status": "complete"}

    with _patch_lister([_CANDIDATE, other]), _patch_coverage(None), _patch_version(), _patch_archived_text(None), \
         patch("ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact", new=AsyncMock(side_effect=gen)), \
         _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline("fl", "2026F", ["bill_summary"], False, limit=10,
                                           include_concept_statements=False, retry_failed=False)
    assert result["bills_text_source_unreachable"] == 1
    assert result["status"] == "partial"


@pytest.mark.asyncio
async def test_a_type_already_present_keeps_a_not_applicable_neighbour_from_being_flagged():
    with _patch_lister([_CANDIDATE]), _patch_coverage({"artifacts": {"bill_summary": {"status": "complete"}}}), \
         _patch_version(), _patch_archived_text("a real bill text that is long enough to read"), _patch_ensure(), \
         patch("ddp_sync.pipelines.session_pipeline_runner.generate_and_store_bill_artifact",
               new=AsyncMock(return_value={"status": "not_applicable"})), \
         _patch_org_status({"has_rows": True, "row_count": 0}):
        result = await run_legbot_pipeline("fl", "2026F", ["bill_summary", "bill_topics"], False, limit=10,
                                           include_concept_statements=False, retry_failed=False)
    bill = result["results"][0]
    assert bill["artifacts_skipped_present"] == ["bill_summary"]
    assert "all_not_applicable_with_text" not in bill
