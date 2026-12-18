"""SYNC-273: a bill whose bill_changelog cannot be made (fewer than two versions, or no transition with a computed diff and
readable text yet) is left out in the run's light phase, from the api-v3 read it already made, BEFORE a LegBot slot is taken.
On 12-16 4,047 of US 119's 6,102 walked bills each waited a median 1.8 hours for a slot only to hear "not applicable" (0.024 s,
nothing written). A bill that can have a changelog is dispatched as before; "api-v3 could not answer" changes nothing."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.pipelines.session_pipeline_runner import run_legbot_pipeline
from ddp_sync.services import local_openstates_client as client
from ddp_sync.services.local_openstates_client import (
    BillLightRead,
    archived_version_transitions,
    get_bill_light_read,
)

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")

_RUNNER = "ddp_sync.pipelines.session_pipeline_runner"
_VERSION = {"version_date": "2026-06-01", "version_note": "c1", "bill_title": "T", "chamber_classification": "lower",
            "jurisdiction_classification": "state"}
_TYPES = ["bill_summary", "bill_changelog"]
_COVERED_SUMMARY = {"artifacts": {"bill_summary": {"status": "complete"}}}  # the changelog has no row (not applicable writes none)


@pytest.fixture(autouse=True)
def _fresh_lines():
    spr._legbot_line = None
    spr._check_line = None
    yield
    spr._legbot_line = None
    spr._check_line = None


def _settings():
    return SimpleNamespace(session_pipeline_concurrency=2, session_pipeline_check_concurrency=4,
                           replica_freshness_check_enabled=False, policy_statement_stop_after_failures=3)


def _holder_logs(mock_logger):
    return [c for c in mock_logger.info.call_args_list if c.args and c.args[0] == "session_pipeline_semaphore_acquired"]


class Run:
    """One session run over `n` bills with every collaborator patched; records what was called."""

    def __init__(self, light, *, coverage=_COVERED_SUMMARY, n=3, dry_run=False):
        self.light, self.coverage, self.n, self.dry_run = light, coverage, n, dry_run
        self.version = AsyncMock(return_value=_VERSION)
        self.changelog = AsyncMock(return_value={"status": "not_applicable"})
        self.artifact = AsyncMock(return_value={"id": 1, "status": "complete"})
        self.ensure = AsyncMock()

    async def __call__(self):
        async def lister(jurisdiction, session_code, **kwargs):
            return [{"gov_id": f"HB {i}", "bill_openstates_id": f"HB-{i}", "session_code": "2026"} for i in range(self.n)]

        async def coverage(**kwargs):
            return self.coverage

        with patch(f"{_RUNNER}.list_current_session_bill_candidates", new=lister), \
                patch(f"{_RUNNER}.get_bill_light_read", new=AsyncMock(return_value=self.light)), \
                patch(f"{_RUNNER}.get_bill_artifacts", new=coverage), \
                patch(f"{_RUNNER}.get_current_version_identity", new=self.version), \
                patch(f"{_RUNNER}.get_archived_bill_text", new=AsyncMock(return_value="x" * 400)), \
                patch(f"{_RUNNER}.ensure_bill_exists", new=self.ensure), \
                patch(f"{_RUNNER}.generate_and_store_bill_changelog", new=self.changelog), \
                patch(f"{_RUNNER}.generate_and_store_bill_artifact", new=self.artifact), \
                patch(f"{_RUNNER}.list_polled_bill_ids", new=AsyncMock(return_value=set())), \
                patch(f"{_RUNNER}.get_settings", return_value=_settings()), \
                patch(f"{_RUNNER}.logger") as log:
            self.result = await run_legbot_pipeline("fl", "2026", _TYPES, False, None, include_concept_statements=False,
                                                    retry_failed=False, dry_run=self.dry_run)
        self.log = log
        return self.result


# --- the run ---------------------------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_covered_bill_with_no_changelog_possible_takes_no_slot_and_costs_no_extra_lookup():
    run = Run(BillLightRead(None, False))
    result = await run()
    assert [r["artifacts_not_applicable"] for r in result["results"]] == [["bill_changelog"]] * 3
    assert [r["artifacts_skipped_present"] for r in result["results"]] == [["bill_summary"]] * 3
    assert all(r["changelog_not_possible"] for r in result["results"])
    assert _holder_logs(run.log) == []  # not one LegBot slot was taken
    run.changelog.assert_not_called()
    run.artifact.assert_not_called()
    run.version.assert_not_called()  # the bill never needed its version identity, the archived text or ensure_bill_exists
    run.ensure.assert_not_called()
    assert result["bills_changelog_not_possible"] == 3
    assert (spr.get_legbot_line()._free, spr.get_check_line()._free) == (2, 4)


@pytest.mark.asyncio
async def test_a_bill_with_no_changelog_possible_and_other_work_takes_one_slot_for_the_other_work_only():
    run = Run(BillLightRead(None, False), coverage=None, n=2)  # nothing covered: the summary still has to be made
    result = await run()
    assert [r["artifacts_generated"] for r in result["results"]] == [["bill_summary"]] * 2
    assert [r["artifacts_not_applicable"] for r in result["results"]] == [["bill_changelog"]] * 2
    run.changelog.assert_not_called()
    assert len(_holder_logs(run.log)) == 2  # one slot per bill, for the summary


@pytest.mark.asyncio
async def test_a_bill_that_can_have_a_changelog_still_takes_a_slot_and_is_dispatched():
    run = Run(BillLightRead(None, True))
    result = await run()
    assert run.changelog.await_count == 3
    assert len(_holder_logs(run.log)) == 3
    assert [r["changelog_not_possible"] for r in result["results"]] == [False] * 3
    assert result["bills_changelog_not_possible"] == 0


@pytest.mark.asyncio
async def test_when_api_v3_could_not_answer_the_changelog_is_dispatched_as_before():
    run = Run(BillLightRead(None, None))
    await run()
    assert run.changelog.await_count == 3
    assert len(_holder_logs(run.log)) == 3


@pytest.mark.asyncio
async def test_an_empty_shell_is_still_skipped_before_anything_else():
    run = Run(BillLightRead("no_version", False))
    result = await run()
    assert [r["skipped_empty_bill"] for r in result["results"]] == ["no_version"] * 3
    assert [r["changelog_not_possible"] for r in result["results"]] == [False] * 3  # skipped as empty first
    assert result["bills_skipped_empty"] == 3
    assert _holder_logs(run.log) == []


@pytest.mark.asyncio
async def test_a_dry_run_reports_a_bill_with_no_changelog_possible_as_not_applicable_not_as_generated():
    run = Run(BillLightRead(None, False), coverage=None, n=2, dry_run=True)
    result = await run()
    assert [r["artifacts_generated"] for r in result["results"]] == [["bill_summary"]] * 2
    assert [r["artifacts_not_applicable"] for r in result["results"]] == [["bill_changelog"]] * 2
    assert _holder_logs(run.log) == []


# --- the read ---------------------------------------------------------------------------------------------------------------


def _version(note, *, diff=None, text="t" * 300, baseline=None):
    v = {"note": note, "date": "2026-06-01", "current_document_id": f"doc-{note}",
         "links": [{"url": f"u{note}", "raw_text": text}]}
    if diff is not None:
        v["diff_from_previous_version"] = diff
    if baseline is not None:
        v["diff_baseline_id"] = baseline
    return v


def test_a_single_version_has_no_changelog_transition():
    assert archived_version_transitions({"versions": [_version("Introduced")]}, "b") is None
    assert archived_version_transitions({"versions": []}, "b") is None
    assert archived_version_transitions({}, "b") is None


def test_two_versions_without_a_computed_diff_have_no_transition_and_with_one_they_do():
    assert archived_version_transitions({"versions": [_version("A"), _version("B")]}, "b") is None
    with_diff = {"versions": [_version("A"), _version("B", diff="- a\n+ b", baseline="doc-A")]}
    found = archived_version_transitions(with_diff, "b")
    assert found is not None and len(found["transitions"]) == 1 and found["transitions"][0]["new_version_note"] == "B"


@pytest.mark.asyncio
async def test_the_light_read_answers_both_questions_from_one_request():
    detail = {"versions": [_version("A"), _version("B", diff="- a\n+ b", baseline="doc-A")]}
    with patch.object(client, "_read_bill_detail", new=AsyncMock(return_value=detail)) as read:
        assert await get_bill_light_read("b") == BillLightRead(None, True)
    read.assert_awaited_once()
    with patch.object(client, "_read_bill_detail", new=AsyncMock(return_value={"versions": [_version("A")]})):
        assert await get_bill_light_read("b") == BillLightRead(None, False)
    # an empty shell is skipped first: the changelog question is not asked of it
    with patch.object(client, "_read_bill_detail", new=AsyncMock(return_value={"versions": []})), \
            patch.object(client, "archived_version_transitions", side_effect=AssertionError("not asked")):
        assert await get_bill_light_read("b") == BillLightRead("no_version", None)


@pytest.mark.asyncio
async def test_the_light_read_says_cannot_tell_when_api_v3_cannot_answer():
    with patch.object(client, "_read_bill_detail", new=AsyncMock(return_value=None)):
        assert await get_bill_light_read("b") == BillLightRead(None, None)


@pytest.mark.asyncio
async def test_a_version_of_an_unexpected_shape_says_cannot_tell_never_impossible_and_never_raises():
    old = {"note": "A", "date": "d", "current_document_id": "doc-A", "links": [None]}  # `links: [None]` raises in the transition rule
    new = _version("B", diff="- a", baseline="doc-A")  # the latest version is fine: the bill is not an empty shell
    with patch.object(client, "_read_bill_detail", new=AsyncMock(return_value={"versions": [old, new]})):
        assert await get_bill_light_read("b") == BillLightRead(None, None)


def test_every_path_without_a_usable_transition_returns_none_never_an_empty_mapping():
    one_old_text_empty = {"versions": [_version("A"), _version("B", diff="- a", baseline="doc-A", text="")]}
    no_baseline = {"versions": [_version("A"), _version("B", diff="- a")]}
    baseline_missing = {"versions": [_version("B", diff="- a", baseline="doc-NOPE")]}
    for detail in ({"versions": None}, one_old_text_empty, no_baseline, baseline_missing):
        assert archived_version_transitions(detail, "b") is None
