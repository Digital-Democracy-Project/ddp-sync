"""SYNC-203 and SYNC-204: the staff single-bill run (POST /trigger/legbot-analyze-bill-full, run_single_bill_full).

SYNC-203: while it runs it is in `services.activity`, so `ddp-sync status` lists it and says a restart is not safe;
        it never stays "running" after it ends, fails or is cancelled.
SYNC-204: `force_org_research` (a staff request for one bill) researches a bill the broker already has research
        for; without it, and in every session run, the "already_researched" skip is unchanged.
"""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync import status_report
from ddp_sync.pipelines.session_pipeline_runner import run_legbot_pipeline, run_single_bill_full
from ddp_sync.services import activity

_RUNNER = "ddp_sync.pipelines.session_pipeline_runner"
_VERSION = {
    "version_date": "2026-06-01",
    "version_note": "Introduced in House",
    "bill_title": "A bill",
    "chamber_classification": "lower",
    "jurisdiction_classification": "state",
}
_BILL = dict(
    bill_openstates_id="55536228-6a5e-4653-b48c-66acacee0e50",
    jurisdiction_iso2="US",
    session_code="119",
    gov_id="HR2347",
    bill_source="https://example.org/hr2347",
    include_concept_statements=False,
    retry_failed=False,
)


@pytest.fixture(autouse=True)
def _clean_activity():
    activity._reset_for_tests()
    yield
    activity._reset_for_tests()


def _org_research_patches(has_rows: bool):
    """The broker's status read and the research write, both mocked; the bill has/has no earlier research."""
    status = patch(f"{_RUNNER}.get_bill_organization_positions_status",
                   new=AsyncMock(return_value={"has_rows": has_rows, "row_count": 7 if has_rows else 0}))
    write = patch(f"{_RUNNER}.generate_and_store_bill_organization_positions", new=AsyncMock(return_value=[]))
    version = patch(f"{_RUNNER}.get_current_version_identity", new=AsyncMock(return_value=_VERSION))
    coverage = patch(f"{_RUNNER}.get_bill_artifacts", new=AsyncMock(return_value=None))
    return status, write, version, coverage


# --- SYNC-204 ------------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_forced_research_runs_for_a_bill_the_broker_already_has_research_for():
    status, write, version, coverage = _org_research_patches(has_rows=True)
    with status as mock_status, write as mock_write, version, coverage:
        result = await run_single_bill_full(**_BILL, artifact_types=[], include_org_research=True,
                                            force_org_research=True)
    mock_write.assert_awaited_once()
    mock_status.assert_not_awaited()  # the gate is not asked, so a failing status read cannot block a staff request
    assert result["org_research_dispatched"] is True
    assert result["org_research_forced"] is True
    assert result["org_research_skipped_reason"] is None


@pytest.mark.asyncio
async def test_without_the_override_an_already_researched_bill_is_still_skipped():
    status, write, version, coverage = _org_research_patches(has_rows=True)
    with status, write as mock_write, version, coverage:
        result = await run_single_bill_full(**_BILL, artifact_types=[], include_org_research=True)
    mock_write.assert_not_awaited()
    assert result["org_research_dispatched"] is False
    assert result["org_research_skipped_reason"] == "already_researched"
    assert "org_research_forced" not in result


@pytest.mark.asyncio
async def test_the_override_without_research_switched_on_is_refused():
    with pytest.raises(ValueError, match="force_org_research needs include_org_research"):
        await run_single_bill_full(**_BILL, artifact_types=["bill_summary"], include_org_research=False,
                                   force_org_research=True)


