"""SYNC-304: the opt-in regeneration of COMPLETE bill_changelog rows (`regenerate_changelog` on the LegBot session trigger).

ddp-sync cannot read when a comparison changed (api-v3's versions carry no comparison time; the broker's coverage read carries no
written time), so the bills to redo are an explicit list. For each listed bill, every hop whose stored changelog is `complete`
is asked again, and a row is replaced ONLY by a clean new answer. The key rule: a failed redo never replaces a good row."""

from __future__ import annotations

from types import SimpleNamespace
from typing import ClassVar
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.triggers import router
from ddp_sync.pipelines import bill_artifact_generation as gen
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.pipelines.bill_artifact_generation import (
    CHANGELOG_REDO_MAX_DIFF_CHARS,
    _mark_stale_legbot_task_failed,
    regenerate_complete_changelogs,
)
from ddp_sync.pipelines.scraper_triggered_legbot import session_run_request
from ddp_sync.pipelines.session_pipeline_runner import run_legbot_pipeline
from ddp_sync.services.broker_client import BrokerClientError
from ddp_sync.services.legbot_client import LegBotDispatchError

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")

GEN = "ddp_sync.pipelines.bill_artifact_generation"
RUNNER = "ddp_sync.pipelines.session_pipeline_runner"
BILL = "8d71a94e-0000-0000-0000-000000000001"
GOOD = {"insufficient_information": False, "sections_added": ["A new section."], "sections_removed": [],
        "sections_modified": [], "policy_implications": "None."}


def _t(note, old, diff="short diff"):
    return {"old_bill_source": "old text", "diff_source": diff, "old_version_date": "", "old_version_note": old,
            "new_version_date": "", "new_version_note": note}


# bill: Introduced -> Engrossed (hop E) -> Enrolled (hop R)
TRANSITIONS = {"transitions": [_t("Engrossed", "Introduced"), _t("Enrolled", "Engrossed")], "versions": []}


def _coverage(**status_by_note):
    return {"versions": [{"bill_version_id": i, "version_note": note, "artifacts": {"bill_changelog": {"status": status}}}
                         for i, (note, status) in enumerate(status_by_note.items())], "unclassified_versions": []}


@pytest.fixture(autouse=True)
def _fresh_lines():
    spr._legbot_line = None
    spr._check_line = None
    yield
    spr._legbot_line = None
    spr._check_line = None


class Store:
    records: ClassVar[list] = []

    async def set_legbot_task(self, task_id, data):
        Store.records.append(data)

    async def delete_legbot_task(self, task_id):
        pass


class World:
    """The patched collaborators of one bill's regeneration: what api-v3 and the broker say, and what LegBot answers."""

    def __init__(self, *, transitions=TRANSITIONS, coverage=None, answers=None):
        self.transitions = transitions
        self.coverage = coverage if coverage is not None else _coverage(Engrossed="complete", Enrolled="complete")
        self.answers = answers if answers is not None else [{"answer": GOOD, "backend": "mlx"}] * 5
        self.dispatch = AsyncMock(side_effect=self._answer)
        self.write = AsyncMock(return_value={"id": 1})
        self._n = 0

    async def _answer(self, **kwargs):
        item = self.answers[self._n]
        self._n += 1
        if isinstance(item, Exception):
            raise item
        return item

    def patches(self):
        return [
            patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=self.transitions)),
            patch(f"{GEN}.get_bill_artifact_coverage_all_versions", new=AsyncMock(return_value=self.coverage)),
            patch(f"{GEN}.dispatch_bill_changelog", new=self.dispatch),
            patch(f"{GEN}.write_bill_artifact", new=self.write),
            patch(f"{GEN}.get_redis_store", return_value=Store()),
        ]

    async def run(self, **kw):
        from contextlib import ExitStack

        with ExitStack() as stack:
            for p in self.patches():
                stack.enter_context(p)
            return await regenerate_complete_changelogs(
                bill_openstates_id=BILL, jurisdiction="FL", session_code="2026", gov_id="HB 1", dry_run=kw.pop("dry_run", False),
                **kw)


