"""SYNC-294: the periodic full walk is on, staggered, and held for a state that has a `full_walk_hold`.

What is pinned (the real `config/sync_schedule.yaml` is read where the file's own values matter):
  * many states due on one night -> exactly one walk starts (the walk-start slot); the rest stay incremental and are due again later;
  * the walk rides a SCHEDULED run of a CLOUD-OWNED state and makes every session of it a full collection (`FULL_COLLECTION`);
  * a manual run (lock token, named sessions, `full`), a resumed run and a state the cloud does not own never ask;
  * the stamp is written only when every session loaded, and a young stamp means "not due";
  * a LegBot session lock, no Redis, a bad spacing value, a missing enrolment or a `full_walk_hold` each mean "no walk";
  * the real file: 30 days, 24 h spacing, and the Michigan hold is a timing key (no state code in the code); the switch is OFF on main
    (SYNC-299) and a copy of the file with it flipped on still has the dates, holds and stagger (the later flip is tested now).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
import yaml

from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.pipelines.cloud_scrape_trigger import FULL_COLLECTION
from ddp_sync.scheduler import DEFAULT_CONFIG_PATH
from ddp_sync.services import redis_store
from ddp_sync.services.redis_store import RedisStore
from tests import sync157_manifest

REAL = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text())["openstates_scrape"]
STATES = [c for c in sync157_manifest.MANIFEST if c != "us"][:16]  # 16 enrolled states: more than the 14 of the ticket
CFG = {"full_walk": {"enabled": True, "interval_days": 30, "min_hours_between_starts": 24}, "timing": {}, "cloud_path": {"enabled": True}}


class FakeClient:
    def __init__(self):
        self.data: dict[str, str] = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, nx=False, ex=None):
        if nx and key in self.data:
            return None
        self.data[key] = value
        return True

    async def eval(self, script, n, key, token, *args):  # the state lock's compare-and-delete
        if self.data.get(key) == token:
            del self.data[key]
            return 1
        return 0

    async def scan_iter(self, match, count=None):
        prefix = match.rstrip("*")
        for k in list(self.data):
            if k.startswith(prefix):
                yield k


@pytest.fixture
def client(monkeypatch):
    fake = FakeClient()
    store = RedisStore()
    store._client = fake
    monkeypatch.setattr(redis_store, "get_redis_store", lambda: store)
    return fake


@pytest.fixture(autouse=True)
def manifest(tmp_path_factory, monkeypatch):
    sync157_manifest.use(tmp_path_factory.mktemp("manifest"), monkeypatch,
                         **sync157_manifest.only("scrape", "full_walk", STATES + ["mi"]),
                         **{f"{c}.enrollment.cloud_path": True for c in STATES + ["mi"]})


async def _due_states(states, config=CFG):
    return [s for s in states if await scrape._periodic_full_walk_due(s, config)]


# --- the stagger ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sixteen_states_due_on_the_same_night_start_exactly_one_walk(client):
    assert await _due_states(STATES) == [STATES[0]]


@pytest.mark.asyncio
async def test_the_walks_spread_one_per_window_and_none_repeats_inside_the_interval(client):
    """Every enrolled state tries every night (the worst case: all nightly). One wins a night; after 16 nights all have walked, once."""
    walked: dict[str, int] = {}
    for night in range(30):
        client.data.pop(redis_store.FULL_WALK_SLOT_KEY, None)  # the 24 h slot has expired
        for s in await _due_states(STATES):
            walked[s] = walked.get(s, 0) + 1
            await RedisStore.set_full_walk_done(redis_store.get_redis_store(), s, datetime.now(timezone.utc).isoformat())
        assert sum(walked.values()) == min(night + 1, len(STATES))  # never two in one night
    assert walked == {s: 1 for s in STATES}


@pytest.mark.asyncio
async def test_a_state_that_loses_the_slot_is_due_again_at_its_next_run(client):
    assert await _due_states(STATES[:2]) == [STATES[0]]
    await redis_store.get_redis_store().set_full_walk_done(STATES[0], datetime.now(timezone.utc).isoformat())  # its walk finished
    client.data.pop(redis_store.FULL_WALK_SLOT_KEY)  # 24 h later
    assert await _due_states(STATES[:2]) == [STATES[1]]


# --- who and when ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_young_stamp_is_not_due_and_an_old_one_is(client):
    store = redis_store.get_redis_store()
    now = datetime.now(timezone.utc)
    await store.set_full_walk_done(STATES[0], (now - timedelta(days=29)).isoformat())
    await store.set_full_walk_done(STATES[1], (now - timedelta(days=31)).isoformat())
    assert await _due_states(STATES[:2]) == [STATES[1]]


@pytest.mark.asyncio
async def test_an_unreadable_stamp_counts_as_never_walked(client):
    client.data[f"{redis_store.FULL_WALK_DONE_PREFIX}{STATES[0]}"] = "not a date"
    assert await _due_states(STATES[:1]) == [STATES[0]]


@pytest.mark.asyncio
async def test_a_state_the_manifest_has_not_enrolled_never_walks(client, tmp_path_factory, monkeypatch):
    sync157_manifest.use(tmp_path_factory.mktemp("m2"), monkeypatch, **sync157_manifest.only("scrape", "full_walk", STATES[1:]))
    assert await _due_states(STATES[:2]) == [STATES[1]]


@pytest.mark.asyncio
async def test_switch_off_means_no_walk(client):
    assert await _due_states(STATES, {**CFG, "full_walk": {**CFG["full_walk"], "enabled": False}}) == []


@pytest.mark.asyncio
async def test_a_held_state_never_walks_and_does_not_use_the_slot(client):
    cfg = {**CFG, "timing": {STATES[0]: {"full_walk_hold": "why"}}}
    assert await _due_states(STATES[:2], cfg) == [STATES[1]]


@pytest.mark.asyncio
async def test_a_legbot_session_lock_for_the_state_means_no_walk_and_keeps_the_slot_free(client):
    from ddp_sync.pipelines.scraper_triggered_legbot import _LOCK_KEY_PREFIX

    client.data[f"{_LOCK_KEY_PREFIX}{STATES[0].upper()}:2025-2026"] = "run"
    assert await _due_states(STATES[:2]) == [STATES[1]]  # the second takes the slot the first did not use


@pytest.mark.asyncio
async def test_no_redis_means_no_walk(monkeypatch):
    store = RedisStore()
    monkeypatch.setattr(redis_store, "get_redis_store", lambda: store)
    assert await _due_states(STATES[:1]) == []


@pytest.mark.parametrize("bad", [0, -1, "x", None])
@pytest.mark.asyncio
async def test_a_bad_spacing_value_fails_closed(client, bad):
    cfg = {**CFG, "full_walk": {**CFG["full_walk"], "min_hours_between_starts": bad}}
    assert await _due_states(STATES[:1], cfg) == []


# --- the run ---------------------------------------------------------------------------------

def _run(config=CFG, **kwargs):
    seen: list[bool] = []

    async def fake_scrape(jurisdiction, session_arg, root, _x, cfg):
        seen.append(FULL_COLLECTION.get())
        return {"success": True}

    async def go(jurisdiction):
        with patch.object(scrape, "_run_scrape", new=fake_scrape), \
                patch.object(scrape, "_write_flow_status", new=AsyncMock()), \
                patch.object(scrape, "_check_sustained_blocking", new=AsyncMock()), \
                patch("ddp_sync.pipelines.openstates_archive.archive_with_retry", new=AsyncMock(return_value=None)):
            result = await scrape.run_state_pipeline(jurisdiction, config, **kwargs)
        return result, seen

    return go


@pytest.mark.asyncio
async def test_a_scheduled_run_of_a_cloud_state_that_is_due_is_a_full_collection_for_every_session_and_is_stamped(client):
    cfg = {**CFG, "timing": {STATES[0]: {"sessions": ["a", "b"]}}}
    result, seen = await _run(cfg)(STATES[0])
    assert seen == [True, True]
    assert result["periodic_full_walk"] is True
    assert client.data[f"{redis_store.FULL_WALK_DONE_PREFIX}{STATES[0]}"]
    result, seen = await _run(cfg)(STATES[0])  # the next scheduled run: stamped, so incremental
    assert seen == [False, False] and "periodic_full_walk" not in result


@pytest.mark.asyncio
async def test_a_failed_walk_is_not_stamped(client):
    async def failing(*a):
        return {"success": False}

    with patch.object(scrape, "_run_scrape", new=failing), patch.object(scrape, "_write_flow_status", new=AsyncMock()), \
            patch.object(scrape, "_check_sustained_blocking", new=AsyncMock()), \
            pytest.raises(scrape.PipelineFailed):
        await scrape.run_state_pipeline(STATES[0], CFG)
    assert f"{redis_store.FULL_WALK_DONE_PREFIX}{STATES[0]}" not in client.data


@pytest.mark.asyncio
@pytest.mark.parametrize("kwargs", [{"full": True}, {"sessions": ["x"]}, {"lock_token": ""}, {"prior_results": [{"success": True}]}])
async def test_a_manual_or_resumed_run_never_decides_a_periodic_walk(client, kwargs):
    with patch.object(scrape, "_periodic_full_walk_due", new=AsyncMock(return_value=True)) as due:
        await _run(CFG, **kwargs)(STATES[0])
    due.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_state_the_cloud_does_not_own_keeps_the_old_marker_path(client, tmp_path_factory, monkeypatch):
    sync157_manifest.use(tmp_path_factory.mktemp("m3"), monkeypatch, **sync157_manifest.only("scrape", "full_walk", STATES),
                         **{f"{c}.enrollment.cloud_path": False for c in STATES})
    with patch.object(scrape, "_periodic_full_walk_due", new=AsyncMock(return_value=True)) as due:
        await _run(CFG)(STATES[0])
    due.assert_not_awaited()


# --- the real file ---------------------------------------------------------------------------

def test_the_real_file_ships_the_switch_off_with_the_thirty_day_interval_and_a_spacing():
    assert REAL["full_walk"]["enabled"] is False  # SYNC-299: off until Ramon says the walks may start
    assert REAL["full_walk"]["interval_days"] == 30
    assert scrape._full_walk_spacing_s(REAL) == 24 * 3600


def test_the_real_file_holds_michigan_by_a_timing_key_and_the_gate_honours_it(monkeypatch):
    assert scrape.full_walk_hold_reason(REAL, "mi")
    assert scrape._full_walk_eligible("mi", REAL) == (False, 0)
    no_dates = {**REAL, "timing": {j: {k: v for k, v in t.items() if k != "full_walk_not_before"} if isinstance(t, dict) else t
                                   for j, t in REAL["timing"].items()}}  # the follow-up's first-walk dates are pinned in its own file
    on = {**no_dates, "full_walk": {**REAL["full_walk"], "enabled": True}}  # the real file's numbers with the switch on (SYNC-299: it ships off)
    assert scrape._full_walk_eligible(STATES[0], no_dates) == (False, 0)  # switch off: nobody
    assert scrape._full_walk_eligible(STATES[0], on) == (True, 30)  # an enrolled state with no hold
    held = [j for j, t in REAL["timing"].items() if isinstance(t, dict) and t.get("full_walk_hold")]
    assert sorted(held) == ["ma", "mi", "mn"]  # three holds today; every other state's walk is not held


def test_the_hold_value_shapes_match_scheduled_skip():
    cfg = {"timing": {"a": {"full_walk_hold": "why "}, "b": {"full_walk_hold": True}, "c": {"full_walk_hold": 3},
                      "d": {"full_walk_hold": False}, "e": {}}}
    assert scrape.full_walk_hold_reason(cfg, "a") == "why"
    assert scrape.full_walk_hold_reason(cfg, "b") == "no reason given"
    assert "treated as a hold" in scrape.full_walk_hold_reason(cfg, "c")
    assert scrape.full_walk_hold_reason(cfg, "d") is None and scrape.full_walk_hold_reason(cfg, "e") is None
    assert scrape.full_walk_hold_reason(cfg, "zz") is None


# --- SYNC-299: off by default, and the later flip ---------------------------------------------

def _flipped_real(monkeypatch=None):
    """The real file's text with the one word flipped, parsed from a temp copy (what a hot edit of the live file does)."""
    text = DEFAULT_CONFIG_PATH.read_text()
    assert text.count("    enabled: false\n") >= 1
    start = text.index("  full_walk:")
    head, tail = text[:start], text[start:]
    tail = tail.replace("    enabled: false\n", "    enabled: true\n", 1)
    assert "    enabled: true\n" in tail.split("min_hours_between_starts")[0]
    return yaml.safe_load(head + tail)["openstates_scrape"]