@pytest.mark.asyncio
async def test_a_session_run_never_forces_research():
    """A big batch keeps skipping bills an earlier batch researched, whatever a staff request may have done."""
    status, write, version, coverage = _org_research_patches(has_rows=True)
    candidate = {"gov_id": "HR1", "bill_openstates_id": "a3afb726-0000-0000-0000-000000000001",
                 "session_code": "119", "live_url_fallback": "https://example.org/1"}
    with patch(f"{_RUNNER}.list_current_session_bill_candidates", new=AsyncMock(return_value=[candidate])), \
         status as mock_status, write as mock_write, version, coverage, \
         patch(f"{_RUNNER}.generate_and_store_bill_artifact", new=AsyncMock(return_value={"id": 1, "status": "complete"})):
        result = await run_legbot_pipeline("us", "119", ["bill_summary"], True, limit=10,
                                           include_concept_statements=False, retry_failed=False)
    mock_status.assert_awaited()
    mock_write.assert_not_awaited()
    assert result["results"][0]["org_research_skipped_reason"] == "already_researched"
    assert "org_research_forced" not in result["results"][0]


# --- SYNC-203 ------------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_single_bill_run_is_listed_while_it_works_and_a_restart_is_not_safe():
    seen = {}

    async def _fake_process_bill(candidate, **kwargs):
        seen["running"] = activity.running()
        seen["safety"] = status_report.restart_safety({"running": activity.running()})
        return {"gov_id": candidate["gov_id"], "artifacts_generated": ["bill_summary"], "error": None}

    with patch(f"{_RUNNER}._process_bill", new=_fake_process_bill):
        result = await run_single_bill_full(**_BILL, artifact_types=["bill_summary"], include_org_research=False)

    (entry,) = seen["running"]
    assert entry["kind"] == "LegBot single-bill run"
    assert (entry["jurisdiction"], entry["session"], entry["detail"]) == ("US", "119", "HR2347")
    assert entry["run_id"] == result["run_id"]
    assert entry["current"] == ["HR2347"]
    assert seen["safety"]["safe"] is False
    assert "LegBot single-bill run (US 119 HR2347)" in seen["safety"]["would_interrupt"][0]
    assert activity.running() == []  # and it is gone once it ends


@pytest.mark.asyncio
async def test_a_single_bill_run_that_crashes_does_not_stay_running():
    with patch(f"{_RUNNER}._process_bill", new=AsyncMock(side_effect=RuntimeError("boom"))):
        with pytest.raises(RuntimeError):
            await run_single_bill_full(**_BILL, artifact_types=["bill_summary"], include_org_research=False)
    assert activity.running() == []


@pytest.mark.asyncio
async def test_a_cancelled_single_bill_run_does_not_stay_running():
    started = asyncio.Event()

    async def _hang(candidate, **kwargs):
        started.set()
        await asyncio.sleep(60)

    with patch(f"{_RUNNER}._process_bill", new=_hang):
        task = asyncio.create_task(
            run_single_bill_full(**_BILL, artifact_types=["bill_summary"], include_org_research=False))
        await asyncio.wait_for(started.wait(), timeout=2)
        assert len(activity.running()) == 1
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert activity.running() == []


@pytest.mark.asyncio
async def test_a_dry_run_says_so_in_the_status_detail():
    seen = {}

    async def _fake_process_bill(candidate, **kwargs):
        seen["running"] = activity.running()
        return {"gov_id": candidate["gov_id"], "error": None}

    with patch(f"{_RUNNER}._process_bill", new=_fake_process_bill):
        await run_single_bill_full(**_BILL, artifact_types=["bill_summary"], include_org_research=False, dry_run=True)
    assert seen["running"][0]["detail"] == "HR2347 (dry run)"


@pytest.mark.asyncio
async def test_a_failure_after_the_bill_is_processed_does_not_leave_the_run_marked_running():
    """pm-review: the guard covers everything after `start`, not only the bill's own work."""
    async def _fake_process_bill(candidate, **kwargs):
        return {"gov_id": candidate["gov_id"], "error": None}

    with patch(f"{_RUNNER}._process_bill", new=_fake_process_bill), \
         patch(f"{_RUNNER}._bill_outcome", side_effect=RuntimeError("outcome failed")):
        with pytest.raises(RuntimeError, match="outcome failed"):
            await run_single_bill_full(**_BILL, artifact_types=["bill_summary"], include_org_research=False)
    assert activity.running() == []
