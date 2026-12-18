"""OPEN-188: a failed Michigan cookie publish retries daily (bounded) and always leaves an ERROR line plus one Slack alert."""

from __future__ import annotations

import tempfile
import textwrap
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from structlog.testing import capture_logs

from ddp_sync.pipelines import mi_cookie_publish as mcp
from ddp_sync.pipelines.monthly_catch_up import monthly_catch_up
from ddp_sync.scheduler import UpdateScheduler
from ddp_sync.services.scrapebot_client import ScrapeBotDispatchError

SECRET = "s3cr3t-cookie-value"
FIRE = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)


# ---- (a) the daily retry: the real monthly_catch_up, a fake clock and a fake published file ----

class World:
    def __init__(self, last):
        self.last, self.runs = last, 0

    async def read(self, now):
        return self.last

    async def run(self):
        self.runs += 1

    async def day(self, n):  # the daily check, n days and 2 hours after the 1st 08:00 fire
        now = FIRE + timedelta(days=n, hours=2)
        return await monthly_catch_up("job", 1, 8, 0, self.read, self.run, clock=lambda: now)


@pytest.mark.asyncio
async def test_a_failed_publish_is_retried_every_day_inside_the_window():
    w = World(FIRE - timedelta(days=30))  # the 1st failed: the file is still last month's
    for n in range(0, 7):
        assert await w.day(n) is True
    assert w.runs == 7


@pytest.mark.asyncio
async def test_retry_stops_after_the_window():
    w = World(FIRE - timedelta(days=30))
    assert await w.day(8) is False  # 8 d 2 h after the fire: outside the 7-day bound
    assert w.runs == 0


@pytest.mark.asyncio
async def test_the_day_seven_check_at_ten_is_outside_the_window_so_the_last_retry_is_day_six():
    w = World(FIRE - timedelta(days=30))
    assert await w.day(6) is True    # 6 d 2 h after the fire
    assert await w.day(7) is False   # 7 d 2 h: just past the 7-day bound


@pytest.mark.asyncio
async def test_no_retry_after_a_success():
    w = World(FIRE + timedelta(minutes=3))  # the 1st's publish landed
    for n in range(0, 7):
        assert await w.day(n) is False
    assert w.runs == 0


@pytest.mark.asyncio
async def test_a_retry_that_succeeds_ends_the_retrying():
    w = World(FIRE - timedelta(days=30))
    assert await w.day(1) is True    # attempt fails: the file stays old
    assert await w.day(2) is True    # attempt succeeds
    w.last = FIRE + timedelta(days=2, hours=2)
    assert await w.day(3) is False
    assert w.runs == 2


def _sched(yaml_extra: str, publish=True, age_flag=False, age_yaml=True) -> UpdateScheduler:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(textwrap.dedent(f"""
        openstates_scrape:
          mi_cookie_publish:
            enabled: true
            day_of_month: 1
            sync_time_utc: "08:00"
{yaml_extra}
          cookie_age_alert:
            enabled: {str(age_yaml).lower()}
        """))
    s = MagicMock()
    s.mi_cookie_publish_enabled = publish
    s.cookie_age_alert_enabled = age_flag
    return UpdateScheduler(settings=s, config_path=Path(f.name))


def _ids(sched):
    return [p[0].id for p in sched.scheduler._pending_jobs]


@pytest.mark.asyncio
async def test_scheduler_registers_the_daily_retry_only_when_the_yaml_names_a_time():
    on = _sched('            daily_retry_utc: "10:00"')
    on._register_mi_cookie_publish_job()
    assert _ids(on).count("mi_cookie_publish_daily_retry") == 1 and _ids(on).count("mi_cookie_publish_catch_up") == 1
    off = _sched("")
    off._register_mi_cookie_publish_job()
    assert "mi_cookie_publish_daily_retry" not in _ids(off)


def test_the_shared_yaml_turns_the_daily_retry_on_for_the_publish_job():
    import yaml

    cfg = yaml.safe_load((Path(__file__).parent.parent / "config" / "sync_schedule.yaml").read_text())
    assert cfg["openstates_scrape"]["mi_cookie_publish"]["daily_retry_utc"] == "10:00"


def test_other_monthly_jobs_and_the_default_window_are_unchanged():
    from ddp_sync.pipelines import monthly_catch_up as m

    assert m.CATCH_UP_WINDOW_DAYS == 7
    interval = _sched('            daily_retry_utc: "10:00"')
    # the interval-schedule branch (no day_of_month) registers neither a catch-up nor a retry
    interval._sync_config["openstates_scrape"]["mi_cookie_publish"].pop("day_of_month")
    interval._register_mi_cookie_publish_job()
    assert "mi_cookie_publish_daily_retry" not in _ids(interval) and "mi_cookie_publish_catch_up" not in _ids(interval)


# ---- (b) the failure log line and the one daily alert ----

@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "p")
    mcp._alerted.clear()


def _run(coro_factory):
    return coro_factory()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["mint", "upload", "boom"])
