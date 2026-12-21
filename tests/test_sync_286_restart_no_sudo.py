"""SYNC-286: `ddp-sync restart` runs as the service's own user with no sudo: the service restarts itself and launchd starts it again.

Nothing real is touched: a fake Redis, a fake git, a scripted status, and a stand-in for the process exit. The checks themselves
(`check_restartable`, `git_preflight`) are the safe-restart script's own, loaded from this checkout, and pinned by
tests/test_sync_277_safe_restart.py; here each is pinned again THROUGH the no-sudo path. `yes` (Ramon, 2026-12-21: "Yes: sessions may use
--yes") is OFF by default and means what the script's `--yes` means: a run one resume short of its limit, or resuming off, may be marked lost
(announced); a run AT its limit and every other refusal stay refused."""

from __future__ import annotations

import asyncio
import json
import os
import signal
import threading

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync import cli
from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes import health
from ddp_sync.pipelines.scraper_triggered_legbot import RESTART_STOPPED_ERROR
from ddp_sync.services import run_pause
from ddp_sync.services import safe_restart as sr

SCRIPT = sr._script()


def run_rec(run_id="legbot-session-nj", status="running", count=0, **extra):
    return {"run_id": run_id, "status": status, "jurisdiction_iso2": "NJ", "session_code": "222", "resume_count": count, **extra}


def snapshot(runs=(), **extra):
    return {"pause": run_pause.pause_state(), "session_resume_max": 2, "background_session_runs": list(runs), "running": [],
            "fargate_jobs": [], "sync_tasks": [], "unreadable": [], **extra}


class FakeRedis:
    def __init__(self):
        self.d: dict = {}
        self.deleted: list = []

    async def get(self, key):
        return self.d.get(key)

    async def set(self, key, value, ex=None, nx=False):
        if nx and key in self.d:
            return None
        self.d[key] = value
        return True

    async def delete(self, *keys):
        for k in keys:
            self.d.pop(k, None)
            self.deleted.append(k)
        return len(keys)


class World:
    """The fake outside: scripted statuses, git answers, an exit that only records."""

    def __init__(self, monkeypatch):
        self.redis = FakeRedis()
        self.calls: list[str] = []
        self.statuses: list = []  # callables or dicts, consumed in turn; the last repeats
        self.git_answers = {"rev-parse --abbrev-ref HEAD": "main", "remote get-url origin": SCRIPT.ORIGINS[0] + ".git",
                            "status --porcelain": "", "fetch origin main": "", "diff --name-only --diff-filter=A HEAD..FETCH_HEAD": "src/new.py",
                            "rev-parse HEAD": "aaa", "pull --ff-only origin main": "Fast-forward", "rev-parse FETCH_HEAD": "aaa",
                            "log --oneline aaa..aaa": ""}
        world = self
        monkeypatch.setattr(run_pause, "_client", lambda: world.redis)
        monkeypatch.setattr(run_pause, "_state", None)
        monkeypatch.setattr(run_pause, "_held_runs", {})
        monkeypatch.setattr(SCRIPT, "POLL_S", 0.001)
        monkeypatch.setattr(SCRIPT, "SETTLE_TIMEOUT_S", 0.05)  # a run that never settles is read as a problem at once

        class Git:
            def log(self, text):
                pass

            def git(self, *args, raw=False):
                key = " ".join(a for a in args if a not in ("-z", "--no-renames"))
                world.calls.append("git " + key + (" [paused]" if run_pause.is_paused() else " [not paused]"))
                answer = world.git_answers.get(key)
                if isinstance(answer, Exception):
                    raise answer
                if answer is None and args[:2] == ("log", "--oneline"):
                    answer = ""
                if isinstance(answer, tuple):
                    return answer
                if "-z" in args and answer:
                    answer = "\0".join(answer.splitlines()) + "\0"
                return 0, answer

        async def status():
            item = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
            return item() if callable(item) else item

        monkeypatch.setattr(sr, "_GitIO", Git)
        monkeypatch.setattr(sr, "_status", status)
        monkeypatch.setattr(sr, "_exit_process", lambda: self.calls.append("EXIT"))
        self.alerts: list = []
        monkeypatch.setattr("ddp_sync.slack_alerts.post_alert", lambda text, **kw: self.alerts.append((text, kw)) or True)

    async def settle(self):
        while sr._tasks:
            await asyncio.gather(*list(sr._tasks))

    def record(self):
        raw = self.redis.d.get(sr.RECORD_KEY)
        return json.loads(raw) if raw else None

    @property
    def exited(self):
        return "EXIT" in self.calls

    @property
    def pulled(self):
        return any(c.startswith("git pull") for c in self.calls)


@pytest.fixture
def world(monkeypatch):
    return World(monkeypatch)


def clean(world, count=0):
    before = lambda: snapshot([run_rec(count=count)])
    world.statuses = [before]


