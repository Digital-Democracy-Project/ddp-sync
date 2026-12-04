"""Daily comparison of upstream openstates' session dates with our fork's (OPEN-1265).

A Voatz poll closes at the end of its session's last day, taken from our hand-kept `legislative_sessions` in the
openstates-scrapers fork (the broker copies it every 30 minutes). Nothing noticed when the public openstates project
changed a session's dates. This job runs ddp-open-states' read-only `check-session-dates.py`, reads the status file it
wrote and tells #automation-errors (`post_alert`, the path the fork-upstream check already uses) when:

- a NEW difference appeared (a start or end date that differs, or a session upstream has and our fork lacks); a
  difference already reported is not repeated, and one that goes away and comes back is reported again;
- a state could not be read: the check measured nothing for it, so that is never read as "no change" (first night, the
  third, then every `repeat_days`).

It never writes the session list, the broker or Voatz. Sessions that need a real source (`needs_candidate`) are counted in
the alert and in the status file for the person who records candidates (OPEN-1264); they are not alerted on their own.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import sys
import time
from datetime import UTC, datetime
from typing import Any

import structlog

from ddp_sync.pipelines.fork_upstream_check import _default_repo_cfgs
from ddp_sync.pipelines.openstates_scrape import (
    _get_root,
    _run_with_group_kill,
    _write_flow_status,
)
from ddp_sync.slack_alerts import post_alert, safe_dedupe_key

logger = structlog.get_logger()

FLOW_KEY = "session_date_check"
STATUS_FILENAME = "session-date-status.json"
CANDIDATES_FILENAME = "session-date-candidates.json"
ALERT_STATE_FILENAME = "session-date-alert-state.json"
SCRIPT_NAME = "check-session-dates.py"
RUN_TIMEOUT_SECONDS = 1800  # about 90 s for 40 states at 1 s a request
DEFAULT_REPEAT_DAYS = 7
_FAILURE_ALERT_STREAKS = (1, 3)
_LISTED = 8  # differences named in one alert; the count is always the full number


def scrapers_repos(config: dict | None) -> tuple[str, str]:
    """(fork, upstream) as GitHub `owner/name` for openstates-scrapers, from the SAME list the fork-upstream check uses
    (`fork_upstream_check.repos` in the yaml, else its defaults), so the two checks can never look at different repositories.
    Raises ValueError with an actionable message when that list has no openstates-scrapers entry, more than one, or an entry
    without both names: the job then reports a failure and does not run the script with guessed repositories."""
    cfgs = ((config or {}).get("fork_upstream_check") or {}).get("repos") or _default_repo_cfgs()
    found = [c for c in cfgs if isinstance(c, dict) and c.get("name") == "openstates-scrapers"]
    if len(found) != 1:
        raise ValueError(f"fork_upstream_check.repos must have exactly one openstates-scrapers entry, has {len(found)}")
    cfg = found[0]
    if not cfg.get("fork") or not cfg.get("upstream"):
        raise ValueError("fork_upstream_check.repos: the openstates-scrapers entry needs both `fork` and `upstream`")

    def owner_name(url: str) -> str:
        return url.removeprefix("https://github.com/").removesuffix(".git").strip("/")

    return owner_name(cfg["fork"]), owner_name(cfg["upstream"])


def _load(path: str) -> dict[str, Any]:
    try:
        with open(path) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path: str, data: dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def alertable(status: dict[str, Any]) -> dict[str, str]:
    """{difference key: one-line text} for every difference of a kind the script marks alertable (not `missing_upstream`)."""
    out: dict[str, str] = {}
    for code, entry in sorted((status.get("states") or {}).items()):
        commit = (entry.get("upstream_commit") or {}).get("sha")
        for d in entry.get("differences", []):
            if d["kind"] == "missing_upstream":
                continue
            if d["kind"] == "missing_in_fork":
                text = f"{code.upper()} {d['session']}: upstream has a session our fork lacks ({d['upstream']})"
            else:
                text = f"{code.upper()} {d['session']} {d['kind'].replace('_differs', '').replace('_', ' ')}: ours {d['fork']}, upstream {d['upstream']}"
            out[d["key"]] = text + (f" (upstream commit {commit})" if commit else "")
    return out


def failure_alert_due(streak: int, last_alert_at: str | None, repeat_days: int, now: datetime) -> bool:
    if streak in _FAILURE_ALERT_STREAKS:
        return True
    if streak < max(_FAILURE_ALERT_STREAKS):
        return False
    if not last_alert_at:
        return True
    return (now - datetime.fromisoformat(last_alert_at)).total_seconds() >= repeat_days * 86400


def build_alerts(status: dict[str, Any], prev: dict[str, Any], now: datetime, repeat_days: int, run_failed: str | None) -> tuple[list[str], dict[str, Any]]:
    """The alert texts for this run and the memory to keep for the next one."""
    alerts: list[str] = []
    current = alertable(status) if status else {}
    reported = set(prev.get("reported_keys", []))
    streak = prev.get("failure_streak", 0)
    last_failure_alert = prev.get("last_failure_alert_at")

    failed_states = list((status.get("summary") or {}).get("states_failed", [])) if status else []
    problem = run_failed or (f"could not read: {', '.join(failed_states)}" if failed_states else None)
    if problem:
        streak += 1
        if failure_alert_due(streak, last_failure_alert, repeat_days, now):
            alerts.append(
                f":x: *Could not check upstream's session dates against ours* (run {streak} in a row): {problem[:300]}. "
                f"A state that was not read is not 'no change'. Status file: logs/{STATUS_FILENAME}."
            )
            last_failure_alert = now.isoformat()
    else:
        streak, last_failure_alert = 0, None

    if status:
        new = {k: v for k, v in current.items() if k not in reported}
        if new:
            needs = (status.get("summary") or {}).get("needs_candidate", 0)
            lines = [f"- {t}" for t in list(new.values())[:_LISTED]]
            more = f"\n(and {len(new) - _LISTED} more)" if len(new) > _LISTED else ""
            alerts.append(
                f":calendar: *{len(new)} new difference(s) between upstream openstates and our fork in session dates* "
                f"(a Voatz poll closes on a session's last day):\n" + "\n".join(lines) + more +
                f"\n{needs} session(s) need a real source (OPEN-1264). Nothing was changed: a date is fixed by a pull request to the scrapers fork."
            )
        # Keep only what is still true now: a difference that went away and comes back is reported again.
        reported = set(current) if not failed_states else reported | set(current)
    memory = {"reported_keys": sorted(reported), "failure_streak": streak, "last_failure_alert_at": last_failure_alert, "updated_at": now.isoformat()}
    return alerts, memory


async def run_session_date_check_job(config: dict | None = None) -> dict[str, Any]:
    """Run the read-only script, read its status file, alert per the rules above, record a flow status."""
    config = config or {}
    cfg = config.get("session_date_check", {}) or {}
    root = _get_root(config)
    logs = os.path.join(root, "logs")
    status_path = os.path.join(logs, STATUS_FILENAME)
    script = os.path.join(root, SCRIPT_NAME)
    repeat_days = cfg.get("repeat_days", DEFAULT_REPEAT_DAYS)
    now = datetime.now(UTC)
    start = time.monotonic()
    logger.info("session_date_check: starting")

    run_failed: str | None = None
    status: dict[str, Any] = {}
    try:
        fork_repo, upstream_repo = scrapers_repos(config)
    except ValueError as e:
        run_failed = str(e)
    if run_failed:
        pass  # the script is not run with guessed repositories
    elif not os.path.exists(script):
        run_failed = f"{SCRIPT_NAME} is not in {root}"
    else:
        # The old file is removed first: a file that exists afterwards was written by THIS run, whatever the clocks say.
        with contextlib.suppress(FileNotFoundError):
            os.remove(status_path)
        cmd = [sys.executable, script, "--out", status_path, "--candidates", os.path.join(logs, CANDIDATES_FILENAME),
               "--fork-repo", fork_repo, "--upstream-repo", upstream_repo]
        rc, _out, err, timed_out, _ = await asyncio.to_thread(_run_with_group_kill, cmd, dict(os.environ), RUN_TIMEOUT_SECONDS, cwd=root)
        status = _load(status_path)
        fresh = os.path.exists(status_path)
        if timed_out:
            run_failed = f"timed out after {RUN_TIMEOUT_SECONDS}s"
        elif rc not in (0, 3):
            run_failed = f"{SCRIPT_NAME} exited {rc}: {(err or b'').decode(errors='replace').strip()[-200:]}"
        elif not fresh or not status:
            run_failed = "the script wrote no new status file"
        if run_failed:
            status = {}  # never read an old file as this run's answer

    alert_state_path = os.path.join(logs, ALERT_STATE_FILENAME)
    prev = _load(alert_state_path)
    alerts, memory = build_alerts(status, prev, now, repeat_days, run_failed)
    try:
        await asyncio.to_thread(_write, alert_state_path, memory)
    except OSError as e:
        logger.error("session_date_check: could not write its alert memory", path=alert_state_path, error=str(e))
        alerts.append(f":x: *session date check could not write its alert memory* ({e}); alerts may repeat.")
    for text in alerts:
        # CAMS's operator-alert route (post_alert tries it first) posts a repeat of the same dedupe_key once a day at most; the
        # memory above already decides WHAT is new, this keeps a retried run from posting the same text twice in a day.
        key = safe_dedupe_key("session_date_check:" + hashlib.sha1(text.encode()).hexdigest()[:16])
        await asyncio.to_thread(post_alert, text, source="session_date_check", dedupe_key=key)

    summary = (status.get("summary") or {}) if status else {}
    failed = bool(run_failed or summary.get("states_failed"))
    duration = round(time.monotonic() - start, 1)
    await _write_flow_status(FLOW_KEY, {
        "flow": FLOW_KEY,
        "started_at": now.isoformat(),
        "completed_at": datetime.now(UTC).isoformat(),
        "status": "failed" if failed else "completed",
        "error": run_failed or (f"could not read: {', '.join(summary['states_failed'])}" if summary.get("states_failed") else None),
        "duration_seconds": duration,
        "summary": summary,
    })
    logger.info("session_date_check: done", failed=failed, alerts=len(alerts), duration_seconds=duration)
    return {"success": not failed, "alerts_sent": len(alerts), "summary": summary, "duration_seconds": duration}
