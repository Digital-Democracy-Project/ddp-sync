"""SYNC-262: a monthly job missed across a restart is caught up once at start-up. Fake clock, fake last-run store."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
import structlog

from ddp_sync.pipelines.monthly_catch_up import (
    monthly_catch_up,
    most_recent_fire,
    needs_catch_up,
)
from ddp_sync.scheduler import UpdateScheduler

UTC = UTC
FIRE = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)  # day 1, 08:00


class World:
    """A fake clock plus a fake 'last successful run' that a run of the job moves to the clock's time."""

    def __init__(self, now, last):
        self.now, self.last, self.runs = now, last, 0

    async def read(self, now):
        return self.last

    async def run(self):
        self.runs += 1
        self.last = self.now

    async def restart(self, now=None):
        if now:
            self.now = now
        return await monthly_catch_up("job", 1, 8, 0, self.read, self.run, clock=lambda: self.now)


@pytest.mark.asyncio
async def test_a_restart_after_the_fire_with_a_stale_last_run_runs_once():
    w = World(FIRE + timedelta(hours=5), FIRE - timedelta(days=30))
    assert await w.restart() is True
    assert w.runs == 1


@pytest.mark.asyncio
async def test_b_a_fresh_last_run_does_not_run():
    w = World(FIRE + timedelta(hours=5), FIRE + timedelta(minutes=2))
    assert await w.restart() is False
    assert w.runs == 0


@pytest.mark.asyncio
async def test_c_a_restart_before_the_fire_time_does_not_run():
    # 07:00 on the 1st: the most recent fire is last month's, which the stale last run already covers
    w = World(FIRE - timedelta(hours=1), datetime(2026, 11, 1, 8, 1, tzinfo=UTC))
    assert await w.restart() is False
    assert w.runs == 0


@pytest.mark.asyncio
async def test_d_two_restarts_in_a_row_run_once():
    w = World(FIRE + timedelta(hours=5), FIRE - timedelta(days=30))
    assert await w.restart() is True
    assert await w.restart(FIRE + timedelta(hours=18)) is False
    assert w.runs == 1


@pytest.mark.asyncio
async def test_e_no_last_run_record_behaves_as_today_and_logs_why():
    w = World(FIRE + timedelta(hours=5), None)
    with structlog.testing.capture_logs() as logs:
        assert await w.restart() is False
    assert w.runs == 0
    assert any("no last-run record" in e["event"] for e in logs)


@pytest.mark.asyncio
async def test_outside_the_seven_day_window_does_not_run():
    w = World(FIRE + timedelta(days=7, minutes=1), FIRE - timedelta(days=30))
    assert await w.restart() is False
    w2 = World(FIRE + timedelta(days=7), FIRE - timedelta(days=30))
    assert await w2.restart() is True


@pytest.mark.asyncio
async def test_one_info_line_and_a_failing_run_never_raises():
    w = World(FIRE + timedelta(hours=5), FIRE - timedelta(days=30))

    async def boom():
        raise RuntimeError("x")

    with structlog.testing.capture_logs() as logs:
        assert await monthly_catch_up("cookie", 1, 8, 0, w.read, boom, clock=lambda: w.now) is False
    assert any(e["event"] == "monthly catch-up: cookie" and e["log_level"] == "info" for e in logs)


def test_most_recent_fire_handles_year_start_and_short_months():
    assert most_recent_fire(1, 8, 0, datetime(2027, 1, 1, 7, 59, tzinfo=UTC)) == datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
    assert most_recent_fire(31, 8, 0, datetime(2026, 3, 5, tzinfo=UTC)) == datetime(2026, 1, 31, 8, 0, tzinfo=UTC)  # no Feb 31
    assert needs_catch_up(None, FIRE, FIRE) is False


def _sched(yaml_extra: str) -> UpdateScheduler:
    import tempfile
    import textwrap
    from pathlib import Path

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(textwrap.dedent(f"""
        openstates_scrape:
          mi_cookie_publish:
            enabled: true
{yaml_extra}
        """))
    s = MagicMock()
    s.mi_cookie_publish_enabled = True
    return UpdateScheduler(settings=s, config_path=Path(f.name))


@pytest.mark.asyncio
async def test_scheduler_registers_one_catch_up_only_for_the_monthly_schedule():
    def ids(sched):
        return [p[0].id for p in sched.scheduler._pending_jobs]

    monthly = _sched('            day_of_month: 1\n            sync_time_utc: "08:00"')
    monthly._register_mi_cookie_publish_job()
    assert ids(monthly).count("mi_cookie_publish_catch_up") == 1
    interval = _sched("            interval_hours: 6")
    interval._register_mi_cookie_publish_job()
    assert "mi_cookie_publish" in ids(interval) and "mi_cookie_publish_catch_up" not in ids(interval)


