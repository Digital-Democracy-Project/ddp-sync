"""SYNC-289: the empty-bill skip (SYNC-241) is kept exactly, and made visible: the old `no_text` is split by what the same
api-v3 answer shows (`newest_text_pending`, `text_not_exposed`, `no_text`), the run summary names the skipped bills (up to 50
per reason), and one alert goes out when more than 10% of a walk (at least 20 bills) was skipped. One rule, no state in it."""

from __future__ import annotations

import pytest

from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.services.local_openstates_client import empty_bill_reason
from tests.test_sync_241_empty_bill_catch import (
    REAL,
    _bill,
    _candidate,
    _chars,
    _Run,
    _version,
)

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")


def _unplaced(archived_text, note="A3009"):
    """An unplaced version as api-v3 returns it: no link raw_text, the stored text in `archived_raw_text` (the New York shape)."""
    return {"note": note, "date": "", "links": [{"url": f"https://x/{note}"}], "archived_raw_text": archived_text}


# ---- classification (acceptance 1)
def test_a_newest_version_with_no_document_while_an_older_one_has_text_is_newest_text_pending():  # Ohio SB 120 shape
    assert empty_bill_reason(_bill(_version(REAL, "As Reported"), _version(None, "As Passed by the House"))) == "newest_text_pending"


def test_a_newest_version_whose_text_is_only_archived_is_text_not_exposed():  # New York shape
    assert empty_bill_reason(_bill(_unplaced(REAL))) == "text_not_exposed"
    assert empty_bill_reason(_bill(_unplaced(REAL, "A3009"), _unplaced(REAL, "A3009A"))) == "text_not_exposed"


def test_text_not_exposed_wins_over_an_older_version_with_text():
    assert empty_bill_reason(_bill(_version(REAL, "Old"), _unplaced(REAL))) == "text_not_exposed"


def test_no_text_anywhere_is_no_text():  # DC shape: the only documents are errors, so no raw_text
    assert empty_bill_reason(_bill(_version(None, "A"), _version(None, "B"))) == "no_text"
    assert empty_bill_reason(_bill(_version(None, "A"), _unplaced(None))) == "no_text"
    assert empty_bill_reason(_bill(_version("   ", "A"), _unplaced("of 1\nof 1"))) == "no_text"  # unreadable is not text


def test_an_older_version_with_only_archived_text_still_counts_as_text_elsewhere():
    assert empty_bill_reason(_bill(_unplaced(REAL, "A3009"), _version(None, "Introduced"))) == "newest_text_pending"


def test_the_old_reasons_and_the_pass_are_unchanged():
    assert empty_bill_reason(_bill()) == "no_version"
    assert empty_bill_reason(_bill(_version("of 1\n(no text)\nof 1"))) == "text_too_short"
    assert empty_bill_reason(_bill(_version(_chars(48)))) is None
    assert empty_bill_reason(_bill(_version(None, "A"), _version(REAL, "B"))) is None


# ---- the skip itself is unchanged (acceptance 2)
@pytest.mark.asyncio
async def test_the_same_bills_are_skipped_and_nothing_else_is_reached_over_a_mixed_list():
    reasons = {1: "newest_text_pending", 2: "text_not_exposed", 3: "no_text", 4: "no_version", 5: "text_too_short"}
    ids = {_candidate(n)["bill_openstates_id"]: r for n, r in reasons.items()}
    run = _Run(ids)
    summary = await run(candidates=[_candidate(n) for n in range(1, 8)])
    by_id = {r["gov_id"]: r for r in summary["results"]}
    assert {g for g, r in by_id.items() if r["skipped_empty_bill"]} == {f"LC {n}" for n in reasons}
    assert summary["bills_skipped_empty"] == 5
    for n, reason in reasons.items():
        bill = by_id[f"LC {n}"]
        assert bill["skipped_empty_bill"] == reason and spr._bill_outcome(bill) == "skipped"
        assert (bill["artifacts_generated"], bill["artifacts_failed"], bill["error"]) == ([], [], None)
    assert run.generate.await_count == 2  # LC 6 and LC 7 only, as before
    run.version.assert_awaited()  # for those two; the five never reached it (next assert counts)
    assert run.version.await_count == 2 and run.ensure.await_count == 2


# ---- the summary (acceptance 3)
@pytest.mark.asyncio
async def test_the_summary_counts_per_reason_and_names_the_bills():
    ids = {_candidate(1)["bill_openstates_id"]: "newest_text_pending", _candidate(2)["bill_openstates_id"]: "text_not_exposed",
           _candidate(3)["bill_openstates_id"]: "text_not_exposed"}
    summary = await _Run(ids)(candidates=[_candidate(n) for n in range(1, 5)])
    assert summary["bills_skipped_empty"] == 3
    assert summary["skipped_empty_by_reason"] == {"newest_text_pending": 1, "text_not_exposed": 2}
    assert summary["skipped_empty_bills"] == {"newest_text_pending": ["LC 1"], "text_not_exposed": ["LC 2", "LC 3"]}
    assert summary["skipped_empty_more"] == 0


