"""SYNC-240: an unchanged-text comparison (`""`, present) is a real hop and gets a changelog row; `None` / absent still means
"not computed" and is skipped (Maine LD 917, 345, 2016, 2027, 114: the cleaner recompute left them an empty comparison).

What a LegBot that does not know the "no change" answer yet (AGENTS-311) does with an empty diff is covered too: it declines
it as `diff_unavailable`, and ddp-sync must then write nothing (a failed row would count as "present" under the
never-regenerate rule and keep the later, correct row from ever being written)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from ddp_sync.pipelines import bill_artifact_redo as redo
from ddp_sync.pipelines.bill_artifact_generation import (
    dispatch_and_record_bill_artifact,
    generate_and_store_bill_changelog,
)
from ddp_sync.services.local_openstates_client import get_archived_version_transitions

GEN = "ddp_sync.pipelines.bill_artifact_generation"
LOCAL = "ddp_sync.services.local_openstates_client"
BILL = {"bill_openstates_id": "8d71a94e-0000-0000-0000-000000000240", "jurisdiction": "ME", "session_code": "132"}
NEW = {"version_date": "2026-02-01", "version_note": "Chapter 55"}
NO_CHANGE_ANSWER = {"answer": {"insufficient_information": False, "sections_added": [], "sections_removed": [],
                               "sections_modified": [], "policy_implications": "No change to the law text."},
                    "backend": "mlx"}
DECLINED = {"answer": {"insufficient_information": True, "reason": "diff_unavailable"}, "backend": "mlx"}


class _Settings:
    local_openstates_api_base = "http://localhost:8002"
    cams_api_token = "cams"  # a host with CAMS access (the Mac): the route answers the local api-v3
    rds_openstates_api_base = ""
    rds_openstates_api_key = ""
    local_openstates_api_key = ""


def _ver(note, *, diff=None, base=None, date=""):
    version = {"note": note, "date": date, "current_document_id": f"doc:{note}",
               "links": [{"url": f"https://x/{note}", "raw_text": f"the full archived text of {note}"}]}
    if diff is not None:
        version["diff_from_previous_version"] = diff
    if base is not None:
        version["diff_baseline_id"] = f"doc:{base}"
    return version


async def _transitions_for(versions):
    response = MagicMock(status_code=200)
    response.json.return_value = {"versions": versions}
    client = AsyncMock()
    client.get = AsyncMock(return_value=response)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=client)
    context.__aexit__ = AsyncMock(return_value=False)
    with patch(f"{LOCAL}.get_settings", return_value=_Settings()), patch.object(httpx, "AsyncClient", return_value=context):
        return await get_archived_version_transitions("some-uuid")


# --- the reader: "" is a hop, None is not ----------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_an_empty_comparison_with_archived_baseline_text_is_a_transition():
    result = await _transitions_for([_ver("Introduced"), _ver("Chapter 55", diff="", base="Introduced")])
    [transition] = result["transitions"]
    assert transition["diff_source"] == ""
    assert (transition["old_version_note"], transition["new_version_note"]) == ("Introduced", "Chapter 55")
    assert transition["old_bill_source"] == "the full archived text of Introduced"


@pytest.mark.asyncio
async def test_a_comparison_that_is_none_or_absent_is_still_skipped():
    absent = _ver("Chapter 55", base="Introduced")
    explicit_none = _ver("Chapter 55", base="Introduced")
    explicit_none["diff_from_previous_version"] = None
    assert await _transitions_for([_ver("Introduced"), absent]) is None
    assert await _transitions_for([_ver("Introduced"), explicit_none]) is None


@pytest.mark.asyncio
async def test_an_empty_comparison_without_a_baseline_id_or_baseline_text_is_still_skipped():
    """No id, no guess; and a baseline with no archived text has nothing to show (both unchanged rules)."""
    assert await _transitions_for([_ver("Introduced"), _ver("Chapter 55", diff="")]) is None
    no_text = _ver("Introduced")
    no_text["links"][0].pop("raw_text")
    assert await _transitions_for([no_text, _ver("Chapter 55", diff="", base="Introduced")]) is None


# --- the normal trigger ---------------------------------------------------------------------------------------------------


def _resolved(diff):
    return {"transitions": [{"old_bill_source": "Archived introduced text.", "diff_source": diff,
                             "old_version_date": "2026-01-01", "old_version_note": "Introduced",
                             "new_version_date": NEW["version_date"], "new_version_note": NEW["version_note"]}],
            "versions": [{"date": "2026-01-01", "note": "Introduced"},
                         {"date": NEW["version_date"], "note": NEW["version_note"]}]}


@pytest.fixture
def no_redis():
    class Store:
        async def set_legbot_task(self, *a, **k):
            pass

        async def delete_legbot_task(self, *a, **k):
            pass

    with patch(f"{GEN}.get_redis_store", return_value=Store()):
        yield


@pytest.mark.asyncio
async def test_the_normal_trigger_writes_the_no_change_row_for_an_empty_comparison(no_redis):
    with patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=_resolved(""))), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=NO_CHANGE_ANSWER)) as dispatch, \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 5, "created": True})) as write:
        result = await generate_and_store_bill_changelog(**BILL, **NEW)
    assert result["status"] == "complete"
    assert dispatch.await_args.kwargs["diff_source"] == ""  # handed on as it is, not dropped and not replaced
    written = write.await_args.kwargs
    assert (written["status"], written["compare_version_note"]) == ("complete", "Introduced")
    assert "No change to the law text." in written["content"]


@pytest.mark.asyncio
async def test_a_legbot_that_declines_an_empty_diff_gets_nothing_written(no_redis):
    """Until AGENTS-311: the decline is not a failed row (it would block the real row for ever)."""
    with patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=_resolved(""))), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=DECLINED)), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        result = await generate_and_store_bill_changelog(**BILL, **NEW)
    assert result["status"] == "not_applicable"
    write.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_decline_of_a_real_diff_is_still_a_failed_row(no_redis):
    """The guard is only for the empty diff: any other decline (even `diff_unavailable` on a non-empty one) is recorded."""
    with patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=_resolved("--- a\n+++ b\n@@ -1 +1 @@\n-x\n+y\n"))), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=DECLINED)), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 6, "created": True})) as write:
        result = await generate_and_store_bill_changelog(**BILL, **NEW)
    assert result["status"] == "failed"
    assert write.await_args.kwargs["status"] == "failed"


@pytest.mark.asyncio
async def test_an_empty_diff_declined_for_another_reason_is_still_recorded(no_redis):
    """Only `diff_unavailable` on an empty diff is "LegBot does not know this yet"; any other reason is a real answer."""
    other = {"answer": {"insufficient_information": True, "reason": "diff_too_ambiguous"}, "backend": "mlx"}
    with patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=_resolved(""))), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=other)), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 7, "created": True})) as write:
        result = await generate_and_store_bill_changelog(**BILL, **NEW)
    assert result["status"] == "failed"
    assert write.await_args.kwargs["failure_reason"] == "diff_too_ambiguous"


@pytest.mark.asyncio
async def test_never_regenerate_still_holds_for_an_empty_comparison(no_redis):
    """LD 917 / 345: the old row is of any status, so the normal trigger leaves it (only the redo route replaces it)."""
    coverage = {"versions": [{"bill_version_id": 1, "version_note": NEW["version_note"],
                              "artifacts": {"bill_changelog": {"status": "complete", "compare_version_id": 2}}}],
                "unclassified_versions": []}
    with patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=_resolved(""))), \
            patch(f"{GEN}.get_bill_artifact_coverage_all_versions", new=AsyncMock(return_value=coverage)), \
            patch("ddp_sync.pipelines.bill_version.BillVersionSyncService._backfill_missing_versions", new=AsyncMock(return_value=0)), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=NO_CHANGE_ANSWER)) as dispatch, \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        result = await generate_and_store_bill_changelog(**BILL, **NEW, gov_id="LD 917")
    assert result["status"] == "not_applicable"
    dispatch.assert_not_awaited()
    write.assert_not_awaited()


# --- the redo route -------------------------------------------------------------------------------------------------------


ROW = {"id": 41, "jurisdiction": "ME", "session": "132", "bill_openstates_id": BILL["bill_openstates_id"],
       "version_date": NEW["version_date"], "version_note": NEW["version_note"]}


@pytest.mark.asyncio
async def test_the_redo_route_finds_and_redoes_the_row_of_an_empty_comparison(no_redis):
    """The stale LD 917 row: the transition now exists, so the listed row is overwritten in place (target id 41)."""
    with patch.object(redo, "get_archived_version_transitions", new=AsyncMock(return_value=_resolved(""))), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=NO_CHANGE_ANSWER)), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 41, "created": False})) as write:
        outcome = await redo._redo_one(ROW, artifact_type="bill_changelog", broker_api_base=None, broker_api_token=None)
    assert outcome == "redone"
    assert write.await_args.kwargs["artifact_id"] == 41
    assert write.await_args.kwargs["status"] == "complete"


@pytest.mark.asyncio
async def test_the_redo_route_keeps_the_old_row_when_legbot_declines_the_empty_diff(no_redis):
    with patch.object(redo, "get_archived_version_transitions", new=AsyncMock(return_value=_resolved(""))), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=DECLINED)), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        outcome = await redo._redo_one(ROW, artifact_type="bill_changelog", broker_api_base=None, broker_api_token=None)
    assert outcome == "skipped"
    write.assert_not_awaited()


# --- the on-demand endpoint -----------------------------------------------------------------------------------------------


ONDEMAND = {**BILL, **NEW, "bill_source": "https://example.test/ld", "broker_api_base": "http://localhost:8080",
            "broker_api_token": "t", "artifact_type": "bill_changelog"}


@pytest.mark.asyncio
async def test_the_on_demand_endpoint_resolves_the_placeholder_to_a_real_row_for_an_unchanged_text_bill(no_redis):
    write = AsyncMock(side_effect=[{"id": 9, "created": True}, {"id": 9, "created": False}])
    with patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=_resolved(""))), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=NO_CHANGE_ANSWER)), \
            patch(f"{GEN}.write_bill_artifact", new=write):
        await dispatch_and_record_bill_artifact(**ONDEMAND)
    statuses = [call.kwargs["status"] for call in write.await_args_list]
    assert statuses == ["pending", "complete"]  # the placeholder becomes the row; no failed write
    assert write.await_args_list[1].kwargs["artifact_id"] == 9


@pytest.mark.asyncio
async def test_the_on_demand_endpoint_is_unchanged_while_legbot_still_declines_the_empty_diff(no_redis):
    write = AsyncMock(side_effect=[{"id": 9, "created": True}, {"id": 9, "created": False}])
    with patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=_resolved(""))), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=DECLINED)), \
            patch(f"{GEN}.write_bill_artifact", new=write):
        await dispatch_and_record_bill_artifact(**ONDEMAND)
    resolved = write.await_args_list[1].kwargs
    assert (resolved["status"], resolved["failure_reason"]) == ("failed", "no_version_transition_available")
