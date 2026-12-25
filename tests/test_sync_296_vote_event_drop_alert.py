"""SYNC-296: a Fargate load whose log says `vote_events_fewer_than_stored` (openstates-core OPEN-1784) alerts once per load
when the total of vote events lost reaches `VOTE_DROP_ALERT_MIN_EVENTS`. `post_alert` is faked; no network."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from tests.test_cloud_scrape_trigger import _stopped_response
from tests.test_sync_213_fargate_filing_figures import (
    COLLECTION_OK,
    IMPORT_SUMMARY,
    LOAD_RECORD,
    _logs,
    _manifest,  # noqa: F401 -- autouse fixtures of the module this reuses
    _no_sleep,  # noqa: F401
    _scrape,
    _two_tasks,
)


def _line(bill, chambers):
    return f"2026-12-25 10:00:00 WARNING openstates: vote_events_fewer_than_stored bill={bill} chambers={chambers}"


def test_the_lines_are_summed_over_bills_and_chambers():
    text = "\n".join([_line("b1", "lower:5/2,upper:3/3"), "noise", _line("b2", "upper:4/1")])
    assert cst.parse_vote_event_drops(text) == {"bills": 2, "events_lost": 6, "bill_ids": ["b1", "b2"]}


def test_a_chamber_that_did_not_lose_adds_nothing_and_a_bill_with_no_loss_is_not_listed():
    assert cst.parse_vote_event_drops(_line("b1", "lower:2/2,upper:1/4")) == {"bills": 0, "events_lost": 0, "bill_ids": []}
    assert cst.parse_vote_event_drops(_line("b2", "lower:5/2,upper:1/4"))["events_lost"] == 3  # a gain never offsets a loss


@pytest.mark.parametrize("text", ["", "bill: 1 new 0 updated 0 noop", "vote_events_fewer_than_stored bill= chambers="])
def test_a_log_without_the_lines_is_zeros(text):
    assert cst.parse_vote_event_drops(text)["events_lost"] == 0


def test_a_bill_named_twice_is_listed_once_with_both_losses():
    out = cst.parse_vote_event_drops(_line("b1", "lower:3/1") + "\n" + _line("b1", "upper:2/0"))
    assert out == {"bills": 1, "events_lost": 4, "bill_ids": ["b1"]}


def _drops(n_bills, per_bill):
    return cst.parse_vote_event_drops("\n".join(_line(f"ocd-bill/{i}", f"lower:{per_bill}/0") for i in range(n_bills)))


def test_at_the_threshold_one_alert_with_counts_and_a_few_bill_ids_and_a_run_key():
    with patch.object(cst, "post_alert", return_value=True) as pa:
        assert cst._alert_vote_event_drops("mi session=2026", "run-1", _drops(8, 1)) is True
    pa.assert_called_once()
    text = pa.call_args.args[0]
    assert "8 fewer in 8 bill(s)" in text and "ocd-bill/0" in text and "ocd-bill/4" in text and "ocd-bill/5" not in text and "3 more" in text
    assert pa.call_args.kwargs == {"source": "openstates_load.vote_events_fewer", "dedupe_key": "vote_events_fewer:run-1"}


def test_below_the_threshold_nothing_is_posted():
    with patch.object(cst, "post_alert") as pa:
        assert cst._alert_vote_event_drops("mi", "r", _drops(1, cst.VOTE_DROP_ALERT_MIN_EVENTS - 1)) is False
    pa.assert_not_called()


def test_one_bill_losing_many_alerts_as_well_as_many_bills_losing_one():
    with patch.object(cst, "post_alert", return_value=True) as pa:
        assert cst._alert_vote_event_drops("mi", "r", _drops(1, cst.VOTE_DROP_ALERT_MIN_EVENTS)) is True
    pa.assert_called_once()


def test_nothing_lost_posts_nothing():
    with patch.object(cst, "post_alert") as pa:
        assert cst._alert_vote_event_drops("mi", "r", _drops(0, 0)) is False
    pa.assert_not_called()


def test_a_failing_alert_never_raises():
    with patch.object(cst, "post_alert", side_effect=RuntimeError("slack down")):
        assert cst._alert_vote_event_drops("mi", "r", _drops(5, 1)) is False


def test_the_figures_read_fills_the_drops_from_the_same_log_read():
    logs = _logs([IMPORT_SUMMARY, _line("b1", "lower:9/0")], [COLLECTION_OK])
    out: dict = {}
    figures, why = cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, logs, drops_out=out)
    assert why is None and figures["bills_new"] == 12
    assert out["events_lost"] == 9
    plain = _logs([IMPORT_SUMMARY], [COLLECTION_OK])  # one fetch of the load log costs the same paging with or without drops_out
    cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, plain)
    assert logs.calls.count("scraper/scraper/load") == plain.calls.count("scraper/scraper/load")


def test_a_drop_read_that_fails_leaves_the_figures_alone():
    logs = _logs([IMPORT_SUMMARY], [COLLECTION_OK])
    with patch.object(cst, "parse_vote_event_drops", side_effect=ValueError("boom")):
        figures, why = cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, logs, drops_out={})
    assert why is None and figures["bills_new"] == 12


def test_through_a_whole_scrape_a_dropping_load_alerts_once_and_still_succeeds():
    ecs = _two_tasks(_stopped_response(exit_code=0), _stopped_response(exit_code=0))
    lines = [IMPORT_SUMMARY, LOAD_RECORD] + [_line(f"ocd-bill/{i}", "upper:2/0") for i in range(4)]
    with patch.object(cst, "post_alert", return_value=True) as pa:
        result = _scrape(ecs, _logs(lines, [COLLECTION_OK]))
    assert result["success"] is True
    assert result["vote_event_drops"]["events_lost"] == 8
    pa.assert_called_once()


def test_a_clean_load_posts_nothing_and_adds_no_key():
    ecs = _two_tasks(_stopped_response(exit_code=0), _stopped_response(exit_code=0))
    with patch.object(cst, "post_alert") as pa:
        result = _scrape(ecs, _logs([IMPORT_SUMMARY, LOAD_RECORD], [COLLECTION_OK]))
    assert result["success"] is True and "vote_event_drops" not in result
    pa.assert_not_called()