@pytest.mark.asyncio
async def test_with_the_real_files_switch_off_no_state_is_a_candidate_for_a_periodic_full_walk(client):
    bare = {**REAL, "timing": {}, "cloud_path": {"enabled": True}}  # no holds, no dates: the switch is the only thing that says no
    assert bare["full_walk"]["enabled"] is False
    assert await _due_states(STATES, bare) == []
    assert await _due_states(STATES, {**bare, "full_walk": {**bare["full_walk"], "enabled": True}}) == [STATES[0]]  # the same file, on


@pytest.mark.asyncio
async def test_the_flipped_copy_keeps_every_interval_date_and_hold_so_the_flip_is_one_word(client):
    flipped = _flipped_real()
    assert flipped["full_walk"] == {**REAL["full_walk"], "enabled": True}  # only the switch differs
    assert {k: v for k, v in flipped.items() if k != "full_walk"} == {k: v for k, v in REAL.items() if k != "full_walk"}
    assert flipped["full_walk"]["interval_days"] == 30 and scrape._full_walk_spacing_s(flipped) == 24 * 3600
    dated = {j: t["full_walk_not_before"] for j, t in flipped["timing"].items() if isinstance(t, dict) and t.get("full_walk_not_before")}
    assert len(dated) == 14
    for j, d in dated.items():
        datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc)  # a real date
        before = scrape.full_walk_not_before_reason(flipped, j, datetime(2000, 1, 1, tzinfo=timezone.utc))
        assert before and d in before  # a future date holds the walk back, whatever the switch
    held = sorted(j for j, t in flipped["timing"].items() if isinstance(t, dict) and t.get("full_walk_hold"))
    assert held == ["ma", "mi", "mn"]
    for j in held:
        assert scrape._full_walk_eligible(j, flipped) == (False, 0)


@pytest.mark.asyncio
async def test_the_flipped_copy_walks_nobody_before_the_dates_and_staggers_after_them(client, tmp_path_factory, monkeypatch):
    flipped = _flipped_real()
    sync157_manifest.use(tmp_path_factory.mktemp("m4"), monkeypatch, **sync157_manifest.only("scrape", "full_walk", ["va", "wa", "pa"]),
                         **{f"{c}.enrollment.cloud_path": True for c in ("va", "wa", "pa")})
    def clock(now):
        class Clock(scrape.datetime):
            @classmethod
            def now(cls, tz=None):
                return now if tz else now.replace(tzinfo=None)
        return Clock

    real_dt = scrape.datetime
    for now, expected in ((datetime(2026, 12, 26, tzinfo=timezone.utc), []), (datetime(2027, 3, 1, tzinfo=timezone.utc), ["va"])):
        monkeypatch.setattr(scrape, "datetime", clock(now))
        client.data.pop(redis_store.FULL_WALK_SLOT_KEY, None)
        assert await _due_states(["va", "wa", "pa"], flipped) == expected  # before every date: none; after: the one slot
    monkeypatch.setattr(scrape, "datetime", real_dt)
