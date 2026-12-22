"""SYNC-172: the weekly states run on their own days instead of all starting Sunday 02:00 UTC.

Config only: every weekly state got its own `openstates_scrape.timing` entry. These tests read the REAL
`config/sync_schedule.yaml` and check what the scheduler makes of it: a weekly state on a non-Sunday day, the
nightly states unchanged, every `day` a real weekday name (the scheduler falls back to Sunday on anything else,
silently), and dynamic_cadence still lifting a non-Sunday weekly state to nightly and back. WHO is scraped stays the
manifest's: a temp manifest stands in for ddp-open-states here, and the SYNC-152 guard test checks the real one.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
import yaml

from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.scheduler import _DAY_ABBR, DEFAULT_CONFIG_PATH, UpdateScheduler
from ddp_sync.services import jurisdiction_enrollment as je

REAL = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text())["openstates_scrape"]
TIMING = REAL["timing"]
# SYNC-290: the 120th Congress starts 2027-01-03 and a `120` run before then exits 1, so only the 119th is listed (each
# chamber in turn). Re-add "120 chamber=lower" and "120 chamber=upper" here and in sync_schedule.yaml by 2027-01-03.
USA_SESSIONS = ["119 chamber=lower", "119 chamber=upper"]


def _entry():
    return {"status": "live", "archive": {"enabled": True, "scheduled": True}, "enrollment": {"cloud_path": True}}


@pytest.fixture(autouse=True)
def manifest(tmp_path, monkeypatch):
    """Every state the real timing map names is scraped (usa is spelled `us` in the manifest)."""
    je._cache.clear()
    je._logged.clear()
    monkeypatch.delenv(je.MODE_ENV, raising=False)
    codes = {"us" if j == "usa" else j: _entry() for j in TIMING}
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump(codes))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))


def _registered(cadences=None) -> UpdateScheduler:
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    sched = UpdateScheduler(settings=settings, config_path=DEFAULT_CONFIG_PATH)
    sched._register_openstates_scrape_jobs(cadences)
    return sched


def _trigger(sched, j) -> tuple[str, str, str]:
    f = {x.name: str(x) for x in sched.scheduler.get_job(f"openstates_scrape_{j}").trigger.fields}
    return f["day_of_week"], f["hour"], f["minute"]


def test_state_timing_gives_a_weekly_state_its_own_non_sunday_day():
    assert scrape.state_timing(REAL, "ma") == {"floor": "weekly", "day": "monday", "hour": 12, "minute": 0, "sessions": []}
    assert scrape.state_timing(REAL, "la")["day"] == "thursday"


def test_the_nightly_states_are_unchanged():
    assert scrape.state_timing(REAL, "wa") == {"floor": "nightly", "day": "sunday", "hour": 2, "minute": 30, "sessions": []}
    assert scrape.state_timing(REAL, "usa") == {
        "floor": "nightly", "day": "sunday", "hour": 3, "minute": 0,
        "sessions": USA_SESSIONS,
    }
    assert scrape.state_timing(REAL, "pa") == {"floor": "nightly", "day": "sunday", "hour": 4, "minute": 0, "sessions": []}


def test_usa_scrapes_the_119th_congress_only_until_the_120th_starts_and_its_timing_is_otherwise_unchanged():
    """The real file's `usa` sessions parse to the two 119th entries (list order = run order; the 120th joins on 2027-01-03, SYNC-290); the rest of its
    timing is still nightly 03:00 UTC."""
    t = scrape.state_timing(REAL, "usa")
    assert t["sessions"] == USA_SESSIONS
    assert (t["floor"], t["hour"], t["minute"]) == ("nightly", 3, 0)


def test_every_day_in_the_real_file_is_a_weekday_the_scheduler_knows():
    """`_DAY_ABBR.get(day, "sun")`: a misspelt day would quietly put a state back on Sunday."""
    days = {j: t.get("day") for j, t in TIMING.items() if t.get("day") is not None}
    days["(defaults)"] = REAL["defaults"]["day"]
    assert {j: d for j, d in days.items() if d not in _DAY_ABBR} == {}
    weekly_without_day = [j for j, t in TIMING.items() if t.get("floor", "weekly") == "weekly" and "day" not in t]
    assert weekly_without_day == []


def test_massachusetts_runs_alone_on_its_day_except_new_jersey():
    """MA walks every bill (10-16 h); no other weekly state shares its day, except nj (Ramon 12-15: "A weekday, like Monday 12:00 UTC"),
    which starts an hour later (13:00; MA holds 12:00)."""
    weekly = {j: scrape.state_timing(REAL, j) for j in TIMING if scrape.state_timing(REAL, j)["floor"] == "weekly"}
    assert sorted(j for j, t in weekly.items() if t["day"] == weekly["ma"]["day"]) == ["ma", "nj"]
    assert (weekly["nj"]["hour"], weekly["ma"]["hour"]) == (13, 12)


# The agreed layout (SYNC-172), as the scheduler must register it: (day_of_week, hour, minute). "*" = nightly.
EXPECTED = {
    "ma": ("mon", "12", "0"),
    "va": ("tue", "12", "0"), "ut": ("tue", "12", "0"),
    "az": ("wed", "12", "0"), "nc": ("wed", "12", "0"),
    "la": ("thu", "12", "0"), "ne": ("thu", "12", "0"),
    "al": ("fri", "12", "0"), "ga": ("fri", "12", "0"),
    "nv": ("sat", "12", "0"), "or": ("sat", "12", "0"),
    "ar": ("tue", "12", "0"),  # SYNC-231
    "nh": ("wed", "12", "0"),  # SYNC-250
    "wi": ("thu", "12", "0"),  # SYNC-252
    "tn": ("wed", "12", "0"),  # SYNC-249
    "sc": ("fri", "12", "0"),  # SYNC-266
    "in": ("*", "1", "30"),  # SYNC-257: nightly full walk
    # SYNC-172 follow-up (2026-12-15): the former Sunday-default and explicit-Sunday states, one start per hour from 13:00 UTC
    "mn": ("tue", "13", "0"), "hi": ("tue", "14", "0"), "sd": ("tue", "15", "0"), "vt": ("tue", "16", "0"),
    "id": ("tue", "17", "0"), "ca": ("tue", "18", "0"),
    "me": ("wed", "13", "0"), "mo": ("wed", "14", "0"), "ks": ("wed", "15", "0"), "ri": ("wed", "16", "0"),
    "ms": ("wed", "17", "0"), "mi": ("wed", "18", "0"),
    "mt": ("thu", "13", "0"), "ok": ("thu", "14", "0"), "il": ("thu", "15", "0"), "ak": ("thu", "16", "0"),
    "nm": ("thu", "17", "0"), "de": ("thu", "18", "0"),
    "md": ("fri", "13", "0"), "ky": ("fri", "14", "0"), "ct": ("fri", "15", "0"), "co": ("fri", "16", "0"),
    "fl": ("fri", "17", "0"), "wy": ("fri", "18", "0"),
    "ia": ("sat", "13", "0"), "wv": ("sat", "14", "0"), "tx": ("sat", "16", "0"),
    "nd": ("sat", "17", "0"),
    # kept on Sunday 02:00: a LegBot-on session that ends 2026-12-31 or later and is not yet protected by SYNC-243's filter
    "ny": ("sun", "2", "0"), "oh": ("sun", "2", "0"), "dc": ("sun", "2", "0"),
    "nj": ("mon", "13", "0"),  # Ramon 12-15: "A weekday, like Monday 12:00 UTC"; MA holds 12:00, so the next free hour
    "wa": ("*", "2", "30"), "usa": ("*", "3", "0"), "pa": ("*", "4", "0"),
}


def test_the_scheduler_registers_exactly_the_agreed_layout():
    """pm-review: every state, not a sample, so a wrong-but-valid day for one state cannot slip through."""
    assert set(TIMING) == set(EXPECTED)
    sched = _registered()
    # a state with `scheduled_skip` keeps its layout entry (day and hour for the day it is released) but has no job
    # (test_sync_172_scheduled_skip.py); every other state is exactly as agreed
    held = {j for j in EXPECTED if scrape.scheduled_skip_reason(REAL, j)}
    assert {j: _trigger(sched, j) for j in EXPECTED if j not in held} == {j: v for j, v in EXPECTED.items() if j not in held}
    assert all(sched.scheduler.get_job(f"openstates_scrape_{j}") is None for j in held)
    assert {j for j in EXPECTED if EXPECTED[j][0] == "*"} == {j for j in TIMING if TIMING[j]["floor"] == "nightly"}


def test_dynamic_cadence_lifts_a_non_sunday_state_to_nightly_and_back_to_its_own_day():
    sched = _registered()
    sched._register_openstates_scrape_jobs({"la": "nightly"})
    assert _trigger(sched, "la") == ("*", "12", "0")
    assert sched._openstates_cadence["la"] == "nightly"

    sched._register_openstates_scrape_jobs({})
    assert _trigger(sched, "la") == ("thu", "12", "0")
    assert sched._openstates_cadence["la"] == "weekly"


def test_south_carolina_runs_friday_noon_clear_of_the_long_runs_and_the_people_jobs():
    """SYNC-266: SC's ~7.3 h run (both sessions walk until 2027-01-12) must not share a day with MA (10-16 h), start on the
    Sunday 02:00 pile-up, start inside a nightly state's run (pa ~04:00-11:00), or meet the Sunday 10:00 people refresh."""
    assert "sessions" not in TIMING["sc"]  # raw entry: both sessions walk, the scraper's own active flag shrinks the run
    sc = scrape.state_timing(REAL, "sc")
    assert (sc["floor"], sc["day"], sc["hour"], sc["minute"], sc["sessions"]) == ("weekly", "friday", 12, 0, [])
    weekly = {j: scrape.state_timing(REAL, j) for j in TIMING if scrape.state_timing(REAL, j)["floor"] == "weekly"}
    assert {"al", "ga", "sc"} <= {j for j, t in weekly.items() if t["day"] == "friday"}  # the SYNC-172 follow-up added later-slot states
    assert weekly["ma"]["day"] != sc["day"]
    nightly_end = max(scrape.state_timing(REAL, j)["hour"] for j in TIMING if scrape.state_timing(REAL, j)["floor"] == "nightly") + 7
    assert sc["hour"] >= nightly_end  # pa starts 04:00 and runs ~7 h
    assert REAL["people_pull"]["sync_time_utc"] == "03:00" and sc["day"] != REAL["people_refresh"]["sync_day"]


