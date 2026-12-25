"""SYNC-294 follow-up (Ramon, 2026-12-24: "All 14 but spread them around the month").

The walk-start slot alone cannot spread 14 first walks over 30 days: a weekly state that loses the slot waits a week. So each
enrolled state carries `timing.<state>.full_walk_not_before` (a date floor). Pinned here, from the REAL `sync_schedule.yaml`:
  * the 14 enrolled states each have a date, and replaying the real run times (each state's own `timing` slot) with those dates and
    the real 24 h spacing starts every one of them within 30 days of the assumed release, no two within the spacing;
  * the same holds for every release weekday up to a week late (a late release may push some walks, never past day 41, and the
    slot still allows one start per day), and a floor never lets a walk start before its date;
  * the floor key itself: future date = not yet, past date or no key = no effect, a bad value fails closed.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import yaml

from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.scheduler import DEFAULT_CONFIG_PATH

REAL = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text())["openstates_scrape"]
ENROLLED_14 = ["usa", "fl", "wa", "va", "mi", "ut", "az", "ma", "pa", "ga", "nm", "wy", "ak", "mn"]  # the ticket's list (timing keys)
RELEASE = datetime(2027, 1, 4, tzinfo=timezone.utc)  # Monday 00:00 UTC, the assumed release
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _runs(state, start, horizon_days=90):
    t = REAL["timing"][state]
    h, m = (int(x) for x in t["start_utc"].split(":"))
    for d in range(horizon_days):
        day = start + timedelta(days=d)
        if t["floor"] == "nightly" or DAYS[day.weekday()] == t["day"]:
            yield day.replace(hour=h, minute=m)


def _first_walks(start, config=REAL, lifted=ENROLLED_14):
    """Replay the real rules: a state's scheduled run walks when its floor date has passed, it has not walked, and no walk started in
    the last `min_hours_between_starts` hours. Holds are treated as lifted for `lifted`."""
    spacing = timedelta(hours=config["full_walk"]["min_hours_between_starts"])
    runs = sorted((ts, s) for s in lifted for ts in _runs(s, start))
    first, last = {}, None
    for ts, s in runs:
        if s in first:
            continue
        before = config["timing"][s].get("full_walk_not_before")
        if before and ts < datetime.strptime(before, "%Y-%m-%d").replace(tzinfo=timezone.utc):
            continue
        if last is None or ts - last >= spacing:
            first[s] = last = ts
    return first


def test_every_enrolled_state_has_a_first_walk_date():
    assert all(REAL["timing"][s].get("full_walk_not_before") for s in ENROLLED_14)
    for s in ENROLLED_14:
        datetime.strptime(REAL["timing"][s]["full_walk_not_before"], "%Y-%m-%d")  # a real date


def test_all_fourteen_first_walks_land_inside_thirty_days_of_the_release_and_never_inside_the_spacing():
    first = _first_walks(RELEASE)
    assert set(first) == set(ENROLLED_14)
    times = sorted(first.values())
    assert times[-1] - RELEASE < timedelta(days=REAL["full_walk"]["interval_days"])
    spacing = timedelta(hours=REAL["full_walk"]["min_hours_between_starts"])
    assert all(b - a >= spacing for a, b in zip(times, times[1:]))
    # spread, not bunched: no five days pass without a start, and the first and last thirds are both used
    assert all((b - a) < timedelta(days=4) for a, b in zip(times, times[1:]))
    assert (times[0] - RELEASE) < timedelta(days=2) and (times[-1] - RELEASE) > timedelta(days=24)


def test_each_walk_starts_on_its_own_floor_date_in_the_released_week():
    for s, ts in _first_walks(RELEASE).items():
        assert ts.date().isoformat() == REAL["timing"][s]["full_walk_not_before"], s


def test_a_late_release_never_starts_a_walk_before_its_date_and_still_finishes_inside_thirty_days_of_the_release():
    """Release 0-13 days after the assumed Monday: the floors that have passed do nothing, the 24 h slot spaces what is left."""
    spacing = timedelta(hours=REAL["full_walk"]["min_hours_between_starts"])
    for late in range(0, 14):
        start = RELEASE + timedelta(days=late)
        first = _first_walks(start)
        assert set(first) == set(ENROLLED_14), late
        times = sorted(first.values())
        assert all(b - a >= spacing for a, b in zip(times, times[1:])), late
        assert times[-1] - start < timedelta(days=REAL["full_walk"]["interval_days"]), late  # 30 days from THIS release
        for s, ts in first.items():
            assert ts.date().isoformat() >= REAL["timing"][s]["full_walk_not_before"], s


def test_without_the_dates_a_larger_spacing_cannot_fit_the_month():
    """Why the dates exist: no date floors, 48 h spacing (the earlier proposal) puts the last of the 14 first walks past day 30."""
    bare = {"full_walk": {**REAL["full_walk"], "min_hours_between_starts": 48},
            "timing": {s: {k: v for k, v in REAL["timing"][s].items() if k != "full_walk_not_before"} for s in ENROLLED_14}}
    assert max(_first_walks(RELEASE, bare).values()) - RELEASE > timedelta(days=30)


def test_the_floor_key_future_past_absent_and_bad():
    cfg = {"timing": {"a": {"full_walk_not_before": "2027-01-05"}, "b": {}, "c": {"full_walk_not_before": "soon"},
                      "d": {"full_walk_not_before": ""}}}
    day = datetime(2027, 1, 5, tzinfo=timezone.utc)
    assert "not before 2027-01-05" in scrape.full_walk_not_before_reason(cfg, "a", day - timedelta(seconds=1))
    assert scrape.full_walk_not_before_reason(cfg, "a", day) is None  # the date itself is allowed
    assert scrape.full_walk_not_before_reason(cfg, "a", day + timedelta(days=400)) is None  # a stale date does nothing
    assert scrape.full_walk_not_before_reason(cfg, "b", day) is None and scrape.full_walk_not_before_reason(cfg, "d", day) is None
    assert scrape.full_walk_not_before_reason(cfg, "zz", day) is None and scrape.full_walk_not_before_reason(None, "a", day) is None
    assert "not a YYYY-MM-DD date" in scrape.full_walk_not_before_reason(cfg, "c", day)  # fail closed


def test_the_gate_honours_the_floor(monkeypatch):
    from tests import sync157_manifest
    import pytest

    mp = pytest.MonkeyPatch()
    try:
        sync157_manifest.use(__import__("pathlib").Path(__import__("tempfile").mkdtemp()), mp, **sync157_manifest.only("scrape", "full_walk", ["fl"]))
        cfg = {"full_walk": {"enabled": True, "interval_days": 30}, "timing": {"fl": {"full_walk_not_before": "2999-01-01"}}}
        assert scrape._full_walk_eligible("fl", cfg) == (False, 0)
        cfg["timing"]["fl"]["full_walk_not_before"] = "2000-01-01"
        assert scrape._full_walk_eligible("fl", cfg) == (True, 30)
    finally:
        mp.undo()


def test_the_held_states_keep_their_existing_hold_lines():
    """mi keeps its full_walk_hold; ma and mn carry a full_walk_hold too (SYNC-285 removed their scheduled_skip)."""
    for j in ("mi", "ma", "mn"):
        assert scrape.full_walk_hold_reason(REAL, j)
    assert scrape.scheduled_skip_reason(REAL, "ma") is None and scrape.scheduled_skip_reason(REAL, "mn") is None


def test_ma_and_mn_stay_held_when_only_their_scheduled_skip_is_lifted():
    """SYNC-285 (#428) removed ma's and mn's scheduled_skip; the walk holds must keep them out of the forced full walks."""
    for j in ("ma", "mn"):
        assert scrape.full_walk_hold_reason(REAL, j)
        lifted = {**REAL, "timing": {**REAL["timing"], j: {k: v for k, v in REAL["timing"][j].items() if k != "scheduled_skip"}}}
        assert scrape.scheduled_skip_reason(lifted, j) is None
        assert scrape.full_walk_hold_reason(lifted, j)
        assert scrape._full_walk_eligible(j, lifted) == (False, 0)
