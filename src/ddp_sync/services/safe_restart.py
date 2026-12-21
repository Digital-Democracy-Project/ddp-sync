"""SYNC-286: `ddp-sync restart` with no sudo. The service restarts ITSELF; launchd's KeepAlive starts it again.

The service is a system LaunchDaemon that runs as `agentsmith`, so `agentsmith` can neither kickstart it nor need to: it can
already pause, resume and read status through the API key. This module is the same sequence as `scripts/ddp-sync-safe-restart`
(SYNC-277), run inside the daemon: refuse while anything a restart would stop is running; pause; wait until paused; check again;
`git pull --ff-only origin main` in the checkout it runs from (it owns it); then exit (SIGTERM), so KeepAlive starts the new code.
The next process takes the pause off and checks that no run turned `lost` (`finish_after_start`, called from the lifespan).

NOTHING of the checks is copied: `check_restartable`, `git_preflight`, the timeouts and the good/bad run states are LOADED from
the script file in this checkout (`_script()`), so the two paths cannot drift. The sudo script, its sudoers rule and its tests are
untouched and stay the fallback (and Ramon's own `--yes` with his real-user + terminal check).

`yes` (Ramon, 2026-12-21: "Yes: sessions may use --yes"), OFF by default, means EXACTLY what it means in the script's
`check_restartable` (scripts/ddp-sync-safe-restart:138-142 and 151-153): it accepts a restart that marks a run `lost` when that run is
ONE resume short of its limit (`count == limit - 1`), and when resuming is turned off (limit 0) with runs in flight (every running run is
lost). It does NOT accept a run already AT its limit (:148-150, "refused even with --yes"), a run whose count or the limit is not
reported (:146-147), or anything else the script refuses. `would_be_lost` names those runs; the answer and the record announce them
("MARKED LOST by this restart: re-send"), and after the restart `_verify` treats exactly those as expected (reported, not alarmed);
a run that turned lost and was NOT announced is still a problem and an alert.

State is ONE Redis record (`RECORD_KEY`, TTL 1 h) and ONE lock (`LOCK_KEY`, TTL 25 min, SET NX): two restarts cannot overlap, and a
second request is `busy`. The record survives the exit, so the next process knows the restart was requested (it resumes ONLY then,
and ONLY a pause whose `paused_by` is `RESTART_BY`), and so `ddp-sync restart` can follow it across the restart. A crash or stop
before the planned exit (`state` is not `exiting`) is treated the same way: the new process takes our pause off, says "interrupted"
and still checks the runs; a pause that is still on (Redis down at start-up) shows in `ddp-sync status` with its age and who made it.
"""

from __future__ import annotations

import asyncio
import functools
import importlib.machinery
import importlib.util
import json
import os
import pwd
import signal
import subprocess
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import structlog

from ddp_sync.services import run_pause

logger = structlog.get_logger(__name__)

RESTART_BY = "ddp-sync restart"  # the `paused_by` of the pause this module makes: the only pause the next start-up takes off
RECORD_KEY = "ddp:safe_restart"
LOCK_KEY = "ddp:safe_restart:lock"
RECORD_TTL_S = 3600
LOCK_TTL_S = 1500  # longer than the pause wait + pull + start-up + settle, so a live restart always holds it
EXIT_FALLBACK_S = 90  # if a graceful stop has not ended the process by then, it ends it (launchd starts it again)
ACTIVE = ("pausing", "waiting for pause", "pulling", "exiting")
CHECKOUT = Path(__file__).resolve().parents[3]  # the checkout this process runs from: the one it pulls
SCRIPT = CHECKOUT / "scripts" / "ddp-sync-safe-restart"