async def started(world):
    answer = await sr.request_restart("test")
    await world.settle()
    return answer


async def assert_nothing_changed(world, answer, why_contains=""):
    assert answer["result"] == "refused", answer
    assert why_contains in "; ".join(answer["why"])
    assert not run_pause.is_paused() and not world.exited and not world.pulled
    assert sr.LOCK_KEY not in world.redis.d  # the lock is not left behind
    assert world.record() is None


# ---- the whole sequence ------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_the_clean_case_pauses_then_pulls_then_exits_and_the_pause_stays_on_for_the_next_process(world):
    clean(world)
    answer = await started(world)
    assert answer["result"] == "started"
    assert [c for c in world.calls if c.startswith("git pull") or c == "EXIT"] == ["git pull --ff-only origin main [paused]", "EXIT"]
    assert run_pause.pause_state()["paused_by"] == sr.RESTART_BY  # still on: the next process takes it off
    record = world.record()
    assert record["state"] == "exiting" and record["head_after"] == "aaa" and record["runs_before"] == [{"run_id": "legbot-session-nj"}]
    assert sr.LOCK_KEY in world.redis.d  # held across the exit


@pytest.mark.asyncio
async def test_the_pull_is_fast_forward_only_and_of_main(world):
    clean(world)
    await started(world)
    assert "git pull --ff-only origin main [paused]" in world.calls
    assert not any(c.startswith("git pull") and "--ff-only" not in c for c in world.calls)


# ---- every refusal of the script, through the no-sudo path, always without --yes ----------------------------------------

@pytest.mark.parametrize("status,words", [
    (snapshot(fargate_jobs=[{"run_id": "mi-1"}]), "cloud load/scrape"),
    (snapshot(running=[{"kind": "single-bill LegBot run", "run_id": "x"}]), "would stop and not resume"),
    (snapshot(sync_tasks=[{"task_id": "t"}]), "sync task"),
    (snapshot(unreadable=["redis"]), "could not read"),
    (snapshot([run_rec(count=1)]), "one more restart marks it lost"),  # one resume short of the limit: needs --yes, never here
    (snapshot([run_rec(count=2)]), "marks it lost"),
    (snapshot([run_rec(count=None)]), "not reported"),
    (snapshot([run_rec(count=0)], session_resume_max=0), "resuming is turned off"),
    (snapshot([run_rec(count=0)], session_resume_max=None), "not reported"),
])
@pytest.mark.asyncio
async def test_the_scripts_refusals_hold_here_and_nothing_changes(world, status, words):
    world.statuses = [status]
    await assert_nothing_changed(world, await sr.request_restart("test"), words)


@pytest.mark.asyncio
async def test_someone_elses_pause_is_not_touched_and_not_restarted_over(world):
    await run_pause.pause("api-v3 rebuild", "")
    world.statuses = [lambda: snapshot([run_rec()])]
    answer = await sr.request_restart("test")
    assert answer["result"] == "refused" and "someone else's pause" in answer["why"][0]
    assert run_pause.pause_state()["paused_by"] == "api-v3 rebuild" and not world.exited


@pytest.mark.parametrize("key,answer,words", [
    ("rev-parse --abbrev-ref HEAD", "feature", "not main"),
    ("remote get-url origin", "https://example.com/x.git", "origin is not"),
    ("status --porcelain", " M src/a.py", "changes to tracked files"),
    ("fetch origin main", (1, "no network"), "fetch"),
])
@pytest.mark.asyncio
async def test_the_git_checks_refuse_before_any_pause(world, key, answer, words):
    clean(world)
    world.git_answers[key] = answer
    await assert_nothing_changed(world, await sr.request_restart("test"), words)


@pytest.mark.asyncio
async def test_an_untracked_path_in_the_way_of_an_incoming_file_refuses(world):
    clean(world)
    world.git_answers["status --porcelain"] = "?? src/new.py"
    await assert_nothing_changed(world, await sr.request_restart("test"), "in the way")


# ---- backing out after the pause puts the pause back ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_load_that_starts_while_pausing_stops_the_restart_and_puts_the_pause_back(world):
    ok = lambda: snapshot([run_rec()])
    paused_with_load = lambda: snapshot([run_rec()], fargate_jobs=[{"run_id": "mi-2"}])
    world.statuses = [ok, paused_with_load]
    answer = await started(world)
    assert answer["result"] == "started"
    assert not run_pause.is_paused() and not world.exited and not world.pulled
    assert world.record()["state"] == "stopped" and "cloud load/scrape" in world.record()["message"]
    assert sr.LOCK_KEY not in world.redis.d


@pytest.mark.asyncio
async def test_the_check_after_the_pause_is_without_yes_too(world):
    ok = lambda: snapshot([run_rec(count=0)])
    one_short = lambda: snapshot([run_rec(count=1)])
    world.statuses = [ok, one_short]
    await started(world)
    assert not world.exited and not world.pulled and not run_pause.is_paused() and "marks it lost" in world.record()["message"]


