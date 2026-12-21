"""SYNC-283: the Mac ddp-sync log must be able to show whether a session run happened and which bills it listed.

Rotation with 14 days kept, the candidate fields on the run's start and end lines, one `session_pipeline_bill_skipped` line per
bill dropped before the ensure call, and a line for a received hand-off. Every broker and api-v3 answer is a fake."""

from __future__ import annotations

import logging
from logging.handlers import TimedRotatingFileHandler
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog
from structlog.testing import capture_logs

from ddp_sync import app as app_module
from ddp_sync.config import SyncSettings
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.services import local_openstates_client as client
from ddp_sync.services.broker_client import BrokerClientError
from ddp_sync.services.local_openstates_client import BillLightRead
from ddp_sync.services.replica_freshness import FreshnessResult

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")

SPR = "ddp_sync.pipelines.session_pipeline_runner"
_VERSION = {"version_date": "2027-01-05", "version_note": "Introduced", "bill_title": "A bill",
            "chamber_classification": "lower", "jurisdiction_classification": "state"}


def _candidate(n: int) -> dict:
    return {"gov_id": f"LC {n}", "bill_openstates_id": f"a042e904-0000-0000-0000-{n:012d}", "session_code": "2027",
            "live_url_fallback": "u"}


def _events(logs, name):
    return [e for e in logs if e["event"] == name]


# --- rotation (acceptance 1) ----------------------------------------------------------------------------------------------


@pytest.fixture
def restore_logging():
    root = logging.getLogger()
    saved_handlers, saved_level = list(root.handlers), root.level
    saved_structlog = structlog.get_config()
    yield
    for handler in list(root.handlers):
        if handler not in saved_handlers:
            root.removeHandler(handler)
            handler.close()
    root.handlers[:] = saved_handlers
    root.setLevel(saved_level)
    structlog.configure(**saved_structlog)


def test_log_file_rotates_at_midnight_keeping_the_configured_days(tmp_path, restore_logging):
    logging.getLogger().handlers.clear()
    log_file = tmp_path / "logs" / "app.log"
    app_module._configure_logging("INFO", str(log_file), 14)
    [handler] = [h for h in logging.getLogger().handlers if isinstance(h, TimedRotatingFileHandler)]
    assert (handler.when, handler.backupCount) == ("MIDNIGHT", 14)
    assert handler.baseFilename == str(log_file)


def test_the_file_holds_the_pipelines_structlog_lines_and_the_standard_library_lines(tmp_path, restore_logging):
    logging.getLogger().handlers.clear()
    log_file = tmp_path / "app.log"
    app_module._configure_logging("INFO", str(log_file), 14)
    structlog.get_logger().info("session_pipeline_run_start", run_id="r1", candidate_mode="bulk")
    logging.getLogger("ddp_sync.other").info("a stdlib line")
    for handler in logging.getLogger().handlers:
        handler.flush()
    text = log_file.read_text()
    assert "session_pipeline_run_start" in text and "candidate_mode=bulk" in text
    assert "a stdlib line" in text


def test_the_file_is_installed_even_when_the_root_logger_already_has_a_handler(tmp_path, restore_logging):
    root = logging.getLogger()
    root.handlers[:] = [logging.StreamHandler()]  # a host that configured logging first makes basicConfig a no-op
    log_file = tmp_path / "app.log"
    app_module._configure_logging("INFO", str(log_file), 14)
    structlog.get_logger().info("session_pipeline_run_start", run_id="r2")
    for handler in root.handlers:
        handler.flush()
    assert any(isinstance(h, TimedRotatingFileHandler) for h in root.handlers)
    assert "session_pipeline_run_start" in log_file.read_text()


def test_no_log_file_changes_nothing(restore_logging):
    logging.getLogger().handlers.clear()
    before = structlog.get_config()["logger_factory"]
    app_module._configure_logging("INFO")
    assert not any(isinstance(h, TimedRotatingFileHandler) for h in logging.getLogger().handlers)
    assert structlog.get_config()["logger_factory"] is before


def test_the_settings_default_is_off_and_14_days():
    s = SyncSettings()
    assert (s.log_file, s.log_backup_days) == ("", 14)