# --- regenerated / skipped ----------------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_complete_changelog_is_regenerated_and_written_over_the_same_version():
    world = World()
    out = await world.run()
    assert out["regenerated"] == ["Engrossed", "Enrolled"] and out["kept_after_failure"] == []
    assert world.dispatch.await_count == 2
    written = [c.kwargs for c in world.write.await_args_list]
    assert [w["version_note"] for w in written] == ["Engrossed", "Enrolled"]
    assert all(w["status"] == "complete" and w["artifact_type"] == "bill_changelog" for w in written)


@pytest.mark.asyncio
async def test_only_hops_that_hold_a_complete_row_are_asked_again():
    """A hop with no row, a failed row, a pending row or a rejected row is the normal walk's business, not this run's."""
    world = World(coverage={"versions": [
        {"version_note": "Engrossed", "artifacts": {"bill_changelog": {"status": "failed"}}},
        {"version_note": "Enrolled", "artifacts": {}}], "unclassified_versions": []})
    out = await world.run()
    assert out["planned"] == [] and world.dispatch.await_count == 0 and world.write.await_count == 0
    for row in ({"status": "pending"}, {"status": "complete", "review_status": "rejected"}):
        world = World(coverage={"versions": [{"version_note": "Engrossed", "artifacts": {"bill_changelog": row}}],
                                "unclassified_versions": []})
        assert (await world.run())["planned"] == []


@pytest.mark.asyncio
async def test_other_artifact_types_are_never_touched():
    """The coverage names a complete bill_summary on every version; only bill_changelog is asked for or written."""
    coverage = {"versions": [{"version_note": "Engrossed", "artifacts": {
        "bill_changelog": {"status": "complete"}, "bill_summary": {"status": "complete"}, "bill_topics": {"status": "complete"}}}],
        "unclassified_versions": []}
    world = World(coverage=coverage)
    await world.run()
    assert {c.kwargs["artifact_type"] for c in world.write.await_args_list} == {"bill_changelog"}
    assert world.dispatch.await_count == 1


@pytest.mark.asyncio
async def test_a_dry_run_lists_the_hops_and_calls_legbot_and_the_broker_for_nothing():
    world = World()
    out = await world.run(dry_run=True)
    assert out["planned"] == ["Engrossed", "Enrolled"] and out["regenerated"] == []
    assert world.dispatch.await_count == 0 and world.write.await_count == 0


# --- the key rule: a failed redo never replaces a good row --------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", [
    {"insufficient_information": True, "reason": "model_decline_x", "decline_kind": "model_decline"},
    {"insufficient_information": True, "reason": "unparseable_json"},          # a cut-off or unreadable model reply
    {"insufficient_information": True, "reason": "diff_unavailable"},
    # flagged but with real content: the normal walk publishes this with a review marker (SYNC-47); a regeneration must not
    {"insufficient_information": True, "sections_added": ["Something real."], "reason": "r"},
], ids=["declined", "unreadable", "diff_unavailable", "flagged_but_populated"])
async def test_a_failed_redo_never_replaces_a_good_row(answer):
    world = World(answers=[{"answer": answer, "backend": "mlx"}] * 2)
    out = await world.run()
    assert out["regenerated"] == [] and out["kept_after_failure"] == ["Engrossed", "Enrolled"]
    world.write.assert_not_awaited()  # not a complete row, not a failed row: the old row is untouched


@pytest.mark.asyncio
@pytest.mark.parametrize("error", [LegBotDispatchError("timed out"), BrokerClientError("write refused")],
                         ids=["timeout_or_error", "broker_error"])
async def test_a_timeout_or_error_keeps_the_old_row_and_the_bills_other_hops_go_on(error):
    world = World(answers=[error, {"answer": GOOD, "backend": "mlx"}])
    out = await world.run()
    assert out["kept_after_failure"] == ["Engrossed"] and out["regenerated"] == ["Enrolled"]
    assert [c.kwargs["version_note"] for c in world.write.await_args_list] == ["Enrolled"]