@pytest.mark.asyncio
async def test_the_last_look_is_right_before_the_stop_after_the_pull(world):
    ok = lambda: snapshot([run_rec(count=0)])
    load_after_pull = lambda: snapshot([run_rec(count=0)], fargate_jobs=[{"run_id": "mi-3"}])
    world.statuses = [ok, ok, load_after_pull]  # request, paused, then the look after the pull
    await started(world)
    assert world.pulled and not world.exited and not run_pause.is_paused() and "cloud load/scrape" in world.record()["message"]


@pytest.mark.asyncio
async def test_a_run_that_appears_while_pausing_is_verified_after_the_restart_too(world):
    first = lambda: snapshot([run_rec("legbot-session-nj")])
    paused = lambda: snapshot([run_rec("legbot-session-nj"), run_rec("legbot-session-ga")])
    world.statuses = [first, paused]
    await started(world)
    assert [r["run_id"] for r in world.record()["runs_before"]] == ["legbot-session-nj", "legbot-session-ga"]


@pytest.mark.asyncio
async def test_the_interrupted_message_does_not_claim_no_pull_was_done(world):
    await after_restart(world, record_state="pulling")
    assert "may or may not have been pulled" in world.record()["message"] and "no pull" not in world.record()["message"]


@pytest.mark.asyncio
async def test_no_restart_when_the_pause_wait_times_out(world, monkeypatch):
    ok = lambda: snapshot([run_rec()])
    monkeypatch.setattr(SCRIPT, "PAUSE_TIMEOUT_S", 0)
    never = lambda: {**snapshot([run_rec()]), "pause": {"state": "pausing"}}
    world.statuses = [ok, never]
    await started(world)
    assert not world.exited and not world.pulled and not run_pause.is_paused()
    assert "not fully paused" in world.record()["message"]


@pytest.mark.parametrize("key,answer", [("pull --ff-only origin main", (1, "fatal: Not possible to fast-forward")),
                                        ("rev-parse FETCH_HEAD", "bbb")])
@pytest.mark.asyncio
async def test_a_pull_that_fails_or_leaves_the_checkout_off_origin_stops_before_the_exit(world, key, answer):
    clean(world)
    world.git_answers[key] = answer
    await started(world)
    assert not world.exited and not run_pause.is_paused() and world.record()["state"] == "stopped"


@pytest.mark.asyncio
async def test_a_pause_someone_made_in_the_gap_is_left_alone(world):
    clean(world)

    async def other_pause(by, reason=""):
        return {"already_paused": True}

    world.statuses = [lambda: snapshot([run_rec()])]
    from unittest import mock
    with mock.patch.object(run_pause, "pause", other_pause), mock.patch.object(run_pause, "resume") as resume:
        await started(world)
    assert resume.call_count == 0 and not world.exited and world.record()["state"] == "stopped"


@pytest.mark.asyncio
async def test_an_unexpected_error_after_the_pause_takes_the_pause_off_again(world):
    clean(world)
    world.git_answers["rev-parse HEAD"] = OSError("disk")
    await started(world)
    assert not run_pause.is_paused() and not world.exited and "OSError" in world.record()["message"]


# ---- the lock, and the dry run --------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_second_restart_while_one_runs_is_busy_and_changes_nothing(world):
    clean(world)
    first = await sr.request_restart("one")  # the task has not run yet: the lock is held
    second = await sr.request_restart("two")
    assert first["result"] == "started" and second["result"] == "busy"
    await world.settle()
    assert world.calls.count("EXIT") == 1


@pytest.mark.asyncio
async def test_a_restart_after_a_finished_one_is_accepted_again(world):
    clean(world)
    world.git_answers["pull --ff-only origin main"] = (1, "no")
    await started(world)
    assert sr.LOCK_KEY not in world.redis.d
    assert (await sr.request_restart("again"))["result"] == "started"
    await world.settle()


@pytest.mark.asyncio
async def test_dry_run_runs_the_checks_and_changes_nothing(world):
    clean(world)
    answer = await sr.dry_run()
    assert answer == {"result": "ok", "dry_run": True, "why": []}
    assert not run_pause.is_paused() and not world.exited and not world.pulled and not world.redis.d


@pytest.mark.asyncio
async def test_dry_run_reports_the_same_refusals(world):
    world.statuses = [snapshot([run_rec(count=1)])]
    answer = await sr.dry_run()
    assert answer["result"] == "refused" and "marks it lost" in answer["why"][0] and not world.redis.d


@pytest.mark.asyncio
async def test_dry_run_says_so_when_a_restart_is_running(world):
    clean(world)
    await sr.request_restart("one")
    assert "another restart is running" in (await sr.dry_run())["why"][0]
    await world.settle()


