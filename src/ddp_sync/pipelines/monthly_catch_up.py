"""SYNC-262: a monthly job whose fire time passed while ddp-sync was down is caught up at startup.

The scheduler keeps its jobs in memory, so a restart across a monthly fire time (launchd restarts the Mac service about every
13 h) forgets that fire: the next one is computed from "now", a month later (SYNC-260). At startup this compares the job's
last SUCCESSFUL run with the most recent scheduled fire time and, when the last run is older than that fire and the fire is
no more than `CATCH_UP_WINDOW_DAYS` ago, runs the job once and logs `monthly catch-up: <job>`.

Only the WAF cookie publish has a "last successful run" that survives a restart: the published file's own age
(`cookie_age_alert.read_cookie_age`, SYNC-261). The other monthly job (Wikipedia paragraphs) keeps no last-run record, so it is
not caught up here (no new store was added for it). Pure functions take `now` so tests use a fake clock.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

import structlog

logger = structlog.get_logger()

CATCH_UP_WINDOW_DAYS = 7


def most_recent_fire(day_of_month: int, hour: int, minute: int, now: datetime) -> datetime | None:
    """The latest UTC time at or before `now` that a monthly cron on `day_of_month` hh:mm fires (months without that day are
    skipped, as APScheduler's CronTrigger skips them). None when no month in the last 13 has the day."""
    year, month = now.year, now.month
    for _ in range(13):
        try:
            fire = datetime(year, month, day_of_month, hour, minute, tzinfo=UTC)
        except ValueError:
            fire = None
        if fire is not None and fire <= now:
            return fire
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return None


def needs_catch_up(last_run: datetime | None, fire: datetime | None, now: datetime, window_days: float = CATCH_UP_WINDOW_DAYS) -> bool:
    """True when the last successful run is older than the most recent fire and that fire is within the window."""
    if last_run is None or fire is None:
        return False
    return last_run < fire and (now - fire) <= timedelta(days=window_days)


async def monthly_catch_up(
    job: str,
    day_of_month: int,
    hour: int,
    minute: int,
    read_last_run: Callable[[datetime], Awaitable[datetime | None]],
    run: Callable[[], Awaitable[object]],
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> bool:
    """Run `run()` once when `job`'s last successful run (from `read_last_run(now)`; None = no record) is older than its most
    recent fire and the fire is inside the window. Returns True when it ran. Never raises."""
    try:
        now = clock()
        fire = most_recent_fire(day_of_month, hour, minute, now)
        last = await read_last_run(now)
        if last is None:
            logger.info("monthly catch-up: no last-run record, nothing to compare; behaving as scheduled", job=job)
            return False
        if not needs_catch_up(last, fire, now):
            logger.info("monthly catch-up: not needed", job=job, last_run=last.isoformat(), last_fire=fire.isoformat() if fire else None)
            return False
        logger.info(f"monthly catch-up: {job}", job=job, last_run=last.isoformat(), missed_fire=fire.isoformat())
        await run()
        return True
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 - a catch-up must never crash the scheduler
        logger.error("monthly catch-up: failed (reading the last run or running the job)", job=job, error=type(exc).__name__ + ": " + str(exc))
        return False