# ---- SYNC-172 follow-up (2026-12-15): the ~30 Sunday-default states spread across the week ----
FOLLOW_UP = [
    "mn", "hi", "sd", "vt", "id", "ca", "me", "mo", "ks", "ri", "ms", "mi", "mt", "ok", "il", "ak", "nm",
    "md", "ky", "ct", "co", "fl", "wy", "ia", "wv", "de", "tx", "nd",
]
KEEP_ON_SUNDAY = ["ny", "oh", "dc"]  # CAMS and LegBot upgrades 12-15: unprotected until 2027-01-01 00:00 UTC (NJ is not here: DECIDED Monday 12:00 UTC, Ramon 12-15, "A weekday, like Monday 12:00 UTC"; nj 13:00 because MA holds 12:00)
HEAVY = ["ma", "sc", "la", "ia", "me", "mn"]  # a run of ~6 h or more (ia 11 h, me 6.2 h measured; mn's first load took days)
# Pipeline hours per state: measured where a prod note has one, else ~0.8 h per 1,000 bills of the open session (a proxy).
HOURS = {
    "ma": 15, "va": .4, "ut": .6, "az": 1.4, "nc": 1.2, "la": 4.0, "ne": 1.2, "al": 1.3, "ga": .4, "nv": .15, "or": .5,
    "ar": .1, "nh": 1.1, "wi": 2.2, "tn": 1.0, "sc": 7.3,
    "mn": 8, "hi": 2.6, "sd": 1.5, "vt": 1.4, "id": .7, "ca": .5, "me": 6.2, "mo": 2.5, "ks": 1.2, "ri": .6, "ms": .5,
    "mi": .1, "mt": 3.6, "ok": 2.5, "il": 1.0, "ak": 1.0, "nm": .2, "md": 3.4, "ky": 1.4, "ct": 1.0, "co": .6, "fl": .25,
    "wy": .2, "ia": 11, "wv": 2.4, "de": 1.0, "tx": .6, "nd": .2, "nj": 9.4,  # nj: proxy, first walk [unknown]
}
NIGHTLY_STARTS = [(1, 30), (2, 30), (3, 0), (4, 0)]
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _weekly():
    return {j: scrape.state_timing(REAL, j) for j in TIMING if scrape.state_timing(REAL, j)["floor"] == "weekly"}