@pytest.mark.asyncio
async def test_no_redis_means_no_restart(world, monkeypatch):
    monkeypatch.setattr(run_pause, "_client", lambda: None)
    clean(world)
    assert (await sr.request_restart("x"))["result"] == "refused"
    assert (await sr.dry_run())["result"] == "refused" and not world.exited


# ---- after the start: resume, check, never a pause left on silently -------------------------------------------------------

async def after_restart(world, record_state="exiting", pause_by=sr.RESTART_BY, runs_after=None, record=True, announced=()):
    world.redis.d[sr.LOCK_KEY] = "abcd1234"
    if record:
        world.redis.d[sr.RECORD_KEY] = json.dumps({"restart_id": "abcd1234", "state": record_state, "runs_before": [{"run_id": "legbot-session-nj"}],
                                                  "will_be_lost": [{"run_id": i} for i in announced], "head_after": "f" * 40, "message": "x"})
    if pause_by:
        await run_pause.pause(pause_by, "planned restart")
    world.statuses = [lambda: snapshot(runs_after if runs_after is not None else [run_rec(count=1)])]
    await sr.finish_after_start()
    await world.settle()


@pytest.mark.asyncio
async def test_after_the_restart_the_pause_is_taken_off_and_the_run_is_reported_running(world):
    await after_restart(world)
    assert not run_pause.is_paused()
    assert world.record()["state"] == "done" and "none lost" in world.record()["message"] and sr.LOCK_KEY not in world.redis.d
    assert world.alerts == []


@pytest.mark.parametrize("status", ["lost", "failed", "cancelled", None])
@pytest.mark.asyncio
async def test_a_run_that_turned_lost_is_reported_and_alerted(world, status):
    await after_restart(world, runs_after=[run_rec(status=status, error="restart_stopped")] if status else [])
    record = world.record()
    assert record["state"] == "problem" and "legbot-session-nj" in record["message"]
    assert len(world.alerts) == 1 and world.alerts[0][1]["dedupe_key"] == "safe_restart_problem:abcd1234"
    assert sr.LOCK_KEY not in world.redis.d


@pytest.mark.asyncio
async def test_a_stop_before_the_planned_exit_does_not_leave_the_pause_on(world):
    await after_restart(world, record_state="waiting for pause")
    assert not run_pause.is_paused()
    assert "INTERRUPTED" in world.redis.d[sr.RECORD_KEY] or world.record()["state"] in ("done", "problem")
    assert world.record().get("planned") is False


@pytest.mark.asyncio
async def test_a_pause_someone_else_made_is_left_on_after_a_restart(world):
    await after_restart(world, pause_by="api-v3 rebuild")
    assert run_pause.pause_state()["paused_by"] == "api-v3 rebuild"


@pytest.mark.asyncio
async def test_a_leftover_pause_with_no_record_is_left_on_and_shown(world):
    await after_restart(world, record=False)
    assert run_pause.is_paused()  # not provably ours to take off; `ddp-sync status` shows who, when and for how long
    assert world.record() is None


@pytest.mark.parametrize("state", ["done", "stopped", "problem"])
@pytest.mark.asyncio
async def test_a_finished_record_does_not_resume_anything_at_a_later_start(world, state):
    await after_restart(world, record_state=state)
    assert run_pause.is_paused()


@pytest.mark.asyncio
async def test_start_up_never_raises_when_redis_fails(world, monkeypatch):
    class Broken(FakeRedis):
        async def get(self, key):
            raise RuntimeError("down")

    monkeypatch.setattr(run_pause, "_client", lambda: Broken())
    assert await sr.finish_after_start() is None


# ---- `yes`: exactly what the script's --yes covers (Ramon, 2026-12-21) ----------------------------------------------------------

@pytest.mark.asyncio
async def test_a_run_one_resume_short_is_restarted_over_only_with_yes_and_is_announced(world):
    clean(world, count=1)
    assert (await sr.request_restart("t"))["result"] == "refused"  # (d) the default still refuses a run that would be marked lost
    assert not world.exited
    answer = await sr.request_restart("t", yes=True)
    await world.settle()
    assert answer["result"] == "started" and world.exited
    lost = answer["will_be_lost"]
    assert lost == [{"run_id": "legbot-session-nj", "jurisdiction_iso2": "NJ", "session_code": "222", "resume_count": 1, "limit": 2}]
    assert "MARKED LOST by this restart" in answer["warning"] and "legbot-session-nj (NJ 222, resumed 1 of 2)" in answer["warning"]
    assert world.record()["will_be_lost"] == lost and world.record()["yes"] is True


@pytest.mark.asyncio
async def test_resuming_turned_off_with_runs_in_flight_is_accepted_with_yes_and_announces_every_run(world):
    world.statuses = [lambda: snapshot([run_rec("a"), run_rec("b")], session_resume_max=0)]
    assert (await sr.request_restart("t"))["result"] == "refused"
    answer = await sr.request_restart("t", yes=True)
    await world.settle()
    assert answer["result"] == "started" and [r["run_id"] for r in answer["will_be_lost"]] == ["a", "b"]


