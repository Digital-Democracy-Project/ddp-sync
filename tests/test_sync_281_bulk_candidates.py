"""SYNC-281: a LegBot session run works only on the broker's bulk "needs work" list, with the old full walk as a periodic sweep
and as the fallback.

The broker route (BROKER-921, `GET /api/bill-artifacts/needs-work/`) and api-v3's `GET /ddp/legbot/latest-versions`
(OPEN-1788) do not exist yet: every broker and api-v3 answer below is a FAKE built from the agreed shape.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import structlog

from ddp_sync.config import SyncSettings, _non_negative_int
from ddp_sync.pipelines import bulk_candidates as bc
from ddp_sync.pipelines import scraper_triggered_legbot as stl
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.pipelines.session_pipeline_runner import run_legbot_pipeline
from ddp_sync.services import broker_client, local_openstates_client
from ddp_sync.services.broker_client import BrokerClientError
from ddp_sync.services.redis_store import LEGBOT_FULL_SWEEP_PREFIX, RedisStore
from tests.test_scraper_triggered_legbot import FakeRedisClient

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")

KINDS = ["bill_summary", "bill_pros_cons"]
_REAL_CLIENT = httpx.AsyncClient  # httpx is one module: patching it twice must not wrap the patch


@pytest.fixture(autouse=True)
def _fresh_lines(monkeypatch):
    monkeypatch.setattr(spr, "_legbot_line", None)
    monkeypatch.setattr(spr, "_check_line", None)
    monkeypatch.setattr(spr, "_session_pipeline_active_holders", 0)
    monkeypatch.setattr(spr, "get_archived_bill_text", AsyncMock(return_value=None))


def _bill(n: int, session: str = "2026F") -> dict:
    return {"gov_id": f"HB {n}", "bill_openstates_id": f"00000000-0000-0000-0000-{n:012d}", "session_code": session,
            "live_url_fallback": ""}


def _row(n: int, needs=None) -> dict:
    return {"bill_openstates_id": f"ocd-bill/00000000-0000-0000-0000-{n:012d}", "gov_id": f"HB {n}", "latest_version_id": n,
            "version_note": "Introduced", "version_date": "2026-01-01", "needs": needs or []}


def _missing(*kinds, reason="missing") -> list[dict]:
    return [{"kind": k, "reason": reason} for k in kinds]


def _page(rows, *, in_broker=None, up=None, listed=None, next_after=None) -> dict:
    n_listed = sum(1 for r in rows if r["needs"])
    return {"results": rows, "next_after": next_after,
            "session_bills_in_broker": len(rows) if in_broker is None else in_broker,
            "bills_up_to_date": len(rows) - n_listed if up is None else up,
            "bills_listed_total": n_listed if listed is None else listed}


@pytest.fixture
def settings(monkeypatch):
    holder = {"value": SyncSettings(bill_artifact_bulk_audit_bills=0)}
    monkeypatch.setattr(bc, "get_settings", lambda: holder["value"])
    return holder


def _fakes(monkeypatch, *, pages, count, lister=None, coverage=None):
    needs = AsyncMock(side_effect=pages)
    monkeypatch.setattr(bc, "list_bill_artifacts_needs_work", needs)
    monkeypatch.setattr(bc, "count_current_session_bills", AsyncMock(return_value=count))
    full = AsyncMock(return_value=lister or [])
    monkeypatch.setattr(bc, "list_current_session_bill_candidates", full)
    monkeypatch.setattr(spr, "list_current_session_bill_candidates", full)
    cov = AsyncMock(side_effect=coverage) if callable(coverage) else AsyncMock(return_value=coverage)
    monkeypatch.setattr(bc, "get_bill_artifacts", cov)
    return needs, full, cov


# ---- the bulk list drives the run ----------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_the_bulk_list_drives_the_run_and_the_whole_session_is_never_listed(monkeypatch, settings):
    rows = [_row(1, _missing("bill_summary")), _row(2), _row(3), _row(4, _missing("bill_pros_cons")), _row(5)]
    needs, full, _ = _fakes(monkeypatch, pages=[_page(rows)], count=5)
    checked = []

    async def coverage(**kw):
        checked.append(kw["gov_id"])

    monkeypatch.setattr(spr, "get_bill_artifacts", coverage)
    monkeypatch.setattr(spr, "get_current_version_identity", AsyncMock(return_value=None))
    result = await run_legbot_pipeline("fl", "2026F", KINDS, False, None, include_concept_statements=False,
                                       retry_failed=False, dry_run=True, candidate_mode="bulk")
    assert result["candidate_mode"] == "bulk"
    assert sorted(checked) == ["HB 1", "HB 4"]  # only the two listed bills were checked one by one
    full.assert_not_awaited()
    assert result["bills_considered"] == 2
    assert needs.await_args.kwargs["kinds"] == KINDS and needs.await_args.kwargs["include_covered"] is True


@pytest.mark.asyncio
async def test_the_per_bill_rules_still_block_an_over_included_bill(monkeypatch, settings):
    """The safety net: a listed bill that the per-bill coverage check finds complete is skipped, nothing generated."""
    _fakes(monkeypatch, pages=[_page([_row(1, _missing("bill_summary", "bill_pros_cons"))])], count=1)
    monkeypatch.setattr(spr, "get_bill_artifacts", AsyncMock(return_value={"bill_version_id": 1, "artifacts": {
        "bill_summary": {"status": "complete"}, "bill_pros_cons": {"status": "complete"}}}))
    generate = AsyncMock()
    monkeypatch.setattr(spr, "generate_and_store_bill_artifact", generate)
    result = await run_legbot_pipeline("fl", "2026F", KINDS, False, None, include_concept_statements=False,
                                       retry_failed=False, candidate_mode="bulk")
    assert result["candidate_mode"] == "bulk" and result["bills_considered"] == 1
    generate.assert_not_awaited()
    assert result["results"][0]["artifacts_skipped_present"] == KINDS


@pytest.mark.asyncio
async def test_a_failed_row_is_not_listed_unless_retry_failed(monkeypatch, settings):
    rows = [_row(1, _missing("bill_summary", reason="failed")), _row(2, _missing("bill_summary", reason="rejected")),
            _row(3, _missing("bill_summary", reason="unknown_version"))]
    _fakes(monkeypatch, pages=[_page(rows), _page(rows)], count=3)
    quiet = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    retry = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=True)
    assert [c["gov_id"] for c in quiet.candidates] == ["HB 2", "HB 3"]
    assert [c["gov_id"] for c in retry.candidates] == ["HB 1", "HB 2", "HB 3"]


@pytest.mark.asyncio
async def test_pages_are_followed_and_a_bill_seen_twice_is_kept_once(monkeypatch, settings):
    first = _page([_row(1, _missing("bill_summary")), _row(2)], in_broker=3, up=2, listed=1, next_after=10)
    second = _page([_row(2), _row(3)], next_after=None)
    needs, _, _ = _fakes(monkeypatch, pages=[first, second], count=3)
    built = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    assert [c["gov_id"] for c in built.candidates] == ["HB 1"]
    assert [call.kwargs["after"] for call in needs.await_args_list] == [0, 10]
    assert built.stats["broker_pages"] == 2


@pytest.mark.asyncio
async def test_a_cursor_that_does_not_advance_is_an_error_not_a_loop(monkeypatch, settings):
    _fakes(monkeypatch, pages=[_page([_row(1)], next_after=0)] * 3, count=1)
    with pytest.raises(bc.BulkCandidatesError, match="did not advance"):
        await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)


# ---- reconciliation and fallback ------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_reconciliation_mismatch_beyond_the_threshold_falls_back_to_the_full_walk(monkeypatch, settings, caplog):
    rows = [_row(n) for n in range(1, 201)]
    bad = _page(rows, in_broker=500, up=200, listed=0)  # 200 + 0 != 500
    _, full, _ = _fakes(monkeypatch, pages=[bad], count=200, lister=[_bill(1), _bill(2)])
    monkeypatch.setattr(spr, "get_bill_artifacts", AsyncMock(return_value=None))
    with structlog.testing.capture_logs() as logs:
        result = await run_legbot_pipeline("fl", "2026F", KINDS, False, None, include_concept_statements=False,
                                           retry_failed=False, dry_run=True, candidate_mode="bulk")
    assert result["candidate_mode"] == "full_walk_fallback"
    assert "does not reconcile" in result["candidate_stats"]["fallback_reason"]
    full.assert_awaited()
    assert result["bills_considered"] == 2  # the whole (fake) session, never an empty list
    assert any(e["event"] == "bulk_candidates_failed_full_walk_fallback" and e["log_level"] == "warning" for e in logs)


@pytest.mark.asyncio
async def test_a_small_difference_within_the_tolerance_is_accepted(monkeypatch, settings):
    rows = [_row(n) for n in range(1, 301)]
    ok = _page(rows, in_broker=302, up=300, listed=0)  # 2 bills moved while paging
    _fakes(monkeypatch, pages=[ok], count=302)
    built = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    assert built.stats["bills_up_to_date"] == 300


@pytest.mark.asyncio
async def test_rows_that_do_not_match_the_headers_count_as_a_mismatch(monkeypatch, settings):
    rows = [_row(n) for n in range(1, 101)]
    lie = _page(rows, in_broker=100, up=100, listed=0)
    lie["results"] = rows[:10] + [_row(n, _missing("bill_summary")) for n in range(101, 191)]  # 90 listed rows, header says 0
    _fakes(monkeypatch, pages=[lie], count=190)
    with pytest.raises(bc.BulkCandidatesError, match="do not match its counts"):
        await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)


@pytest.mark.asyncio
async def test_losing_every_sparse_listed_row_is_never_inside_the_tolerance(monkeypatch, settings):
    """The listed bills are the work set: 3 listed of 1,000 is 0.3 %, well inside a 0.5 % tolerance of the session. A broker
    that says it listed 3 but sends none must still fail the reconciliation (pm-review)."""
    rows = [_row(n) for n in range(1, 998)]
    sparse = _page(rows, in_broker=1000, up=997, listed=3)  # sums to 1000, but not one listed row arrived
    _fakes(monkeypatch, pages=[sparse], count=1000)
    with pytest.raises(bc.BulkCandidatesError, match="do not match its counts"):
        await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)


@pytest.mark.asyncio
async def test_a_missing_header_count_is_an_error(monkeypatch, settings):
    page = _page([_row(1)])
    del page["bills_listed_total"]
    _fakes(monkeypatch, pages=[page], count=1)
    with pytest.raises(bc.BulkCandidatesError, match="bills_listed_total"):
        await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [BrokerClientError("rejected the needs-work read (404): Not Found"),
                                     BrokerClientError("ddp-broker-py unreachable: timed out")])
async def test_a_failed_needs_work_call_404_or_timeout_falls_back_with_a_warning(monkeypatch, settings, failure):
    _, full, _ = _fakes(monkeypatch, pages=[failure], count=2, lister=[_bill(1), _bill(2)])
    monkeypatch.setattr(spr, "get_bill_artifacts", AsyncMock(return_value=None))
    with structlog.testing.capture_logs() as logs:
        result = await run_legbot_pipeline("fl", "2026F", KINDS, False, None, include_concept_statements=False,
                                           retry_failed=False, dry_run=True, candidate_mode="bulk")
    assert result["candidate_mode"] == "full_walk_fallback" and result["bills_considered"] == 2
    full.assert_awaited()
    assert [e for e in logs if e["event"] == "bulk_candidates_failed_full_walk_fallback"]


@pytest.mark.asyncio
async def test_an_api_v3_count_that_cannot_be_read_falls_back(monkeypatch, settings):
    _, full, _ = _fakes(monkeypatch, pages=[_page([_row(1)])], count=1, lister=[_bill(1)])
    monkeypatch.setattr(bc, "count_current_session_bills",
                        AsyncMock(side_effect=local_openstates_client.CandidateListError("down")))
    monkeypatch.setattr(spr, "get_bill_artifacts", AsyncMock(return_value=None))
    result = await run_legbot_pipeline("fl", "2026F", KINDS, False, None, include_concept_statements=False,
                                       retry_failed=False, dry_run=True, candidate_mode="bulk")
    assert result["candidate_mode"] == "full_walk_fallback"


@pytest.mark.asyncio
@pytest.mark.parametrize("types, policy", [(["bill_changelog"], False), (["bill_summary"], True)])
async def test_a_run_the_bulk_list_cannot_answer_for_walks_the_session(monkeypatch, settings, types, policy):
    needs, full, _ = _fakes(monkeypatch, pages=[], count=1, lister=[_bill(1)])
    monkeypatch.setattr(spr, "get_bill_artifacts", AsyncMock(return_value=None))
    result = await run_legbot_pipeline("fl", "2026F", types, False, None, include_concept_statements=False,
                                       include_policy_statement=policy, retry_failed=False, dry_run=True,
                                       candidate_mode="bulk")
    assert result["candidate_mode"] == "full_walk_fallback"
    assert result["candidate_stats"]["fallback_reason"] == "bulk_not_applicable"
    needs.assert_not_awaited()


# ---- bills the broker does not hold ---------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_bills_the_broker_does_not_hold_are_walked_the_old_way(monkeypatch, settings):
    rows = [_row(1, _missing("bill_summary")), _row(2)]
    session_bills = [_bill(1), _bill(2), _bill(3), _bill(4)]  # api-v3 lists 4; the broker answered about 2
    _, full, _ = _fakes(monkeypatch, pages=[_page(rows)], count=4, lister=session_bills)
    built = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    assert [c["gov_id"] for c in built.candidates] == ["HB 1", "HB 3", "HB 4"]  # listed + the two the broker lacks
    assert built.stats["not_in_broker"] == 2 and built.stats["not_in_broker_walked"] == 2
    full.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_session_the_broker_fully_holds_never_lists_api_v3_bills(monkeypatch, settings):
    _, full, _ = _fakes(monkeypatch, pages=[_page([_row(1, _missing("bill_summary")), _row(2)])], count=2)
    await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    full.assert_not_awaited()


# ---- the audit ------------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_the_audit_warns_when_a_left_out_bill_actually_needs_work(monkeypatch, settings):
    settings["value"] = SyncSettings(bill_artifact_bulk_audit_bills=50)
    rows = [_row(1, _missing("bill_summary")), _row(2), _row(3)]

    async def coverage(**kw):  # HB 2 is complete, HB 3 has no bill_pros_cons: the route under-included it
        done = {"bill_summary": {"status": "complete"}}
        if kw["gov_id"] == "HB 2":
            done["bill_pros_cons"] = {"status": "complete"}
        return {"bill_version_id": 1, "artifacts": done}

    _fakes(monkeypatch, pages=[_page(rows)], count=3, coverage=coverage)
    with structlog.testing.capture_logs() as logs:
        built = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    warned = [e for e in logs if e["event"] == "bulk_candidate_under_inclusion"]
    assert len(warned) == 1 and warned[0]["bills"] == 1 and warned[0]["log_level"] == "warning"
    assert built.stats["audited"] == 2 and built.stats["audit_under_included"] == 1
    assert [c["gov_id"] for c in built.candidates] == ["HB 1", "HB 3"]  # the false negative is worked this run too


@pytest.mark.asyncio
async def test_the_audit_is_quiet_when_the_list_is_right_and_off_at_zero(monkeypatch, settings):
    settings["value"] = SyncSettings(bill_artifact_bulk_audit_bills=50)
    done = {"bill_version_id": 1, "artifacts": {k: {"status": "complete"} for k in KINDS}}
    _, _, cov = _fakes(monkeypatch, pages=[_page([_row(1), _row(2)]), _page([_row(1), _row(2)])], count=2, coverage=done)
    with structlog.testing.capture_logs() as logs:
        built = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    assert not [e for e in logs if e["event"] == "bulk_candidate_under_inclusion"] and built.stats["audited"] == 2
    cov.reset_mock()
    settings["value"] = SyncSettings(bill_artifact_bulk_audit_bills=0)
    await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    cov.assert_not_awaited()


@pytest.mark.asyncio
async def test_the_audit_samples_at_most_the_configured_number_of_left_out_bills(monkeypatch, settings):
    settings["value"] = SyncSettings(bill_artifact_bulk_audit_bills=3)
    done = {"bill_version_id": 1, "artifacts": {k: {"status": "complete"} for k in KINDS}}
    _, _, cov = _fakes(monkeypatch, pages=[_page([_row(n) for n in range(1, 21)])], count=20, coverage=done)
    await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    assert cov.await_count == 3


# ---- the dry run line -----------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_dry_run_prints_the_bulk_size_beside_the_per_bill_count_and_the_mode(monkeypatch, settings):
    rows = [_row(1, _missing("bill_summary"))] + [_row(n) for n in range(2, 51)]
    _fakes(monkeypatch, pages=[_page(rows)], count=50)
    monkeypatch.setattr(spr, "get_bill_artifacts", AsyncMock(return_value=None))
    with structlog.testing.capture_logs() as logs:
        result = await run_legbot_pipeline("fl", "2026F", KINDS, False, None, include_concept_statements=False,
                                           retry_failed=False, dry_run=True, candidate_mode="bulk")
    stats = result["candidate_stats"]
    assert (result["candidate_mode"], stats["bulk_size"], stats["per_bill_count"]) == ("bulk", 1, 50)
    assert stats["estimate_bulk_seconds"] < stats["estimate_per_bill_seconds"] and "estimate" in stats["estimate_basis"]
    line = [e for e in logs if e["event"] == "session_pipeline_candidate_stats"]
    assert line and line[0]["bulk_size"] == 1 and line[0]["per_bill_count"] == 50 and line[0]["mode"] == "bulk"


@pytest.mark.asyncio
async def test_a_dry_run_of_a_full_sweep_prints_both_numbers_too(monkeypatch, settings):
    sess = [_bill(n) for n in range(1, 6)]
    _, full, _ = _fakes(monkeypatch, pages=[_page([_row(1, _missing("bill_summary")), _row(2), _row(3), _row(4), _row(5)])],
                        count=5, lister=sess)
    monkeypatch.setattr(spr, "get_bill_artifacts", AsyncMock(return_value=None))
    result = await run_legbot_pipeline("fl", "2026F", KINDS, False, None, include_concept_statements=False,
                                       retry_failed=False, dry_run=True, candidate_mode="full_sweep")
    assert result["candidate_mode"] == "full_sweep" and result["bills_considered"] == 5
    assert result["candidate_stats"]["bulk_size"] == 1 and result["candidate_stats"]["per_bill_count"] == 5


@pytest.mark.asyncio
async def test_a_real_full_sweep_never_reads_the_bulk_list(monkeypatch, settings):
    needs, _, _ = _fakes(monkeypatch, pages=[], count=1, lister=[_bill(1)])
    monkeypatch.setattr(spr, "get_bill_artifacts", AsyncMock(return_value=None))
    monkeypatch.setattr(spr, "get_current_version_identity", AsyncMock(return_value=None))
    result = await run_legbot_pipeline("fl", "2026F", KINDS, False, None, include_concept_statements=False,
                                       retry_failed=False, candidate_mode="full_sweep")
    needs.assert_not_awaited()
    assert result["candidate_mode"] == "full_sweep" and result["candidate_stats"]["per_bill_count"] == 1


# ---- the full sweep: due or not ---------------------------------------------------------------------------------------

def _store(last: datetime | None = None, *, jurisdiction="FL", session="2026F"):
    store = RedisStore()
    store._client = FakeRedisClient()
    if last is not None:
        store._client.store[f"{LEGBOT_FULL_SWEEP_PREFIX}{jurisdiction}:{session}"] = last.isoformat().encode()
    return store


def _now():
    return datetime.now(UTC)


@pytest.mark.asyncio
async def test_a_sweep_is_due_when_never_done_and_after_the_interval_but_not_before():
    s = SyncSettings(bill_artifact_full_sweep_days=7)
    mode = lambda store, **kw: stl._candidate_mode(store, "fl", "2026f", force=kw.get("force", False), settings=s)
    assert await mode(_store(None)) == "full_sweep"
    assert await mode(_store(_now() - timedelta(days=6, hours=23))) == "bulk"
    assert await mode(_store(_now() - timedelta(days=7, minutes=1))) == "full_sweep"
    assert await mode(_store(_now() - timedelta(days=30))) == "full_sweep"


@pytest.mark.asyncio
async def test_a_forced_sweep_a_zero_interval_a_future_stamp_and_an_unreadable_key_are_all_sweeps():
    recent = _now() - timedelta(hours=1)
    s7, s0 = SyncSettings(bill_artifact_full_sweep_days=7), SyncSettings(bill_artifact_full_sweep_days=0)
    assert await stl._candidate_mode(_store(recent), "fl", "2026f", force=True, settings=s7) == "full_sweep"
    assert await stl._candidate_mode(_store(recent), "fl", "2026f", force=False, settings=s0) == "full_sweep"
    assert await stl._candidate_mode(_store(_now() + timedelta(days=2)), "fl", "2026f", force=False, settings=s7) == "full_sweep"
    bad = _store(None)
    bad._client.store[f"{LEGBOT_FULL_SWEEP_PREFIX}FL:2026F"] = b"not a time"
    assert await stl._candidate_mode(bad, "fl", "2026f", force=False, settings=s7) == "full_sweep"
    down = _store(recent)
    down._client.get = AsyncMock(side_effect=RuntimeError("redis down"))
    assert await stl._candidate_mode(down, "fl", "2026f", force=False, settings=s7) == "full_sweep"


@pytest.mark.asyncio
async def test_the_sweep_key_is_per_session_has_no_expiry_and_is_found_again_by_a_new_store():
    store = _store(None)
    await stl._record_full_sweep(store, "fl", "2026f", {"candidate_mode": "full_sweep"}, limit=None, dry_run=False)
    client = store._client
    assert list(client.store) == [f"{LEGBOT_FULL_SWEEP_PREFIX}FL:2026F"]
    assert client.set_ex_history == []  # no expiry (not even a long one)
    fresh = RedisStore()  # a restart: a new process, the same Redis
    fresh._client = client
    s = SyncSettings(bill_artifact_full_sweep_days=7)
    assert await stl._candidate_mode(fresh, "fl", "2026f", force=False, settings=s) == "bulk"
    assert await stl._candidate_mode(fresh, "fl", "2026g", force=False, settings=s) == "full_sweep"  # another session


@pytest.mark.asyncio
@pytest.mark.parametrize("result, kw", [
    ({"candidate_mode": "bulk"}, {}),
    ({"candidate_mode": "full_walk_fallback"}, {}),
    ({"candidate_mode": "explicit_list"}, {}),
    ({"candidate_mode": "full_sweep", "status": "partial"}, {}),
    ({"candidate_mode": "full_sweep", "status": "failed"}, {}),
    ({"candidate_mode": "full_sweep", "stopped_early": "Jev down"}, {}),
    ({"candidate_mode": "full_sweep", "truncated": True}, {}),
    ({"candidate_mode": "full_sweep"}, {"dry_run": True}),
    ({"candidate_mode": "full_sweep"}, {"limit": 10}),
])
async def test_only_a_finished_unlimited_real_full_sweep_is_recorded(result, kw):
    store = _store(None)
    await stl._record_full_sweep(store, "fl", "2026f", result, limit=kw.get("limit"), dry_run=kw.get("dry_run", False))
    assert store._client.store == {}


# ---- the trigger and the route ---------------------------------------------------------------------------------------

@pytest.fixture
def trigger_env(monkeypatch):
    store = RedisStore()
    store._client = FakeRedisClient()
    from ddp_sync.services import redis_store as rs_module

    monkeypatch.setattr(rs_module, "_redis_store", store)
    holder = {"settings": SyncSettings(legbot_scrape_completion_trigger_enabled=True, bill_artifact_full_sweep_days=7)}
    monkeypatch.setattr(stl, "get_settings", lambda: holder["settings"])
    return store, holder


async def _trigger(**kw):
    return await stl.trigger_scraper_session_pipeline("fl", "2026F", ["bill_summary"], False, None,
                                                      include_concept_statements=False, require_trigger_enabled=False, **kw)


@pytest.mark.asyncio
async def test_the_trigger_sweeps_first_then_goes_bulk_for_a_week_and_sweeps_again(trigger_env):
    store, _ = trigger_env
    seen = []

    async def pipeline(*a, **kw):
        seen.append(kw["candidate_mode"])
        return {"bills_considered": 1, "candidate_mode": kw["candidate_mode"], "truncated": False}

    with patch("ddp_sync.pipelines.session_pipeline_runner.run_legbot_pipeline", new=pipeline):
        assert (await _trigger())["success"]
        assert (await _trigger())["success"]
        assert seen == ["full_sweep", "bulk"]  # the first run is the sweep; it was recorded; the second is bulk
        store._client.store[f"{LEGBOT_FULL_SWEEP_PREFIX}FL:2026F"] = (_now() - timedelta(days=8)).isoformat().encode()
        await _trigger()
        assert seen == ["full_sweep", "bulk", "full_sweep"]


@pytest.mark.asyncio
async def test_full_sweep_true_forces_a_sweep_even_when_one_ran_a_minute_ago(trigger_env):
    store, _ = trigger_env
    store._client.store[f"{LEGBOT_FULL_SWEEP_PREFIX}FL:2026F"] = _now().isoformat().encode()
    seen = []

    async def pipeline(*a, **kw):
        seen.append(kw["candidate_mode"])
        return {"candidate_mode": kw["candidate_mode"]}

    with patch("ddp_sync.pipelines.session_pipeline_runner.run_legbot_pipeline", new=pipeline):
        await _trigger()
        await _trigger(full_sweep=True)
    assert seen == ["bulk", "full_sweep"]


@pytest.mark.asyncio
async def test_an_explicit_bill_list_is_not_a_bulk_run_and_never_records_a_sweep(trigger_env):
    store, _ = trigger_env
    seen = []

    async def pipeline(*a, **kw):
        seen.append(kw["candidate_mode"])
        return {"candidate_mode": "explicit_list"}

    with patch("ddp_sync.pipelines.session_pipeline_runner.run_legbot_pipeline", new=pipeline):
        await _trigger(bill_candidates=[_bill(1)])
    assert seen == ["full_sweep"] and f"{LEGBOT_FULL_SWEEP_PREFIX}FL:2026F" not in store._client.store


def test_the_saved_request_holds_the_mode_flag_and_never_a_list_and_a_resume_sends_it_again():
    request = stl.session_run_request(
        artifact_types=["bill_summary"], include_org_research=False, limit=None, include_concept_statements=False,
        include_policy_statement=False, retry_failed=False, dry_run=False, bill_candidates=None,
        require_trigger_enabled=False, environment=None, full_sweep=True)
    assert request["full_sweep"] is True and request["bill_candidates"] is None
    with patch("ddp_sync.api.routes.triggers._resolve_batch_broker_target", return_value=(None, None)):
        assert stl._resume_kwargs(request)["full_sweep"] is True
        assert stl._resume_kwargs({**request, "full_sweep": None})["full_sweep"] is False
        old = {k: v for k, v in request.items() if k != "full_sweep"}  # a record saved before SYNC-281
        assert stl._resume_kwargs(old)["full_sweep"] is False


@pytest.mark.asyncio
async def test_a_background_bulk_run_saves_the_mode_not_the_list_and_a_resume_works_the_list_out_again(trigger_env):
    store, _ = trigger_env
    store._client.store[f"{LEGBOT_FULL_SWEEP_PREFIX}FL:2026F"] = _now().isoformat().encode()
    listed = [_row(1, _missing("bill_summary")), _row(2)]
    runs = []

    async def pipeline(*a, **kw):
        runs.append(kw["candidate_mode"])
        # what a real bulk run returns: one entry per bill it worked on, with the bill ids
        return {"bills_considered": 1, "candidate_mode": "bulk", "candidate_stats": {"mode": "bulk", "bulk_size": 1},
                "results": [{"gov_id": "HB 1", "bill_openstates_id": "00000000-0000-0000-0000-000000000001"}]}

    request = stl.session_run_request(
        artifact_types=["bill_summary"], include_org_research=False, limit=None, include_concept_statements=False,
        include_policy_statement=False, retry_failed=False, dry_run=False, bill_candidates=None,
        require_trigger_enabled=False, environment=None)
    record = stl.new_session_run_record("legbot-session-x", "fl", "2026F", request)
    kwargs = {"artifact_types": ["bill_summary"], "include_org_research": False, "limit": None,
              "include_concept_statements": False, "require_trigger_enabled": False, "full_sweep": False}
    with patch("ddp_sync.pipelines.session_pipeline_runner.run_legbot_pipeline", new=pipeline):
        await stl.run_session_pipeline_in_background("legbot-session-x", "fl", "2026F", record=record, **kwargs)
        saved = json.loads(store._client.store[f"{RedisStore.LEGBOT_SESSION_RUN_PREFIX}legbot-session-x"])
        assert saved["candidate_mode"] == "bulk" and saved["status"] == "completed"
        assert saved["request"]["bill_candidates"] is None  # the list was not saved into the request
        assert "00000000-0000-0000-0000-000000000001" not in json.dumps(saved["request"])
        assert saved["result"]["candidate_stats"]["bulk_size"] == 1
        # resumed: nothing but the request is used; the mode and the list are worked out again
        await stl.run_session_pipeline_in_background("legbot-session-x", "fl", "2026F", record=record, **kwargs)
    assert runs == ["bulk", "bulk"] and listed  # (two runs, each decided its own mode from Redis, not from the record)


# ---- the clients ---------------------------------------------------------------------------------------------------

def _mock_httpx(monkeypatch, handler):
    real = _REAL_CLIENT
    monkeypatch.setattr(broker_client.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **{k: v for k, v in kw.items()}))


@pytest.mark.asyncio
async def test_the_broker_client_sends_the_agreed_request_with_the_service_token(monkeypatch):
    seen = {}

    def handler(request):
        seen["url"], seen["auth"] = request.url, request.headers["authorization"]
        return httpx.Response(200, json=_page([_row(1, _missing("bill_summary"))]))

    _mock_httpx(monkeypatch, handler)
    body = await broker_client.list_bill_artifacts_needs_work(
        jurisdiction="FL", session_code="2026F", kinds=KINDS, after=7, limit=1000, include_covered=True,
        broker_api_base="http://broker", broker_api_token="tok")
    assert body["results"][0]["gov_id"] == "HB 1"
    assert seen["auth"] == "Bearer tok" and seen["url"].path == "/api/bill-artifacts/needs-work/"
    params = dict(seen["url"].params)
    assert params == {"jurisdiction": "FL", "session": "2026F", "kinds": "bill_summary,bill_pros_cons", "after": "7",
                      "limit": "1000", "include_covered": "true"}


@pytest.mark.asyncio
@pytest.mark.parametrize("handler", [
    lambda r: httpx.Response(404, text="Not Found"),
    lambda r: httpx.Response(200, text="<html>"),
    lambda r: httpx.Response(200, json=["not", "an", "object"]),
    lambda r: (_ for _ in ()).throw(httpx.ConnectTimeout("timed out")),
])
async def test_the_broker_client_raises_for_a_404_a_bad_body_or_a_timeout(monkeypatch, handler):
    _mock_httpx(monkeypatch, handler)
    with pytest.raises(BrokerClientError):
        await broker_client.list_bill_artifacts_needs_work(jurisdiction="FL", session_code="2026F", kinds=KINDS,
                                                           broker_api_base="http://broker", broker_api_token="t")


@pytest.mark.asyncio
async def test_the_session_count_uses_the_listers_filter_and_never_reads_a_failure_as_zero(monkeypatch):
    seen = []

    def handler(request):
        seen.append(dict(request.url.params))
        return httpx.Response(200, json={"pagination": {"total_items": 11875}, "results": [{}]})

    real = _REAL_CLIENT
    monkeypatch.setattr(local_openstates_client.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(local_openstates_client, "api_v3", lambda s, j=None: ("http://api", "k"))
    assert await local_openstates_client.count_current_session_bills("nj", session_code="222") == 11875
    lister = await _lister_params(monkeypatch)
    assert {k: seen[0][k] for k in ("jurisdiction", "session", "bill_types_only")} == \
        {k: lister[k] for k in ("jurisdiction", "session", "bill_types_only")}
    for bad in (httpx.Response(500), httpx.Response(200, json={"results": []}), httpx.Response(200, text="x")):
        monkeypatch.setattr(local_openstates_client.httpx, "AsyncClient",
                            lambda bad=bad, **kw: real(transport=httpx.MockTransport(lambda r, bad=bad: bad), **kw))
        with pytest.raises(local_openstates_client.CandidateListError):
            await local_openstates_client.count_current_session_bills("nj", session_code="222")


async def _lister_params(monkeypatch) -> dict:
    seen = []

    def handler(request):
        seen.append(dict(request.url.params))
        return httpx.Response(200, json={"results": [], "pagination": {"max_page": 1, "total_items": 0}})

    real = _REAL_CLIENT
    monkeypatch.setattr(local_openstates_client.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    await local_openstates_client.list_current_session_bill_candidates("nj", session_code="222", limit=None)
    return seen[0]


# ---- the upstream pairing (flag, default off) --------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_latest_versions_are_paged_by_cursor_and_a_failed_page_gives_no_partial_map(monkeypatch):
    pages = [{"results": [{"ocd_bill_id": "ocd-bill/aaa", "latest_version": {"note": "Enrolled", "date": "2026-03-01"}},
                          {"ocd_bill_id": "ocd-bill/bbb", "latest_version": None}], "next_after": "bbb"},
             {"results": [{"ocd_bill_id": "ocd-bill/ccc", "latest_version": {"note": "Introduced", "date": "2026-01-01"}}],
              "next_after": None}]
    get = AsyncMock(side_effect=pages)
    monkeypatch.setattr(local_openstates_client, "_get_json_with_retry", get)
    latest = await local_openstates_client.list_latest_versions("fl", "2026F", api_base="http://api", api_key="k")
    assert latest == {"aaa": {"note": "Enrolled", "date": "2026-03-01"}, "ccc": {"note": "Introduced", "date": "2026-01-01"}}
    assert get.await_args_list[0].args[0] == "http://api/ddp/legbot/latest-versions"
    assert get.await_args_list[1].args[1]["after"] == "bbb" and get.await_args_list[0].args[1]["session"] == "2026F"
    monkeypatch.setattr(local_openstates_client, "_get_json_with_retry", AsyncMock(side_effect=[pages[0], None]))
    assert await local_openstates_client.list_latest_versions("fl", "2026F", api_base="http://api") is None
    assert await local_openstates_client.list_latest_versions("fl", "2026F", api_base="") is None


def _pairing(monkeypatch, settings, *, enabled, latest):
    settings["value"] = SyncSettings(bill_artifact_bulk_audit_bills=0, bill_artifact_upstream_pairing_enabled=enabled)
    monkeypatch.setattr(bc, "api_v3", lambda s, j=None: ("http://api", "k"))
    lv = AsyncMock(return_value=latest)
    monkeypatch.setattr(bc, "list_latest_versions", lv)
    return lv


@pytest.mark.asyncio
async def test_upstream_pairing_is_off_by_default_and_adds_nothing(monkeypatch, settings):
    lv = _pairing(monkeypatch, settings, enabled=False, latest={})
    _fakes(monkeypatch, pages=[_page([_row(1), _row(2)])], count=2)
    built = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    lv.assert_not_awaited()
    assert built.candidates == [] and built.stats["upstream_newer"] is None
    assert SyncSettings().bill_artifact_upstream_pairing_enabled is False


@pytest.mark.asyncio
async def test_upstream_pairing_adds_a_bill_whose_latest_upstream_version_differs(monkeypatch, settings):
    same = {"note": "Introduced", "date": "2026-01-01T00:00:00"}
    newer = {"note": "Enrolled", "date": "2026-03-01"}
    _pairing(monkeypatch, settings, enabled=True,
             latest={"00000000-0000-0000-0000-000000000001": same, "00000000-0000-0000-0000-000000000002": newer})
    _fakes(monkeypatch, pages=[_page([_row(1), _row(2), _row(3, _missing("bill_summary"))])], count=3)
    built = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    assert [c["gov_id"] for c in built.candidates] == ["HB 3", "HB 2"]  # HB 1 is the same version; HB 2 has a newer one
    assert built.stats["upstream_newer"] == 1


@pytest.mark.asyncio
async def test_an_unreadable_upstream_never_fails_the_run(monkeypatch, settings):
    _pairing(monkeypatch, settings, enabled=True, latest=None)
    _fakes(monkeypatch, pages=[_page([_row(1, _missing("bill_summary"))])], count=1)
    built = await bc.build_bulk_candidates("fl", "2026F", KINDS, retry_failed=False)
    assert [c["gov_id"] for c in built.candidates] == ["HB 1"] and built.stats["upstream_newer"] is None


# ---- settings ---------------------------------------------------------------------------------------------------------

def test_the_new_settings_default_and_fail_safe(caplog):
    s = SyncSettings()
    assert (s.bill_artifact_full_sweep_days, s.bill_artifact_bulk_audit_bills) == (7, 50)
    assert _non_negative_int(None, default=7, name="X") == 7
    assert _non_negative_int(" ", default=7, name="X") == 7
    assert _non_negative_int("0", default=7, name="X") == 0  # an explicit 0 is a real value
    assert _non_negative_int("3", default=7, name="X") == 3
    with caplog.at_level(logging.WARNING):
        assert _non_negative_int("-1", default=7, name="X") == 7
        assert _non_negative_int("abc", default=7, name="X") == 7