@pytest.mark.asyncio
async def test_a_local_timeout_is_never_retried_on_the_paid_backend():
    """The session walk passes `fallback_events` (AGENTS-355: one Claude retry on a local timeout); the regeneration must not."""
    seen = {}

    async def fallback(call, *, events, **kw):
        seen["events"] = events
        return await call(None, None, None)

    world = World()
    with patch(f"{GEN}.dispatch_with_claude_fallback", new=fallback):
        await world.run()
    assert seen["events"] is None


@pytest.mark.asyncio
async def test_a_redo_whose_dispatch_never_finished_gets_no_failed_row_from_the_recovery_sweep():
    """The crash path: the recovery record of a redo remembers `write_failed_row` False; the sweep must then keep the old row."""
    with patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        kept = await _mark_stale_legbot_task_failed({"bill_openstates_id": BILL, "write_failed_row": False}, reason="x")
        assert kept is True
        write.assert_not_awaited()
        await _mark_stale_legbot_task_failed({"bill_openstates_id": BILL, "jurisdiction": "FL", "session_code": "2026",
                                              "version_date": "", "version_note": "n"}, reason="x")  # a normal dispatch
        write.assert_awaited_once()
        assert write.await_args.kwargs["status"] == "failed"


@pytest.mark.asyncio
async def test_a_regeneration_dispatch_is_tracked_so_a_crash_cannot_write_a_failed_row():
    """The regeneration's own dispatch leaves a recovery record that says "no failed row, clean answer only"."""
    Store.records = []

    async def tracked(**kwargs):
        await kwargs["on_task_created"]("t1")
        return {"answer": GOOD, "backend": "mlx"}

    world = World()
    world.dispatch = AsyncMock(side_effect=tracked)
    await world.run()
    assert Store.records and all(r["write_failed_row"] is False and r["complete_only"] is True for r in Store.records)


@pytest.mark.asyncio
async def test_the_recovery_record_remembers_complete_only():
    stored = []

    class Rec(Store):
        async def set_legbot_task(self, task_id, data):
            stored.append(data)

    async def fake(*, old_bill_source, diff_source, on_task_created):
        await on_task_created("t1")
        return {"answer": GOOD, "backend": "mlx"}

    with patch(f"{GEN}.get_redis_store", return_value=Rec()), patch(f"{GEN}.dispatch_bill_changelog", new=fake), \
            patch(f"{GEN}._write_changelog_answer", new=AsyncMock(return_value={"status": "complete"})) as write:
        await gen._dispatch_and_write_changelog(
            bill_openstates_id="a", jurisdiction="FL", session_code="2026", version_date="", version_note="n",
            old_bill_source="o", diff_source="d", old_version_date="", old_version_note="p", broker_api_base=None,
            broker_api_token=None, write_failed_row=False, complete_only=True)
    assert stored[0]["complete_only"] is True and write.await_args.kwargs["complete_only"] is True


# --- size ---------------------------------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_diff_over_the_paid_backend_size_is_skipped_and_counted_not_asked():
    big = "x" * (CHANGELOG_REDO_MAX_DIFF_CHARS + 1)
    edge = "x" * CHANGELOG_REDO_MAX_DIFF_CHARS  # exactly at the line stays local, as LegBot's `>` rule does
    world = World(transitions={"transitions": [_t("Engrossed", "Introduced", big), _t("Enrolled", "Engrossed", edge)],
                               "versions": []})
    out = await world.run()
    assert out["skipped_for_size"] == ["Engrossed"] and out["regenerated"] == ["Enrolled"]
    assert world.dispatch.await_count == 1
    dry = await World(transitions=world.transitions).run(dry_run=True)
    assert dry["skipped_for_size"] == ["Engrossed"] and dry["planned"] == ["Enrolled"]


# --- through the session run: the request rules, current session only, the counts --------------------------------------------


def _settings():
    return SimpleNamespace(session_pipeline_concurrency=2, session_pipeline_check_concurrency=4,
                           replica_freshness_check_enabled=False, policy_statement_stop_after_failures=3)


