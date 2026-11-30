"""SYNC-178: the `ddp-sync` command on a ddp-sync host (`scripts/ddp-sync`, linked into /usr/local/bin like `cams`).

    ddp-sync status           everything this host's ddp-sync is running, holding and has scheduled (plain text)
    ddp-sync status --json    the same as JSON (GET /ddp-sync/v1/status)
    ddp-sync pause [--reason TEXT]   SYNC-212: no new LegBot bill starts; the ones running finish; `status` says when it is
                                     safe to rebuild api-v3 or the broker (POST /ddp-sync/v1/pause)
    ddp-sync resume                  the waiting bills go on (POST /ddp-sync/v1/resume)

It asks the running service (DDP_SYNC_URL, default http://localhost:8001) with the service's own API key, read through
ddp-sync's settings (Secrets Manager, else .env) and never printed. Read only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_URL = "http://localhost:8001"
TIMEOUT_S = 20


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
    state = answer.get("state")
    if path == "resume":
        text = "Resumed: the waiting bills go on." if answer.get("was_paused") else "Nothing was paused."
        if answer.get("was_paused") and not answer.get("cleared"):
            text += " WARNING: the pause could not be cleared in Redis; a restart would pause again. Run resume once more."
        return text
    text = {"paused": "Paused: nothing is running; it is safe to rebuild api-v3 or the broker for ddp-sync's LegBot runs.",
            "pausing": (f"Pausing: {answer.get('held', 0)} bill(s) still running, no new one starts. Run `ddp-sync status` "
                        "until it says paused.")}.get(state, f"State: {state}")
    if answer.get("already_paused"):
        text = "Already paused. " + text
    if not answer.get("saved", True):
        text += " WARNING: the pause could not be saved in Redis, so a restart would end it."
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ddp-sync", description="ddp-sync on this host.")
    sub = parser.add_subparsers(dest="command", required=True)
    status_parser = sub.add_parser("status", help="what ddp-sync is running, holding and has scheduled")
    status_parser.add_argument("--json", action="store_true", help="print the JSON answer instead of text")
    status_parser.add_argument("--url", help=f"the service's address (default DDP_SYNC_URL or {DEFAULT_URL})")
    pause_parser = sub.add_parser("pause", help="no new LegBot bill starts; the running ones finish (SYNC-212)")
    pause_parser.add_argument("--reason", default="", help="why (shown in `ddp-sync status`)")
    pause_parser.add_argument("--url", help=f"the service's address (default DDP_SYNC_URL or {DEFAULT_URL})")
    resume_parser = sub.add_parser("resume", help="the waiting LegBot bills go on (SYNC-212)")
    resume_parser.add_argument("--url", help=f"the service's address (default DDP_SYNC_URL or {DEFAULT_URL})")
    args = parser.parse_args(argv)
    if args.command == "status":
        return status(as_json=args.json, url=args.url)
    if args.command == "pause":
        return _post("pause", {"by": os.environ.get("USER") or "operator", "reason": args.reason}, args.url, None)
    if args.command == "resume":
        return _post("resume", None, args.url, None)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