@pytest.mark.parametrize("runs,cap", [([run_rec(count=2)], 2), ([run_rec(count=3)], 2), ([run_rec(count=1), run_rec("b", count=2)], 2),
                                      ([run_rec(count=None)], 2), ([run_rec(count=0)], None)])
@pytest.mark.asyncio
async def test_a_run_at_its_limit_or_not_reported_is_still_refused_with_yes(world, runs, cap):
    world.statuses = [snapshot(runs, session_resume_max=cap)]
    await assert_nothing_changed(world, await sr.request_restart("t", yes=True))
    answer = await sr.dry_run(True)
    assert answer["result"] == "refused" and "will_be_lost" not in answer


@pytest.mark.parametrize("status,words", [
    (snapshot([run_rec(count=1)], fargate_jobs=[{"run_id": "mi-1"}]), "cloud load/scrape"),
    (snapshot([run_rec(count=1)], running=[{"kind": "single-bill LegBot run", "run_id": "x"}]), "would stop and not resume"),
    (snapshot([run_rec(count=1)], sync_tasks=[{"task_id": "t"}]), "sync task"),
    (snapshot([run_rec(count=1)], unreadable=["redis"]), "could not read"),
])
@pytest.mark.asyncio
async def test_every_other_check_still_refuses_with_yes(world, status, words):
    world.statuses = [status]
    await assert_nothing_changed(world, await sr.request_restart("t", yes=True), words)


@pytest.mark.asyncio
async def test_someone_elses_pause_and_the_git_checks_still_refuse_with_yes(world):
    await run_pause.pause("api-v3 rebuild", "")
    world.statuses = [lambda: snapshot([run_rec(count=1)])]
    answer = await sr.request_restart("t", yes=True)
    assert answer["result"] == "refused" and "someone else's pause" in answer["why"][0] and run_pause.pause_state()["paused_by"] == "api-v3 rebuild"
    await run_pause.resume()
    for key, bad in (("rev-parse --abbrev-ref HEAD", "feature"), ("status --porcelain", " M a.py"), ("fetch origin main", (1, "no network"))):
        world.git_answers[key] = bad
        world.statuses = [snapshot([run_rec(count=1)])]
        answer = await sr.request_restart("t", yes=True)
        assert answer["result"] == "refused", key
        world.git_answers[key] = {"rev-parse --abbrev-ref HEAD": "main", "status --porcelain": "", "fetch origin main": ""}[key]
    assert not world.exited and not world.pulled


@pytest.mark.asyncio
async def test_a_load_that_starts_while_pausing_still_stops_a_yes_restart(world):
    ok = lambda: snapshot([run_rec(count=1)])
    world.statuses = [ok, lambda: snapshot([run_rec(count=1)], fargate_jobs=[{"run_id": "mi-2"}])]
    await sr.request_restart("t", yes=True)
    await world.settle()
    assert not world.exited and not world.pulled and not run_pause.is_paused() and world.record()["state"] == "stopped"


@pytest.mark.asyncio
async def test_a_run_whose_count_moved_to_one_short_while_pausing_is_announced_too_with_yes_and_stops_without(world):
    first = lambda: snapshot([run_rec(count=0)])
    moved = lambda: snapshot([run_rec(count=1)])
    world.statuses = [first, moved]
    await sr.request_restart("t", yes=True)
    await world.settle()
    assert world.exited and [r["run_id"] for r in world.record()["will_be_lost"]] == ["legbot-session-nj"]


@pytest.mark.asyncio
async def test_a_run_that_becomes_one_short_only_at_the_last_look_is_announced_too(world):
    quiet = lambda: snapshot([run_rec(count=0)])
    world.statuses = [quiet, quiet, lambda: snapshot([run_rec(count=1)])]  # request, paused, the look after the pull
    await sr.request_restart("t", yes=True)
    await world.settle()
    assert world.exited and [r["run_id"] for r in world.record()["will_be_lost"]] == ["legbot-session-nj"]


@pytest.mark.asyncio
async def test_the_dry_run_with_yes_pauses_nothing_and_says_what_it_would_mark_lost(world):
    clean(world, count=1)
    assert (await sr.dry_run())["result"] == "refused"
    answer = await sr.dry_run(True)
    assert answer["result"] == "ok" and answer["will_be_lost"][0]["run_id"] == "legbot-session-nj" and "MARKED LOST" in answer["warning"]
    assert not run_pause.is_paused() and not world.exited and not world.pulled and not world.redis.d


@pytest.mark.asyncio
async def test_a_dry_run_with_nothing_to_lose_has_no_announcement(world):
    clean(world, count=0)
    assert await sr.dry_run(True) == {"result": "ok", "dry_run": True, "why": []}


