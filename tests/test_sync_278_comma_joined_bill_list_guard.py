# ruff: noqa: F811 -- the fixtures are imported, as in the neighbouring tests
"""SYNC-278: a bill list joined with commas (`2025-2026 bill_no=HB1,HB2,...`) is refused with a plain 400 before any task
starts. On 2026-12-18 it became 1,016 sessions and 1,016 failing cloud scrapes."""

from __future__ import annotations

import logging

import pytest

from ddp_sync.api.routes.triggers import COMMA_BILL_LIST_MESSAGE, _parse_sessions
from tests.test_sync_181_full_reimport import _post, redis  # noqa: F401

BILLS = [f"HB{4000 + i}" for i in range(1016)]
COMMA_LIST = "2025-2026 bill_no=" + ",".join(BILLS)  # the 12-18 shape


def test_the_1016_bill_comma_list_is_refused_and_launches_nothing(redis, caplog):
    with caplog.at_level(logging.WARNING):
        resp, bg = _post("mi", sessions=COMMA_LIST)
    assert resp.status_code == 400
    detail = resp.json()["detail"]
    assert COMMA_BILL_LIST_MESSAGE in detail and "1015 of the sessions entries" in detail and "HB4001" in detail
    bg.assert_not_awaited()
    assert not [k for k in redis.data if k.startswith("ddp:pipeline_lock")]  # no state lock taken
    assert len([r for r in caplog.records if "refused sessions" in r.getMessage()]) == 1


def test_the_message_says_how_to_do_it():
    assert COMMA_BILL_LIST_MESSAGE.startswith("join bills with +, not commas")
    assert "bill_no=HB1+HB2" in COMMA_BILL_LIST_MESSAGE


@pytest.mark.parametrize("bad", ["34 bill_no=SB1,SB2", "34 bill_no=SB1,HR 5", "34 bill_no=SB1,sb2"])
def test_other_bill_shapes_are_refused(bad):
    with pytest.raises(Exception) as e:
        _parse_sessions(bad)
    assert e.value.status_code == 400 and COMMA_BILL_LIST_MESSAGE in e.value.detail


@pytest.mark.parametrize("raw, expected", [
    ("2027,2025-2026", ["2027", "2025-2026"]),
    ("119 chamber=lower,119 chamber=upper", ["119 chamber=lower", "119 chamber=upper"]),
    ("2025-2026 bill_no=HB1+HB2", ["2025-2026 bill_no=HB1+HB2"]),
    ("2025-2026 bill_no=HB1,2025-2026 bill_no=HB2", ["2025-2026 bill_no=HB1", "2025-2026 bill_no=HB2"]),
    ("34 bill_no=SB21", ["34 bill_no=SB21"]),
    ("34 bill_no=SB21,35,2025S1", ["34 bill_no=SB21", "35", "2025S1"]),  # a session code is not a bill number
    ("HB1,HB2", ["HB1", "HB2"]),  # no bill_no= before them: not this guard's case, parsed as before
    (None, None),
])
def test_valid_forms_parse_as_before(raw, expected):
    assert _parse_sessions(raw) == expected


def test_valid_session_list_still_launches(redis):
    resp, bg = _post("ma", sessions="2027,2025-2026")
    assert resp.status_code == 202
    assert bg.await_args.kwargs["sessions"] == ["2027", "2025-2026"]


def test_the_answer_text_is_the_detail_the_operator_sees():
    with pytest.raises(Exception) as e:
        _parse_sessions("34 bill_no=SB1,SB2,SB3")
    assert e.value.detail == f"2 of the sessions entries are bill numbers (first: 'SB2'); {COMMA_BILL_LIST_MESSAGE}"


def test_a_letter_first_session_code_before_the_bill_entry_is_untouched():
    """The guard only looks after a `bill_no=` entry (the incident's shape); a session such as S1 ahead of it parses."""
    assert _parse_sessions("S1,34 bill_no=SB21") == ["S1", "34 bill_no=SB21"]
