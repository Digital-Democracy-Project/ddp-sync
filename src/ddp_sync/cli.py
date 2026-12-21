"""SYNC-178: the `ddp-sync` command on a ddp-sync host (`scripts/ddp-sync`, linked into /usr/local/bin like `cams`).

    ddp-sync status           everything this host's ddp-sync is running, holding and has scheduled (plain text)
    ddp-sync status --json    the same as JSON (GET /ddp-sync/v1/status)
    ddp-sync pause [--reason TEXT]   SYNC-212/274: no new LegBot bill starts, and no scrape pipeline starts its next session entry
                                     or its archive; what is running finishes; `status` says when it is safe to rebuild api-v3 or
                                     the broker (POST /ddp-sync/v1/pause)
    ddp-sync resume                  the waiting bills go on (POST /ddp-sync/v1/resume)
    ddp-sync pause --run RUN_ID [--reason TEXT]   SYNC-272: hold ONE run (no new bill; the running ones finish; other runs go on)
    ddp-sync resume --run RUN_ID     let that run go on (the plain `resume` does not release a held run)
    ddp-sync kill ID [--reason TEXT]   SYNC-268/274: end ONE run: a LegBot background session run (waiting or running, with the pause on
                                     or off), or a scrape/load/archive job of one state (its cloud run id `mi-...`, a Fargate task id
                                     or ARN, or the state code of a pipeline running here): its loop stops, its tasks are stopped and a
                                     restart does not resume it (POST /ddp-sync/v1/session-runs/<id>/kill)
    ddp-sync no-resume        SYNC-211/274: before a restart meant to STOP what is running: the LegBot session runs AND the in-flight
                                     scrape, load and archive jobs are not resumed (their Fargate tasks are stopped)
    ddp-sync no-resume --clear   withdraw it
    ddp-sync restart --dry-run [--yes]   SYNC-286: the safe restart's checks only, no sudo (POST /ddp-sync/v1/restart {"dry_run": true})
    ddp-sync restart [--yes]     SYNC-286: pause, wait, pull main, the service stops and launchd starts it, resume, check; no sudo.
                                 A restart that would mark a run lost is refused unless --yes (a run one resume short of its limit, or
                                 resuming off); the runs marked lost are named, re-send them. A run AT its limit is refused even with --yes.

It asks the running service (DDP_SYNC_URL, default http://localhost:8001) with the service's own API key, read through
ddp-sync's settings (Secrets Manager, else .env) and never printed. Read only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_URL = "http://localhost:8001"
TIMEOUT_S = 20

RESTART_WAIT_S = 1200  # pause wait (600) + stop and start (180) + settle (120), with room
RESTART_POLL_S = 5


def _api_key() -> str:
    from ddp_sync.config import get_settings

    return get_settings().api_key


def status(as_json: bool = False, url: str | None = None, api_key: str | None = None) -> int:
    base = (url or os.environ.get("DDP_SYNC_URL") or DEFAULT_URL).rstrip("/")
    request = urllib.request.Request(
        f"{base}/ddp-sync/v1/status" + ("" if as_json else "?format=text"),
        headers={"Authorization": f"Bearer {api_key if api_key is not None else _api_key()}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            body = response.read().decode()
    except urllib.error.HTTPError as exc:
        reason = "the API key was refused" if exc.code == 401 else f"it answered {exc.code}"
        print(f"ddp-sync at {base}: {reason}.", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"ddp-sync is not answering at {base} ({getattr(exc, 'reason', exc)}). Is the service running?",
              file=sys.stderr)
        return 1
    print(json.dumps(json.loads(body), indent=2) if as_json else body.rstrip("\n"))
    return 0


def _post(path: str, payload: dict | None, url: str | None, api_key: str | None) -> int:
    """SYNC-212: pause or resume, then print the answer in words. Exit 0 when it was done."""
    base = (url or os.environ.get("DDP_SYNC_URL") or DEFAULT_URL).rstrip("/")
    request = urllib.request.Request(
        f"{base}/ddp-sync/v1/{path}", data=json.dumps(payload or {}).encode(), method="POST",
        headers={"Authorization": f"Bearer {api_key if api_key is not None else _api_key()}",
                 "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            answer = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        reason = "the API key was refused" if exc.code == 401 else f"it answered {exc.code}"
        print(f"ddp-sync at {base}: {reason}.", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"ddp-sync is not answering at {base} ({getattr(exc, 'reason', exc)}). Is the service running?",
              file=sys.stderr)
        return 1
    print(describe_pause_answer(path, answer))
    return 0


def describe_pause_answer(path: str, answer: dict) -> str:
    if path.endswith(("/release", "/hold")):  # SYNC-272: one run
        run_id = answer.get("run_id")
        if path.endswith("/release"):
            text = (f"Run {run_id} is released: its waiting bills go on in their normal turn." if answer.get("was_held")
                    else f"Run {run_id} was not held.")
            return text + ("" if answer.get("cleared") else " WARNING: the hold record could not be cleared in Redis; run it once more.")
        text = (f"Run {run_id} is held: no new bill of it starts, the bills in flight finish, other runs go on. "
                f"`ddp-sync resume --run {run_id}` lets it go on.")
        if answer.get("already_held"):
            text = "Already held. " + text
        return text + ("" if answer.get("saved", True) else " WARNING: the hold could not be saved in Redis, so a restart would end it.")
    state = answer.get("state")
    if path == "resume":
        text = "Resumed: the waiting bills go on." if answer.get("was_paused") else "Nothing was paused."
        if not answer.get("cleared"):
            text += " WARNING: the pause record could not be cleared in Redis; a restart would pause again. Run resume once more."
        return text
    text = {"paused": "Paused: nothing is running; it is safe to rebuild api-v3 or the broker for ddp-sync's LegBot runs.",
            "pausing": (f"Pausing: {answer.get('held', 0)} bill(s) still running, no new one starts. Run `ddp-sync status` "
                        "until it says paused.")}.get(state, f"State: {state}")
    if answer.get("already_paused"):
        text = "Already paused. " + text
    if not answer.get("saved", True):
        text += " WARNING: the pause could not be saved in Redis, so a restart would end it."
    return text


def kill(run_id: str, reason: str = "", url: str | None = None, api_key: str | None = None) -> int:
    """SYNC-268: end one background LegBot session run; print the answer in words. Exit 0 when the kill was accepted (cancelled, or still stopping)."""
    base = (url or os.environ.get("DDP_SYNC_URL") or DEFAULT_URL).rstrip("/")
    request = urllib.request.Request(
        f"{base}/ddp-sync/v1/session-runs/{urllib.parse.quote(run_id, safe='')}/kill", method="POST",
        data=json.dumps({"by": os.environ.get("USER") or "operator", "reason": reason}).encode(),
        headers={"Authorization": f"Bearer {api_key if api_key is not None else _api_key()}",
                 "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            answer = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        reason_text = {401: "the API key was refused", 404: f"there is no run {run_id} that ddp-sync can end here (see `ddp-sync status` and the log)",
                       409: f"run {run_id} already ended"}.get(exc.code, f"it answered {exc.code}")
        print(f"ddp-sync at {base}: {reason_text}. Nothing was changed.", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"ddp-sync is not answering at {base} ({getattr(exc, 'reason', exc)}). Nothing was changed.", file=sys.stderr)
        return 1
    print(describe_kill_answer(run_id, answer))
    return 0


def describe_kill_answer(run_id: str, answer: dict) -> str:
    if answer.get("jurisdiction"):  # SYNC-274: a scrape/load/archive job or a state pipeline, not a LegBot session run
        stopped = "; ".join(answer.get("stopped_tasks") or []) or "no task of it was in flight"
        pipe = {"ended": "its pipeline has stopped (no further session entry, no archive or hand-off, its state lock is free)",
                "stopping": "its pipeline has not stopped yet (it writes `cancelled` when it does)",
                }.get(answer.get("pipeline"), "its pipeline was not running in this process")
        warn = (" WARNING: the stop request FAILED for these Fargate tasks (the others were asked to stop; nothing here confirms they have), check them in AWS: "
                + "; ".join(answer["stop_failed"]) + ".") if answer.get("stop_failed") else ""
        return (f"{answer.get('kind', 'Run')} {run_id} of {answer['jurisdiction'].upper()} is ended: {pipe}; "
                f"{answer.get('cleared_records', 0)} saved job record(s) cleared, so a restart will not resume it; Fargate: {stopped}. "
                f"Work already loaded stays.{warn}")
    if answer.get("result") == "cancelling":
        return (f"Run {run_id} is being cancelled: no new bill starts, but a bill in flight has not stopped yet. "
                "`ddp-sync status` says when the run is cancelled.")
    return (f"Run {run_id} is cancelled: no new bill starts, the bills in flight were stopped, its session lock is free, bills "
            "already finished keep their results, and a restart will not start it again.")


def no_resume(clear: bool = False, url: str | None = None, api_key: str | None = None) -> int:
    """SYNC-211: set (or with `clear`, withdraw) the do-not-resume marker the next start-up reads once."""
    base = (url or os.environ.get("DDP_SYNC_URL") or DEFAULT_URL).rstrip("/")
    request = urllib.request.Request(
        f"{base}/ddp-sync/v1/session-runs/no-resume", method="DELETE" if clear else "POST",
        headers={"Authorization": f"Bearer {api_key if api_key is not None else _api_key()}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        reason = "the API key was refused" if exc.code == 401 else f"it answered {exc.code}"
        print(f"ddp-sync at {base}: {reason}. Nothing was changed.", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"ddp-sync is not answering at {base} ({getattr(exc, 'reason', exc)}). Nothing was changed.", file=sys.stderr)
        return 1
    print("The do-not-resume marker is withdrawn: a restart will resume the runs." if clear else
          "Set: the next ddp-sync start-up will NOT resume the LegBot session runs, nor any in-flight scrape, load or archive job "
          "(it marks the runs lost, clears the saved jobs, stops their Fargate tasks, and forgets this). "
          "It expires by itself after 6 hours; `ddp-sync no-resume --clear` withdraws it.")
    return 0


def _call(method: str, path: str, payload: dict | None, base: str, api_key: str) -> tuple[int, dict]:
    """One API call: (HTTP status, JSON body). A 4xx/5xx with a JSON body is returned, not raised. Connection failures raise URLError/TimeoutError."""
    request = urllib.request.Request(
        f"{base}/ddp-sync/v1/{path}", method=method, data=None if payload is None else json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return response.status, json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode())
        except ValueError:
            return exc.code, {}


def restart(extra: list[str], url: str | None = None, api_key: str | None = None) -> int:
    """SYNC-286: the safe restart, with no sudo. POST /restart (the service runs the safe-restart checks itself), then follow GET /restart
    across the stop and start until it says done. `--dry-run` is the checks only. The only options are `--dry-run` and `--yes`, each once.
    `--yes` means what the sudo script's `--yes` means (Ramon, 2026-12-21: "Yes: sessions may use --yes"): a run one resume short of its
    limit (or resuming turned off) is marked lost, and the answer names it LOUDLY so the caller re-sends it; a run AT its limit is still
    refused. Exit 0 only when done, with no run lost that was not announced."""
    if len(set(extra)) != len(extra) or not set(extra) <= {"--dry-run", "--yes"}:
        print("usage: ddp-sync restart [--dry-run] [--yes]. Nothing was run.", file=sys.stderr)
        return 2
    dry, yes = "--dry-run" in extra, "--yes" in extra
    base = (url or os.environ.get("DDP_SYNC_URL") or DEFAULT_URL).rstrip("/")
    key = api_key if api_key is not None else _api_key()
    try:
        code, answer = _call("POST", "restart", {"dry_run": dry, "yes": yes}, base, key)
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"ddp-sync is not answering at {base} ({getattr(exc, 'reason', exc)}). Is the service running?", file=sys.stderr)
        return 1
    if code == 401:
        print(f"ddp-sync at {base}: the API key was refused.", file=sys.stderr)
        return 1
    result = answer.get("result")
    if result in ("refused", "busy") or code not in (200, 202):
        hint = ("" if yes else " Add --yes to accept a run one resume short of its limit (or resuming turned off) being marked lost: it is "
                               "announced and you re-send it. A run already at its limit is refused even with --yes.")
        print(f"REFUSED: {'; '.join(answer.get('why') or [f'ddp-sync answered {code}'])}\nNothing was changed.{hint}", file=sys.stderr)
        return 1
    if answer.get("warning"):
        print("!!! " + answer["warning"], file=sys.stderr)
    if dry:
        print("dry run: all checks pass. A real run would pause LegBot, wait until paused, check again, pull main (fast-forward only), "
              "stop ddp-sync so launchd starts it again, resume, and check that no run was lost. Nothing was changed.")
        return 0
    restart_id = answer.get("restart_id")
    print(f"restart {restart_id} started: pausing LegBot, then ddp-sync stops and starts again (up to {RESTART_WAIT_S // 60} minutes).")
    waited, last, down = 0, None, False
    while waited <= RESTART_WAIT_S:
        try:
            _, record = _call("GET", "restart", None, base, key)
            down = False
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if not down:
                print("  ddp-sync is not answering (restarting); waiting")
            down = True
            record = None
        if record is not None:
            if record.get("restart_id") != restart_id:
                print("restart record is gone or replaced: run `ddp-sync status` and check by hand.", file=sys.stderr)
                return 1
            state = record.get("state")
            if state != last:
                print(f"  {state}: {record.get('message') or ''}")
                last = state
            if state == "done":
                gone = record.get("lost_as_announced") or []
                if gone:
                    print(f"done: ddp-sync restarted and resumed. !!! MARKED LOST AS ANNOUNCED, RE-SEND NOW: {', '.join(gone)}", file=sys.stderr)
                else:
                    print("done: ddp-sync restarted and resumed; no run was lost.")
                return 0
            if state in ("stopped", "problem"):
                print(f"{state.upper()}: {record.get('message')}", file=sys.stderr)
                return 1
        time.sleep(RESTART_POLL_S)
        waited += RESTART_POLL_S
    print("gave up waiting: run `ddp-sync status` (it shows the pause and the last restart) and check by hand.", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["restart"]:  # SYNC-286: every other word is judged by `restart` itself (argparse would read --dry-run itself)
        return restart(argv[1:])
    parser = argparse.ArgumentParser(prog="ddp-sync", description="ddp-sync on this host.")
    sub = parser.add_subparsers(dest="command", required=True)
    status_parser = sub.add_parser("status", help="what ddp-sync is running, holding and has scheduled")
    status_parser.add_argument("--json", action="store_true", help="print the JSON answer instead of text")
    status_parser.add_argument("--url", help=f"the service's address (default DDP_SYNC_URL or {DEFAULT_URL})")
    pause_parser = sub.add_parser("pause", help="no new LegBot bill starts; the running ones finish (SYNC-212)")
    pause_parser.add_argument("--run", help="hold only this run (legbot-session-...), not all of them (SYNC-272)")
    pause_parser.add_argument("--reason", default="", help="why (shown in `ddp-sync status`)")
    pause_parser.add_argument("--url", help=f"the service's address (default DDP_SYNC_URL or {DEFAULT_URL})")
    resume_parser = sub.add_parser("resume", help="the waiting LegBot bills go on (SYNC-212)")
    resume_parser.add_argument("--run", help="release only this held run (SYNC-272); without it, the global resume")
    resume_parser.add_argument("--url", help=f"the service's address (default DDP_SYNC_URL or {DEFAULT_URL})")
    kill_parser = sub.add_parser("kill", help="end ONE run: a LegBot session run, or a scrape/load/archive job of a state (SYNC-268, SYNC-274)")
    kill_parser.add_argument("run_id", help="a run id `ddp-sync status` shows (legbot-session-...), a scrape's cloud run id (mi-...), a Fargate task id or ARN, or a state code")
    kill_parser.add_argument("--reason", default="", help="why (kept in the run's record and shown in `ddp-sync status`)")
    kill_parser.add_argument("--url", help=f"the service's address (default DDP_SYNC_URL or {DEFAULT_URL})")
    no_resume_parser = sub.add_parser("no-resume", help="do not resume LegBot session runs or in-flight scrape/load/archive jobs at the next restart (SYNC-211, SYNC-274)")
    no_resume_parser.add_argument("--clear", action="store_true", help="withdraw the request instead")
    no_resume_parser.add_argument("--url", help=f"the service's address (default DDP_SYNC_URL or {DEFAULT_URL})")
    sub.add_parser("restart", help="the safe restart of ddp-sync, no sudo (SYNC-286): `--dry-run` is the checks only")
    args = parser.parse_args(argv)
    if args.command == "status":
        return status(as_json=args.json, url=args.url)
    if args.command in ("pause", "resume") and args.run:  # SYNC-272: one run, by its own route
        verb = "hold" if args.command == "pause" else "release"
        payload = {"by": os.environ.get("USER") or "operator", "reason": args.reason} if verb == "hold" else None
        return _post(f"session-runs/{urllib.parse.quote(args.run, safe='')}/{verb}", payload, args.url, None)
    if args.command == "pause":
        return _post("pause", {"by": os.environ.get("USER") or "operator", "reason": args.reason}, args.url, None)
    if args.command == "resume":
        return _post("resume", None, args.url, None)
    if args.command == "kill":
        return kill(args.run_id, reason=args.reason, url=args.url)
    if args.command == "no-resume":
        return no_resume(clear=args.clear, url=args.url)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