@pytest.mark.asyncio
async def test_start_up_just_before_a_fire_leaves_that_fire_to_the_cron(monkeypatch):
    """pm-review: the catch-up job runs 60 s after start, possibly after the fire. It must judge as of the START time, so a
    start-up at 07:59:30 (stale last run, last month's fire is the latest before start) does not publish at 08:01:30."""
    import ddp_sync.scheduler as scheduler_mod
    from ddp_sync.pipelines import cookie_age_alert, mi_cookie_publish

    start = datetime(2026, 12, 1, 7, 59, 30, tzinfo=UTC)

    class _Dt(datetime):
        calls = 0

        @classmethod
        def now(cls, tz=None):
            _Dt.calls += 1
            return start if _Dt.calls == 1 else start + timedelta(seconds=120)  # later calls: after the fire

    monkeypatch.setattr(scheduler_mod, "datetime", _Dt)
    monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "p")
    published = []

    async def fake_publish(config=None):
        published.append(1)

    monkeypatch.setattr(mi_cookie_publish, "run_mi_cookie_publish_job", fake_publish)
    # last publish 29 days ago (Nov 1 08:00 -> stale only against a fire after it; Dec 1 08:00 had not happened at start)
    monkeypatch.setattr(cookie_age_alert, "read_cookie_age",
                        lambda *a, **k: {"status": "read", "age_days": (start - datetime(2026, 11, 1, 8, 1, tzinfo=UTC)).total_seconds() / 86400})
    sched = _sched('            day_of_month: 1\n            sync_time_utc: "08:00"')
    sched._register_mi_cookie_publish_job()
    job = [p[0] for p in sched.scheduler._pending_jobs if p[0].id == "mi_cookie_publish_catch_up"][0]
    await job.func()
    assert published == []


# ---- adapter level: the real reader's result shape ({"status": "read", "age_days": unrounded float}) ----

def _patch_reader(monkeypatch, result=None, exc=None):
    from ddp_sync.pipelines import cookie_age_alert

    def fake(state, bucket, prefix, now, s3_client=None):
        if exc:
            raise exc
        return result(now) if callable(result) else result

    monkeypatch.setattr(cookie_age_alert, "read_cookie_age", fake)


def _written(minutes_before_now_fire_offset):
    """A reader result for a file written `offset` minutes after FIRE, as the reader computes it at `now`."""
    return lambda now: {"status": "read", "age_days": (now - (FIRE + timedelta(minutes=minutes_before_now_fire_offset))).total_seconds() / 86400}


@pytest.mark.asyncio
@pytest.mark.parametrize("offset,runs", [(-5, True), (5, False)])
async def test_reader_shape_file_written_5_minutes_before_or_after_the_fire(monkeypatch, offset, runs):
    from ddp_sync.scheduler import _cookie_last_run

    monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "p")
    _patch_reader(monkeypatch, _written(offset))
    now = FIRE + timedelta(hours=5)
    ran = []

    async def run():
        ran.append(1)

    assert await monthly_catch_up("c", 1, 8, 0, _cookie_last_run, run, clock=lambda: now) is runs
    assert bool(ran) is runs


@pytest.mark.asyncio
@pytest.mark.parametrize("setup,reason", [
    ("noprefix", "SCRAPER_MEMORY_PREFIX is not set"),
    ({"status": "missing", "age_days": None}, "is missing"),
    ({"status": "unreadable", "age_days": None}, "is unreadable"),
])
async def test_no_record_log_says_why(monkeypatch, setup, reason):
    from ddp_sync.scheduler import _cookie_last_run

    if setup == "noprefix":
        monkeypatch.delenv("SCRAPER_MEMORY_PREFIX", raising=False)
    else:
        monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "p")
        _patch_reader(monkeypatch, setup)
    ran = []

    async def run():
        ran.append(1)

    with structlog.testing.capture_logs() as logs:
        assert await monthly_catch_up("c", 1, 8, 0, _cookie_last_run, run, clock=lambda: FIRE + timedelta(hours=5)) is False
    assert not ran
    assert any("no last-run record" in e["event"] and reason in e["event"] for e in logs)


@pytest.mark.asyncio
async def test_a_reader_exception_keeps_start_up_alive_and_logs_the_reason(monkeypatch):
    from ddp_sync.scheduler import _cookie_last_run

    monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "p")
    _patch_reader(monkeypatch, exc=RuntimeError("s3 down"))
    ran = []

    async def run():
        ran.append(1)

    with structlog.testing.capture_logs() as logs:
        assert await monthly_catch_up("c", 1, 8, 0, _cookie_last_run, run, clock=lambda: FIRE + timedelta(hours=5)) is False
    assert not ran
    assert any(e["log_level"] == "error" and "RuntimeError: s3 down" in e["error"] for e in logs)