async def _run(world, *, session="2026", current=("2026",), types=("bill_changelog",), dry_run=False, candidates=None,
               **flags):
    from contextlib import ExitStack

    candidates = candidates if candidates is not None else [{"gov_id": "HB 1", "bill_openstates_id": BILL}]
    light = SimpleNamespace(empty_reason=None, changelog_possible=True)
    with ExitStack() as stack:
        for p in world.patches():
            stack.enter_context(p)
        stack.enter_context(patch(f"{RUNNER}.get_bill_light_read", new=AsyncMock(return_value=light)))
        stack.enter_context(patch(f"{RUNNER}.list_polled_bill_ids", new=AsyncMock(return_value=set())))
        stack.enter_context(patch(f"{RUNNER}.get_settings", return_value=_settings()))
        stack.enter_context(patch("ddp_sync.ingestion.sources.openstates.OpenStatesSource.get_current_session_identifiers",
                                  new=AsyncMock(return_value=list(current))))
        normal = stack.enter_context(patch(f"{RUNNER}.get_bill_artifacts", new=AsyncMock()))
        return normal, await run_legbot_pipeline(
            "fl", session, list(types), flags.pop("include_org_research", False), None,
            include_concept_statements=flags.pop("include_concept_statements", False), retry_failed=False, dry_run=dry_run,
            bill_candidates=candidates, regenerate_changelog=True, **flags)


@pytest.mark.asyncio
async def test_a_run_regenerates_listed_bills_and_reports_the_counts():
    world = World(answers=[{"answer": GOOD, "backend": "mlx"}, {"answer": {"insufficient_information": True}, "backend": "mlx"}])
    normal, summary = await _run(world)
    assert summary["changelog_hops_regenerated"] == 1 and summary["changelog_hops_kept_after_failure"] == 1
    assert summary["changelog_hops_skipped_for_size"] == 0
    assert summary["results"][0]["changelog_hops_regenerated"] == ["Engrossed"]
    normal.assert_not_awaited()  # the normal per-type walk (coverage gate, never-regenerate) was not used
    assert [c.kwargs["version_note"] for c in world.write.await_args_list] == ["Engrossed"]


@pytest.mark.asyncio
async def test_the_run_end_line_carries_the_three_counts():
    big = "x" * (CHANGELOG_REDO_MAX_DIFF_CHARS + 1)
    world = World(transitions={"transitions": [_t("Engrossed", "Introduced", big), _t("Enrolled", "Engrossed")], "versions": []},
                  answers=[{"answer": {"insufficient_information": True}, "backend": "mlx"}])
    with patch(f"{RUNNER}.logger") as log:
        await _run(world)
    end = next(c for c in log.info.call_args_list if c.args and c.args[0] == "session_pipeline_run_end")
    assert (end.kwargs["changelog_hops_regenerated"], end.kwargs["changelog_hops_kept_after_failure"],
            end.kwargs["changelog_hops_skipped_for_size"]) == (0, 1, 1)


@pytest.mark.asyncio
async def test_a_dry_run_lists_the_same_hops_and_asks_legbot_nothing():
    real = World()
    _, real_summary = await _run(real)
    dry = World()
    _, dry_summary = await _run(dry, dry_run=True)
    assert dry_summary["results"][0]["changelog_hops_planned"] == real_summary["results"][0]["changelog_hops_regenerated"]
    assert dry.dispatch.await_count == 0 and dry.write.await_count == 0
    assert dry_summary["changelog_hops_planned"] == 2 and dry_summary["changelog_hops_regenerated"] == 0


@pytest.mark.asyncio
async def test_a_bill_not_on_the_list_is_not_touched():
    """The 'comparison not newer' case: ddp-sync has no timestamp to compare, so only a listed bill is ever asked again."""
    world = World()
    listed = [{"gov_id": "HB 2", "bill_openstates_id": "other-bill"}]
    await _run(world, candidates=listed)
    assert {c.kwargs["bill_openstates_id"] for c in world.write.await_args_list} == {"other-bill"}