# --- the run's start and end lines (acceptance 2 and 3) -------------------------------------------------------------------


async def _run(candidates=None, lister=None, **kwargs):
    spr._legbot_line = None
    spr._check_line = None
    lister = lister or AsyncMock(return_value=[_candidate(1)])
    with patch(f"{SPR}.list_current_session_bill_candidates", new=lister), \
            patch(f"{SPR}.get_bill_light_read", new=AsyncMock(return_value=BillLightRead(None, None))), \
            patch(f"{SPR}.get_bill_artifacts", new=AsyncMock(return_value=None)), \
            patch(f"{SPR}.get_current_version_identity", new=AsyncMock(return_value=_VERSION)), \
            patch(f"{SPR}.get_archived_bill_text", new=AsyncMock(return_value="text " * 200)), \
            patch(f"{SPR}.ensure_bill_exists", new=AsyncMock()), \
            patch(f"{SPR}.generate_and_store_bill_artifact", new=AsyncMock(return_value={"status": "complete"})), \
            patch(f"{SPR}.get_settings", return_value=SyncSettings(replica_freshness_check_enabled=False)), \
            capture_logs() as logs:
        summary = await spr.run_legbot_pipeline("fl", "2027", ["bill_summary"], False, 10 if candidates is None else None,
                                                include_concept_statements=False, retry_failed=False,
                                                bill_candidates=candidates, **kwargs)
    return summary, logs


@pytest.mark.asyncio
async def test_run_start_names_the_candidate_mode_asked_for_and_the_session():
    _summary, logs = await _run(candidate_mode="bulk")
    [start] = _events(logs, "session_pipeline_run_start")
    assert (start["candidate_mode"], start["session_code"]) == ("bulk", "2027")


@pytest.mark.asyncio
async def test_run_start_says_explicit_list_when_the_caller_named_the_bills():
    _summary, logs = await _run(candidates=[_candidate(1)])
    [start] = _events(logs, "session_pipeline_run_start")
    assert start["candidate_mode"] == "explicit_list"


@pytest.mark.asyncio
async def test_run_end_carries_what_the_listing_saw():
    async def lister(jurisdiction, session_code, **kwargs):
        kwargs["listing_stats"].update(pages_fetched=3, duplicates_dropped=2, unique_candidates=2,
                                       api_reported_total_items=2)
        return [_candidate(1), _candidate(2)]

    _summary, logs = await _run(lister=lister)
    [end] = _events(logs, "session_pipeline_run_end")
    # listed = what api-v3 returned (2 unique + 2 repeats), not what the run went on to process
    assert (end["candidates_listed"], end["unique_candidates"], end["duplicates_dropped"], end["pages_fetched"],
            end["api_reported_total_items"], end["candidate_mode"]) == (4, 2, 2, 3, 2, "full_sweep")
    assert not _events(logs, "session_pipeline_candidates_short_of_api_total")


@pytest.mark.asyncio
async def test_a_listing_short_of_the_api_total_warns_with_both_numbers():
    async def lister(jurisdiction, session_code, **kwargs):
        kwargs["listing_stats"].update(pages_fetched=2, duplicates_dropped=1, unique_candidates=1, api_reported_total_items=3)
        return [_candidate(1)]

    _summary, logs = await _run(lister=lister, )
    # a run with a limit never compares: it was told to stop early
    assert not _events(logs, "session_pipeline_candidates_short_of_api_total")
    spr._legbot_line = None
    with patch(f"{SPR}.list_current_session_bill_candidates", new=lister), \
            patch(f"{SPR}.get_settings", return_value=SyncSettings(replica_freshness_check_enabled=False)), \
            patch(f"{SPR}._process_bill", new=AsyncMock(return_value={"gov_id": "LC 1"})), \
            capture_logs() as logs:
        await spr.run_legbot_pipeline("fl", "2027", ["bill_summary"], False, None, include_concept_statements=False,
                                      retry_failed=False)
    [warn] = _events(logs, "session_pipeline_candidates_short_of_api_total")
    assert (warn["unique_candidates"], warn["api_reported_total_items"], warn["missing"]) == (1, 3, 2)
    assert warn["log_level"] == "warning"