@pytest.mark.asyncio
async def test_an_announced_lost_run_is_reported_as_announced_not_alarmed(world):
    await after_restart(world, runs_after=[run_rec(status="lost", error=RESTART_STOPPED_ERROR)], announced=["legbot-session-nj"])
    record = world.record()
    assert record["state"] == "done" and record["lost_as_announced"] == ["legbot-session-nj"]
    assert "MARKED LOST AS ANNOUNCED, re-send: legbot-session-nj" in record["message"] and "none lost" not in record["message"]
    assert world.alerts == []


@pytest.mark.asyncio
async def test_an_unannounced_lost_run_is_still_a_problem_and_an_alert(world):
    await after_restart(world, runs_after=[run_rec(status="lost", error=RESTART_STOPPED_ERROR)], announced=["some-other-run"])
    assert world.record()["state"] == "problem" and len(world.alerts) == 1


@pytest.mark.asyncio
async def test_an_announced_run_that_is_lost_for_another_reason_is_still_a_problem(world):
    await after_restart(world, runs_after=[run_rec(status="lost", error="cancelled by hand: something else")], announced=["legbot-session-nj"])
    assert world.record()["state"] == "problem" and len(world.alerts) == 1 and world.record()["lost_as_announced"] == []


@pytest.mark.asyncio
async def test_a_record_from_before_the_yes_change_still_verifies(world):
    world.redis.d[sr.LOCK_KEY] = "abcd1234"
    world.redis.d[sr.RECORD_KEY] = json.dumps({"restart_id": "abcd1234", "state": "exiting", "runs_before": [{"run_id": "legbot-session-nj"}], "message": "x"})
    await run_pause.pause(sr.RESTART_BY, "planned restart")
    world.statuses = [lambda: snapshot([run_rec(count=1)])]
    await sr.finish_after_start()
    await world.settle()
    assert world.record()["state"] == "done" and world.record()["lost_as_announced"] == []


@pytest.mark.asyncio
async def test_an_announced_run_that_failed_or_vanished_is_still_a_problem(world):
    await after_restart(world, runs_after=[run_rec(status="failed", error="boom")], announced=["legbot-session-nj"])
    assert world.record()["state"] == "problem" and len(world.alerts) == 1


@pytest.mark.asyncio
async def test_an_announced_run_that_survived_is_just_running(world):
    await after_restart(world, runs_after=[run_rec(count=2)], announced=["legbot-session-nj"])
    record = world.record()
    assert record["state"] == "done" and record["lost_as_announced"] == [] and "none lost" in record["message"]


@pytest.mark.parametrize("cap", [None, 0, 1, 2, 3])
@pytest.mark.parametrize("count", [None, 0, 1, 2, 3])
def test_would_be_lost_is_exactly_what_the_scripts_yes_accepts(cap, count):
    status = snapshot([run_rec(count=count)], session_resume_max=cap)
    accepted_only_by_yes = set(SCRIPT.check_restartable(status, False)) - set(SCRIPT.check_restartable(status, True))
    assert bool(sr.would_be_lost(status)) == bool(accepted_only_by_yes)


# ---- no sudo, no launchctl, one process exit ---------------------------------------------------------------------------------