@pytest.mark.asyncio
async def test_a_non_current_session_is_refused_before_anything_is_read():
    world = World()
    with pytest.raises(ValueError, match="current session only"):
        await _run(world, session="2024", current=("2026",))
    with pytest.raises(ValueError, match="current session only"):
        await _run(world, session="2026", current=())  # api-v3 could not say which is current
    assert world.dispatch.await_count == 0 and world.write.await_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("kwargs", [
    {"types": ("bill_changelog", "bill_summary")}, {"types": ("bill_summary",)},
    {"include_org_research": True}, {"include_concept_statements": True}, {"include_policy_statement": True},
    {"candidates": []},
], ids=["two_types", "other_type", "org_research", "concept_statements", "policy_statement", "empty_list"])
async def test_the_request_must_be_bill_changelog_alone_with_an_explicit_list(kwargs):
    world = World()
    with pytest.raises(ValueError):
        await _run(world, **kwargs)
    assert world.dispatch.await_count == 0 and world.write.await_count == 0


@pytest.mark.asyncio
async def test_a_run_without_the_option_is_unchanged_and_never_regenerates():
    """Default off: the same bill, a complete changelog, no option: the normal walk counts it present and asks nothing."""
    world = World()
    cands = [{"gov_id": "HB 1", "bill_openstates_id": BILL}]
    cov = {"artifacts": {"bill_changelog": {"status": "complete"}}}
    from contextlib import ExitStack

    with ExitStack() as stack:
        for p in world.patches():
            stack.enter_context(p)
        stack.enter_context(patch(f"{RUNNER}.get_bill_light_read", new=AsyncMock(
            return_value=SimpleNamespace(empty_reason=None, changelog_possible=True))))
        stack.enter_context(patch(f"{RUNNER}.get_bill_artifacts", new=AsyncMock(return_value=cov)))
        stack.enter_context(patch(f"{RUNNER}._changelog_fully_covered", new=AsyncMock(return_value=True)))
        stack.enter_context(patch(f"{RUNNER}.list_polled_bill_ids", new=AsyncMock(return_value=set())))
        stack.enter_context(patch(f"{RUNNER}.get_settings", return_value=_settings()))
        summary = await run_legbot_pipeline("fl", "2026", ["bill_changelog"], False, None, include_concept_statements=False,
                                            retry_failed=False, bill_candidates=cands)
    assert world.dispatch.await_count == 0 and world.write.await_count == 0
    assert "changelog_hops_regenerated" not in summary
    assert summary["results"][0]["artifacts_skipped_present"] == ["bill_changelog"]


# --- the trigger --------------------------------------------------------------------------------------------------------------


def test_the_request_field_defaults_off_and_reaches_the_pipeline_only_when_set():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "t"
    body = {"jurisdiction_iso2": "FL", "session_code": "2026", "artifact_types": ["bill_changelog"], "include_org_research": False,
            "include_concept_statements": False, "limit": None, "retry_failed": False, "dry_run": True,
            "bill_candidates": [{"gov_id": "HB 1", "bill_openstates_id": BILL}]}
    client = TestClient(app)
    with patch("ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
               new=AsyncMock(return_value={"success": True, "run_id": "r"})) as trigger:
        assert client.post("/trigger/bill-artifact-generation", json=body).status_code == 200
        assert "regenerate_changelog" not in trigger.await_args.kwargs
        assert client.post("/trigger/bill-artifact-generation", json={**body, "regenerate_changelog": True}).status_code == 200
        assert trigger.await_args.kwargs["regenerate_changelog"] is True
    with patch("ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
               new=AsyncMock(return_value={"success": False, "error": "invalid_request", "detail": "not current"})):
        assert client.post("/trigger/bill-artifact-generation", json={**body, "regenerate_changelog": True}).status_code == 400


def test_a_background_regeneration_is_never_resumed_after_a_restart():
    base = {"artifact_types": ["bill_changelog"], "include_org_research": False, "limit": None,
            "include_concept_statements": False, "include_policy_statement": False, "retry_failed": False, "dry_run": False,
            "bill_candidates": [{"gov_id": "HB 1", "bill_openstates_id": BILL}], "require_trigger_enabled": False,
            "environment": None}
    assert session_run_request(**base)["resumable"] is True
    assert session_run_request(**base, regenerate_changelog=True)["resumable"] is False