def _page(ids, total, max_page):
    response = MagicMock(status_code=200)
    response.json.return_value = {
        "results": [{"id": f"ocd-bill/{i}", "identifier": f"HB {n}", "sources": []} for n, i in ids],
        "pagination": {"max_page": max_page, "total_items": total}}
    return response


@pytest.mark.asyncio
async def test_the_real_lister_fills_listing_stats_without_changing_what_it_returns():
    pages = [_page([(1, "u1"), (2, "u2")], 3, 2), _page([(2, "u2")], 3, 2)]  # u2 repeats across pages: a sort tie
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=pages)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=mock_client)
    cm.__aexit__ = AsyncMock(return_value=False)
    settings = MagicMock(local_openstates_api_base="http://x", local_openstates_api_key="k", rds_openstates_api_base="",
                         rds_openstates_api_key="")
    stats: dict = {}
    with patch(f"{client.__name__}.get_settings", return_value=settings), patch(f"{client.__name__}.httpx.AsyncClient",
                                                                              return_value=cm):
        result = await client.list_current_session_bill_candidates("fl", session_code="2027", limit=None,
                                                                   listing_stats=stats)
    assert [c["gov_id"] for c in result] == ["HB 1", "HB 2"]
    assert stats == {"pages_fetched": 2, "duplicates_dropped": 1, "unique_candidates": 2, "api_reported_total_items": 3}


# --- the per-bill skip line (acceptance 4) --------------------------------------------------------------------------------


async def _one_bill(*, light=None, coverage=None, version=_VERSION, ensure=None, freshness=None,
                    freshness_on=False, allowed=True):
    spr._legbot_line = None
    spr._check_line = None
    settings = SyncSettings(replica_freshness_check_enabled=freshness_on, replica_freshness_content_check_enabled=True)
    with patch(f"{SPR}.get_bill_light_read", new=AsyncMock(return_value=light or BillLightRead(None, None))), \
            patch(f"{SPR}.get_bill_artifacts", new=coverage or AsyncMock(return_value=None)), \
            patch(f"{SPR}.get_current_version_identity", new=AsyncMock(return_value=version)), \
            patch(f"{SPR}.get_archived_bill_text", new=AsyncMock(return_value="text " * 200)), \
            patch(f"{SPR}.ensure_bill_exists", new=ensure or AsyncMock()), \
            patch(f"{SPR}.check_bill_version_freshness", new=AsyncMock(return_value=freshness)), \
            patch(f"{SPR}._ensure_retry_sleep", new=AsyncMock()), \
            patch(f"{SPR}._legbot_allowed_codes", return_value={"FL"} if allowed else set()), \
            patch(f"{SPR}.generate_and_store_bill_artifact", new=AsyncMock(return_value={"status": "complete"})), \
            patch(f"{SPR}.get_settings", return_value=settings), \
            capture_logs() as logs:
        summary = await spr.run_legbot_pipeline("fl", "2027", ["bill_summary"], False, None,
                                                include_concept_statements=False, retry_failed=False,
                                                bill_candidates=[_candidate(1)])
    return summary, _events(logs, "session_pipeline_bill_skipped")


@pytest.mark.asyncio
async def test_a_bill_that_goes_through_has_no_skip_line():
    _summary, skipped = await _one_bill()
    assert skipped == []


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["no_version", "no_text", "text_too_short"])
async def test_an_empty_bill_logs_one_skip_line_with_its_gov_id(reason):
    _summary, skipped = await _one_bill(light=BillLightRead(reason, None))
    [line] = skipped
    assert (line["gov_id"], line["reason"]) == ("LC 1", f"empty_bill:{reason}")


@pytest.mark.asyncio
async def test_a_jurisdiction_off_the_allowlist_logs_one_skip_line():
    _summary, skipped = await _one_bill(allowed=False)
    [line] = skipped
    assert (line["gov_id"], line["reason"]) == ("LC 1", "jurisdiction_not_on_allowlist")