@pytest.mark.asyncio
async def test_a_run_with_no_empty_bill_keeps_its_summary_as_before():
    summary = await _Run({})(candidates=[_candidate(1)])
    assert not any(k.startswith("skipped_empty_") for k in summary)


def test_at_most_50_ids_per_reason_and_the_rest_counted():
    results = [{"gov_id": f"B {i}", "skipped_empty_bill": "text_not_exposed"} for i in range(60)]
    results += [{"gov_id": f"C {i}", "skipped_empty_bill": "no_text"} for i in range(3)] + [{"gov_id": "ok"}]
    by_reason, bills, more = spr._empty_skip_report(results)
    assert by_reason == {"text_not_exposed": 60, "no_text": 3}
    assert bills["text_not_exposed"] == [f"B {i}" for i in range(50)] and len(bills["no_text"]) == 3
    assert more == 10


# ---- the alert (acceptance 4)
@pytest.fixture
def alerts(monkeypatch):
    sent = []
    monkeypatch.setattr(spr, "post_alert", lambda text, **kw: sent.append((text, kw)) or True)
    return sent


async def _walk(total, skipped, reason="text_not_exposed", **kw):
    ids = {_candidate(n)["bill_openstates_id"]: reason for n in range(1, skipped + 1)}
    return await _Run(ids)(candidates=[_candidate(n) for n in range(1, total + 1)], **kw)


@pytest.mark.asyncio
async def test_an_alert_above_ten_percent_names_the_run_counts_and_first_ten_bills(alerts):
    await _walk(100, 11)
    [(text, kw)] = alerts
    assert "11 of 100" in text and "text_not_exposed 11" in text and "FL 2027" in text
    first = text.split("First bills: ")[1].split(". ")[0].split(", ")
    assert first == [f"LC {n}" for n in range(1, 11)]
    assert kw["source"] == "legbot.empty_skips" and kw["dedupe_key"].startswith("legbot_empty_skips:")


@pytest.mark.asyncio
@pytest.mark.parametrize("total,skipped", [(100, 10), (100, 9), (19, 19), (20, 2)])
async def test_no_alert_at_or_below_ten_percent_or_under_twenty_bills(alerts, total, skipped):
    await _walk(total, skipped)
    assert alerts == []


async def _walk_mixed(total, **n_by_reason):
    ids, n = {}, 0
    for reason, count in n_by_reason.items():
        for _ in range(count):
            n += 1
            ids[_candidate(n)["bill_openstates_id"]] = reason
    return await _Run(ids)(candidates=[_candidate(k) for k in range(1, total + 1)])


@pytest.mark.asyncio
async def test_a_walk_of_only_no_version_shells_raises_no_alert_but_is_still_reported(alerts):  # the US 119 shape: 245 of 333
    summary = await _walk_mixed(333, no_version=245)
    assert alerts == []
    assert summary["skipped_empty_by_reason"] == {"no_version": 245} and summary["bills_skipped_empty"] == 245


@pytest.mark.asyncio
async def test_real_skips_above_ten_percent_alert_and_no_version_is_its_own_line_not_in_the_count(alerts):
    await _walk_mixed(100, text_not_exposed=11, no_version=40)
    [(text, _kw)] = alerts
    assert "skipped 11 of 100" in text and "text_not_exposed 11" in text
    assert "no_version 40" not in text and "No text yet (no stored version, not counted above): 40" in text
    assert "LC 12" not in text  # the no_version ids are not among the first bills


@pytest.mark.asyncio
async def test_real_skips_at_ten_percent_do_not_alert_however_many_no_version_shells_there_are(alerts):
    await _walk_mixed(100, no_text=10, no_version=60)
    assert alerts == []


@pytest.mark.asyncio
async def test_a_dry_run_posts_no_alert_but_still_reports_the_bills(alerts):
    summary = await _walk(30, 30, dry_run=True)
    assert alerts == [] and summary["skipped_empty_by_reason"] == {"text_not_exposed": 30}
    await _walk(30, 30)
    assert len(alerts) == 1  # the same walk, not dry, alerts


@pytest.mark.asyncio
async def test_a_failing_alert_never_fails_the_run(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("slack down")

    monkeypatch.setattr(spr, "post_alert", boom)
    summary = await _walk(30, 30)
    assert summary["bills_skipped_empty"] == 30


# ---- compatibility (acceptance 5)
@pytest.mark.asyncio
async def test_the_old_count_and_event_keep_their_names(caplog):
    summary = await _walk(2, 1, reason="no_text")
    assert summary["bills_skipped_empty"] == 1 and summary["results"][0]["skipped_empty_bill"] == "no_text"