async def test_every_failure_logs_one_error_and_alerts_with_no_secret(failure):
    from boto3.exceptions import S3UploadFailedError

    mint = patch.object(mcp.scrapebot_client, "dispatch_mint_cookies",
                        side_effect=ScrapeBotDispatchError(f"mint_incomplete {SECRET}") if failure == "mint" else None,
                        return_value={"cookies": [{"name": "x", "value": SECRET, "expires": 0}], "user_agent": "ua"})
    s3 = MagicMock()
    if failure == "upload":
        s3.upload_file.side_effect = S3UploadFailedError(f"AccessDenied {SECRET}")
    if failure == "boom":
        s3.upload_file.side_effect = RuntimeError(SECRET)
    with mint, patch.object(mcp.boto3, "client", return_value=s3), patch.object(mcp, "post_alert", return_value=True) as alert, \
            capture_logs() as logs:
        result = await mcp.run_mi_cookie_publish_job({})
    assert result["success"] is False
    errors = [e for e in logs if e["event"] == "mi_cookie_publish: publish failed"]
    assert len(errors) == 1 and errors[0]["log_level"] == "error"
    assert errors[0]["job"] == "mi_cookie_publish" and errors[0]["jurisdiction"] == "mi"
    assert errors[0]["reason"] == {"mint": "mint_failed", "upload": "publish_failed", "boom": "unexpected_error"}[failure]
    assert alert.call_count == 1
    text = alert.call_args.args[0]
    assert alert.call_args.kwargs["source"] == "mi_cookie_publish"
    assert errors[0]["reason"] in text and "`mi`" in text
    assert SECRET not in text and SECRET not in repr(errors)


@pytest.mark.asyncio
async def test_missing_prefix_also_alerts(monkeypatch):
    monkeypatch.delenv("SCRAPER_MEMORY_PREFIX")
    with patch.object(mcp, "post_alert", return_value=True) as alert:
        await mcp.run_mi_cookie_publish_job({})
    assert alert.call_count == 1 and "missing_scraper_memory_prefix" in alert.call_args.args[0]


@pytest.mark.asyncio
async def test_the_failure_alert_fires_once_per_day_with_a_dated_dedupe_key():
    with patch.object(mcp.scrapebot_client, "dispatch_mint_cookies", side_effect=ScrapeBotDispatchError("x")), \
            patch.object(mcp, "post_alert", return_value=True) as alert:
        await mcp.run_mi_cookie_publish_job({})
        await mcp.run_mi_cookie_publish_job({})  # a second failure the same day (e.g. a start-up catch-up)
        assert alert.call_count == 1
        today = datetime.now(UTC).date().isoformat()
        assert alert.call_args.kwargs["dedupe_key"] == f"mi_cookie_publish_failed:mi:{today}"
        mcp._alerted.clear()
        mcp._alerted.add(("mi", "2000-01-01"))  # yesterday's record does not silence today
        await mcp.run_mi_cookie_publish_job({})
        assert alert.call_count == 2


@pytest.mark.asyncio
async def test_a_broken_alert_never_raises():
    with patch.object(mcp.scrapebot_client, "dispatch_mint_cookies", side_effect=ScrapeBotDispatchError("x")), \
            patch.object(mcp, "post_alert", side_effect=RuntimeError("slack down")):
        assert (await mcp.run_mi_cookie_publish_job({}))["success"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize("first", [False, "raise"])
async def test_a_failed_alert_send_does_not_silence_the_next_failure_the_same_day(first):
    send = [RuntimeError("slack down")] if first == "raise" else [False]
    with patch.object(mcp.scrapebot_client, "dispatch_mint_cookies", side_effect=ScrapeBotDispatchError("x")), \
            patch.object(mcp, "post_alert", side_effect=send + [True, True]) as alert:
        await mcp.run_mi_cookie_publish_job({})  # alert not delivered
        await mcp.run_mi_cookie_publish_job({})  # tries again, delivered
        await mcp.run_mi_cookie_publish_job({})  # delivered already today: silent
    assert alert.call_count == 2


@pytest.mark.asyncio
async def test_a_success_alerts_nothing():
    s3 = MagicMock()
    with patch.object(mcp.scrapebot_client, "dispatch_mint_cookies", return_value={"cookies": [{"name": "x", "value": "v", "expires": 0}], "user_agent": "ua"}), \
            patch.object(mcp.boto3, "client", return_value=s3), patch.object(mcp, "post_alert") as alert:
        assert (await mcp.run_mi_cookie_publish_job({}))["success"] is True
    alert.assert_not_called()


# ---- (b) the age-alert host gate stays, but a missing gate is loud ----

def test_age_alert_off_on_a_publishing_host_warns_at_startup():
    sched = _sched("", publish=True, age_flag=False)
    with capture_logs() as logs:
        sched._register_cookie_age_alert_job()
    warns = [e for e in logs if e["log_level"] == "warning" and "OFF on this host" in e["event"]]
    assert len(warns) == 1 and "cookie_age_alert" not in _ids(sched)


def test_age_alert_off_on_a_non_publishing_host_stays_quiet():
    sched = _sched("", publish=False, age_flag=False)  # EC2: no publish, no age alert, no warning
    with capture_logs() as logs:
        sched._register_cookie_age_alert_job()
    assert not [e for e in logs if e["log_level"] == "warning"]


def test_age_alert_on_registers_and_does_not_warn():
    sched = _sched("", publish=True, age_flag=True)
    with capture_logs() as logs:
        sched._register_cookie_age_alert_job()
    assert "cookie_age_alert" in _ids(sched) and not [e for e in logs if e["log_level"] == "warning"]