@functools.lru_cache(maxsize=1)
def _script():
    """The safe-restart script as a module (its checks and constants). Loaded from this checkout, never from the root-owned copy."""
    loader = importlib.machinery.SourceFileLoader("ddp_sync_safe_restart_script", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


class _GitIO:
    """What the script's `git_preflight` needs: `log` and `git` (as this process's own user, with the script's fixed environment)."""

    def log(self, text: str) -> None:
        logger.info("safe_restart_git", detail=text)

    def git(self, *args: str, raw: bool = False) -> tuple[int, str]:
        sr = _script()
        env = {"PATH": sr.SAFE_PATH, "HOME": pwd.getpwuid(os.getuid()).pw_dir, "GIT_TERMINAL_PROMPT": "0"}
        done = subprocess.run([sr.GIT, "-C", str(CHECKOUT), *args], capture_output=True, text=True, timeout=300, check=False, env=env)
        out = done.stdout + done.stderr
        return done.returncode, out if raw else out.strip()


async def _git(*args: str) -> tuple[int, str]:
    return await asyncio.to_thread(_GitIO().git, *args)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _exit_process() -> None:
    """Stop this process the way `launchctl kickstart -k` does (SIGTERM: uvicorn's graceful stop); KeepAlive starts it again.
    A stop that has not finished after EXIT_FALLBACK_S is ended (a timer thread, so a stalled event loop cannot hold it)."""
    timer = threading.Timer(EXIT_FALLBACK_S, os._exit, args=(0,))
    timer.daemon = True
    timer.start()
    os.kill(os.getpid(), signal.SIGTERM)


# ---- the record -------------------------------------------------------------------------------------------------------------

async def read_record() -> dict[str, Any] | None:
    client = run_pause._client()
    if client is None:
        return None
    raw = await client.get(RECORD_KEY)
    return json.loads(raw) if raw else None


async def _write(record: dict[str, Any], **fields: Any) -> dict[str, Any]:
    record.update(fields, updated_at=_now())
    client = run_pause._client()
    if client is not None:
        try:
            await client.set(RECORD_KEY, json.dumps(record), ex=RECORD_TTL_S)
        except Exception as exc:  # noqa: BLE001 -- the restart goes on; the log line is the trail
            logger.warning("safe_restart_record_not_saved", error=str(exc))
    logger.warning("safe_restart", restart_id=record.get("restart_id"), state=record.get("state"), message=record.get("message"))
    return record


async def _unlock() -> None:
    client = run_pause._client()
    if client is not None:
        try:
            await client.delete(LOCK_KEY)
        except Exception as exc:  # noqa: BLE001 -- the TTL frees it
            logger.warning("safe_restart_unlock_failed", error=str(exc))


# ---- the checks (the script's own) ---------------------------------------------------------------------------------------

def would_be_lost(status: dict[str, Any]) -> list[dict[str, Any]]:
    """The runs a restart now would mark `lost` that the script's `yes` accepts (see the module docstring): resuming off (limit 0) = every
    running run; otherwise a run with `count == limit - 1`. A parity test pins this to `check_restartable(status, True)` against
    `check_restartable(status, False)`, so it cannot drift from the script."""
    cap = status.get("session_resume_max")
    out = []
    for run in _script().session_runs(status):
        count = run.get("resume_count")
        if (isinstance(cap, int) and cap <= 0) or (isinstance(cap, int) and isinstance(count, int) and count == cap - 1):
            out.append({"run_id": run.get("run_id"), "jurisdiction_iso2": run.get("jurisdiction_iso2"), "session_code": run.get("session_code"),
                        "resume_count": count, "limit": cap})
    return out


def announcement(lost: list[dict[str, Any]]) -> str:
    return ("MARKED LOST by this restart (re-send them afterwards): "
            + "; ".join(f"{r['run_id']} ({r['jurisdiction_iso2']} {r['session_code']}, resumed {r['resume_count']} of {r['limit']})" for r in lost))


async def refusals(status: dict[str, Any], yes: bool = False) -> list[str]:
    """Why a restart now is not safe (empty = safe). Same rules as the script, with the script's own meaning of `yes`."""
    sr = _script()
    why: list[str] = []
    state = (status.get("pause") or {}).get("state")
    if state in ("pausing", "paused"):
        why.append(f"LegBot is already {state}: someone else's pause (an api-v3 or broker rebuild?); a restart resumes only a pause it made")
    why += sr.check_restartable(status, yes)
    if not why:
        try:
            await asyncio.to_thread(sr.git_preflight, _GitIO())
        except sr.Refused as exc:
            why.append(str(exc))
    return why


async def _status() -> dict[str, Any]:
    from ddp_sync.status_report import collect

    return await collect()


async def _wait_for(ready, timeout_s: float) -> dict[str, Any] | None:
    loop = asyncio.get_running_loop()
    start = loop.time()
    while True:
        status = await _status()
        if ready(status):
            return status
        if loop.time() - start >= timeout_s:
            return None
        await asyncio.sleep(_script().POLL_S)


# ---- the request -------------------------------------------------------------------------------------------------------

async def dry_run(yes: bool = False) -> dict[str, Any]:
    """The checks only: no lock, no pause, no pull, no exit. With `yes` it also says which runs the restart WOULD mark lost."""
    client = run_pause._client()
    if client is None:
        return {"result": "refused", "dry_run": True, "why": ["Redis is not reachable, so a restart could not be followed or resumed"]}
    status = await _status()
    why = await refusals(status, yes)
    if await client.get(LOCK_KEY):
        why.insert(0, "another restart is running")
    answer = {"result": "refused" if why else "ok", "dry_run": True, "why": why}
    lost = would_be_lost(status) if yes and not why else []
    if lost:
        answer.update(will_be_lost=lost, warning="A real restart with --yes would mark these runs lost. " + announcement(lost))
    return answer


async def request_restart(by: str = "operator", yes: bool = False) -> dict[str, Any]:
    client = run_pause._client()
    if client is None:
        return {"result": "refused", "why": ["Redis is not reachable, so a restart could not be followed or resumed"]}
    restart_id = uuid.uuid4().hex[:8]
    if not await client.set(LOCK_KEY, restart_id, nx=True, ex=LOCK_TTL_S):
        return {"result": "busy", "why": ["another restart is running"], "record": await read_record()}
    try:
        status = await _status()
        why = await refusals(status, yes)
    except BaseException:
        await _unlock()
        raise
    if why:
        await _unlock()
        return {"result": "refused", "why": why}
    before = [{"run_id": r["run_id"]} for r in _script().session_runs(status)]
    lost = would_be_lost(status)  # non-empty only with `yes` (without it the checks above refused)
    record = await _write({"restart_id": restart_id, "by": by, "started_at": _now(), "runs_before": before, "yes": yes, "will_be_lost": lost},
                          state="pausing", message="checks passed; pausing LegBot" + (f". {announcement(lost)}" if lost else ""))
    task = asyncio.create_task(_run(record))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    answer = {"result": "started", "restart_id": restart_id, "record": record}
    if lost:
        answer.update(will_be_lost=lost, warning=announcement(lost))
    return answer


_tasks: set[asyncio.Task] = set()


async def _stop(record: dict[str, Any], reason: str, resume: bool = True) -> None:
    """Back out BEFORE the exit: put our pause back (resume), say why, free the lock. Nothing was restarted."""
    if resume:
        try:
            await run_pause.resume()
        except Exception as exc:  # noqa: BLE001
            reason += f" (WARNING: the resume failed: {exc}; ddp-sync is still PAUSED: run `ddp-sync resume`)"
    await _write(record, state="stopped", message=f"STOPPED before the restart: {reason}. Nothing was restarted.")
    await _unlock()


async def _run(record: dict[str, Any]) -> None:
    sr = _script()
    try:
        answer = await run_pause.pause(RESTART_BY, "planned restart (SYNC-286)")
        if answer.get("already_paused"):  # someone paused between our check and our request: theirs, not ours to resume
            return await _stop(record, "LegBot was paused by someone else a moment ago; their pause is left as it is", resume=False)
        await _write(record, state="waiting for pause", message=f"waiting until paused (up to {sr.PAUSE_TIMEOUT_S}s)")
        paused = await _wait_for(lambda s: (s.get("pause") or {}).get("state") == "paused", sr.PAUSE_TIMEOUT_S)
        if paused is None:
            return await _stop(record, f"ddp-sync was not fully paused after {sr.PAUSE_TIMEOUT_S}s")
        yes = bool(record.get("yes"))
        why = sr.check_restartable(paused, yes)
        if why:
            return await _stop(record, "; ".join(why))
        seen = {r["run_id"] for r in record.get("runs_before") or []}  # a run that appeared while pausing is verified too
        lost_now = would_be_lost(paused)  # counts can move while pausing: announce what the check above just accepted
        known = {r["run_id"] for r in record.get("will_be_lost") or []}
        await _write(record, state="pulling", message="git pull --ff-only origin main",
                     will_be_lost=(record.get("will_be_lost") or []) + [r for r in lost_now if r["run_id"] not in known],
                     runs_before=(record.get("runs_before") or []) + [{"run_id": r["run_id"]} for r in sr.session_runs(paused)
                                                                      if r["run_id"] not in seen])
        _, head_before = await _git("rev-parse", "HEAD")
        rc, out = await _git("pull", "--ff-only", "origin", "main")
        if rc != 0:
            return await _stop(record, "git pull --ff-only failed (not a fast-forward, or no network): " + out[-300:])
        rc, head_now = await _git("rev-parse", "HEAD")
        rc2, remote = await _git("rev-parse", "FETCH_HEAD")
        if rc != 0 or rc2 != 0 or head_now != remote:
            return await _stop(record, "the checkout is not at origin/main after the pull (local commits ahead of it?)")
        _, pulled = await _git("log", "--oneline", f"{head_before}..{head_now}")
        last = await _status()
        why = sr.check_restartable(last, yes)  # the pull took time: the last look is right before the stop
        if why:
            return await _stop(record, "; ".join(why))
        known = {r["run_id"] for r in record.get("will_be_lost") or []}
        record["will_be_lost"] = (record.get("will_be_lost") or []) + [r for r in would_be_lost(last) if r["run_id"] not in known]
        await _write(record, state="exiting", head_before=head_before, head_after=head_now,
                     message="commits pulled: " + (pulled.replace("\n", "; ") if pulled else "none (already up to date)")
                     + "; ddp-sync is stopping and launchd starts it again")
    except Exception as exc:  # noqa: BLE001 -- a failed step puts the pause back; it never leaves it on
        return await _stop(record, f"{type(exc).__name__}: {exc}")
    _exit_process()


# ---- after the restart -----------------------------------------------------------------------------------------------

async def finish_after_start() -> asyncio.Task | None:
    """Called from the lifespan once start-up has restored the pause and restarted the runs. If a restart was requested (the record is
    in an active state) and the pause in force is the one this module made, take it off. Then check the runs in the background.
    Never raises: start-up must not fail on it."""
    try:
        record = await read_record()
        if not record or record.get("state") not in ACTIVE:
            return None
        planned = record.get("state") == "exiting"
        pause = run_pause.pause_state()
        if pause.get("state") in ("pausing", "paused") and pause.get("paused_by") == RESTART_BY:
            await run_pause.resume()
        message = ("ddp-sync restarted; LegBot resumed" if planned else
                   f"INTERRUPTED: the process stopped while the restart was {record.get('state')} (before the planned exit; the "
                   "checkout may or may not have been pulled: see `git log` there); the pause this restart made was taken off")
        await _write(record, state="resuming", planned=planned, message=message)
        task = asyncio.create_task(_verify(record))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
        return task
    except Exception as exc:  # noqa: BLE001
        logger.error("safe_restart_finish_failed", error=str(exc))
        return None


async def _verify(record: dict[str, Any]) -> None:
    """Every run that was running before must be running, queued or finished, never lost, failed or cancelled. A run that turned `lost`
    and was announced before the restart (`will_be_lost`, `yes`) is reported ("marked lost as announced: re-send"), not alarmed."""
    from ddp_sync.pipelines.scraper_triggered_legbot import RESTART_STOPPED_ERROR

    sr = _script()
    ids = [r["run_id"] for r in record.get("runs_before") or []]
    try:
        def settled(s: dict[str, Any]) -> bool:
            runs = {r.get("run_id"): r for r in s.get("background_session_runs") or []}
            return (s.get("pause") or {}).get("state") == "running" and all(
                runs.get(i, {}).get("status") in sr.GOOD_AFTER + sr.BAD_AFTER for i in ids)

        final = await _wait_for(settled, sr.SETTLE_TIMEOUT_S) or await _status()  # not settled in time: judge what is there now
        after = {r.get("run_id"): r for r in final.get("background_session_runs") or []}
        problems, as_announced = [], []
        announced = {r["run_id"] for r in record.get("will_be_lost") or []}
        if (final.get("pause") or {}).get("state") != "running":
            problems.append("LegBot is still paused: run `ddp-sync resume`")
        for run_id in ids:
            r = after.get(run_id) or {}
            if r.get("status") == "lost" and run_id in announced and r.get("error") == RESTART_STOPPED_ERROR:
                # announced before the restart (`yes`) AND marked lost by a restart's start-up (that error is written only there): expected,
                # to be re-sent. A lost run with any other reason is a real failure even when its id was announced.
                as_announced.append(run_id)
            elif r.get("status") not in sr.GOOD_AFTER:
                problems.append(f"{run_id} is {r.get('status')}: {r.get('error') or r.get('resume_refused') or 'no reason given'}")
        gone = f"MARKED LOST AS ANNOUNCED, re-send: {', '.join(as_announced)}" if as_announced else ""
        if problems:
            text = "PROBLEM after the restart: " + "; ".join(problems) + (f". Also {gone}" if gone else "")
            await _write(record, state="problem", lost_as_announced=as_announced, message=text)
            from ddp_sync.slack_alerts import post_alert

            await asyncio.to_thread(post_alert, f":warning: ddp-sync restart {record.get('restart_id')}: {text}",
                                    source="safe-restart", dedupe_key=f"safe_restart_problem:{record.get('restart_id')}")
            return
        head = record.get("head_after")
        running = len(ids) - len(as_announced)
        await _write(record, state="done", lost_as_announced=as_announced,
                     message=(record.get("message") or "") + f"; {running} LegBot run(s) running again"
                     + (f"; {gone}" if gone else ", none lost") + (f"; now at {head[:8]}" if head else ""))
    except Exception as exc:  # noqa: BLE001
        await _write(record, state="problem", message=f"the check after the restart failed: {type(exc).__name__}: {exc}")
    finally:
        await _unlock()
