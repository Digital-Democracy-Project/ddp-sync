# ruff: noqa: F811 -- the fixtures are imported, as in the neighbouring tests
"""SYNC-275: `bill_no=HB1+HB2+...` is one entry's bill list in the scrape trigger, and the "remaining sessions not started"
alert is cut to a size the alert accepts (the second Michigan alert was refused above 8,000 characters)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines import openstates_scrape as scrape
from tests.test_sync_153_archive_after_scrape_only import (  # noqa: F401
    _pipeline_patches,
    manifest,
)
from tests.test_sync_181_full_reimport import _post, redis  # noqa: F401

BILLS = [f"HB{4000 + i}" for i in range(1016)]
CHUNKS = [BILLS[i:i + 254] for i in range(0, len(BILLS), 254)]  # 4 chunks of 254
ENTRY = "2025-2026 bill_no={}"


def _entry(chunk):
    return ENTRY.format("+".join(chunk))


def test_the_four_michigan_chunks_are_four_entries_not_1016(redis):
    # TestClient encodes the plus as %2B, the form the operator sends; the trigger decodes it back to a plus
    resp, bg = _post("ma", sessions=",".join(_entry(c) for c in CHUNKS))
    assert resp.status_code == 202, resp.text
    assert bg.await_args.kwargs["sessions"] == [_entry(c) for c in CHUNKS]
    assert len(CHUNKS) == 4 and all(len(c) == 254 for c in CHUNKS[:3])


def test_one_call_of_254_bills_is_one_entry(redis):
    resp, bg = _post("ma", sessions=_entry(CHUNKS[0]))
    assert resp.status_code == 202
    assert bg.await_args.kwargs["sessions"] == [_entry(CHUNKS[0])]


def test_the_old_comma_list_is_still_one_entry_per_item(redis):
    resp, bg = _post("ma", sessions=",".join(f"2025-2026 bill_no={b}" for b in BILLS[:5]))
    assert resp.status_code == 202
    assert bg.await_args.kwargs["sessions"] == [f"2025-2026 bill_no={b}" for b in BILLS[:5]]
    redis.data.clear()  # the first call's state lock
    resp, bg = _post("ma", sessions="34 bill_no=SB21")  # the single-bill form
    assert bg.await_args.kwargs["sessions"] == ["34 bill_no=SB21"]


def test_a_raw_plus_in_the_url_arrives_as_a_space_and_is_not_a_list(redis):
    """What an operator gets by typing `+` unencoded: the query decodes it to a space, so `bill_no=HB1 HB2` is the
    argument `HB2`, which is no key=value pair: a 400, never a silent one-bill run."""
    resp, bg = _post("ma", sessions="34 bill_no=HB1 HB2")
    assert resp.status_code == 400
    bg.assert_not_awaited()


@pytest.mark.parametrize("bad", [
    "34+35", "34 chamber=lower+upper", "34 bill_no=HB1++HB2", "34 bill_no=+HB1", "34 bill_no=HB1+", "34 bill_no=HB1+HB2;x",
    "34 bill_no=HB1+HB 2", "34 start=1+2", "34+bill_no=HB1",
])
def test_a_plus_anywhere_else_is_a_400(redis, bad):
    resp, bg = _post("ma", sessions=bad)
    assert resp.status_code == 400, (bad, resp.text)
    bg.assert_not_awaited()


def test_the_scraper_argument_is_the_comma_list():
    assert scrape.session_entry_arg("2025-2026 bill_no=HB1+HB2+HB3") == "session=2025-2026 bill_no=HB1,HB2,HB3"
    assert scrape.session_entry_arg("34 bill_no=SB21") == "session=34 bill_no=SB21"
    assert scrape.session_entry_arg("118 chamber=lower") == "session=118 chamber=lower"
    assert scrape.session_entry_arg(None) is None and scrape.session_entry_arg("") is None


@pytest.mark.asyncio
async def test_the_pipeline_runs_one_scrape_per_entry_with_the_comma_list(redis):
    seen = []

    async def _scrape(jurisdiction, session_arg, root, timeout_s=None, config=None):
        seen.append(session_arg)
        return {"success": True}

    p = _pipeline_patches([])
    with patch.object(scrape, "_run_scrape", new=_scrape), p[1], p[2], p[3], p[4]:
        await scrape.run_state_pipeline("mi", {}, {"enabled": True}, sessions=[_entry(c) for c in CHUNKS])
    assert seen == ["session=2025-2026 bill_no=" + ",".join(c) for c in CHUNKS]


def test_the_collector_command_carries_the_list_as_one_word():
    arg = scrape.session_entry_arg("2025-2026 bill_no=HB1+HB2")
    assert ["mi", *arg.split()] == ["mi", "session=2025-2026", "bill_no=HB1,HB2"]


# --- the alert -----------------------------------------------------------------------------------------------------


def test_a_long_not_started_list_is_cut_and_says_how_many():
    sessions = [f"2025-2026 bill_no=HB{i}" for i in range(1000)]
    text = cst._sessions_for_alert(sessions)
    assert len(text) <= 4100
    assert text.startswith("1000 sessions: ")
    shown = text.count("bill_no=")
    assert 0 < shown < 1000 and text.endswith(f"... and {1000 - shown} more")


def test_a_short_list_is_shown_whole():
    assert cst._sessions_for_alert(["a", "b"]) == "2 sessions: ['a', 'b']"


@pytest.mark.asyncio
async def test_the_alert_for_a_resume_that_failed_stays_under_8000():
    sessions = [f"2025-2026 bill_no=HB{i}" for i in range(1000)]
    record = {"jurisdiction": "mi", "session_arg": "session=2025-2026", "remaining_sessions": sessions}
    with patch.object(cst, "_resume_scrape_holding_state_lock",
                      new=AsyncMock(return_value={"success": False, "error": "load_failed: boom"})), \
            patch("ddp_sync.pipelines.openstates_scrape._alert_scrape_failure") as alert:
        await cst._resume_and_continue("mi-1", record)
    label, reason, _ = alert.call_args.args
    assert len(reason) < 6000 and len(label) + len(reason) < 8000
    assert "1000 sessions" in reason and "more" in reason


@pytest.mark.asyncio
async def test_the_alert_when_the_continuation_cannot_run_stays_under_8000():
    sessions = [f"2025-2026 bill_no=HB{i}" for i in range(1000)]
    record = {"jurisdiction": "mi", "session_arg": "session=2025-2026", "remaining_sessions": sessions}
    with patch.object(cst, "_resume_scrape_holding_state_lock", new=AsyncMock(return_value={"success": True})), \
            patch("ddp_sync.scheduler.get_scheduler", return_value=None), \
            patch("ddp_sync.pipelines.openstates_scrape.run_state_pipeline", new=AsyncMock(side_effect=RuntimeError("busy"))), \
            patch("ddp_sync.pipelines.openstates_scrape._alert_scrape_failure") as alert:
        await cst._resume_and_continue("mi-1", record)
    reason = alert.call_args.args[1]
    assert len(reason) < 6000 and "1000 sessions" in reason and "busy" in reason