def test_git_runs_directly_as_this_user_with_a_fixed_environment(monkeypatch):
    seen = {}
    import subprocess

    def fake_run(argv, **kw):
        seen.update(argv=argv, env=kw["env"])
        return subprocess.CompletedProcess(argv, 0, stdout="main\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setenv("GIT_DIR", "/elsewhere")
    assert sr._GitIO().git("rev-parse", "HEAD") == (0, "main")
    assert seen["argv"][:3] == [SCRIPT.GIT, "-C", str(sr.CHECKOUT)] and "sudo" not in " ".join(seen["argv"])
    assert set(seen["env"]) == {"PATH", "HOME", "GIT_TERMINAL_PROMPT"} and seen["env"]["PATH"] == SCRIPT.SAFE_PATH


def test_the_exit_is_a_sigterm_to_this_process_with_a_fallback_timer(monkeypatch):
    kills, timers = [], []
    monkeypatch.setattr(os, "kill", lambda pid, sig: kills.append((pid, sig)))

    class T:
        def __init__(self, interval, fn, args=()):
            timers.append((interval, fn, args))
            self.daemon = False

        def start(self):
            pass

    monkeypatch.setattr(threading, "Timer", T)
    sr._exit_process()
    assert kills == [(os.getpid(), signal.SIGTERM)] and timers == [(sr.EXIT_FALLBACK_S, os._exit, (0,))]


def test_the_checks_are_the_scripts_own_loaded_from_this_checkout():
    assert SCRIPT.check_restartable.__code__.co_filename == str(sr.SCRIPT)
    assert sr.SCRIPT == sr.CHECKOUT / "scripts" / "ddp-sync-safe-restart" and sr.SCRIPT.exists()


def test_neither_module_runs_sudo_launchctl_or_a_kill_by_pattern():
    import inspect
    import re

    for module in (sr, cli):
        code = re.sub(r'""".*?"""', "", inspect.getsource(module), flags=re.DOTALL)
        code = "\n".join(line.split("#")[0] for line in code.splitlines())
        for word in ("pkill", "killall", "launchctl", "limactl", "colima", "kickstart"):
            assert word not in code, (module.__name__, word)
    assert "subprocess.run([SUDO" not in inspect.getsource(cli)


# ---- the routes -----------------------------------------------------------------------------------------------------------

@pytest.fixture
def client(world):
    app = FastAPI()
    app.include_router(health.router)
    app.dependency_overrides[api_key_auth] = lambda: "k"
    return TestClient(app)


def test_the_restart_routes_need_the_api_key(world, monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr("ddp_sync.api.auth.get_settings", lambda: SimpleNamespace(api_key="the-key"))  # never the real settings (AWS)
    app = FastAPI()
    app.include_router(health.router)
    for method in ("post", "get"):
        assert getattr(TestClient(app), method)("/restart").status_code == 401


def test_route_dry_run_started_busy_and_refused(world, client):
    clean(world)
    assert client.post("/restart", json={"dry_run": True}).json()["result"] == "ok"
    first = client.post("/restart", json={})
    assert first.status_code == 202 and first.json()["result"] == "started"
    assert client.post("/restart", json={}).status_code == 409
    assert client.get("/restart").json()["state"] in sr.ACTIVE


def test_route_yes_is_off_by_default_and_accepted_when_sent(world, client):
    world.statuses = [snapshot([run_rec(count=1)])]
    refused = client.post("/restart", json={"dry_run": True}).json()
    assert refused["result"] == "refused" and "marks it lost" in refused["why"][0]
    ok = client.post("/restart", json={"dry_run": True, "yes": True}).json()
    assert ok["result"] == "ok" and ok["will_be_lost"][0]["run_id"] == "legbot-session-nj" and "MARKED LOST" in ok["warning"]
    started = client.post("/restart", json={"yes": True})
    assert started.status_code == 202 and started.json()["will_be_lost"][0]["resume_count"] == 1
    assert "legbot-session-nj" in started.json()["warning"]


def test_the_record_is_empty_when_there_was_no_restart(world, client):
    assert client.get("/restart").json() == {}


@pytest.mark.asyncio
async def test_status_text_shows_the_last_restart_so_a_stopped_one_is_never_silent(world):
    from ddp_sync.status_report import format_text

    data = {**snapshot(), "generated_at": "2026-12-21T00:00:00+00:00", "locks": [], "recent": [], "scheduled": {"jobs": []},
            "safe_restart": {"restart_id": "abcd1234", "state": "stopped", "message": "STOPPED before the restart: x",
                             "updated_at": "2026-12-21T00:00:00+00:00"}}
    assert "Last `ddp-sync restart` (abcd1234" in format_text(data) and "STOPPED" in format_text(data)


# ---- the command ---------------------------------------------------------------------------------------------------------------

class FakeApi:
    def __init__(self, post, records):
        self.post, self.records, self.calls = post, list(records), []

    def __call__(self, method, path, payload, base, key):
        self.calls.append((method, path, payload))
        if method == "POST":
            return self.post
        item = self.records.pop(0) if len(self.records) > 1 else self.records[0]
        if isinstance(item, Exception):
            raise item
        return 200, item


def run_cli(monkeypatch, argv, api):
    monkeypatch.setattr(cli, "_call", api)
    monkeypatch.setattr(cli, "_api_key", lambda: "k")
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    return cli.main(argv)


@pytest.mark.parametrize("argv", [["restart", "now"], ["restart", "--yes", "--yes"], ["restart", "--dry-run", "--dry-run"], ["restart", "--force"]])
def test_the_command_refuses_other_words_and_repeats_and_calls_nothing(monkeypatch, capsys, argv):
    api = FakeApi((200, {}), [{}])
    assert run_cli(monkeypatch, argv, api) == 2 and api.calls == []
    assert "usage: ddp-sync restart [--dry-run] [--yes]" in capsys.readouterr().err


@pytest.mark.parametrize("argv,payload", [(["restart"], {"dry_run": False, "yes": False}), (["restart", "--yes"], {"dry_run": False, "yes": True}),
                                          (["restart", "--dry-run"], {"dry_run": True, "yes": False}),
                                          (["restart", "--dry-run", "--yes"], {"dry_run": True, "yes": True}),
                                          (["restart", "--yes", "--dry-run"], {"dry_run": True, "yes": True})])
def test_the_command_sends_yes_only_when_typed(monkeypatch, argv, payload):
    api = FakeApi((200, {"result": "ok"}), [{}])
    run_cli(monkeypatch, argv, api)
    assert api.calls[0] == ("POST", "restart", payload)


def test_the_command_runs_no_sudo_and_no_subprocess(monkeypatch):
    import subprocess

    def boom(*a, **k):
        raise AssertionError("no subprocess")

    monkeypatch.setattr(subprocess, "run", boom)
    api = FakeApi((200, {"result": "ok", "why": []}), [{}])
    assert run_cli(monkeypatch, ["restart", "--dry-run"], api) == 0
    assert api.calls == [("POST", "restart", {"dry_run": True, "yes": False})]


def test_a_refusal_exits_1_and_says_what_yes_would_cover(monkeypatch, capsys):
    api = FakeApi((200, {"result": "refused", "why": ["run x one more restart marks it lost"]}), [{}])
    assert run_cli(monkeypatch, ["restart"], api) == 1
    err = capsys.readouterr().err
    assert "marks it lost" in err and "Nothing was changed" in err and "Add --yes" in err and "resuming turned off" in err and "already at its limit is refused even with --yes" in err
    api = FakeApi((200, {"result": "refused", "why": ["run x has already been resumed 2 time(s) of 2"]}), [{}])
    assert run_cli(monkeypatch, ["restart", "--yes"], api) == 1
    assert "Add --yes" not in capsys.readouterr().err  # already given: no hint to give it again


def test_the_announcement_is_printed_loudly_before_and_the_runs_are_named_after(monkeypatch, capsys):
    warning = "MARKED LOST by this restart (re-send them afterwards): legbot-session-nj (NJ 222, resumed 1 of 2)"
    api = FakeApi((202, {"result": "started", "restart_id": "r1", "warning": warning, "will_be_lost": [{"run_id": "legbot-session-nj"}]}),
                  [{"restart_id": "r1", "state": "done", "message": "m", "lost_as_announced": ["legbot-session-nj"]}])
    assert run_cli(monkeypatch, ["restart", "--yes"], api) == 0
    err = capsys.readouterr().err
    assert "!!! MARKED LOST by this restart" in err and "legbot-session-nj" in err and "RE-SEND NOW: legbot-session-nj" in err


def test_a_dry_run_with_yes_prints_what_it_would_mark_lost(monkeypatch, capsys):
    api = FakeApi((200, {"result": "ok", "warning": "MARKED LOST by this restart (re-send them afterwards): legbot-session-nj (NJ 222, resumed 1 of 2)"}), [{}])
    assert run_cli(monkeypatch, ["restart", "--dry-run", "--yes"], api) == 0
    assert "legbot-session-nj" in capsys.readouterr().err


def test_the_command_follows_the_restart_across_the_stop_and_exits_0_when_done(monkeypatch, capsys):
    rec = lambda state: {"restart_id": "r1", "state": state, "message": state}
    api = FakeApi((202, {"result": "started", "restart_id": "r1"}),
                  [rec("pausing"), rec("exiting"), ConnectionRefusedError(), cli.urllib.error.URLError("down"), rec("resuming"), rec("done")])
    assert run_cli(monkeypatch, ["restart"], api) == 0
    out = capsys.readouterr().out
    assert "not answering (restarting)" in out and "no run was lost" in out


@pytest.mark.parametrize("state", ["problem", "stopped"])
def test_a_problem_or_a_stopped_restart_exits_1(monkeypatch, capsys, state):
    api = FakeApi((202, {"result": "started", "restart_id": "r1"}), [{"restart_id": "r1", "state": state, "message": "run x is lost"}])
    assert run_cli(monkeypatch, ["restart"], api) == 1
    assert "run x is lost" in capsys.readouterr().err


def test_a_replaced_record_or_a_wait_that_runs_out_exits_1(monkeypatch):
    api = FakeApi((202, {"result": "started", "restart_id": "r1"}), [{"restart_id": "other", "state": "done"}])
    assert run_cli(monkeypatch, ["restart"], api) == 1
    api = FakeApi((202, {"result": "started", "restart_id": "r1"}), [{"restart_id": "r1", "state": "pausing"}])
    assert run_cli(monkeypatch, ["restart"], api) == 1


def test_a_busy_service_and_a_refused_key_exit_1(monkeypatch):
    assert run_cli(monkeypatch, ["restart"], FakeApi((409, {"result": "busy", "why": ["another restart is running"]}), [{}])) == 1
    assert run_cli(monkeypatch, ["restart"], FakeApi((401, {}), [{}])) == 1


def test_the_lifespan_resumes_after_start_up_has_restarted_the_runs_and_before_it_serves():
    import inspect

    from ddp_sync import app

    source = inspect.getsource(app.lifespan)
    assert source.index("reconcile_inflight_fargate_jobs()") < source.index("safe_restart.finish_after_start()") < source.index("    yield")