def test_every_explicit_entry_is_valid():
    for j, t in TIMING.items():
        h, m = (int(x) for x in t["start_utc"].split(":"))
        assert 0 <= h < 24 and 0 <= m < 60, j
        assert t.get("day", "sunday") in DAYS, j
        assert t["floor"] in ("weekly", "nightly"), j


def test_the_states_kept_on_sunday_are_exactly_the_unprotected_legbot_ones():
    on_sunday = sorted(j for j, t in _weekly().items() if t["day"] == "sunday")
    assert on_sunday == sorted(KEEP_ON_SUNDAY)
    assert all((_weekly()[j]["hour"], _weekly()[j]["minute"]) == (2, 0) for j in KEEP_ON_SUNDAY)


def test_no_weekly_state_starts_in_the_sunday_window_or_at_a_nightlys_start():
    for j, t in _weekly().items():
        if j in KEEP_ON_SUNDAY:
            continue
        assert (t["hour"], t["minute"]) not in NIGHTLY_STARTS, j
        assert not (t["day"] == "sunday" and 2 <= t["hour"] * 60 + t["minute"] <= 270), j


def test_each_follow_up_state_has_its_own_slot_and_no_two_heavy_states_share_a_slot_or_a_day():
    slots = [(t["day"], t["hour"], t["minute"]) for j, t in _weekly().items() if j in FOLLOW_UP]
    assert len(slots) == len(FOLLOW_UP) == len(set(slots))  # one start per slot: no pile-up on a day
    all_slots = [(t["day"], t["hour"], t["minute"]) for j, t in _weekly().items() if j in FOLLOW_UP or j == "nj"]
    assert len(all_slots) == len(set(all_slots))
    heavy_days = [_weekly()[j]["day"] for j in HEAVY]
    assert len(heavy_days) == len(set(heavy_days))
    assert "sunday" not in heavy_days


def test_hours_cover_every_weekly_state_and_no_day_is_overloaded():
    """The ~5 h-a-day target of SYNC-172 cannot hold for 40 weekly states (the table is in the PR); this pins the balance reached, so
    a later entry cannot pile one more state onto the busiest day without changing this number (MA's Monday is alone and is its own)."""
    weekly = _weekly()
    assert sorted(set(weekly) - set(KEEP_ON_SUNDAY) - set(HOURS)) == []
    load = {d: sum(HOURS[j] for j, t in weekly.items() if t["day"] == d and j in HOURS) for d in DAYS[:6]}
    assert load["monday"] == 15 + 9.4  # ma alone-ish, plus nj
    assert max(v for d, v in load.items() if d != "monday") <= 17.0, load
