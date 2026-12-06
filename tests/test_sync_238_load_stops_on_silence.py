"""SYNC-238: a Fargate load is stopped only after its task log goes silent, never because a clock ran out while it logs.

The load wait (`_run_load_on_fargate`) used to be a hard ceiling (`load_timeout_seconds`, 2 h; Minnesota raised it to a week). It now
uses the scrape's stall mode: stop after `stall_seconds` (45 min) with no new log line; `load_timeout_seconds` is only the age of
one "still running" alert. A fake clock and a fake log stream stand in for time and CloudWatch.
"""

from __future__ import annotations

from unittest.mock import patch

from ddp_sync.pipelines import cloud_scrape_trigger as cst

HOUR = 3600.0
STALL_S = 2700  # 45 min, the shared default (`_DEFAULT_STALL_S`)


class Clock:
    def __init__(self, step_s=60.0):
        self.now = 1_800_000_000.0
        self.step_s = step_s

    def monotonic(self):
        return self.now

    def time(self):
        return self.now

    def sleep(self, _s):
        self.now += self.step_s


class Ecs:
    """The load task runs until `finish_at` (a clock time) or until stop_task is called, then reports STOPPED."""

    def __init__(self, clock, finish_at=None):
        self.clock, self.finish_at, self.stopped = clock, finish_at, False
        self.stop_task_calls = []

    def describe_tasks(self, **_kw):
        done = self.stopped or (self.finish_at is not None and self.clock.now >= self.finish_at)
        if not done:
            return {"tasks": [{"lastStatus": "RUNNING", "containers": []}]}
        code = 137 if self.stopped else 0
        return {"tasks": [{"lastStatus": "STOPPED", "containers": [{"name": "scraper", "exitCode": code}]}]}

    def stop_task(self, **kw):
        self.stop_task_calls.append(kw)
        self.stopped = True
        return {}


class Logs:
    """The newest log line's time is whatever `newest_at(now)` says (None: an empty stream)."""

    def __init__(self, clock, newest_at):
        self.clock, self.newest_at = clock, newest_at

    def get_log_events(self, **_kw):
        t = self.newest_at(self.clock.now)
        return {"events": [] if t is None else [{"timestamp": int(t * 1000), "message": "x"}]}


CFG = {"cluster": "c", "load_timeout_seconds": 7200}


def _load(clock, ecs, logs, cfg=None):
    alerts = []
    with (
        patch.object(cst, "time", clock),
        patch.object(cst, "post_alert", side_effect=lambda text, source: alerts.append(source)),
        patch.object(cst, "_release_stopped_run_lock", return_value="lock released") as release,
    ):
        result = cst._run_load_on_fargate(
            "mn", "session=2025", "mn-run1", cfg or CFG, ecs, load_task_arn="arn:load", logs_client=logs
        )
    return result, alerts, release


def test_a_load_that_keeps_logging_past_two_hours_is_not_stopped():
    clock = Clock()
    start = clock.now
    ecs = Ecs(clock, finish_at=start + 5 * HOUR)  # finishes by itself after 5 h
    logs = Logs(clock, lambda now: now - 30)  # a line 30 s ago, always
    (ok, detail), alerts, release = _load(clock, ecs, logs)
    assert ok, detail
    assert ecs.stop_task_calls == []
    release.assert_not_called()
    assert alerts == ["openstates_scrape.long_run"]  # one "still running" alert at the 2 h age, and nothing else


def test_a_load_silent_for_45_minutes_is_stopped_and_its_lock_released():
    clock = Clock()
    start = clock.now
    ecs = Ecs(clock, finish_at=start + 10 * HOUR)
    logs = Logs(clock, lambda now: start)  # one line at the start, then nothing
    (ok, detail), _alerts, release = _load(clock, ecs, logs)
    assert not ok
    assert "stalled: no new log line for" in detail
    assert len(ecs.stop_task_calls) == 1
    assert "stall" in ecs.stop_task_calls[0]["reason"]
    assert clock.now - start < STALL_S + 120  # stopped at 45 min, not at 2 h
    release.assert_called_once()
    assert release.call_args.args[2:5] == ("mn_2025", "mn-run1", "_import_lock")


def test_a_line_at_44_minutes_resets_the_silence_clock():
    clock = Clock()
    start = clock.now
    ecs = Ecs(clock, finish_at=start + 3 * HOUR)
    # a line at +44 min, then silence again: stopped 45 min after THAT line (at ~+89 min), not at +45 min
    logs = Logs(clock, lambda now: start if now < start + 44 * 60 else start + 44 * 60)
    (ok, _detail), _alerts, _release = _load(clock, ecs, logs)
    assert not ok
    stopped_at = clock.now - start
    assert 89 * 60 <= stopped_at < 91 * 60, stopped_at


def test_an_unreadable_log_never_counts_as_silence():
    clock = Clock()
    start = clock.now
    ecs = Ecs(clock, finish_at=start + 4 * HOUR)

    class Broken:
        def get_log_events(self, **_kw):
            raise RuntimeError("throttled")

    (ok, detail), _alerts, _release = _load(clock, ecs, Broken())
    assert ok, detail
    assert ecs.stop_task_calls == []


def test_a_states_own_limit_is_only_the_alert_age_not_a_stop():
    """Minnesota's 604,800 s override is no longer needed: with it or without, a logging load runs to its end."""
    for limit in (7200, 604800):
        clock = Clock()
        ecs = Ecs(clock, finish_at=clock.now + 5 * HOUR)
        logs = Logs(clock, lambda now: now - 30)
        (ok, _), alerts, _ = _load(clock, ecs, logs, {**CFG, "load_timeout_seconds": limit})
        assert ok and ecs.stop_task_calls == []
        # the alert comes at 2 h with the shared limit and never within a 5 h load with the week-long one
        assert alerts == (["openstates_scrape.long_run"] if limit == 7200 else [])


def test_run_load_hands_its_logs_client_to_the_fargate_load_wait():
    seen = {}

    def fake_wait(task_arn, cfg, ecs, **kw):
        seen["logs"] = kw.get("logs_client")
        return 0, ""

    marker = object()
    with patch.object(cst, "_wait_for_task_stop", fake_wait):
        ok, detail = cst._run_load(
            "mn", None, "mn-run1", "/root", {"load_on_fargate": True, "cluster": "c"}, None,
            ecs_client=object(), load_task_arn="arn:load", logs_client=marker,
        )
    assert ok, detail
    assert seen["logs"] is marker
