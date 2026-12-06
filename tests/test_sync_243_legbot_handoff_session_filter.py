"""SYNC-243: the post-archive LegBot hand-off keeps only sessions that start in 2027 or later or have not ended.

2026-12-05: the resumed Rhode Island archive handed LegBot the whole finished 2026 session (3,016 bills, ~30 h), US 119
(20,371 bills) and Michigan 2025-26 (4,381). The stand-in manifest has no Rhode Island, so the RI-shaped case (a finished 2026 session) runs under "ma", an enrolled state.
The clock is pinned (TODAY) so no test depends on the real date.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
import structlog

from ddp_sync.config import SyncSettings
from ddp_sync.pipelines.openstates_archive import _maybe_trigger_legbot_for_archive

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")

TODAY = date(2026, 12, 5)
OA = "ddp_sync.pipelines.openstates_archive"


def _session(code, start, end):
    return SimpleNamespace(identifier=code, start_date=start, end_date=end)


def _info(*sessions):
    return SimpleNamespace(sessions=list(sessions))


@pytest.fixture(autouse=True)
def _pin_clock(monkeypatch):
    monkeypatch.setattr(f"{OA}._today_utc", lambda: TODAY)


def _settings(**overrides) -> SyncSettings:
    defaults = dict(
        legbot_scrape_completion_trigger_enabled=True,
        legbot_scrape_completion_trigger_artifact_types=["bill_summary"],
        legbot_scrape_completion_trigger_limit=10,
        legbot_scrape_completion_trigger_include_concept_statements=False,
        legbot_scrape_completion_trigger_resolution_max_bills=500,
        cams_api_token="fake-mac-cams-token",
    )
    defaults.update(overrides)
    return SyncSettings(**defaults)


def _ec2_settings():
    return _settings(
        cams_api_token="",
        rds_openstates_api_base="http://10.0.0.9:8002",
        rds_openstates_api_key="fake",
        mac_ddp_sync_base_url="http://10.0.0.8:8001",
        mac_ddp_sync_api_key="fake",
    )


async def _run(monkeypatch, jurisdiction, touched, info, settings=None, fetch_raises=None):
    """Runs the hook on the Mac path; returns (in-process trigger mock, wireguard mock)."""
    monkeypatch.setattr(f"{OA}.get_settings", lambda: settings or _settings())
    fetch = AsyncMock(return_value=info, side_effect=fetch_raises)
    with (
        patch("ddp_sync.services.local_openstates_client.resolve_touched_sessions", new=AsyncMock(return_value=touched)),
        patch("ddp_sync.ingestion.sources.openstates.OpenStatesSource.fetch_jurisdiction", new=fetch),
        patch("ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
              new=AsyncMock(return_value={"success": True})) as trig,
        patch(f"{OA}._trigger_legbot_session_via_mac_wireguard", new=AsyncMock()) as wg,
    ):
        await _maybe_trigger_legbot_for_archive(jurisdiction, datetime.now(timezone.utc))
    return trig, wg


def _codes(mock, idx=1):
    return [c.args[idx] for c in mock.await_args_list]


@pytest.mark.asyncio
async def test_finished_whole_2026_session_dropped_and_logged(monkeypatch):
    with structlog.testing.capture_logs() as logs:
        trig, _ = await _run(monkeypatch, "ma", ["2026"], _info(_session("2026", "2026-01-06", "2026-06-30")))
    trig.assert_not_awaited()
    dropped = [l for l in logs if l["event"] == "archiver_triggered_legbot_session_dropped_finished"]
    assert len(dropped) == 1 and dropped[0]["jurisdiction"] == "ma" and dropped[0]["session_code"] == "2026"


@pytest.mark.asyncio
async def test_finished_mi_2025_2026_dropped(monkeypatch):
    trig, _ = await _run(monkeypatch, "mi", ["2025-2026"], _info(_session("2025-2026", "2025-01-08", "2026-12-04")))
    trig.assert_not_awaited()


@pytest.mark.asyncio
async def test_finished_us_119_dropped(monkeypatch):
    trig, _ = await _run(monkeypatch, "us", ["119"], _info(_session("119", "2025-01-03", "2026-01-03")))
    trig.assert_not_awaited()


@pytest.mark.asyncio
async def test_not_ended_session_kept_including_ends_today(monkeypatch):
    trig, _ = await _run(
        monkeypatch, "va", ["2026", "2026S1"],
        _info(_session("2026", "2026-01-14", "2026-12-31"), _session("2026S1", "2026-12-01", "2026-12-05")),
    )
    assert _codes(trig) == ["2026", "2026S1"]


@pytest.mark.asyncio
async def test_blank_end_date_kept(monkeypatch):
    trig, _ = await _run(monkeypatch, "va", ["2026"], _info(_session("2026", "2026-01-14", "")))
    assert _codes(trig) == ["2026"]


@pytest.mark.asyncio
async def test_2027_or_later_start_kept_even_when_dated_and_past(monkeypatch):
    # the clock is pinned at 2026-12-05, so an end date before it still must not drop a session starting in 2027
    trig, _ = await _run(monkeypatch, "va", ["2027"], _info(_session("2027", "2027-01-13", "2026-01-01")))
    assert _codes(trig) == ["2027"]


@pytest.mark.asyncio
async def test_2026_dec_31_start_with_past_end_is_dropped(monkeypatch):
    trig, _ = await _run(monkeypatch, "va", ["2026"], _info(_session("2026", "2026-12-31", "2026-12-01")))
    trig.assert_not_awaited()


@pytest.mark.asyncio
async def test_only_open_sessions_of_a_mixed_batch_are_handed_off(monkeypatch):
    trig, _ = await _run(
        monkeypatch, "va", ["2025", "2026"],
        _info(_session("2025", "2025-01-01", "2025-12-31"), _session("2026", "2026-01-01", "")),
    )
    assert _codes(trig) == ["2026"]


@pytest.mark.asyncio
async def test_unreadable_end_date_dropped_and_logged_as_error(monkeypatch):
    with structlog.testing.capture_logs() as logs:
        trig, _ = await _run(monkeypatch, "ma", ["2026"], _info(_session("2026", "2026-01-06", "not-a-date")))
    trig.assert_not_awaited()
    errs = [l for l in logs if l["event"] == "archiver_triggered_legbot_session_dropped_dates_unreadable"]
    assert len(errs) == 1 and errs[0]["log_level"] == "error" and errs[0]["session_code"] == "2026"


@pytest.mark.asyncio
async def test_session_list_unavailable_drops_all_and_logs(monkeypatch):
    with structlog.testing.capture_logs() as logs:
        trig, _ = await _run(monkeypatch, "ma", ["2026"], None)
    trig.assert_not_awaited()
    assert any(l["event"] == "archiver_triggered_legbot_session_dropped_dates_unreadable" for l in logs)


@pytest.mark.asyncio
async def test_session_list_fetch_raising_drops_and_never_propagates(monkeypatch):
    trig, _ = await _run(monkeypatch, "ma", ["2026"], None, fetch_raises=RuntimeError("boom"))
    trig.assert_not_awaited()


@pytest.mark.asyncio
async def test_session_missing_from_the_list_is_dropped(monkeypatch):
    trig, _ = await _run(monkeypatch, "ma", ["2026"], _info(_session("2025", "2025-01-01", "")))
    trig.assert_not_awaited()


@pytest.mark.asyncio
async def test_wireguard_path_gets_the_same_filter(monkeypatch):
    _, wg = await _run(
        monkeypatch, "us", ["118", "119"],
        _info(_session("118", "2023-01-03", "2024-01-03"), _session("119", "2025-01-03", "")),
        settings=_ec2_settings(),
    )
    assert _codes(wg) == ["119"]


@pytest.mark.asyncio
async def test_wireguard_path_drops_a_finished_session(monkeypatch):
    _, wg = await _run(
        monkeypatch, "us", ["119"], _info(_session("119", "2025-01-03", "2026-01-03")), settings=_ec2_settings()
    )
    wg.assert_not_awaited()


@pytest.mark.asyncio
async def test_enrolled_state_current_session_still_handed_off_with_same_arguments(monkeypatch):
    trig, _ = await _run(monkeypatch, "va", ["2026"], _info(_session("2026", "2026-01-14", "")))
    trig.assert_awaited_once_with("VA", "2026", ["bill_summary"], False, 10, include_concept_statements=False)


@pytest.mark.asyncio
async def test_not_enrolled_state_still_skips_before_any_session_lookup(monkeypatch):
    monkeypatch.setattr(f"{OA}.get_settings", lambda: _settings())
    with (
        patch("ddp_sync.services.local_openstates_client.resolve_touched_sessions", new=AsyncMock()) as resolve,
        patch("ddp_sync.ingestion.sources.openstates.OpenStatesSource.fetch_jurisdiction", new=AsyncMock()) as fetch,
    ):
        await _maybe_trigger_legbot_for_archive("al", datetime.now(timezone.utc))
    resolve.assert_not_awaited()
    fetch.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("start", ["2027", "2027-invalid", "2027-02-30", 2027])
async def test_malformed_future_looking_start_date_is_dropped_and_logged(monkeypatch, start):
    with structlog.testing.capture_logs() as logs:
        trig, _ = await _run(monkeypatch, "ma", ["2027"], _info(_session("2027", start, "")))
    trig.assert_not_awaited()
    assert any(l["event"] == "archiver_triggered_legbot_session_dropped_dates_unreadable" for l in logs)


@pytest.mark.asyncio
async def test_non_string_end_date_is_dropped_never_raises(monkeypatch):
    trig, _ = await _run(monkeypatch, "ma", ["2026"], _info(_session("2026", "2026-01-01", 20261231)))
    trig.assert_not_awaited()


@pytest.mark.asyncio
async def test_unreadable_sessions_collection_is_dropped_never_raises(monkeypatch):
    trig, _ = await _run(monkeypatch, "ma", ["2026"], SimpleNamespace(sessions=7))
    trig.assert_not_awaited()
