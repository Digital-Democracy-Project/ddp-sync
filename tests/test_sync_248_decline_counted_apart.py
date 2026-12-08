"""SYNC-248: a LegBot piece the model declined (AGENTS-315's `decline_kind: model_decline`) is counted apart from a failed one.

The failed row is written exactly as before (never-regenerate, BROKER-130; no stored row changes); only the count differs.
Absent label, or `error`, is a failure as before."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines import session_pipeline_runner as runner
from ddp_sync.pipelines.bill_artifact_generation import (
    _write_changelog_answer,
    generate_and_store_bill_artifact,
    generate_and_store_bill_changelog,
    is_model_decline,
)
from ddp_sync.pipelines.session_pipeline_runner import run_legbot_pipeline
from ddp_sync.services import activity
from tests.test_bill_artifact_generation import _RESOLVED_THREE_TRANSITIONS, _THREE_TRANSITION_KWARGS

GEN = "ddp_sync.pipelines.bill_artifact_generation"
_P = "ddp_sync.pipelines.session_pipeline_runner."
COMMON = {"bill_openstates_id": "8d71a94e-0000-0000-0000-000000000001", "jurisdiction": "FL", "session_code": "2026",
          "version_date": "2026-01-05", "version_note": "Introduced"}
CHANGELOG = {"model_name": "mlx", "bill_openstates_id": "abc", "jurisdiction": "FL", "session_code": "2026",
             "version_date": "2026-02-01", "version_note": "Amended", "old_version_date": "2026-01-05",
             "old_version_note": "Introduced", "target_artifact_id": 7, "broker_api_base": None, "broker_api_token": None}
MODEL = {"insufficient_information": True, "reason": "x", "decline_kind": "model_decline"}
ERROR = {"insufficient_information": True, "reason": "x", "decline_kind": "error"}
UNLABELLED = {"insufficient_information": True, "reason": "x"}  # a LegBot older than AGENTS-315


@pytest.fixture(autouse=True)
def archived_text():
    with patch(f"{GEN}.get_archived_bill_text", new=AsyncMock(return_value="ARCHIVED TEXT")):
        yield


# --- the label reaches the result; the written row does not change --------------------------------------------------------


async def _artifact(answer, **kwargs):
    with patch(f"{GEN}.dispatch_bill_question", new=AsyncMock(return_value={"answer": answer, "backend": "mlx"})), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 1})) as write:
        result = await generate_and_store_bill_artifact(**COMMON, artifact_type="bill_summary", **kwargs)
    return result, write


@pytest.mark.asyncio
async def test_a_model_decline_still_writes_the_failed_row_and_labels_the_result():
    result, write = await _artifact(MODEL)
    assert result["status"] == "failed" and result["decline_kind"] == "model_decline" and is_model_decline(result)
    kwargs = write.await_args.kwargs  # the row is the same as for any insufficient_information, no new field
    assert (kwargs["status"], kwargs["failure_stage"], kwargs["failure_reason"]) == ("failed", "generation", "insufficient_information")
    assert "decline_kind" not in kwargs


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", [ERROR, UNLABELLED, {**MODEL, "decline_kind": "something_new"}])
async def test_an_error_or_an_unlabelled_answer_is_not_called_a_decline(answer):
    result, _ = await _artifact(answer)
    assert result["status"] == "failed" and "decline_kind" not in result and not is_model_decline(result)


@pytest.mark.asyncio
async def test_a_redo_that_keeps_the_old_row_still_carries_the_label():
    result, write = await _artifact(MODEL, write_failed_row=False)
    assert result == {"status": "failed", "kept_existing_row": True, "decline_kind": "model_decline"}
    write.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_changelog_model_decline_is_labelled_and_an_error_is_not():
    with patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 1})) as write:
        declined = await _write_changelog_answer(answer=MODEL, **CHANGELOG)
        errored = await _write_changelog_answer(answer=ERROR, **CHANGELOG)
    assert is_model_decline(declined) and not is_model_decline(errored)
    assert all(call.kwargs["status"] == "failed" and "decline_kind" not in call.kwargs for call in write.await_args_list)


# --- a later hop's real failure is not hidden behind an earlier hop's decline ------------------------------------------------


async def _three_hops(results):
    with patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=_RESOLVED_THREE_TRANSITIONS)), \
            patch("ddp_sync.pipelines.bill_version.BillVersionSyncService._backfill_missing_versions", new=AsyncMock(return_value=0)), \
            patch(f"{GEN}._dispatch_and_write_changelog", new=AsyncMock(side_effect=results)):
        return await generate_and_store_bill_changelog(**_THREE_TRANSITION_KWARGS)


_DECLINE = {"status": "failed", "decline_kind": "model_decline"}
_FAILURE = {"status": "failed"}
_OK = {"status": "complete"}


@pytest.mark.asyncio
async def test_a_decline_then_a_real_failure_reports_the_failure():
    assert not is_model_decline(await _three_hops([_DECLINE, _OK, _FAILURE]))


@pytest.mark.asyncio
async def test_a_real_failure_then_a_decline_still_reports_the_failure():
    assert not is_model_decline(await _three_hops([_FAILURE, _DECLINE, _OK]))


@pytest.mark.asyncio
async def test_declines_alone_report_a_decline_and_a_success_alone_is_unchanged():
    assert is_model_decline(await _three_hops([_OK, _DECLINE, _DECLINE]))
    assert (await _three_hops([_OK, _OK, _OK]))["status"] == "complete"


# --- the run counts them apart -----------------------------------------------------------------------------------------------

_VERSION = {"version_date": "2026-06-01", "version_note": "c1", "bill_title": "T",
            "chamber_classification": "lower", "jurisdiction_classification": "state"}


def _candidate(n: int) -> dict:
    return {"gov_id": f"HB {n}", "bill_openstates_id": f"a3afb726-0000-0000-0000-00000000000{n}", "session_code": "2026",
            "live_url_fallback": None}


async def _run(by_type: dict, types: list[str]):
    async def artifact(**kwargs):
        return by_type[kwargs["artifact_type"]]

    with patch(_P + "list_current_session_bill_candidates", new=AsyncMock(return_value=[_candidate(1)])), \
         patch(_P + "get_bill_artifacts", new=AsyncMock(return_value=None)), \
         patch(_P + "get_current_version_identity", new=AsyncMock(return_value=_VERSION)), \
         patch(_P + "get_archived_bill_text", new=AsyncMock(return_value="text")), \
         patch(_P + "ensure_bill_exists", new=AsyncMock(return_value={"bill_id": 1, "created": True})), \
         patch(_P + "generate_and_store_bill_artifact", new=AsyncMock(side_effect=artifact)), \
         patch(_P + "get_bill_organization_positions_status", new=AsyncMock(return_value={"has_rows": False, "row_count": 0})):
        return await run_legbot_pipeline("fl", "2026", types, True, limit=10, include_concept_statements=False,
                                         retry_failed=False)


@pytest.mark.asyncio
@pytest.mark.usefixtures("legbot_stand_in_manifest")
async def test_a_run_counts_declined_pieces_apart_from_failed_ones():
    summary = await _run({"bill_summary": {"status": "failed", "decline_kind": "model_decline"},
                          "bill_topics": {"status": "failed"}}, ["bill_summary", "bill_topics"])
    bill = summary["results"][0]
    assert bill["artifacts_declined"] == ["bill_summary"]
    assert bill["artifacts_failed"] == ["bill_topics"]  # no label: a failure, as before
    assert (summary["artifacts_declined"], summary["artifacts_failed"]) == (1, 1)


@pytest.mark.asyncio
@pytest.mark.usefixtures("legbot_stand_in_manifest")
async def test_a_run_of_only_declines_has_no_failed_pieces():
    summary = await _run({"bill_summary": {"status": "failed", "decline_kind": "model_decline"}}, ["bill_summary"])
    assert (summary["artifacts_declined"], summary["artifacts_failed"]) == (1, 0)
    assert summary["results"][0]["artifacts_failed"] == []


def test_a_bill_outcome_of_only_declines_is_declined_and_a_real_failure_still_wins():
    outcome = runner._bill_outcome
    assert outcome({"artifacts_declined": ["bill_pros_cons"]}) == "declined"
    assert outcome({"artifacts_declined": ["bill_pros_cons"], "artifacts_generated": ["bill_summary"]}) == "generated"
    assert outcome({"artifacts_declined": ["bill_pros_cons"], "artifacts_failed": ["bill_topics"]}) == "failed"
    assert outcome({}) == "skipped"


def test_ddp_sync_status_counts_a_declined_bill_apart_from_a_failed_one():
    entry = {"current": ["HB 1", "HB 2"], "done": 0, "last_progress_ts": 0, "generated": 0, "skipped": 0, "failed": 0, "declined": 0}
    with patch.dict(activity._RUNS, {"run-248": entry}, clear=False):
        activity.bill_finished("run-248", "HB 1", "declined")
        activity.bill_finished("run-248", "HB 2", "failed")
    assert (entry["declined"], entry["failed"], entry["done"]) == (1, 1, 2)