@pytest.mark.asyncio
async def test_a_replica_not_fresh_bill_logs_one_skip_line_with_the_detail():
    _summary, skipped = await _one_bill(freshness_on=True, freshness=FreshnessResult(is_fresh=False, reason="hash differs"))
    [line] = skipped
    assert (line["gov_id"], line["reason"], line["detail"]) == ("LC 1", "replica_not_fresh", "hash differs")


@pytest.mark.asyncio
async def test_a_failed_coverage_read_logs_one_skip_line():
    _summary, skipped = await _one_bill(coverage=AsyncMock(side_effect=BrokerClientError("down")))
    [line] = skipped
    assert (line["gov_id"], line["reason"]) == ("LC 1", "coverage_check_failed")


@pytest.mark.asyncio
async def test_a_bill_with_no_version_identity_logs_one_skip_line_not_one_per_piece():
    _summary, skipped = await _one_bill(version=None)
    [line] = skipped
    assert (line["gov_id"], line["reason"]) == ("LC 1", "no_version_identity")


@pytest.mark.asyncio
async def test_an_ensure_that_fails_after_its_retries_logs_one_skip_line():
    _summary, skipped = await _one_bill(ensure=AsyncMock(side_effect=BrokerClientError("boom")))
    [line] = skipped
    assert (line["gov_id"], line["reason"]) == ("LC 1", "ensure_failed")


@pytest.mark.asyncio
async def test_the_older_skip_events_are_still_written_beside_the_new_line():
    _summary, logs = await _run(candidates=[_candidate(1)])
    assert not _events(logs, "session_pipeline_bill_skipped")
    with patch(f"{SPR}.get_bill_light_read", new=AsyncMock(return_value=BillLightRead("no_text", None))), \
            patch(f"{SPR}.get_settings", return_value=SyncSettings(replica_freshness_check_enabled=False)), \
            capture_logs() as logs:
        spr._legbot_line = None
        await spr.run_legbot_pipeline("fl", "2027", ["bill_summary"], False, None, include_concept_statements=False,
                                      retry_failed=False, bill_candidates=[_candidate(1)])
    assert _events(logs, "skipped_empty_bill") and _events(logs, "session_pipeline_bill_skipped")


# --- the hand-off received on this host (acceptance 5) --------------------------------------------------------------------


def _route_client():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from ddp_sync.api.auth import api_key_auth
    from ddp_sync.api.routes.triggers import router

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    return TestClient(app)


_BODY = {"jurisdiction_iso2": "sc", "session_code": "2027-2028", "artifact_types": ["bill_summary"],
         "include_org_research": False, "include_concept_statements": False, "retry_failed": False, "limit": 10}


def test_a_received_hand_off_is_logged_with_its_outcome_even_when_no_run_starts(caplog):
    refused = {"success": False, "error": "trigger_disabled"}
    with caplog.at_level(logging.INFO), patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
            new=AsyncMock(return_value=refused)):
        response = _route_client().post("/trigger/bill-artifact-generation", json=_BODY,
                                        headers={"X-DDP-Automated-Trigger": "true"})
    assert response.status_code == 200
    received = [r.getMessage() for r in caplog.records if "archiver_triggered_legbot_received " in r.getMessage()]
    result = [r.getMessage() for r in caplog.records if "archiver_triggered_legbot_received_result" in r.getMessage()]
    assert len(received) == 1 and "jurisdiction=sc" in received[0] and "session_codes=['2027-2028']" in received[0]
    assert "automated=True" in received[0]
    assert len(result) == 1 and "outcome=dropped" in result[0] and "error=trigger_disabled" in result[0]


def test_a_received_hand_off_that_starts_a_run_logs_accepted_with_the_run_id(caplog):
    ok = {"success": True, "run_id": "abc123"}
    with caplog.at_level(logging.INFO), patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline", new=AsyncMock(return_value=ok)):
        response = _route_client().post("/trigger/bill-artifact-generation", json=_BODY)
    assert response.status_code == 200
    [result] = [r.getMessage() for r in caplog.records if "archiver_triggered_legbot_received_result" in r.getMessage()]
    assert "outcome=accepted" in result and "run_id=abc123" in result
