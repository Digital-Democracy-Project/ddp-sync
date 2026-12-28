"""Pipeline that runs OpenStates jurisdiction scrapes on a schedule.

Managed by ddp-sync's APScheduler — replaces the ad-hoc run-all-scrapes.sh
launchd job that ran everything sequentially and caused Sunday jobs to be
skipped when Saturday's FL scrape overran into Sunday morning.

SYNC-152: one pipeline per state. WHO is scraped is one manifest rule (`enrolled_scrape_states`: every state in
ddp-open-states' jurisdictions.yaml whose status is not paused or probing); WHEN is `openstates_scrape.timing` in
sync_schedule.yaml, per state and optional (`state_timing`). Every scraped state gets its own APScheduler job,
`openstates_scrape_<state>`, running `run_state_pipeline`: the scrape (all its sessions, in turn), its run history,
the broker signal, then the archive (which fires LegBot, search refresh and embedding). The manual trigger runs the
same function. There is no primary/secondary split and no batch job.

run-scrape.sh is invoked with SKIP_PATCHES=1; a dedicated patch_refresh job
at 01:00 UTC handles apply-local-patches.sh before the 02:00 UTC scrapes.
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import json
import os
import signal
import subprocess
import threading
import time
from datetime import datetime, timezone
from typing import Any, NamedTuple

import requests
import structlog

from ddp_sync.pipelines.cloud_scrape_trigger import (
    run_cloud_scrape,
    run_in_cloud_scrape_slot,
)
from ddp_sync.pipelines.unmatched_voter_alert import maybe_alert_unmatched_voters
from ddp_sync.services import jurisdiction_enrollment as enrollment
from ddp_sync.services import scrapebot_client
from ddp_sync.services.jurisdiction_enrollment import enrolled
from ddp_sync.services.rds_credentials import resolve_rds_database_url
from ddp_sync.slack_alerts import post_alert

logger = structlog.get_logger()

DEFAULT_OPENSTATES_ROOT = "/Users/agentsmith/Developer/repos/ddp-open-states"

# Per-jurisdiction scrape timeouts. FL 2026 regularly takes 12+ hours.
#
# OPEN-128: MA needs an explicit entry. It used to filter its bill list on the sponsors'
# ResponseDate, which never moves once a bill is filed, so a bill whose only change was an
# action was skipped every run and its actions went stale. That filter is gone
# (openstates-scrapers, ma/bills.py), so every MA run is now a full walk of ~11,500 bills.
#
# A real full walk measured 341 minutes -- 5.7h -- against the 6h `default` this previously fell
# under. A 19-minute margin is not a margin: the walk is bound by malegislature.gov's own ~2s
# per-page response time, which varies, so a slightly slow night would cross it. That matters
# more than a normal timeout because of HOW the kill lands. _run_scrape uses
# subprocess.run(timeout=...), which kills run-scrape.sh from outside its own process, so the
# script's cleanup, marker writes and on_failure() alerting never run -- and openstates-core has
# already wiped the jurisdiction's data directory at scrape start. A timeout kill therefore
# discards the entire run's work, which is exactly the failure OPEN-86's import-as-you-go sweep
# exists to bound. The comment on _alert_scrape_failure() below records that MA already came
# within an hour of this once, at ~5h, before the walk got longer.
#
# OPEN-155 changes what these values are FOR. They are no longer the primary guard against a
# run that has gone wrong -- SCRAPE_STALL_SECONDS is, and it catches a wedged run in 45 minutes
# instead of after hours of nothing. These are now a far backstop for the one case a stall
# detector cannot see: a run making steady, genuine progress that will simply never finish.
#
# That reframing resolves a real problem with MA's 12h. It was sized against a 5.7h walk, then
# the very next walk took 8.21h -- 1.46x headroom, under the 1.5x this module's own test
# asserts. Chasing that with a bigger number was always going to be re-litigated by the third
# measurement, because the spread comes from malegislature.gov's own response time and not from
# anything we control. MA now matches FL at 16h: ~2x the worst observed, and safe to be generous
# with precisely because a wedged run no longer waits for it.
#
# If MA ever genuinely approaches 16h of *productive* work, the answer is still not a bigger
# number: ma/bills.py's scrape() already takes a `scrape_chunk_number` (1-12) built to split
# this walk into shorter runs.
# SYNC-157: a state's own ceiling is the manifest's `scrape.timeout_s` (fl 16h, ma 16h, mi 10h -- OPEN-162: its periodic
# full walk is ~6.5h at MI's 10 requests/minute WAF cap --, wa 8h, us 4h on 2026-11-12); this module kept a copy of it
# (SCRAPE_TIMEOUT_S), which is deleted. A state the manifest cannot answer for gets the default below.
DEFAULT_SCRAPE_TIMEOUT_S = 6 * 3600


def scrape_timeout_s(jurisdiction: str, config: dict | None = None) -> int:
    """The wall-clock ceiling of one scrape run: the manifest's `scrape.timeout_s`, else DEFAULT_SCRAPE_TIMEOUT_S."""
    value = enrollment.manifest_value(jurisdiction, ("scrape", "timeout_s"), _get_root(config))
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else DEFAULT_SCRAPE_TIMEOUT_S


def _get_root(config: dict | None) -> str:
    """OPEN-243: openstates_root is inherently per-host (each ddp-sync host has its own
    checkout path), but sync_schedule.yaml is a single, checked-in file every host pulls via
    git identically -- so a value set there (as openstates_root is, under both
    openstates_scrape: and openstates_archive:) can only ever be one host's path at a time.
    Found live on the EC2-broker host: the checked-in value was the Mac Studio's path,
    breaking cloud_loader.py's invocation on every other host. An env var lets a host override
    its real path without touching the shared YAML -- same shape as REDIS_URL in config.py."""
    env_root = os.getenv("OPENSTATES_ROOT")
    if env_root:
        return env_root
    return (config or {}).get("openstates_root", DEFAULT_OPENSTATES_ROOT)


def session_entry_arg(session: str | None) -> str | None:
    """SYNC-275: a session entry as the scraper argument. `bill_no=HB1+HB2` (one entry's bill list, kept whole by the
    trigger's comma split) becomes the comma list the scraper reads, `bill_no=HB1,HB2`; nothing else changes."""
    if not session:
        return None
    return "session=" + " ".join(
        "bill_no=" + w[len("bill_no="):].replace("+", ",") if w.startswith("bill_no=") else w for w in session.split())


def _alert_scrape_failure(label: str, error: str, duration_seconds: float) -> None:
    """Best-effort Slack + CAMS alert for a scrape that ddp-sync itself gave up on.

    run-scrape.sh has its own Slack/CAMS alerting (run-scrape.sh's on_failure()), but that
    only fires from *inside* the script's own process — a ddp-sync subprocess.run(timeout=...)
    kill (subprocess.TimeoutExpired) or any other exception here happens outside that process
    entirely, so run-scrape.sh never gets a chance to alert on it. Before this, a timeout-kill
    was 100% silent: logged at ERROR and written to a Redis flow-status key that health.py
    doesn't even surface. Found live 2026-08-01 while scoping a scrape auto-retry feature —
    MA's own ~5h failure was close enough to its 6h default timeout that a retry wrapper could
    plausibly hit this exact silent path. Never raises — same convention as every other
    alerting call site in this codebase (push_health_alert, run-scrape.sh's on_failure).
    """
    text = (
        f":red_circle: *OpenStates scrape failed: {label}* — {error} "
        f"(after {duration_seconds:.0f}s) — check ddp-sync logs / scraper.log"
    )
    post_alert(text, source="openstates_scrape.scrape_failure")

    cams_token = os.getenv("CAMS_API_TOKEN", "")
    if cams_token:
        cams_url = os.getenv("CAMS_BASE_URL", "http://localhost:8000")
        payload = {
            "v": 1,
            "service": "ddp-sync",
            "error_type": "ScrapeTimeoutOrSubprocessError",
            "message": f"scrape failed for {label}: {error} (after {duration_seconds:.0f}s)",
            "metadata": {"jurisdiction": label},
        }
        try:
            resp = requests.post(
                f"{cams_url}/api/v1/failures",
                headers={"Authorization": f"Bearer {cams_token}", "Content-Type": "application/json"},
                data=json.dumps(payload),
                timeout=10,
            )
            if not resp.ok:
                logger.error("openstates_scrape: CAMS report failed", status=resp.status_code)
        except Exception as e:  # noqa: BLE001
            logger.error("openstates_scrape: CAMS report error", error=str(e))


def _alert_sustained_block(jurisdiction: str, blocked_count: int, window: int) -> None:
    """Distinctly-worded Slack alert for a *sustained* blocking pattern (OPEN-22 AC2) --
    separate from _alert_scrape_failure's per-run failure alert, so a human notices the
    pattern (e.g. "MI has been blocked 3 of the last 4 weekly runs") without having to
    reconstruct it manually from past per-run alerts/logs. Same channel/token convention as
    _alert_scrape_failure -- no new secret/webhook for what's still #automation-errors.
    Never raises, same convention as every other alerting call site in this module.
    """
    text = (
        f":rotating_light: *{jurisdiction} has been blocked {blocked_count} of the last "
        f"{window} weekly runs* — likely a sustained reputation-blocking window, not a "
        f"one-off failure. See OPEN-22 / README.md."
    )
    post_alert(text, source="openstates_scrape.sustained_block")


def _alert_quiet_jurisdiction(jurisdiction: str, quiet_window: int) -> None:
    """Slack alert for a jurisdiction that used to file bills and has stopped (OPEN-139).

    Worded to say what was measured rather than what it means, because the same signal has more
    than one cause: a stuck incremental cutoff (Arizona, 14 days), a broken change signal, a
    genuine recess, or an end of session. The alert's job is to get a human to look, not to
    diagnose. Same channel/token convention as the other two alert paths in this module, and
    never raises.
    """
    text = (
        f":mag: *{jurisdiction} has imported no new bills in its last {quiet_window} runs* — "
        f"it was filing before that, so collection has stopped rather than the legislature "
        f"being quiet all along. Could be a stuck incremental cutoff (see AZ/OPEN-139), a "
        f"broken change signal, or a real recess. Worth a look either way."
    )
    post_alert(text, source="openstates_scrape.quiet_jurisdiction")


# Substring markers matched against a failed run's output tail to classify *why* it failed
# (OPEN-22 AC0b), so a sustained WAF-block pattern can be told apart from an unrelated network
# blip or code bug. Matched against this same GitHub org's own first-party ScrapeError message
# text (scrapers/mi/_waf_circuit_breaker.py's MAX_CONSECUTIVE_WAF_BLOCKS abort message, OPEN-18/
# OPEN-22 AC7) -- a stable, versioned string this codebase controls, not free-form third-party
# prose, so this is a narrow literal match rather than the kind of generic text-parsing
# reuse-before-reinvent.md warns against.
WAF_BLOCK_MARKERS = ("consecutive waf blocks detected", "waf block detected")

# SYNC-3: how much of run-scrape.sh's shared scraper.log to read after a failed run, looking
# for a WAF block signature classify_failure_reason() cannot otherwise see (see
# _read_scraper_log_tail's docstring for the full story). Generous relative to the 500-byte
# stderr tail elsewhere in this module because scraper.log is shared across concurrent
# jurisdiction runs (the nightly states overlap, and so do the weekly ones that share a day),
# so the line this run actually wrote can sit behind other jurisdictions' output; small enough
# that reading it after every failed run is still a cheap, bounded file read.
SCRAPER_LOG_TAIL_BYTES = 8192


def _scraper_log_size(openstates_root: str) -> int:
    """Current size in bytes of run-scrape.sh's shared scraper.log, or 0 if it doesn't exist yet.

    Call this immediately before launching a run and pass the result as `since_offset` to
    `_read_scraper_log_tail()` after it finishes, so the read is anchored to what THIS run
    appended rather than to a static tail of an ever-growing, cross-run log file (round-1 PM
    review fold, SYNC-3: reading an unanchored tail let a stale marker from an old, already-
    resolved WAF block sit in the last N bytes and get misattributed to a later, unrelated
    failure -- exactly the "one bad Sunday" vs. "MI has been dark for a month" distinction this
    escalation exists to draw, inverted).
    """
    path = os.path.join(openstates_root, "logs", "scraper.log")
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _read_scraper_log_tail(
    openstates_root: str,
    since_offset: int = 0,
    tail_bytes: int = SCRAPER_LOG_TAIL_BYTES,
) -> str:
    """Read what run-scrape.sh's shared scraper.log gained since `since_offset` (SYNC-3 / OPEN-22
    AC0b), bounded to at most `tail_bytes`.

    A real WAF block's detail (WafBlockDetected, raised from scrapers/mi/_waf_circuit_breaker.py)
    only ever reaches scraper.log: it is written to the scrape subprocess's own stdout/stderr,
    which run-scrape.sh's scrape_attempt() pipes through `tee` into this file and nowhere else
    -- never into run-scrape.sh's own external stdout/stderr, which is the only thing
    _run_scrape()'s subprocess capture can otherwise see. Without this, classify_failure_reason()
    only ever gets handed the 500-byte stderr tail of run-scrape.sh's own process, a real WAF
    block always classifies as generic "nonzero_exit_other", and OPEN-22's windowed escalation
    can never accumulate the waf_block records it counts (that was true as of 07fde76 and is
    still true today -- see PR description for the re-confirmation). This makes what scraper.log
    gained during this run part of what gets classified, alongside the existing stderr tail.

    `since_offset` (round-1 PM review fold) is the file's size immediately before this run's
    subprocess was launched (`_scraper_log_size()`, called by `_run_scrape()`) -- reading starts
    there, not from a fixed distance before end-of-file. Without this anchor, scraper.log being
    a long-lived file shared across every run of every jurisdiction (rotated in place at 50MB,
    not reset per run) meant an old WAF marker could sit in the last `tail_bytes` for many
    subsequent runs after the block that produced it was already resolved, misattributing a
    later, unrelated failure (a network blip, a code bug) as `waf_block`. Anchoring to
    `since_offset` means only bytes this run's own subprocess could plausibly have appended are
    ever considered. Still bounded by `tail_bytes` from the END of that new region (not from
    `since_offset` forward) in case this run itself wrote an unusually large amount -- the marker
    this run wrote, if any, is near where its own output ends, not near where it began.

    If the file is now smaller than `since_offset` (rotated away mid-run) or doesn't exist,
    reads from the start instead of returning nothing -- a rotation-adjacent run still deserves a
    best-effort look at whatever is there, rather than silently losing its own WAF signal to a
    coincidental rotation.

    Best-effort and read-only, matching every other alerting/classification call site in this
    module: still shared across concurrent jurisdiction runs (another jurisdiction's own output
    interleaved in the same window is a real, accepted imprecision this offset anchor does not
    fully remove, since the log has no per-line jurisdiction tag to key on), so this narrows the
    stale-marker cross-contamination case, not every cross-run one. Any read failure (missing
    file, path does not exist, mid-rotation) returns "" so the caller falls back to whatever it
    already had (the stderr tail alone) -- exactly today's behaviour.
    """
    path = os.path.join(openstates_root, "logs", "scraper.log")
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            start = since_offset if since_offset <= size else 0
            start = max(start, size - tail_bytes)
            f.seek(start)
            return f.read().decode(errors="replace")
    except OSError:
        return ""


def classify_failure_reason(error: str, output_tail: str) -> str:
    """Classify a failed run's reason for OPEN-22's sustained-pattern escalation.

    `output_tail` is whatever text this run's failure has available to search -- the failing
    subprocess's own stderr tail, the tail of run-scrape.sh's shared scraper.log (SYNC-3), or
    both concatenated. Returns one of "waf_block", "timeout", "network_error",
    "nonzero_exit_other". Best-effort: good enough to distinguish the one thing OPEN-22's
    escalation looks for (a WAF-block-classified failure) from everything else, not an
    exhaustive failure taxonomy.
    """
    if error == "timeout":
        return "timeout"
    haystack = output_tail.lower()
    if any(marker in haystack for marker in WAF_BLOCK_MARKERS):
        return "waf_block"
    if error.startswith("exit_code_"):
        return "nonzero_exit_other"
    return "network_error"


def should_escalate(history: list[dict], window: int, threshold: int) -> bool:
    """Pure function (OPEN-22 AC1-3): has this jurisdiction been WAF-blocked in most/all of
    its last `window` recorded runs?

    Stateless by design -- recomputed from the rolling history every time, no separate streak
    counter to keep in sync. AC5's "a recovered run resets the streak cleanly" falls out for
    free: a success anywhere in the window changes the ratio automatically, with no second
    piece of state that could be forgotten. AC3's "a single bad run must not escalate" holds
    because `threshold` (>1) can't be reached by one failure alone.
    """
    recent = history[-window:]
    blocked = sum(1 for r in recent if r.get("failure_reason") == "waf_block")
    return blocked >= threshold


def scrape_key_for(label: str) -> str:
    """Reproduce run-scrape.sh's own SCRAPE_KEY, which names its marker files.

        SCRAPE_KEY=$(echo "${STATE}${SESSION_ARG:+ $SESSION_ARG}" | tr ' =' '__')

    `label` is this module's existing per-run label -- `f"{jurisdiction} {session_arg}"` when
    there is a session, else the bare jurisdiction -- which is character-for-character the string
    run-scrape.sh builds its key from, because it is assembled from the same two arguments this
    module passes to that script. So `fl session=2026` becomes `fl_session_2026`, and
    `usa session=119 chamber=lower` becomes `usa_session_119_chamber_lower`.

    This is a derivation duplicated across two languages, which is a real coupling and worth
    naming as one: if run-scrape.sh ever changes how it builds that key, this goes quietly
    wrong -- it would read a file that does not exist and report no filing figures rather than
    failing loudly. Pinned by tests against the actual filenames in
    ddp-open-states/logs/last-run so a change on either side breaks a test instead of a metric.
    The alternative -- having run-scrape.sh write to Redis itself -- would put a Redis client in
    a bash script, which is worse.
    """
    return label.replace(" ", "_").replace("=", "_")


def read_filing_counts(openstates_root: str, scrape_key: str) -> dict[str, Any] | None:
    """Read one run's filing figures from run-scrape.sh's `.imported` marker (OPEN-139).

    File format, one line -- see import-summary.sh in ddp-open-states for the full contract:

        ok:37:83:168:incremental      real figures for the last completed run
        unparsed::::incremental       the import ran, its report could not be read

    Returns None when there is nothing trustworthy to report: no file (the jurisdiction has not
    completed a run since that change shipped), an unreadable file, or a status of `unparsed`.
    None means "no measurement", which callers must treat differently from a measured zero --
    conflating them is exactly how a broken scraper comes to look like a quiet week.
    """
    path = os.path.join(openstates_root, "logs", "last-run", f"{scrape_key}.imported")
    try:
        with open(path) as f:
            line = f.read().strip()
    except OSError:
        return None
    parts = line.split(":")
    if len(parts) != 5 or parts[0] != "ok":
        return None
    try:
        return {
            "bills_new": int(parts[1]),
            "bills_updated": int(parts[2]),
            "bills_noop": int(parts[3]),
            "mode": parts[4],
        }
    except ValueError:
        return None


def should_alert_quiet(history: list[dict], window: int) -> bool:
    """Pure function (OPEN-139): has a jurisdiction that used to file bills stopped filing?

    Same stateless shape as should_escalate above -- recomputed from the rolling history every
    time, no separate streak counter to drift out of sync.

    Fires only when both halves are true:

      1. The last `window` MEASURED runs all imported zero new bills, and there are at least
         `window` of them. Runs with no measurement (`bills_new` absent, because the marker was
         missing or the import report was unparseable) are skipped rather than counted as zero.
      2. Somewhere further back in the retained history, this jurisdiction did import new bills.
         Without this, every out-of-session jurisdiction would alert every week all recess --
         and a jurisdiction we have never successfully collected from would alert forever
         instead of being investigated once.

    Deliberately NOT keyed on session state. is_in_session() has five confirmed false-negative
    paths (OPEN-138), including four states reported out-of-session for all 365 days of 2026, so
    gating on it would silently exempt whole jurisdictions from this check. "It used to file and
    has stopped" needs no calendar.

    WHAT THIS DOES AND DOES NOT DETECT -- state it plainly, because condition 2 is a real limit
    and not just an anti-noise nicety:

      detects      a jurisdiction observed filing within its retained history, now at zero for
                   `window` consecutive measured runs. This is the Arizona case.
      misses       a jurisdiction whose entire retained history is zeroes -- e.g. out of session
                   for longer than the history goes back -- that then breaks at the moment
                   filing should have resumed. It stays silent until one positive run is
                   observed. Accepted trade: the alternative alerts every recess, every week,
                   for every quiet jurisdiction, which trains people to ignore it.
      misses       under-collection. A jurisdiction filing 5 bills a week when it should be
                   filing 85 looks healthy here (that is OPEN-134, Michigan).

    Repeat behaviour: while the condition holds this returns True on every run, so a sustained
    quiet period alerts once per run rather than once per episode. That matches should_escalate
    above, which also re-fires while its window stays bad, and for a weekly job it is roughly one
    message a week. Left deliberately consistent with the existing check rather than inventing a
    second, different dedupe policy here.
    """
    measured = [r for r in history if r.get("bills_new") is not None]
    if len(measured) < window:
        return False
    recent = measured[-window:]
    if any(r["bills_new"] > 0 for r in recent):
        return False
    return any(r["bills_new"] > 0 for r in measured[:-window])


def _scrapebot_eligible(jurisdiction: str, config: dict | None) -> bool:
    """Is this jurisdiction opted into ScrapeBot cookie-mint fallback (PLAN-scrapebot.md §3.7)?

    Config-gated per jurisdiction under openstates_scrape.scrapebot_fallback in
    sync_schedule.yaml (SYNC-152 moved it out of the retired `secondary` block) -- absent/disabled by default,
    so adding ScrapeBot never changes behavior for a jurisdiction that hasn't explicitly opted in.
    """
    fallback_cfg = (config or {}).get("scrapebot_fallback", {})
    if not fallback_cfg.get("enabled", False):
        return False
    # SYNC-157: WHO is the manifest's waf.scrapebot_fallback; the yaml keeps only the global switch
    return enrollment.is_enrolled("scrapebot_fallback", jurisdiction, _get_root(config))


def _sweep_import_eligible(jurisdiction: str, config: dict | None) -> bool:
    """Is this jurisdiction opted into run-scrape.sh's import-as-you-go sweep (OPEN-86)?

    Without this, a scrape killed partway through loses everything it had already
    collected: run-scrape.sh imports into Postgres once, at the very end, and the
    next `--scrape` wipes $STATE_DATADIR before starting. That has cost real data
    (FL 213 + MA 473 bills, 2026-07-30) and cost it again in SYNC-35, where a
    ddp-sync restart orphaned AZ's run after it had successfully scraped all 895
    bills -- all of which were then wiped. The sweep imports throughout the run
    instead, so a death mid-scrape keeps whatever earlier sweeps already landed.

    The mechanism has been merged but dark since 2026-07-30: run-scrape.sh reads
    SWEEP_IMPORT_ENABLED and nothing anywhere set it. This is the gate that turns
    it on, deliberately per-jurisdiction so the VA/UT canary can run before FL/MA/
    USA -- PLAN-incremental-scraping.md's own rollout condition.

    Config lives under openstates_scrape.sweep_import in sync_schedule.yaml,
    mirroring scrapebot_fallback's shape above. Absent/disabled by
    default, so a jurisdiction that hasn't opted in is completely unaffected.
    Deliberately NOT a $STATE test in shell (OPEN-124): ddp-sync already resolves
    per-jurisdiction opt-ins from this YAML, and it is what invokes run-scrape.sh,
    so it is the right place to decide.
    """
    sweep_cfg = (config or {}).get("sweep_import", {})
    if not sweep_cfg.get("enabled", False):
        return False
    # SYNC-157: WHO is the manifest's scrape.sweep_import; the yaml keeps only the global switch
    return enrollment.is_enrolled("sweep_import", jurisdiction, _get_root(config))


def _retry_eligible(jurisdiction: str, config: dict | None) -> bool:
    """Is this jurisdiction opted into bounded whole-run retry (OPEN-87)?

    These scrapes run weekly, so a run killed by a transient fault does not get
    another attempt for a week. That is not hypothetical: MA lost a run to a
    network timeout on 2026-08-01 that would have succeeded on a re-run. When a
    jurisdiction is eligible, _run_scrape() invokes run-scrape-retrying.sh
    instead of run-scrape.sh, which re-runs the scrape a bounded number of times
    and lets run-scrape.sh fire exactly one alert at the end rather than one per
    attempt.

    Two conditions, not one: opted in via scrape_retry.jurisdictions AND not
    named in scrape_retry.jurisdictions_excluded. The exclusion is not redundant with the
    allowlist -- it is what still holds when the staged rollout finishes and
    someone widens the allowlist to everything. MI must never be retried, because
    OPEN-53 established that a blind retry against a WAF worsens a block rather
    than recovering from it: every attempt is more traffic from a client the WAF
    already distrusts. MI is the jurisdiction that actually gets WAF-blocked --
    it is why scrapebot_fallback lists exactly ["mi"].

    Config lives under openstates_scrape.scrape_retry in sync_schedule.yaml
    -- named scrape_retry because that file already has an unrelated top-level
    `retry:` block for OpenStates API call retries. Mirroring
    scrapebot_fallback's shape above. Absent/disabled by default, so a
    jurisdiction that hasn't opted in is invoked exactly as it is today -- same
    script, same arguments, no wrapper process at all.

    Deliberately NOT a $STATE test in shell (OPEN-124): ddp-sync already resolves
    per-jurisdiction opt-ins from this YAML, and it is what invokes the scrape,
    so it is the right place to decide. This function is the single source of
    that decision -- the wrapper's own SCRAPE_RETRY_EXCLUDED_JURISDICTIONS is for
    a human invoking it by hand, and is deliberately not passed from here.
    """
    retry_cfg = (config or {}).get("scrape_retry", {})
    if not retry_cfg.get("enabled", False):
        return False
    # SYNC-157: WHO is the manifest's scrape.retry. The old exclusion list (mi) is now a manifest rule: the
    # ddp-open-states validator refuses scrape.retry on a state with a WAF profile (OPEN-53), so MI cannot be enrolled.
    return enrollment.is_enrolled("scrape_retry", jurisdiction, _get_root(config))


def _cloud_path_owns(jurisdiction: str, config: dict | None) -> bool:
    """Does the AWS Fargate path own this jurisdiction right now (OPEN-208)?

    Every phase of the scraper-execution migration rolls out per jurisdiction and rolls
    back per jurisdiction, and `run-scrape.sh`'s all-in-one collect-and-load keeps working
    the whole time (PLAN-scraper-execution-migration.md §3). That is deliberate -- but it
    does not by itself stop the SAME jurisdiction running on both paths at once, which
    doubles request rate against a source site (OPEN-19/21/22/23/52/53/54/106/132's
    resilience work exists precisely because that is expensive) and reproduces the
    duplicate-delivery hazard OPEN-203's import lock exists to survive.

    This is the "exactly one path owns a jurisdiction" gate, and it is a config check, not
    a new mechanism -- `sync_schedule.yaml` already decides per-jurisdiction eligibility in
    one place (OPEN-124/OPEN-140: _scrapebot_eligible/_sweep_import_eligible/_retry_eligible
    above), and this is one more thing it decides. Config lives under
    openstates_scrape.cloud_path, mirroring their shape. Absent/disabled by default, so
    every jurisdiction is mac-owned exactly as today until one is explicitly listed here --
    which as of this writing is none; OPEN-190 is what actually moves one.

    Checked inside _run_scrape() itself -- the one funnel every launch path already goes
    through (scheduled jobs, the manual-trigger endpoint via run_state_pipeline(), and
    retry via run-scrape-retrying.sh, since that wrapper is chosen INSIDE this same
    function) -- rather than at each call site, so "refuses rather than running" is true
    for all of them by construction, not by remembering to add the check everywhere.

    Ownership transfers at the NEXT scheduled run, not at the moment this config changes:
    an in-flight run keeps going, uninterrupted, and OPEN-187's shared lock is what makes
    that safe even in the window where this file says one thing and a run started under
    the old answer is still finishing.
    """
    cloud_cfg = (config or {}).get("cloud_path", {})
    if not cloud_cfg.get("enabled", False):
        return False
    return jurisdiction in _cloud_path_jurisdictions(cloud_cfg, config)


def _cloud_path_jurisdictions(cloud_cfg: dict, config: dict | None) -> list[str]:
    """Who the Fargate path owns right now (SYNC-146). In `authoritative` mode this is the shared list's
    `enrollment.cloud_path` (a state needs no entry in sync_schedule.yaml); in `shadow` mode, or when the shared
    list cannot be read, it is the yaml's own list exactly as before. `enabled` above stays the global switch."""
    # Pass the yaml's list as it is, [] when the key is missing: shadow mode then gives exactly the answer this code gave
    # before SYNC-146 (see `enrolled`'s docstring on the hook gates).
    listed = enrolled("cloud_path", None, _get_root(config))  # SYNC-157: the manifest only, no yaml list
    return [] if listed is None else listed


def _memory_backend_enabled(jurisdiction: str, config: dict | None) -> bool:
    """Should THIS mac-side run externalise its memory to S3 (OPEN-181) for this
    jurisdiction (OPEN-208's rollback requirement)?

    Deliberately a FLOOR, not tied 1:1 to _cloud_path_owns() -- a jurisdiction rolled back
    from cloud to mac ownership has no local watermark at all (the mac never ran it while
    it was cloud-owned), so its first run back needs to HYDRATE from the S3 store rather
    than silently fall back to "no local file found" and full-walk. Turning memory off the
    moment a jurisdiction leaves cloud_path.jurisdictions would be exactly the "rollback
    with the backend disabled, caught rather than silently re-collecting" failure this
    function exists to prevent.

    So there are two lists, not one, mirroring dynamic_cadence's own floor-not-default
    rule elsewhere in this file: `jurisdictions` is who cloud owns RIGHT NOW (rolls back by
    removing a name); `memory_backend_jurisdictions` is who has EVER been split (an
    operator adds a name here at the same time as adding it to `jurisdictions`, and never
    removes it on rollback -- only `jurisdictions` shrinks). A jurisdiction in either list
    gets the S3 backend.

    SYNC-146: "cloud owns it right now" now comes from the shared list in authoritative mode, so a new state is covered
    the moment its `enrollment.cloud_path` is true, with no yaml entry. The yaml `memory_backend_jurisdictions` list is
    what remembers a state AFTER it leaves the cloud path: add the state to it BEFORE turning its cloud_path off
    (nothing can remember that for you once the manifest says false).
    """
    cloud_cfg = (config or {}).get("cloud_path", {})
    # SYNC-157: the yaml floor list is gone; the manifest's enrollment.cloud_path is the one answer. Rolling a state back
    # to the Mac now means leaving cloud_path true until its first Mac run has hydrated (see primitives.md).
    return jurisdiction in _cloud_path_jurisdictions(cloud_cfg, config)


def _full_walk_eligible(jurisdiction: str, config: dict | None) -> tuple[bool, int]:
    """Is this jurisdiction opted into a periodic forced full walk (OPEN-162)?

    Returns (eligible, interval_days). Config lives under
    openstates_scrape.full_walk in sync_schedule.yaml, mirroring sweep_import's
    shape above -- per OPEN-124 this is orchestration (who runs a full walk and
    when), so it belongs in ddp-sync's YAML rather than as a $STATE test in bash.

    Exists because MI's incremental filter has a measured blind spot and no
    backstop. OPEN-158 found that a repeated last-action string hides real
    intervening actions on ~1.2% of bills -- adopted substitutes, committee
    reports, floor referrals, in one case 25 actions behind one repeated string.
    That rate is fine *if* something eventually re-reads every bill. Nothing did:
    run-scrape.sh full-walks only when the .ts marker is absent, and nothing in
    production ever removed one, so MI had exactly one full walk ever (when the
    marker was first absent) and would never have had another.
    """
    cfg = (config or {}).get("full_walk", {})
    if not cfg.get("enabled", False):
        return False, 0
    if not enrollment.is_enrolled("full_walk", jurisdiction, _get_root(config)):  # SYNC-157: the manifest's scrape.full_walk
        return False, 0
    if hold := full_walk_hold_reason(config, jurisdiction):  # SYNC-294: both paths (Mac marker, cloud full=true)
        logger.info("openstates_scrape: periodic full walk held on purpose", jurisdiction=jurisdiction, reason=hold)
        return False, 0
    if early := full_walk_not_before_reason(config, jurisdiction):  # SYNC-294 follow-up: this state's own first-walk date
        logger.info("openstates_scrape: periodic full walk not yet allowed", jurisdiction=jurisdiction, reason=early)
        return False, 0

    # Fail closed on a bad interval rather than trusting the YAML (pm-review round 1).
    # This is worth four lines because of what the blast radius actually is: a `0`, a `-1`
    # or a stray string would make every eligible run overdue, so MI would full-walk on
    # *every* scrape -- ~3,924 requests at a hard 10/min cap against the fleet's most
    # WAF-sensitive site, weekly, from a one-character config typo. int() raising would
    # also take down the scrape path itself, which is outside the OSError handler below.
    try:
        interval_days = int(cfg.get("interval_days", 30))
    except (TypeError, ValueError):
        interval_days = 0
    if interval_days <= 0:
        logger.warning(
            "openstates_scrape: full_walk.interval_days is not a positive number, "
            "not forcing a full walk",
            jurisdiction=jurisdiction,
            interval_days=cfg.get("interval_days"),
        )
        return False, 0
    return True, interval_days


class _ForcedWalk(NamedTuple):
    """A forced full walk in flight, and what it displaced.

    Returned instead of a bare True so the failure path can put the marker back.
    Truthy either way, so `if forced_full_walk:` still reads naturally.
    """

    ts_path: str
    previous_marker: str | None


def _restore_full_walk_marker(forced: _ForcedWalk) -> None:
    """Put back the watermark a forced walk cleared, when that walk did not finish.

    Restores the EXACT previous contents, never a fresh timestamp. Writing "now"
    would advance the watermark past bills nothing examined -- the same trap
    OPEN-163's sweep watermark had to avoid -- turning a failed backstop into
    silent data loss, which is strictly worse than the repeated-full-walk loop
    this is fixing.

    Skipped when the marker could not be read before deletion, or when the run
    already wrote a new one (a partial run that got far enough to record its own
    cutoff owns that value; overwriting it with an older one would re-scrape work
    that did land).
    """
    if forced.previous_marker is None:
        return
    if os.path.exists(forced.ts_path):
        return
    try:
        with open(forced.ts_path, "w") as fh:
            fh.write(forced.previous_marker)
        logger.info(
            "openstates_scrape: forced full walk did not complete, watermark restored "
            "so the next run is incremental again (OPEN-162)",
            marker=forced.ts_path,
            restored_to=forced.previous_marker.strip()[:32],
        )
    except OSError as e:
        # Worth a warning rather than silence: the consequence is that the next
        # scheduled run full-walks again, which is exactly the loop this exists
        # to prevent.
        logger.warning(
            "openstates_scrape: could not restore the full-walk watermark; the next "
            "run will full-walk again",
            marker=forced.ts_path,
            error=str(e),
        )


def _maybe_force_full_walk(
    jurisdiction: str,
    label: str,
    config: dict | None,
    openstates_root: str,
) -> bool:
    """Clear the .ts marker when this jurisdiction's periodic full walk is due.

    run-scrape.sh already full-walks when `logs/last-run/<key>.ts` is absent, so
    forcing one needs no new scraper logic at all -- only a decision about when,
    and a file delete. That is the whole mechanism.

    **Done inline, immediately before the scrape this same call is about to
    start, rather than from a separate scheduled job.** That ordering is the
    design, not an implementation detail:

      * A separate timer could delete the marker while a scrape was in flight.
        run-scrape.sh reads it once at startup, so the delete would not affect
        the running scrape -- it would land on the *next* one, at a time nobody
        chose, and would also destroy the cutoff the in-flight run is about to
        write. Deciding here means the clear and the run that consumes it are
        the same event.
      * It cannot leave a "marker cleared but no scrape ran" state, which would
        silently promote whatever ran next -- possibly a different jurisdiction's
        operator-triggered run -- into an unplanned full walk.
      * Cadence becomes "the last full walk was >= N days ago" rather than a
        calendar date, so a missed or failed run does not skip the cycle: the
        next scrape simply still finds it due. That matches this fleet's standing
        preference for acting on observed state over a schedule.

    Due-ness is tracked in a sibling `<key>.fullwalk` stamp rather than inferred
    from `.ts`'s mtime, because `.ts` is rewritten by *every* run and so cannot
    distinguish "scraped recently" from "fully walked recently".

    Best-effort by design: any filesystem problem here logs and returns False,
    leaving an ordinary incremental run. A failure to force a full walk should
    never cost the regular scrape that was going to happen anyway.
    """
    eligible, interval_days = _full_walk_eligible(jurisdiction, config)
    if not eligible:
        return False

    key = scrape_key_for(label)
    last_run_dir = os.path.join(openstates_root, "logs", "last-run")
    ts_path = os.path.join(last_run_dir, f"{key}.ts")
    stamp_path = os.path.join(last_run_dir, f"{key}.fullwalk")

    # A root that does not exist is a misconfiguration, not a jurisdiction due for
    # a walk. Checked rather than left to makedirs() below, which would happily
    # build logs/last-run/ under a bogus path and report success -- littering a
    # stray tree and claiming a full walk was forced for a scrape that is about to
    # fail for an unrelated reason.
    if not os.path.isdir(openstates_root):
        logger.warning(
            "openstates_scrape: openstates_root does not exist, not forcing a full walk",
            jurisdiction=jurisdiction,
            openstates_root=openstates_root,
        )
        return False

    try:
        now = time.time()
        due_after = interval_days * 86400
        if os.path.exists(stamp_path):
            age = now - os.path.getmtime(stamp_path)
            if age < due_after:
                return False
            last_walk = f"{age / 86400:.1f} days ago"
        else:
            # No stamp: either this jurisdiction just opted in, or it has never
            # had a forced walk. Either way the next run is the right time.
            last_walk = "never"

        # Capture the marker's contents BEFORE deleting, so a failed walk can put
        # it back (see _restore_full_walk_marker). Without this, the three
        # behaviours here combine into a trap: the delete is the mechanism, but
        # run-scrape.sh writes .ts only on success and _record_full_walk stamps
        # only on success -- so a walk that dies partway leaves neither, the next
        # scheduled run sees an absent marker, full-walks again, fails again, and
        # MI never returns to incremental collection. Each cycle spends hours of
        # WAF-capped requests to import a fraction of the corpus. Found by review
        # after the first live walk died at hour four.
        previous_marker = None
        if os.path.exists(ts_path):
            try:
                with open(ts_path) as fh:
                    previous_marker = fh.read()
            except OSError:
                # Readable-or-not, the delete still has to happen for the walk to
                # be a walk. A marker we could not read is one we must not invent
                # a replacement for, so leave previous_marker None and let the
                # restore path skip it rather than writing a guessed timestamp.
                previous_marker = None
            os.remove(ts_path)

        logger.info(
            "openstates_scrape: forcing a full walk, periodic backstop is due (OPEN-162)",
            jurisdiction=jurisdiction,
            interval_days=interval_days,
            last_full_walk=last_walk,
            cleared_marker=ts_path,
            marker_saved=previous_marker is not None,
        )
        # Truthy, so existing `if forced_full_walk:` call sites keep working.
        return _ForcedWalk(ts_path=ts_path, previous_marker=previous_marker)
    except OSError as e:
        logger.warning(
            "openstates_scrape: could not force a full walk, proceeding incrementally",
            jurisdiction=jurisdiction,
            error=str(e),
        )
        return False


def _record_full_walk(label: str, openstates_root: str) -> None:
    """Stamp a forced full walk as DONE, once the run that did it has succeeded.

    Deliberately not written at the moment the marker is cleared (pm-review round
    1's highest-severity finding, and it was right). Clearing the marker does not
    mean a walk happened. The gap is real and reachable: run-scrape.sh takes the
    per-state scrape lock itself, *after* this module has already decided, and if
    another run for the same jurisdiction holds it the script exits
    EXIT_DO_NOT_RETRY immediately rather than waiting. Stamping up front would
    then record a completed backstop for a run that never scraped anything, and
    MI would go another interval with no full walk -- silently, which is the
    failure mode this whole ticket exists to remove.

    Writing it only on success also answers "attempted or completed?" the safer
    way. A failed, stalled or timed-out walk leaves no stamp, so the next run
    still finds one due. The cost of that choice is at worst a repeated full
    walk; the cost of the other choice is a missing one nobody notices.
    """
    key = scrape_key_for(label)
    last_run_dir = os.path.join(openstates_root, "logs", "last-run")
    try:
        os.makedirs(last_run_dir, exist_ok=True)
        with open(os.path.join(last_run_dir, f"{key}.fullwalk"), "w") as fh:
            fh.write(datetime.now(timezone.utc).isoformat())
        logger.info(
            "openstates_scrape: full walk completed, backstop recorded (OPEN-162)",
            jurisdiction=label,
        )
    except OSError as e:
        # The walk itself succeeded, so this must not fail the run. Worst case the
        # stamp is missing and the next run walks again -- wasteful, not wrong.
        logger.warning(
            "openstates_scrape: full walk succeeded but its stamp could not be written",
            jurisdiction=label,
            error=str(e),
        )


async def _maybe_preseed_scrapebot_cookies(
    jurisdiction: str,
    config: dict | None,
    openstates_root: str,
) -> None:
    """Proactively mint fresh WAF-passing cookies via ScrapeBot before scraping a
    jurisdiction opted into scrapebot_fallback (PLAN-scrapebot.md §3.7, revised
    2026-08-05), rather than reactively after a failure.

    Reactive seeding (mint only after a run classified its own failure as
    waf_block) never actually fired against a real production run: the detailed
    WafBlockDetected error only ever reached scraper.log (redirected there inside
    run-scrape.sh's own scrape_attempt() tee pipeline), never run-scrape.sh's
    external stdout/stderr -- the only thing classify_failure_reason() could see
    at the time. So a real MI WAF block always classified as nonzero_exit_other,
    never waf_block, and the reactive fallback silently never triggered. SYNC-3
    later taught classify_failure_reason() to also read the tail of scraper.log
    directly, closing that specific gap -- but proactive minting stays regardless,
    since it sidesteps the detection question entirely: always start with fresh
    cookies, never depend on detecting the failure after the fact.

    Best-effort: a mint failure here must never block or fail the actual scrape
    that follows -- it just proceeds with whatever's already cached, or
    CookieProvider's own self-warm.
    """
    if not _scrapebot_eligible(jurisdiction, config):
        return
    try:
        mint_result = await scrapebot_client.dispatch_mint_cookies(jurisdiction)
        cache_path = scrapebot_client.cache_path_for(jurisdiction, openstates_root)
        scrapebot_client.write_cookie_cache(
            cache_path,
            cookies=mint_result["cookies"],
            user_agent=mint_result["user_agent"],
        )
        logger.info(
            "openstates_scrape: ScrapeBot pre-seeded fresh cookies before scrape",
            jurisdiction=jurisdiction,
            cache_path=cache_path,
        )
    except scrapebot_client.ScrapeBotDispatchError as e:
        logger.warning(
            "openstates_scrape: ScrapeBot pre-seed mint failed, proceeding with "
            "existing/self-warmed cookies",
            jurisdiction=jurisdiction,
            error=str(e),
        )


# OPEN-155: how long a scrape may go without producing any new bill file before it is treated
# as stalled. This is the signal that should end a run -- "is it still doing anything" -- rather
# than the wall-clock ceilings in SCRAPE_TIMEOUT_S, which get both cases wrong: they kill a
# healthy run that is merely slow (MA's full walk measured 5.7h and 8.2h on consecutive
# attempts, a 44% spread caused entirely by the site's own response time) and tolerate a wedged
# one right up until the ceiling expires.
#
# 45 minutes is deliberately far above any legitimate gap between two bills. The slowest
# jurisdiction is MI at a hard 10 requests/minute, where a bill costs a handful of requests --
# under a minute. MA sustains ~1,390 bills/hour. A 45-minute silence is not slowness.
#
# It has to clear the *startup* gap too, not just the between-bills gap: a run produces no files
# at all while it fetches and parses its search page, and for a no-op run it produces none ever.
# That is safe here because a no-op run also exits quickly (VA: 90s), so it is gone long before
# the timer matters.
#
# Setting SCRAPE_STALL_SECONDS=0 disables stall detection entirely and falls back to the
# SCRAPE_TIMEOUT_S ceilings alone -- i.e. exactly the behaviour before this change. That is the
# escape hatch if this ever starts killing healthy runs: it needs no deploy, only a restart.
SCRAPE_STALL_SECONDS = int(os.getenv("SCRAPE_STALL_SECONDS", str(45 * 60)))

# How often the watchdog looks. Cheap (one listdir) and not latency-critical -- the cost of a
# coarse poll is only that a stalled run is killed up to this long after the fact.
_STALL_POLL_SECONDS = 30


def _run_with_group_kill(
    cmd: list[str],
    env: dict,
    timeout: int,
    cwd: str | None = None,
    progress_dir: str | None = None,
    stall_seconds: int | None = None,
) -> tuple[int, bytes, bytes, bool, bool]:
    """Run cmd to completion or timeout, killing its whole process group on timeout.

    subprocess.run(timeout=...) only kills the direct child on TimeoutExpired — verified
    empirically 2026-08-01 that a grandchild process survives a plain subprocess.run
    timeout-kill even with start_new_session=True (that flag only makes the child its own
    process-group leader; nothing then targets that group). For run-scrape.sh specifically,
    the surviving grandchildren are exactly the processes actually doing work — os-update's
    scrape/import, the backgrounded sweep-import loop — which would otherwise keep running
    (and keep holding the import lock, keep writing into $STATE_DATADIR) after ddp-sync has
    already decided the run failed and moved on. Managing the Popen object directly here so a
    timeout can os.killpg() the whole group instead of just the one process we started.
    """
    process = subprocess.Popen(
        cmd,
        env=env,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    # OPEN-155: watch for a stall in a side thread rather than polling communicate() in a loop.
    # communicate() drains both pipes concurrently; replacing it with repeated wait() calls
    # would leave stdout/stderr unread and deadlock the child once a pipe buffer filled. So the
    # blocking call stays exactly as it was and the watchdog only observes and kills.
    stalled = False
    stop_watch = threading.Event()
    watchdog: threading.Thread | None = None

    if progress_dir and stall_seconds:
        def _watch() -> None:
            nonlocal stalled

            def _count() -> int:
                # The work product itself, not the log: a scraper can log continuously while
                # producing nothing. Counting entries is enough -- we only need "did this
                # change", never the actual number. A missing directory reads as -1 and simply
                # counts as "unchanged", which is right: openstates-core wipes and recreates it
                # at scrape start, so it is legitimately absent for a moment.
                #
                # A count is a sound progress signal only because of how openstates-core writes:
                # save_object() (scrape/base.py) writes one flat file per object named
                # f"{obj._type}_{obj._id}.json" where _id is a fresh uuid1() per object. So a
                # save never rewrites an existing file and never nests -- during a healthy run
                # this number only goes up. If that layout ever changes, this detector has to
                # change with it; test_progress_files_match_the_openstates_core_layout pins it.
                try:
                    return len(os.listdir(progress_dir))
                except OSError:
                    return -1

            last_count = _count()
            last_change = time.monotonic()
            while not stop_watch.wait(_STALL_POLL_SECONDS):
                now_count = _count()
                if now_count != last_count:
                    last_count, last_change = now_count, time.monotonic()
                    continue
                if time.monotonic() - last_change >= stall_seconds:
                    # The process may have finished on its own between the last poll and now --
                    # a no-op run writes nothing at all, so it can reach the stall window and
                    # exit cleanly in the same breath. Killing a corpse is harmless, but
                    # *labelling* that run stalled would report a successful scrape as a
                    # failure, so check liveness before claiming anything.
                    if process.poll() is not None:
                        return
                    stalled = True
                    logger.error(
                        "openstates_scrape: no new bills for the stall window — killing",
                        progress_dir=progress_dir,
                        stall_seconds=stall_seconds,
                        files_seen=now_count,
                    )
                    try:
                        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                    except (ProcessLookupError, OSError):
                        pass  # already gone; communicate() below will reap it
                    return

        watchdog = threading.Thread(target=_watch, daemon=True)
        watchdog.start()

    try:
        stdout, stderr = process.communicate(timeout=timeout)
        # A stall kill lands here, not in the TimeoutExpired branch: the process group is dead,
        # so communicate() returns normally. `stalled` is what distinguishes the two.
        return process.returncode, stdout, stderr, False, stalled
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass  # process (and its group) already gone
        stdout, stderr = process.communicate()  # reap; collect whatever was already buffered
        return process.returncode, stdout, stderr, True, stalled
    finally:
        stop_watch.set()
        if watchdog is not None:
            watchdog.join(timeout=_STALL_POLL_SECONDS + 5)


# SYNC-128: how long one jurisdiction's signal to the broker covers. FL/USA call _run_scrape() once per session, back to
# back; this keeps that to one signal per run. A later scrape of the same jurisdiction (new data) signals again once the
# window has passed. Each signal has its own key, `ddp:<signal name>:<code>`.
_BROKER_SIGNAL_DEBOUNCE_TTL_SECONDS = 900


async def _send_broker_signal(name: str, code: str, send) -> None:
    """Send one after-scrape signal to ddp-broker-py, the way every such signal is sent (SYNC-128): skipped loudly when
    the broker base or the signal-only token is unset (SYNC-298: `ddp_broker_signal_token`, never the global
    `ddp_broker_api_token`), debounced 15 minutes per jurisdiction (`ddp:<name>:<code>`, SET NX EX; the
    debounce fails open, a duplicate signal is harmless), then `await send(code)`. Logs `<name>_sent`; raises what
    `send` raises (the caller's catch-all turns it into a WARNING)."""
    from ddp_sync.config import get_settings

    settings = get_settings()
    if not settings.ddp_broker_api_base or not settings.ddp_broker_signal_token:
        logger.warning(f"{name}_not_configured", jurisdiction=code)
        return

    try:
        from ddp_sync.services.redis_store import get_redis_store

        redis_client = get_redis_store()._client
        if redis_client and not await redis_client.set(
            f"ddp:{name}:{code}",
            "1",
            nx=True,
            ex=_BROKER_SIGNAL_DEBOUNCE_TTL_SECONDS,
        ):
            logger.info(f"{name}_debounced", jurisdiction=code)
            return
    except Exception as e:  # noqa: BLE001 -- fail open: a duplicate signal is harmless
        logger.warning(f"{name}_debounce_failed_proceeding", jurisdiction=code, error=str(e))

    await send(code)
    logger.info(f"{name}_sent", jurisdiction=code)


async def _maybe_signal_broker_bill_events(jurisdiction: str, config: dict | None) -> None:
    """SYNC-128: after a successful scrape, ask ddp-broker-py (BROKER-300) to run its bill-event
    check for this jurisdiction now instead of waiting for its own schedule.

    Switch: `openstates_scrape.broker_bill_event_signal.enabled`; WHO: the manifest's
    `enrollment.broker_bill_event_signal` (SYNC-157).
    Best effort: never raises, never retries; a failure is a WARNING and the broker's own schedule
    still picks the changes up later. The debounce fails open (a duplicate signal is harmless).
    """
    try:
        block = (config or {}).get("broker_bill_event_signal") or {}
        if not block.get("enabled", False):
            return
        from ddp_sync.pipelines.openstates_archive import _archive_jurisdiction_code

        code = _archive_jurisdiction_code(jurisdiction).lower()
        if not enrollment.is_enrolled("broker_bill_event_signal", code, _get_root(config)):  # SYNC-157: the manifest
            return

        from ddp_sync.services import broker_client

        await _send_broker_signal("broker_bill_event_signal", code, broker_client.request_bill_event_check)
    except Exception as e:  # noqa: BLE001 -- must never affect the scrape job's own result
        logger.warning("broker_bill_event_signal_failed", jurisdiction=jurisdiction, error=str(e))


async def _maybe_signal_broker_scorecard_refresh(jurisdiction: str, config: dict | None) -> None:
    """BROKER-537: after a successful scrape, tell ddp-broker-py so it reads this state's changed bills and roster and
    refreshes the scorecards they change (its `fetch_jurisdiction_after_scrape`). From 2027-01-01 the broker has no
    nightly chain, so this is how new votes reach scorecards.

    Sent before the archive: a cloud scrape's load into RDS (the database the broker's api-v3 reads) is part of the
    scrape step, so the bills and votes are readable once the scrape succeeds; the archive adds bill texts, which
    scorecards do not use.

    Switch: `openstates_scrape.broker_scorecard_signal.enabled` (default off). No per-state list: every scraped state is
    sent, and the broker decides which it tracks (it answers 200 `queued: false` for the others), so no second copy of
    "which states have scorecards" is kept here. Same sending rules as the bill-event signal (`_send_broker_signal`),
    its own debounce key. Never raises, never retries: a lost signal costs only time, because the broker's next run
    reads everything changed since its last clean run.
    """
    try:
        block = (config or {}).get("broker_scorecard_signal") or {}
        if not block.get("enabled", False):
            return
        from ddp_sync.pipelines.openstates_archive import _archive_jurisdiction_code
        from ddp_sync.services import broker_client

        code = _archive_jurisdiction_code(jurisdiction).lower()
        await _send_broker_signal("broker_scorecard_signal", code, broker_client.request_scorecard_refresh)
    except Exception as e:  # noqa: BLE001 -- must never affect the scrape job's own result
        logger.warning("broker_scorecard_signal_failed", jurisdiction=jurisdiction, error=str(e))


# SYNC-147: runbook rule 1 (people before the first import). Pilot #2's first scrapes loaded with 0 legislators in
# production because nothing checked, and every vote and sponsorship was stored unresolved. A state that is not yet live
# (the manifest's status `scraping`, `validating` or `archived`) is refused when api-v3 holds no legislators for it.
# Live, paused and probing states are never checked, so the live states' behaviour cannot change.
_STATES_THAT_NEED_PEOPLE = ("scraping", "validating", "archived")
_SKIP_PEOPLE_CHECK: contextvars.ContextVar[bool] = contextvars.ContextVar("skip_people_check", default=False)
_PEOPLE_ALREADY_CHECKED: contextvars.ContextVar[bool] = contextvars.ContextVar("people_already_checked", default=False)


async def people_check_refusal(jurisdiction: str, config: dict | None) -> str | None:
    """A plain-language refusal when this state's first scrape would load votes with no legislators to attach them to,
    else None. Asks api-v3 (`local_openstates_client.count_current_people`: the same database the rest of ddp-sync and
    the broker read) only for a state the manifest says is not live yet; an unreadable manifest, an unknown state or a
    live one is not checked. A count of 0, and a count that cannot be read, both refuse (a first scrape without proof is
    exactly the failure this prevents). The manual trigger can override on purpose; the override is logged.

    Only zero versus non-zero matters here. `/people` counts CURRENT legislators, which is the right condition: a state's
    votes resolve against current legislators. The SQL `count_people_loaded` in ddp-open-states (anyone with a membership,
    retired included) cannot be imported into ddp-sync, so this is the accepted equivalent for a zero check; the two NUMBERS
    differ (Pennsylvania: 257 current, 583 members) and nothing here relies on them matching. Replication lag on the Mac's
    api-v3 can make a just-loaded state read 0 for a short time: the check then refuses, which is the safe direction, and
    `?skip_people_check=true` overrides."""
    code = "us" if jurisdiction.lower() == "usa" else jurisdiction.lower()
    manifest = enrollment.load_manifest(_get_root(config))
    entry = (manifest or {}).get(code)
    if not isinstance(entry, dict) or entry.get("status") not in _STATES_THAT_NEED_PEOPLE:
        return None
    if _SKIP_PEOPLE_CHECK.get():
        logger.warning("openstates_scrape: people check skipped on purpose", jurisdiction=jurisdiction, status=entry["status"])
        return None
    if _PEOPLE_ALREADY_CHECKED.get():
        return None  # the manual trigger read the count moments ago and answered its caller (one read, not two)
    from ddp_sync.config import get_settings
    from ddp_sync.services import local_openstates_client

    settings = get_settings()
    # Production's people: the RDS-facing api-v3 when this host has one configured (EC2: no local api-v3 in the
    # container); otherwise the local api-v3, which on the Mac reads a logical replica of production's RDS (so it is
    # production's data plus replication lag).
    if settings.rds_openstates_api_base:
        source, base, key = "rds", settings.rds_openstates_api_base, settings.rds_openstates_api_key
    else:
        source, base, key = "local", settings.local_openstates_api_base, settings.local_openstates_api_key
    count = await local_openstates_client.count_current_people(code, api_base=base, api_key=key)
    logger.info("openstates_scrape: people count read", jurisdiction=jurisdiction, count=count, source=source, base=base)
    if count is None:
        return (
            f"cannot read the legislator count for {code.upper()} from api-v3, so the first scrape is refused rather than "
            f"started without proof that its legislators are loaded (runbook rule 1)."
        )
    if count == 0:
        return (
            f"{code.upper()} has no legislators in production (0 people): load them first (`os-people to-database {code}`), "
            f"or every vote and sponsor will be stored with a name and no person (runbook rule 1, SYNC-147)."
        )
    return None


async def _run_scrape(
    jurisdiction: str,
    session_arg: str | None,
    openstates_root: str,
    timeout_s: int | None = None,
    config: dict | None = None,
) -> dict[str, Any]:
    """One scrape of one jurisdiction (one session, when given): the funnel every scrape goes through.

    SYNC-152: this used to also run the broker signal (SYNC-128) and the archive (OPEN-291's
    `maybe_trigger_archive_after_scrape`) after every successful call, so a state scraped in two
    sessions (the US: both chambers) was archived twice, and the archive's outcome never reached the job.
    Both moved to `run_state_pipeline`, which runs them once, after all of a state's sessions.
    """
    return await _run_scrape_impl(jurisdiction, session_arg, openstates_root, timeout_s, config)


async def _run_scrape_impl(
    jurisdiction: str,
    session_arg: str | None,
    openstates_root: str,
    timeout_s: int | None = None,
    config: dict | None = None,
) -> dict[str, Any]:
    """Run run-scrape.sh for one jurisdiction off the event loop.

    Uses asyncio.to_thread so concurrent job coroutines (e.g. WA and USA
    both at 02:00 UTC) don't block each other in the event loop.
    SKIP_PATCHES=1 is set so apply-local-patches.sh is not re-run for every
    jurisdiction — the patch_refresh job owns that step.

    Pre-seeds ScrapeBot cookies first (PLAN-scrapebot.md §3.7) for any
    jurisdiction opted into scrapebot_fallback -- see
    _maybe_preseed_scrapebot_cookies()'s own docstring for why this is proactive
    now rather than reactive-after-failure. A no-op for every jurisdiction not
    opted in (config defaults to None, in which case it's always a no-op).
    """
    # SYNC-147: before anything runs (cloud or local), a state that is not live yet and has no legislators in
    # production is refused, with a log line and a failed result. Same one funnel, so the manual trigger, the scheduled
    # batch and a retry are all covered.
    refusal = await people_check_refusal(jurisdiction, config)
    if refusal:
        logger.warning("openstates_scrape: refused, no legislators in production", jurisdiction=jurisdiction, reason=refusal)
        return {"success": False, "error": refusal, "refused": "no_legislators_in_production", "duration_seconds": 0.0}

    # OPEN-208: checked first, before anything else -- including ScrapeBot pre-seeding and
    # full-walk forcing below, both of which would be wasted work (and, for ScrapeBot, a
    # real mint against MI's WAF) for a jurisdiction this mac is not supposed to touch at
    # all. Every caller of _run_scrape() funnels through here, so this one check covers
    # scheduled jobs, the manual-trigger endpoint, and retry alike.
    if ((config or {}).get("cloud_path") or {}).get("enabled", False) and enrolled("cloud_path", None, _get_root(config)) is None:
        # SYNC-157: who the cloud owns is the manifest alone (no yaml list to fall back to). When it cannot be read,
        # running the Mac's run-scrape.sh could scrape a state Fargate also collects, so refuse instead (the daily drift
        # check alerts "cloud_path unverifiable").
        logger.error("openstates_scrape: refusing -- the manifest cannot say whether the cloud path owns this state "
                     "(SYNC-157)", jurisdiction=jurisdiction)
        return {"success": False, "error": "cloud_path_ownership_unknown", "duration_seconds": 0.0}
    if _cloud_path_owns(jurisdiction, config):
        # OPEN-193: this used to be a bare skip -- every cloud-owned run before this was a
        # human running `aws ecs run-task` and `cloud_loader.py` by hand (the OPEN-191
        # rehearsal). Now the same funnel that refuses to run run-scrape.sh for a cloud-owned
        # jurisdiction is what actually triggers its cloud run, so "exactly one path owns a
        # jurisdiction" (OPEN-208) keeps meaning something once cloud ownership does something.
        logger.info(
            "openstates_scrape: cloud-owned -- triggering Fargate collection + RDS load "
            "(OPEN-193)",
            jurisdiction=jurisdiction,
        )
        # SYNC-187: on the cloud-scrape pool, not the default one alerts share; a run that must wait logs it.
        return await run_in_cloud_scrape_slot(
            jurisdiction, run_cloud_scrape, jurisdiction, session_arg, openstates_root, config
        )

    await _maybe_preseed_scrapebot_cookies(jurisdiction, config, openstates_root)

    # OPEN-162: force a periodic full walk if one is due, by clearing the marker
    # run-scrape.sh reads. Deliberately here -- inside the one funnel every scrape
    # goes through, immediately before the subprocess that consumes it -- rather
    # than in a separate job; see _maybe_force_full_walk() for why that ordering
    # is what makes it safe against an in-flight run.
    # Same label shape scrape_key_for() and the reporting below both use, so the
    # marker this clears is the one run-scrape.sh will look for.
    forced_full_walk = _maybe_force_full_walk(
        jurisdiction,
        f"{jurisdiction} {session_arg}" if session_arg else jurisdiction,
        config,
        openstates_root,
    )
    # Set only on the success path below. Read by the finally: that restores the
    # watermark -- deliberately one place rather than a restore call at each of
    # the four failure exits, so a fifth exit added later cannot miss it.
    full_walk_completed = False

    # OPEN-87: an opted-in jurisdiction goes through the bounded-retry wrapper instead. The
    # wrapper takes the same arguments and calls run-scrape.sh itself, so nothing else about
    # this invocation changes. Choosing the script (rather than passing run-scrape.sh a "please
    # retry" flag) is what makes the opt-out absolute: a jurisdiction that is not eligible does
    # not get a wrapper process at all, so its invocation is byte-identical to today's.
    retry_enabled = _retry_eligible(jurisdiction, config)
    script = os.path.join(openstates_root, "run-scrape-retrying.sh") if retry_enabled else ""
    if retry_enabled and not os.path.exists(script):
        # These are two separate repos with two separate deploys, so this config can legitimately
        # be live before the wrapper script is. Falling back matters more than it looks: without
        # it, /bin/bash on a missing script exits 127, which is a *positive* return code -- and
        # the returncode != 0 branch below deliberately does not alert on those, on the grounds
        # that run-scrape.sh already alerted from inside the process. Here run-scrape.sh never
        # ran, so nobody would alert and an opted-in jurisdiction would fail silently every
        # cycle until someone noticed the missing data.
        logger.warning(
            "openstates_scrape: retry enabled but run-scrape-retrying.sh is missing — "
            "falling back to run-scrape.sh (deploy ddp-open-states first)",
            jurisdiction=jurisdiction,
            expected_path=script,
        )
        retry_enabled = False
    if not retry_enabled:
        script = os.path.join(openstates_root, "run-scrape.sh")
    cmd = ["/bin/bash", script, jurisdiction]
    if session_arg:
        cmd.append(session_arg)

    env = {**os.environ, "SKIP_PATCHES": "1"}
    if _memory_backend_enabled(jurisdiction, config):
        # scraper-memory.sh reads these; see _memory_backend_enabled() for why this is a
        # floor (once split, always memory-backed) rather than tied 1:1 to current cloud
        # ownership. "prod" matches cloud_collector.py's own MEMORY_PREFIX convention --
        # both sides have to agree on the namespace or they hydrate from empty air.
        env["SCRAPER_MEMORY_BACKEND"] = "s3"
        env["SCRAPER_MEMORY_PREFIX"] = "prod"
        logger.info(
            "openstates_scrape: S3-backed memory enabled for this run (OPEN-208)",
            jurisdiction=jurisdiction,
        )
    if _sweep_import_eligible(jurisdiction, config):
        # run-scrape.sh reads this; see _sweep_import_eligible() for why it exists and why the
        # opt-in lives in YAML rather than as a $STATE test in the script.
        env["SWEEP_IMPORT_ENABLED"] = "1"
        logger.info(
            "openstates_scrape: import-as-you-go sweep enabled for this run",
            jurisdiction=jurisdiction,
        )
    if retry_enabled:
        # run-scrape-retrying.sh reads these; see _retry_eligible() for why the opt-in lives in
        # YAML rather than as a $STATE test in the script. backoff_secs is a YAML list and the
        # wrapper wants a comma string, since it is bash 3.2 and has no arrays to receive.
        retry_cfg = (config or {}).get("scrape_retry", {})
        env["SCRAPE_RETRY_MAX_ATTEMPTS"] = str(retry_cfg.get("max_attempts", 3))
        env["SCRAPE_RETRY_BACKOFF_SECS"] = ",".join(
            str(s) for s in retry_cfg.get("backoff_secs", [900, 1800])
        )
        logger.info(
            "openstates_scrape: bounded retry enabled for this run",
            jurisdiction=jurisdiction,
            max_attempts=env["SCRAPE_RETRY_MAX_ATTEMPTS"],
            backoff_secs=env["SCRAPE_RETRY_BACKOFF_SECS"],
        )
    # OPEN-87, unresolved and deliberately not worked around here: this timeout applies to the
    # whole invocation, which for a retry-enabled jurisdiction means the wrapper AND all of its
    # attempts AND the backoff between them. A 3-attempt wrapper can therefore be killed partway
    # through attempt 2 no matter what budget it keeps for itself, and these values were sized
    # for a single attempt. The plan's original RETRY_TOTAL_BUDGET_SECS was the mechanism for
    # keeping the wrapper inside this ceiling, and the simplified scope dropped it -- so the
    # interaction is now unguarded by design rather than by oversight. Raising these values,
    # having the wrapper read the ceiling, or scheduling per-attempt instead of per-invocation
    # are all real options; picking one is an operator decision on OPEN-87, not something to
    # settle by quietly inventing a budget here.
    timeout = timeout_s or scrape_timeout_s(jurisdiction, config)
    label = f"{jurisdiction} {session_arg}" if session_arg else jurisdiction

    logger.info(
        "openstates_scrape: starting",
        jurisdiction=jurisdiction,
        session=session_arg,
        timeout_s=timeout,
    )

    start = time.monotonic()
    try:
        # OPEN-155: the wall-clock `timeout` is now a far backstop, not the primary guard.
        # What ends a wedged run is the absence of new bill files in the jurisdiction's own data
        # directory -- the actual work product. openstates-core wipes and repopulates this
        # directory, so "count changed" is a direct read of whether the scrape is still doing
        # anything, and it needs no cooperation from the scraper.
        progress_dir = os.path.join(openstates_root, "openstates-scrapers", "_data", jurisdiction)
        # SYNC-3: captured before launch so a WAF marker in scraper.log can only ever be
        # attributed to what THIS run appended -- see _read_scraper_log_tail's docstring.
        scraper_log_offset = _scraper_log_size(openstates_root)
        returncode, _stdout, stderr, timed_out, stalled = await asyncio.to_thread(
            _run_with_group_kill, cmd, env, timeout, None, progress_dir, SCRAPE_STALL_SECONDS
        )
        duration = round(time.monotonic() - start, 1)

        # OPEN-155: checked before `timed_out` because it is the more specific diagnosis. A
        # stall says "this run wedged" -- actionable, and pointing at the scraper or the site. A
        # ceiling hit says only "this took longer than a number someone chose", which after this
        # change should be vanishingly rare and means the run was making steady progress the
        # whole time. Conflating them would throw away exactly the distinction this ticket
        # exists to draw.
        #
        # Alerts for the same reason a timeout does: the process group was killed from outside,
        # so run-scrape.sh's own ERR trap never ran and nothing else will say this happened.
        if stalled:
            logger.error(
                "openstates_scrape: stalled — no new bills for the stall window",
                jurisdiction=jurisdiction,
                session=session_arg,
                stall_seconds=SCRAPE_STALL_SECONDS,
                duration_seconds=duration,
            )
            await asyncio.to_thread(
                _alert_scrape_failure,
                label,
                f"stalled — no new bill files for {SCRAPE_STALL_SECONDS}s "
                f"(killed after {duration:.0f}s; the wall-clock ceiling was {timeout}s)",
                duration,
            )
            return {
                "success": False,
                "error": "stalled",
                # Reuses the timeout classification deliberately: OPEN-22's sustained-pattern
                # escalation counts categories, and a stall and a ceiling hit are the same thing
                # to it -- "this jurisdiction keeps not finishing". Adding a category would make
                # a repeatedly-stalling jurisdiction look like two smaller unrelated problems.
                "failure_reason": classify_failure_reason("timeout", ""),
                "jurisdiction": label,
                "duration_seconds": duration,
            }

        if timed_out:
            logger.error(
                "openstates_scrape: timeout",
                jurisdiction=jurisdiction,
                session=session_arg,
                timeout_s=timeout,
                duration_seconds=duration,
            )
            # Whole process group killed above, before run-scrape.sh's own ERR trap ever got a
            # chance to run — it never alerted on this one. We're the only ones who know it
            # happened, so we're the only ones who can alert.
            await asyncio.to_thread(_alert_scrape_failure, label, f"timed out after {timeout}s", duration)
            return {
                "success": False,
                "error": "timeout",
                "failure_reason": classify_failure_reason("timeout", ""),
                "jurisdiction": label,
                "duration_seconds": duration,
            }

        if returncode != 0:
            stderr_tail = (stderr or b"").decode(errors="replace")[-500:]
            # SYNC-3: stderr_tail alone cannot see a WAF block -- see _read_scraper_log_tail's
            # docstring for why. Concatenated (not swapped in) so a real stderr message is never
            # discarded, and so the WAF-marker search below still works when this read fails.
            scraper_log_tail = _read_scraper_log_tail(openstates_root, since_offset=scraper_log_offset)
            classification_tail = f"{stderr_tail}\n{scraper_log_tail}"
            logger.error(
                "openstates_scrape: failed",
                jurisdiction=jurisdiction,
                session=session_arg,
                returncode=returncode,
                stderr_tail=stderr_tail,
                duration_seconds=duration,
            )
            if returncode < 0:
                # Negative returncode = killed by a signal that didn't originate from our own
                # timeout handling above (OOM killer, `kill` from an operator, another
                # supervisor). run-scrape.sh's `trap ... ERR` only fires on an ordinary command
                # failure inside the script, not on the script's own process receiving a
                # terminating signal — so unlike a plain nonzero exit, this one was never
                # self-alerted, and we're the only ones who saw it.
                await asyncio.to_thread(_alert_scrape_failure, label, f"killed by signal {-returncode}", duration)
            # else (positive returncode): run-scrape.sh's own on_failure() already fired its
            # Slack/CAMS alert from inside the process before exiting nonzero — alerting again
            # here would double-page for the exact same failure.
            error = f"exit_code_{returncode}"
            return {
                "success": False,
                "error": error,
                "failure_reason": classify_failure_reason(error, classification_tail),
                "jurisdiction": label,
                "duration_seconds": duration,
            }

        logger.info(
            "openstates_scrape: done",
            jurisdiction=jurisdiction,
            session=session_arg,
            duration_seconds=duration,
        )
        # OPEN-162: only now is the backstop genuinely done. Every failure path
        # above returns before this, so a walk that was forced but did not
        # complete leaves no stamp and stays due.
        if forced_full_walk:
            _record_full_walk(label, openstates_root)
        full_walk_completed = True
        return {"success": True, "jurisdiction": label, "duration_seconds": duration}

    except Exception as e:
        duration = round(time.monotonic() - start, 1)
        logger.error(
            "openstates_scrape: subprocess error",
            jurisdiction=jurisdiction,
            session=session_arg,
            error=str(e),
            duration_seconds=duration,
        )
        # Something failed before/while invoking the subprocess itself (e.g. the script or
        # openstates_root path doesn't exist) — run-scrape.sh never started, so it never had a
        # chance to alert either.
        await asyncio.to_thread(_alert_scrape_failure, label, str(e), duration)
        error = str(e)
        return {
            "success": False,
            "error": error,
            "failure_reason": classify_failure_reason(error, ""),
            "jurisdiction": label,
            "duration_seconds": duration,
        }
    finally:
        # OPEN-162: a forced walk that did not finish must give the watermark back,
        # or MI is stranded in full-walk mode -- absent marker means full walk, and
        # nothing else writes .ts on a failure. In `finally` rather than at each
        # failure return so there is exactly one place this can be got wrong.
        if forced_full_walk and not full_walk_completed:
            _restore_full_walk_marker(forced_full_walk)


async def _write_flow_status(flow_key: str, status: dict) -> None:
    """Best-effort Redis flow_status write. Never raises."""
    try:
        from ddp_sync.services.redis_store import get_redis_store
        redis_store = get_redis_store()
        await redis_store.set_flow_status(flow_key, status)
    except Exception as e:
        logger.warning("openstates_scrape: redis write failed", flow=flow_key, error=str(e))


# Defaults if sync_schedule.yaml's openstates_scrape.escalation block is absent -- deliberately
# "most, not all" (3 of 4): a single bad run (AC3) must never escalate, but escalating only on
# a full 4-for-4 streak would delay detection by an extra week versus catching it at 3.
DEFAULT_ESCALATION_WINDOW = 4
DEFAULT_ESCALATION_THRESHOLD = 3

# OPEN-139: how many consecutive measured runs with zero new bills before saying a jurisdiction
# has gone quiet. 3 rather than 2 because these are weekly jobs and a real legislature can
# genuinely file nothing for a fortnight; 3 weeks of silence from a jurisdiction that was filing
# is worth a look. Unlike the escalation pair above there is no separate threshold -- this fires
# only on an unbroken run of zeroes, because a single non-zero week proves collection still works
# and there is nothing to report.
DEFAULT_QUIET_WINDOW = 3


async def _check_sustained_blocking(
    flow_key: str,
    jurisdictions: list[str],
    results: list[dict[str, Any]],
    config: dict | None,
) -> None:
    """Record this run's outcome into each jurisdiction's rolling history, then run two
    independent checks over that history.

    The first is OPEN-22's: escalate if a sustained WAF-blocking pattern shows up (AC0-AC5).
    The second is OPEN-139's: alert if a jurisdiction that used to file bills has stopped.

    They share the append because there is one record per run, and splitting it would mean two
    writers racing to extend the same Redis list. Best-effort throughout: a Redis hiccup here
    must never fail the scrape job itself, same convention as _write_flow_status.
    """
    escalation_cfg = (config or {}).get("escalation", {})  # SYNC-152: was under the retired `secondary` block
    window = escalation_cfg.get("window_size", DEFAULT_ESCALATION_WINDOW)
    threshold = escalation_cfg.get("threshold", DEFAULT_ESCALATION_THRESHOLD)

    filing_cfg = (config or {}).get("filing_activity", {})
    filing_enabled = filing_cfg.get("enabled", False)
    quiet_window = filing_cfg.get("quiet_window", DEFAULT_QUIET_WINDOW)
    openstates_root = _get_root(config)

    try:
        from ddp_sync.services.redis_store import get_redis_store
        redis_store = get_redis_store()
    except Exception as e:
        logger.warning("openstates_scrape: redis unavailable for history tracking", error=str(e))
        return

    now = datetime.now(timezone.utc).isoformat()
    for jurisdiction, result in zip(jurisdictions, results):
        record = {
            "timestamp": now,
            "success": result["success"],
            "failure_reason": result.get("failure_reason"),
        }
        # OPEN-139: fold this run's filing figures into the same record. Only for a run that
        # succeeded -- a failed run's marker is either absent or left over from an earlier run,
        # and either way it is not a measurement of this one. Absent keys mean "not measured",
        # which should_alert_quiet skips rather than counting as a zero.
        if result["success"]:
            key = scrape_key_for(result.get("jurisdiction", jurisdiction))
            if result.get("load_on_fargate"):
                # SYNC-213: a Fargate load writes no `.imported` marker; the cloud scrape read the figures from the
                # tasks' own logs and put them on the result. Never the marker for this run: a state that moved to the
                # Fargate load may still have an older EC2-path run's marker, which is not a measurement of this one.
                counts = result.get("filing_figures")
            else:
                counts = read_filing_counts(openstates_root, key)
            if counts is not None:
                record["bills_new"] = counts["bills_new"]
                record["bills_updated"] = counts["bills_updated"]
                if "bills_noop" in counts:
                    record["bills_noop"] = counts["bills_noop"]
                if counts.get("mode"):  # a Fargate run whose collection record could not be read has counts, no mode
                    record["scrape_mode"] = counts["mode"]
            elif result.get("load_on_fargate"):
                # A real mismatch, and the only case a Fargate load warns: the load succeeded and its log gave no
                # `bill:` line (or could not be read). Says why, so an operator can read the load task's log by hand.
                logger.warning(
                    "openstates_scrape: no usable filing figures for a successful Fargate load — "
                    + str(result.get("filing_figures_unreadable") or "the load's figures were not read"),
                    jurisdiction=jurisdiction,
                    scrape_key=key,
                )
            else:
                # A run that SUCCEEDED and still has no usable marker is the one case worth
                # saying out loud. Before the producing half of OPEN-139 ships this is expected
                # and harmless; after it, it means the two sides disagree -- most likely because
                # scrape_key_for() and run-scrape.sh's SCRAPE_KEY have drifted apart, which
                # otherwise degrades silently into "this jurisdiction reports no filing figures,
                # forever". The path is logged so an operator can settle it with one `ls`.
                # Warning, not an error, and never raises: instrumentation must not fail a scrape.
                logger.warning(
                    "openstates_scrape: no usable filing figures for a successful run — "
                    "expected marker missing, unreadable, or unparsed",
                    jurisdiction=jurisdiction,
                    scrape_key=key,
                    expected_path=os.path.join(
                        openstates_root, "logs", "last-run", f"{key}.imported"
                    ),
                )
        try:
            await redis_store.append_run_history(
                flow_key, jurisdiction, record, max_len=max(window, 20)
            )
            history = await redis_store.get_run_history(flow_key, jurisdiction)
        except Exception as e:
            logger.warning(
                "openstates_scrape: run-history tracking failed",
                jurisdiction=jurisdiction,
                error=str(e),
            )
            continue

        if should_escalate(history, window, threshold):
            recent = history[-window:]
            blocked = sum(1 for r in recent if r.get("failure_reason") == "waf_block")
            logger.error(
                "openstates_scrape: sustained blocking pattern detected",
                jurisdiction=jurisdiction,
                blocked=blocked,
                window=window,
                threshold=threshold,
            )
            await asyncio.to_thread(_alert_sustained_block, jurisdiction, blocked, window)

        # OPEN-139. Gated off by default: this needs a few runs of history before it can say
        # anything, and until then it would only ever be wrong in one direction or the other.
        if filing_enabled and should_alert_quiet(history, quiet_window):
            logger.error(
                "openstates_scrape: jurisdiction has stopped filing new bills",
                jurisdiction=jurisdiction,
                quiet_window=quiet_window,
            )
            await asyncio.to_thread(_alert_quiet_jurisdiction, jurisdiction, quiet_window)


# ---------------------------------------------------------------------------
# Public job functions — called by the scheduler (via closures) and by
# the trigger endpoint directly. Each accepts the openstates_scrape config
# block so settings are driven from sync_schedule.yaml.
# ---------------------------------------------------------------------------

async def run_patch_refresh_job(config: dict | None = None) -> dict[str, Any]:
    """Apply local patches to openstates-core and openstates-scrapers.

    Runs apply-local-patches.sh once daily at 01:00 UTC before any scrapes
    start. The scrape jobs set SKIP_PATCHES=1 so they don't repeat this step.
    """
    openstates_root = _get_root(config)
    script = os.path.join(openstates_root, "apply-local-patches.sh")
    start_time = datetime.now(timezone.utc)

    logger.info("openstates_patch_refresh: starting", openstates_root=openstates_root)
    t = time.monotonic()

    try:
        # _run_with_group_kill rather than subprocess.run: apply-local-patches.sh shells out to
        # git, and subprocess.run(timeout=...) kills only the direct child — leaving those git
        # operations running against a half-rebuilt scraper worktree that a concurrent scrape
        # may already be reading through run-scrape.sh's READER_MARKER lock. Same reasoning as
        # _run_scrape's own use of this helper.
        returncode, _stdout, stderr_bytes, timed_out, _stalled = await asyncio.to_thread(
            _run_with_group_kill,
            ["/bin/bash", script],
            dict(os.environ),
            300,
            openstates_root,
        )
        duration = round(time.monotonic() - t, 1)

        if timed_out:
            logger.error("openstates_patch_refresh: timeout", duration_seconds=duration)
            await _write_flow_status("openstates_patch_refresh", {
                "flow": "openstates_patch_refresh",
                "started_at": start_time.isoformat(),
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "status": "failed",
                "error": "timeout",
                "duration_seconds": duration,
            })
            # We killed the script's whole process group, so its own ERR trap never ran and it
            # never alerted. We're the only ones who know this happened.
            await asyncio.to_thread(_alert_scrape_failure, "patch refresh", "timed out after 300s", duration)
            return {"success": False, "error": "timeout", "duration_seconds": duration}

        if returncode != 0:
            stderr = (stderr_bytes or b"").decode(errors="replace")[-500:]
            logger.error(
                "openstates_patch_refresh: failed",
                returncode=returncode,
                stderr_tail=stderr,
                duration_seconds=duration,
            )
            await _write_flow_status("openstates_patch_refresh", {
                "flow": "openstates_patch_refresh",
                "started_at": start_time.isoformat(),
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "status": "failed",
                "error": f"exit_code_{returncode}",
                "duration_seconds": duration,
            })
            await asyncio.to_thread(_alert_scrape_failure, "patch refresh", f"exited {returncode}: {stderr[-200:]}", duration)
            return {"success": False, "error": f"exit_code_{returncode}", "duration_seconds": duration}

        logger.info("openstates_patch_refresh: done", duration_seconds=duration)
        await _write_flow_status("openstates_patch_refresh", {
            "flow": "openstates_patch_refresh",
            "started_at": start_time.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "status": "completed",
            "duration_seconds": duration,
        })
        return {"success": True, "duration_seconds": duration}

    # No `except subprocess.TimeoutExpired` here any more: _run_with_group_kill swallows it and
    # returns timed_out=True, handled inside the try above.
    except Exception as e:
        duration = round(time.monotonic() - t, 1)
        logger.error("openstates_patch_refresh: error", error=str(e), duration_seconds=duration)
        # Deliberately NOT alerting here. OPEN-127 is scoped to subprocess failures (timeout,
        # nonzero exit), and _run_scrape has no generic-exception branch at all, so there's no
        # established behaviour to match. An exception here is a scheduler/config/coding fault
        # rather than a scrape failure, and routing those into #automation-errors is its own
        # decision. Left as-is per /pm-review round 1.
        return {"success": False, "error": str(e), "duration_seconds": duration}


# ---------------------------------------------------------------------------
# SYNC-152: one pipeline per state. WHO is scraped is the manifest; WHEN is `timing`.
# ---------------------------------------------------------------------------

# The rolling run history every state's pipeline writes (ddp:flow_history:openstates_scrape:<state>) and the cadence
# review reads. Before SYNC-152 only the secondary batch wrote history (under `openstates_secondary_scrapes`), so FL,
# WA, USA and PA were never reviewed on evidence (FL's review read a key nothing wrote).
SCRAPE_HISTORY_FLOW = "openstates_scrape"
# The pre-SYNC-152 key the cadence review falls back to while the new one is still empty. Its lists stop being appended
# to and expire 30 days after their last write (RedisStore.RUN_HISTORY_TTL), so the fallback ends by itself.
LEGACY_SCRAPE_HISTORY_FLOW = "openstates_secondary_scrapes"

# A scraped state with no `openstates_scrape.timing` entry gets these, overlaid by `openstates_scrape.defaults`.
# Weekly, Sunday 02:00 UTC: where a scraped state with no `timing` entry runs (SYNC-172 gave each weekly state its own day).
DEFAULT_TIMING: dict[str, Any] = {"floor": "weekly", "day": "sunday", "start_utc": "02:00"}
_TIMING_FLOORS = ("nightly", "weekly")


class PipelineFailed(RuntimeError):
    """Raised by `run_state_pipeline` when any session failed or the archive failed, so APScheduler logs an error
    instead of "executed successfully". The run's status record has already been written by then."""

    def __init__(self, jurisdiction: str, results: list[dict[str, Any]], archived: bool | None):
        failed = [r.get("jurisdiction") or r.get("session") or jurisdiction for r in results if not r.get("success")]
        reason = []
        if failed:
            reason.append(f"{len(failed)} of {len(results)} scrape session(s) failed: {failed}")
        if archived is False:
            reason.append("the archive failed")
        super().__init__(f"{jurisdiction}: " + "; ".join(reason or ["failed"]))
        self.jurisdiction, self.results, self.archived = jurisdiction, results, archived


class PipelineBusy(RuntimeError):
    """SYNC-153: raised by `run_state_pipeline` when another run already holds the state's pipeline lock (a manual
    trigger, or a run still going). The scheduled job logs it as an error and its next start time tries again; nothing is
    dropped silently, because the run holding the lock archives its own scrape."""

    def __init__(self, jurisdiction: str):
        super().__init__(f"{jurisdiction}: a run for this state is already in progress (pipeline lock held)")
        self.jurisdiction = jurisdiction


def _wait_s(block: dict | None, jurisdiction: str | None = None) -> int:
    """A Fargate block's max wait for one state (`max_wait_seconds_by_jurisdiction` over `max_wait_seconds`), as
    cloud_scrape_trigger._fargate_config resolves it, defaulting to its 12 h."""
    from ddp_sync.pipelines.cloud_scrape_trigger import _DEFAULT_MAX_WAIT_S

    fargate = ((block or {}).get("cloud_path") or {}).get("fargate") or {}
    from ddp_sync.pipelines.cloud_scrape_trigger import state_max_wait_s

    own = state_max_wait_s(jurisdiction, _get_root(block)) if jurisdiction else None  # SYNC-157: the manifest
    return int(own or fargate.get("max_wait_seconds") or _DEFAULT_MAX_WAIT_S)


def pipeline_lock_ttl_s(
    jurisdiction: str, config: dict | None, archive_config: dict | None, sessions: list[str] | None = None
) -> int:
    """SYNC-153: the state's pipeline lock TTL, the worst case of a whole run: per session, the scrape's Fargate wait
    plus its RDS load timeout; then 1 + len(ARCHIVE_RETRY_DELAYS_S) archive attempts at the archive's Fargate wait;
    the retry delays; and 1 h. With today's limits: about 53.5 h for a one-session state, 65.5 h for MA (24 h scrape
    wait) and 67.5 h for the US (two sessions). Safe only because every lock is cleared when ddp-sync starts.
    OPEN-477: the scrape's wait is no longer a stop (only a stall stops it; the wait is when a "still running" alert
    goes out), so a run still logging could in theory outlive this TTL; that alert fires long before it does, and the
    scheduler's max_instances=1 still keeps the same state's job from overlapping itself."""
    from ddp_sync.pipelines.cloud_scrape_trigger import _DEFAULT_LOAD_TIMEOUT_S
    from ddp_sync.pipelines.openstates_archive import ARCHIVE_RETRY_DELAYS_S

    sessions = max(len(sessions if sessions is not None else state_timing(config, jurisdiction)["sessions"]), 1)
    fargate = ((config or {}).get("cloud_path") or {}).get("fargate") or {}
    load = int(fargate.get("load_timeout_seconds") or _DEFAULT_LOAD_TIMEOUT_S)
    attempts = 1 + len(ARCHIVE_RETRY_DELAYS_S)
    return (sessions * (_wait_s(config, jurisdiction) + load) + attempts * _wait_s(archive_config)
            + sum(ARCHIVE_RETRY_DELAYS_S) + 3600)


def enrolled_scrape_states(config: dict | None) -> list[str] | None:
    """Every state ddp-sync scrapes: the manifest's `scrape` rule (status not paused or probing), spelled the way the
    scrape side spells it (`usa` for the federal one). The ONE answer the scheduler, the manual trigger, the cadence
    review and the guard test use; sync_schedule.yaml has no list of its own. None when the manifest cannot be read
    (logged once by jurisdiction_enrollment); an empty list is a real answer."""
    return enrolled("scrape", None, _get_root(config))


def state_timing(config: dict | None, jurisdiction: str) -> dict[str, Any]:
    """WHEN one scraped state runs: built-in defaults, overlaid by `openstates_scrape.defaults`, overlaid by
    `openstates_scrape.timing.<state>`. Returns floor ("nightly"/"weekly"; a FLOOR that dynamic_cadence may raise and
    never lowers), day (used only while the effective tempo is weekly), hour and minute (UTC), and sessions (run in turn;
    empty means one run with no session argument, which scrapes every session the scraper marks active)."""
    cfg = config or {}
    merged = {**DEFAULT_TIMING, **(cfg.get("defaults") or {}), **((cfg.get("timing") or {}).get(jurisdiction) or {})}
    floor = str(merged.get("floor", "weekly")).strip().lower()
    if floor not in _TIMING_FLOORS:
        logger.warning("openstates_scrape: unrecognised timing floor, using weekly", jurisdiction=jurisdiction, floor=floor)
        floor = "weekly"
    hour, minute = map(int, str(merged["start_utc"]).split(":"))
    return {
        "floor": floor,
        "day": str(merged.get("day") or "sunday").strip().lower(),
        "hour": hour,
        "minute": minute,
        "sessions": [str(s) for s in (merged.get("sessions") or [])],
    }


# SYNC-223: a state at status `scraping` (onboarded, not live yet) is started by the SCHEDULER only once someone has given it an
# explicit `openstates_scrape.timing.<state>` entry. Without one, the weekly default would start its first full run (Alaska: a
# first walk of every bill) at Sunday 02:00 UTC with nobody having chosen the time. A live state keeps running on the default
# without an entry, exactly as before; a manual trigger is never affected (it is a person choosing to run it).
_STATES_THAT_NEED_A_TIMING_ENTRY = ("scraping",)


def scheduled_skip_reason(config: dict | None, jurisdiction: str) -> str | None:
    """A person's on-purpose hold on one state's SCHEDULED run (`openstates_scrape.timing.<state>.scheduled_skip`: a non-empty
    reason string, or true; false, 0, empty or absent = no hold; any other value still holds, and says so), else None. The key sits in the one per-state map that may exist (`timing`), the code names no
    state, and it never touches the manifest: the state stays enrolled everywhere (broker hourly check, polls, the "new data"
    signal, the website's coverage list), only the scheduler registers no `openstates_scrape_<state>` job for it. A manual
    trigger never reads it. Remove the key to release: the SYNC-232 reload re-registers the job within a minute."""
    entry = ((config or {}).get("timing") or {}).get(jurisdiction)
    flag = entry.get("scheduled_skip") if isinstance(entry, dict) else None
    if not flag:
        return None
    # fail closed: any other truthy value still holds the state (a safety hold must not lapse on a typo), but says so plainly
    why = (flag.strip() or "no reason given") if isinstance(flag, str) else (
        "no reason given" if flag is True else f"unsupported value {flag!r}, treated as a hold")
    return f"{jurisdiction}: scheduled run skipped on purpose (openstates_scrape.timing.{jurisdiction}.scheduled_skip): {why}"


def full_walk_hold_reason(config: dict | None, jurisdiction: str) -> str | None:
    """SYNC-294: a person's on-purpose hold on one state's PERIODIC full walk (`openstates_scrape.timing.<state>.full_walk_hold`: a
    non-empty reason string, or true; false, 0, empty or absent = no hold; any other value still holds), else None. Same shape
    and same place as `scheduled_skip` (the one per-state timing map; the code names no state; the manifest is untouched). The
    state keeps its ordinary incremental runs and stays enrolled; only the periodic walk is not started. A manual
    `full=true` run never reads it. Remove the key to release (the running service re-reads the file)."""
    entry = ((config or {}).get("timing") or {}).get(jurisdiction)
    flag = entry.get("full_walk_hold") if isinstance(entry, dict) else None
    if not flag:
        return None
    return (flag.strip() or "no reason given") if isinstance(flag, str) else (
        "no reason given" if flag is True else f"unsupported value {flag!r}, treated as a hold")


def full_walk_not_before_reason(config: dict | None, jurisdiction: str, now: datetime | None = None) -> str | None:
    """SYNC-294 follow-up (Ramon, 2026-12-24: "spread them around the month"): the earliest UTC date this state's periodic walk may
    start (`openstates_scrape.timing.<state>.full_walk_not_before: "YYYY-MM-DD"`, read as midnight UTC), else None. A date still in the future, or a
    value that is not a date, means "not yet" (fail closed). It is a floor, never a trigger: the walk still needs the state's own
    scheduled run, the interval and the walk-start slot, and once the date has passed the key does nothing (a stale date is
    harmless, and a state with no key is unaffected). Same shape and same place as `full_walk_hold`; the code names no state.
    Why a date: the walk-start slot alone cannot spread 14 walks over the month (a weekly state that loses the slot waits a whole
    week), so the first walks are placed by date in the per-state `timing` line, which is allowed config."""
    entry = ((config or {}).get("timing") or {}).get(jurisdiction)
    raw = entry.get("full_walk_not_before") if isinstance(entry, dict) else None
    if raw is None or raw == "":
        return None
    try:
        day = datetime.strptime(str(raw), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return f"{jurisdiction}: full_walk_not_before {str(raw)[:30]!r} is not a YYYY-MM-DD date, treated as not yet"
    if (now or datetime.now(timezone.utc)) < day:
        return f"{jurisdiction}: periodic full walk not before {day.date().isoformat()} (openstates_scrape.timing.{jurisdiction}.full_walk_not_before)"
    return None


def _full_walk_spacing_s(config: dict | None) -> int | None:
    """Seconds no two periodic walks may start within (`full_walk.min_hours_between_starts`, default 24); None on a bad value,
    which means no walk starts (fail closed, like `interval_days`)."""
    try:
        hours = float((((config or {}).get("full_walk")) or {}).get("min_hours_between_starts", 24))
    except (TypeError, ValueError):
        return None
    return int(hours * 3600) if hours > 0 else None


async def _periodic_full_walk_due(jurisdiction: str, config: dict | None) -> bool:
    """SYNC-294: should THIS scheduled run of a cloud-owned state be a full walk (`full=true`, no `start=` cutoff)?

    The walk rides the state's own scheduled run, so it starts at that state's own timing slot and adds no start time of its own
    (the quiet windows and nightly starts of `timing` already hold). Yes only when ALL hold, checked cheapest first:
      1. `full_walk.enabled` and the manifest's `scrape.full_walk` (`_full_walk_eligible`, the same gate as the Mac path);
      2. no `timing.<state>.full_walk_hold` (read inside `_full_walk_eligible`, so the Mac path honours it too);
      3. the last finished walk (Redis stamp) is at least `interval_days` old, or there is none;
      4. no LegBot session run holds a lock for this state (its own pipeline run is the caller's state lock);
      5. this state wins the one walk-start slot: no other walk started in the last `min_hours_between_starts` hours.
    That slot is the stagger: however many states are due on the same night, one starts and the others stay incremental and
    are due again at their next scheduled run (a week later for a weekly state), so a fleet that is all due on the first night
    spreads itself out, and so does any number of states added later. Every "no" is an ordinary incremental run, never a
    failed one; Redis that cannot answer is a "no"."""
    from ddp_sync.pipelines.scraper_triggered_legbot import legbot_session_run_in_flight
    from ddp_sync.services.redis_store import get_redis_store

    eligible, interval_days = _full_walk_eligible(jurisdiction, config)
    if not eligible:
        return False
    spacing_s = _full_walk_spacing_s(config)
    if spacing_s is None:
        logger.warning("openstates_scrape: full_walk.min_hours_between_starts is not a positive number, "
                       "not forcing a full walk", jurisdiction=jurisdiction)
        return False
    store = get_redis_store()
    if not store.is_available:
        logger.warning("openstates_scrape: no Redis, not forcing a full walk", jurisdiction=jurisdiction)
        return False
    last = await store.get_full_walk_done(jurisdiction)
    if last:
        try:
            done = datetime.fromisoformat(last)
            if done.tzinfo is None:
                done = done.replace(tzinfo=timezone.utc)
            if (datetime.now(timezone.utc) - done).total_seconds() < interval_days * 86400:
                return False
        except ValueError:
            logger.warning("openstates_scrape: unreadable full walk stamp, treating the state as never walked",
                           jurisdiction=jurisdiction, stamp=last[:40])
    if await legbot_session_run_in_flight(jurisdiction):
        logger.info("openstates_scrape: periodic full walk due but a LegBot session run is in flight, "
                    "staying incremental", jurisdiction=jurisdiction)
        return False
    if not await store.claim_full_walk_slot(jurisdiction, spacing_s):
        logger.info("openstates_scrape: periodic full walk due but another walk started in the last "
                    f"{spacing_s // 3600} h, staying incremental until the next scheduled run", jurisdiction=jurisdiction)
        return False
    logger.info("openstates_scrape: periodic full walk starting (SYNC-294)", jurisdiction=jurisdiction,
                interval_days=interval_days, last_full_walk=last or "never")
    return True


def scheduled_start_refusal(config: dict | None, jurisdiction: str) -> str | None:
    """Why the scheduler must not register this state's job yet, in plain words, else None. First, an on-purpose
    `scheduled_skip` (any status; `scheduled_skip_reason`). Then only a manifest status of
    `scraping` with no (or an empty) `timing` entry is held back. A manifest that cannot be read, an unknown state, and every other
    status (live, validating, archived, probing, paused) are not judged here: SYNC-152's enrollment already decides who is
    scraped at all, and this must never remove a state that runs today."""
    if skip := scheduled_skip_reason(config, jurisdiction):
        return skip
    status = enrollment.manifest_value(jurisdiction, ("status",), _get_root(config), optional=True)
    if status not in _STATES_THAT_NEED_A_TIMING_ENTRY:
        return None
    entry = ((config or {}).get("timing") or {}).get(jurisdiction)
    if isinstance(entry, dict) and entry:
        return None
    return (
        f"{jurisdiction} is at status '{status}' with no openstates_scrape.timing entry, so the scheduler does not start it: "
        f"its first run needs an explicit approval (add a timing entry in sync_schedule.yaml when its first run is approved, "
        f"or trigger it by hand; SYNC-223)."
    )


async def _record_periodic_full_walk(jurisdiction: str) -> None:
    """SYNC-294: stamp a finished periodic full walk of a cloud-owned state (Redis; the Mac path's `.fullwalk` file stays its own)."""
    from ddp_sync.services.redis_store import get_redis_store

    if not await get_redis_store().set_full_walk_done(jurisdiction, datetime.now(timezone.utc).isoformat()):
        logger.warning("openstates_scrape: periodic full walk finished but its stamp could not be written; the state "
                       "stays due", jurisdiction=jurisdiction)


async def _logged(step: str, jurisdiction: str, coro) -> None:
    """Await one bookkeeping step (history, broker signal, status) and log any exception instead of raising: a Redis or
    broker hiccup must never stop a successful scrape from being archived, nor hide the run's real outcome."""
    try:
        await coro
    except Exception as e:  # noqa: BLE001 -- bookkeeping never changes the pipeline's outcome
        logger.error("openstates_pipeline: bookkeeping step failed", step=step, jurisdiction=jurisdiction, error=str(e))


async def _record_scrape_history(jurisdiction: str, results: list[dict[str, Any]], config: dict | None) -> None:
    """One history record per session run, under `openstates_scrape:<state>` for every state: the same record (success,
    WAF classification, filing counts) and the same two checks (sustained WAF blocking, quiet jurisdiction) the
    secondary batch used to run for its states only."""
    await _check_sustained_blocking(SCRAPE_HISTORY_FLOW, [jurisdiction] * len(results), results, config)


async def run_state_pipeline(
    jurisdiction: str,
    config: dict | None,
    archive_config: dict | None = None,
    *,
    skip_people_check: bool = False,
    people_checked: bool = False,
    lock_token: str | None = None,
    sessions: list[str] | None = None,
    full: bool = False,
    prior_results: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Scrape one state, then archive it (which fires LegBot, search refresh and embedding). The ONE path for the
    scheduler's `openstates_scrape_<state>` job and the manual trigger.

    1. every session in `timing.<state>.sessions` in turn (the US: both chambers), each in its own try, so one
       session's crash does not skip the next; no sessions means one run with no session argument;
    2. the run history for every session (`_record_scrape_history`);
    3. once at least one session succeeded: the broker signals (SYNC-128, BROKER-537), the unmatched-voter check
       (OPEN-855) and ONE archive, after all sessions;
    4. raises `PipelineFailed` when any session failed or the archive failed. A one-chamber US run still archives
       what it got (that data is real), but is reported as failed.

    The status record `openstates_scrape_<state>` is written once, in `finally`, after the archive outcome is known.
    History, broker signal and status are bookkeeping: a failure in any of them is logged and changes nothing.
    `skip_people_check` / `people_checked` are the manual trigger's SYNC-147 override and "already read" flags.
    SYNC-181: `sessions` (a manual run's own list, same form as `timing.<state>.sessions`) replaces the scheduled ones;
    `full` makes each collection full (no `start=`) and keeps the state's lock renewed for the whole run.
    SYNC-210: `prior_results` are the results of sessions already collected and loaded by a scrape ddp-sync resumed after a
    restart; they count as this run's first results, and an empty `sessions` then means "no session left", not "one run
    with no session argument", so only the tail (signals, unmatched-voter check, ONE archive) runs.

    SYNC-153: the whole run holds the state's pipeline lock (`redis_store.state_lock`); a run that finds it held raises
    `PipelineBusy` and does nothing else (no status record: the run holding the lock writes its own). A manual trigger
    took the lock before answering and passes its `lock_token`. The archive is `archive_with_retry` (retries, then an
    alert); a failed lock release is logged and never replaces the outcome.
    """
    from ddp_sync.pipelines import run_kill
    from ddp_sync.pipelines.cloud_scrape_trigger import FULL_COLLECTION
    from ddp_sync.services.redis_store import state_lock

    ttl = pipeline_lock_ttl_s(jurisdiction, config, archive_config, sessions)
    async with state_lock(jurisdiction, ttl, token=lock_token) as held:
        if not held:
            raise PipelineBusy(jurisdiction)
        # SYNC-181: a full re-import can outlive the computed TTL (the scrape's wait is an alert, not a stop: OPEN-477),
        # so its lock is renewed for as long as the run lasts and a nightly of the same state is refused throughout.
        keeper = asyncio.create_task(_keep_state_lock(jurisdiction, lock_token, ttl)) if full and lock_token else None
        full_token = FULL_COLLECTION.set(bool(full))
        run_kill.forget(jurisdiction)  # SYNC-274: a kill asked of an earlier run never ends this one
        # SYNC-274: the body runs as a task of its own so `ddp-sync kill` can end it (run_kill.kill_run cancels exactly this task);
        # a cancel that is not the kill's (a shutdown cancels this coroutine, and so the task) propagates as it always did.
        body = asyncio.create_task(_run_state_pipeline_locked(
            jurisdiction, config, archive_config, skip_people_check=skip_people_check,
            people_checked=people_checked, sessions=sessions, prior_results=prior_results,
            periodic_walk_allowed=not full and lock_token is None and sessions is None and not prior_results,
        ))
        run_kill.register(jurisdiction, body)
        try:
            return await body
        except asyncio.CancelledError:
            asked = run_kill.asked(jurisdiction)
            if asked is None or getattr(asyncio.current_task(), "cancelling", lambda: 0)():
                raise
            return {"success": False, "cancelled": True, "jurisdiction": jurisdiction, "cancelled_by": asked["by"],
                    "cancel_reason": asked["reason"]}
        finally:
            run_kill.unregister(jurisdiction, body)
            run_kill.forget(jurisdiction)
            FULL_COLLECTION.reset(full_token)
            if keeper is not None:  # stopped before state_lock releases the lock, so nothing renews it afterwards
                keeper.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await keeper


# SYNC-181: how often a full re-import renews its state lock (to the run's full TTL each time).
STATE_LOCK_RENEW_S = 600


async def _keep_state_lock(jurisdiction: str, token: str, ttl_s: int) -> None:
    """Renew the state's lock every STATE_LOCK_RENEW_S while a full re-import runs (cancelled when it ends). A lock no
    longer ours is logged and the renewal stops; a Redis that cannot answer is retried at the next tick
    (`extend_state_lock` catches its own errors and returns None: fail open, as acquiring does)."""
    from ddp_sync.services.redis_store import extend_state_lock

    while True:
        await asyncio.sleep(STATE_LOCK_RENEW_S)
        if await extend_state_lock(jurisdiction, token, ttl_s) is False:
            logger.error("openstates_pipeline: full re-import lost its state lock", jurisdiction=jurisdiction)
            return


async def _run_state_pipeline_locked(
    jurisdiction: str, config: dict | None, archive_config: dict | None, *, skip_people_check: bool, people_checked: bool,
    sessions: list[str] | None = None, prior_results: list[dict[str, Any]] | None = None,
    periodic_walk_allowed: bool = False,
) -> dict[str, Any]:
    """`run_state_pipeline`'s body, run while the state's lock is held. SYNC-294: `periodic_walk_allowed` is true only for a
    scheduled run (no manual lock token, no named sessions, not a manual full run, not a resumed one); for a cloud-owned
    state it asks `_periodic_full_walk_due` once, and a yes makes every session of this run a full collection."""
    from ddp_sync.pipelines import run_kill
    from ddp_sync.pipelines.cloud_scrape_trigger import FULL_COLLECTION, REMAINING_SESSIONS
    from ddp_sync.pipelines.openstates_archive import archive_with_retry
    from ddp_sync.services import run_pause

    openstates_root = _get_root(config)
    started = datetime.now(timezone.utc)
    t = time.monotonic()
    results: list[dict[str, Any]] = list(prior_results or [])
    archived: bool | None = None
    outcome = "failed"
    skip_token = _SKIP_PEOPLE_CHECK.set(bool(skip_people_check))
    checked_token = _PEOPLE_ALREADY_CHECKED.set(bool(people_checked))
    logger.info("openstates_pipeline: starting", jurisdiction=jurisdiction)
    walk = False
    walk_token = None
    try:
        if periodic_walk_allowed and _cloud_path_owns(jurisdiction, config):
            walk = await _periodic_full_walk_due(jurisdiction, config)
            if walk:
                walk_token = FULL_COLLECTION.set(True)
        # SYNC-181: a manual run may name its own sessions (same form as `timing.<state>.sessions`)
        run_sessions = (sessions if sessions is not None else state_timing(config, jurisdiction)["sessions"]) or (
            [] if prior_results else [None])  # SYNC-210: a resumed session already ran; none left is not "one more"
        for i, session in enumerate(run_sessions):
            await run_pause.gate(f"{jurisdiction} scrape")  # SYNC-274: a pause stops the next entry from starting
            session_arg = session_entry_arg(session)
            # SYNC-208: the in-flight record of this session's task also holds the sessions after it
            ahead = REMAINING_SESSIONS.set(tuple(s for s in run_sessions[i + 1:] if s))
            try:
                results.append(await _run_scrape(jurisdiction, session_arg, openstates_root, None, config))
            except Exception as e:  # noqa: BLE001 -- one session's crash must not skip the rest
                logger.error("openstates_pipeline: scrape raised", jurisdiction=jurisdiction, session=session, error=str(e))
                label = f"{jurisdiction} {session_arg}" if session_arg else jurisdiction
                results.append({"success": False, "error": str(e), "jurisdiction": label, "session": session})
            finally:
                REMAINING_SESSIONS.reset(ahead)
        await _logged("history", jurisdiction, _record_scrape_history(jurisdiction, results, config))
        if walk and results and all(r.get("success") for r in results):
            # stamped only when every session of the walk loaded, like the Mac path's `.fullwalk`: a failed walk leaves the
            # state due, and its next scheduled run (after the walk-start spacing) tries again
            await _logged("full_walk_stamp", jurisdiction, _record_periodic_full_walk(jurisdiction))
        if any(r.get("success") for r in results):
            await _logged("broker_signal", jurisdiction, _maybe_signal_broker_bill_events(jurisdiction, config))
            await _logged("broker_scorecard_signal", jurisdiction, _maybe_signal_broker_scorecard_refresh(jurisdiction, config))
            await _logged("unmatched_voter_alert", jurisdiction, maybe_alert_unmatched_voters(jurisdiction, config))  # OPEN-855
            archived = await archive_with_retry(jurisdiction, archive_config)
        if not all(r.get("success") for r in results) or archived is False:
            raise PipelineFailed(jurisdiction, results, archived)
        outcome = "completed"
        return {"success": True, "jurisdiction": jurisdiction, "results": results, "archived": archived,
                **({"periodic_full_walk": True} if walk else {})}
    except asyncio.CancelledError:  # SYNC-274: `ddp-sync kill` (or a shutdown): the record below says which
        outcome = "cancelled"
        raise
    finally:
        if walk_token is not None:
            FULL_COLLECTION.reset(walk_token)
        _PEOPLE_ALREADY_CHECKED.reset(checked_token)
        _SKIP_PEOPLE_CHECK.reset(skip_token)
        duration = round(time.monotonic() - t, 1)
        (logger.info if outcome == "completed" else logger.error)(
            "openstates_pipeline: done", jurisdiction=jurisdiction, status=outcome, archived=archived,
            sessions=len(results), failed=sum(1 for r in results if not r.get("success")), duration_seconds=duration,
        )
        flow = f"openstates_scrape_{jurisdiction}"
        killed = run_kill.asked(jurisdiction) if outcome == "cancelled" else None  # SYNC-274: who, when and why, when it was a kill
        await _logged("status", jurisdiction, _write_flow_status(flow, {
            "flow": flow,
            "started_at": started.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "status": outcome,
            "results": results,
            "archived": archived,
            "duration_seconds": duration,
            **({"periodic_full_walk": True} if walk else {}),
            **({"cancelled_by": killed["by"], "cancel_reason": killed["reason"], "cancelled_at": killed["at"]} if killed else {}),
        }))


async def _maybe_signal_broker_scorecard_refresh_after_people(config: dict | None, states: list[str] | None = None) -> None:
    """BROKER-541: after a successful weekly people refresh, tell ddp-broker-py once for each state it imported, so a
    roster change (a resignation, a new member) reaches that state's scorecards now, not at its next scrape (up to a
    week out of session; Ramon, 2026-11-18: "make the weekly job refresh too"). The broker route reads the state's
    roster on every call (`fetch_jurisdiction_after_scrape`).

    The states are the manifest's `enrollment.people_refresh`, the same field run-people-refresh.sh imports. Same switch
    as the after-scrape signal (`openstates_scrape.broker_scorecard_signal.enabled`, default off) and the same sending
    rules (`_send_broker_signal`), under its own debounce name: a scrape signal sent minutes before the import finished
    must not swallow this one. The local script path calls it when the script exited 0, or (SYNC-302) after an exit 1 with
    the states that worked, read from the script's one `PEOPLE_REFRESH_FAILED_STATES:` stdout line. OPEN-882: the
    Fargate task names each state's result, so `people_refresh_task.finish` passes `states`, the ones that worked, and
    only those are signalled (even when others failed). One state's failure never stops the others; nothing here raises or changes the job's result.
    """
    try:
        block = (config or {}).get("broker_scorecard_signal") or {}
        if not block.get("enabled", False):
            return
        from ddp_sync.pipelines.openstates_archive import _archive_jurisdiction_code
        from ddp_sync.services import broker_client

        codes = states if states is not None else enrollment.manifest_codes("people_refresh", _get_root(config)) or []
        for jurisdiction in codes:
            code = jurisdiction
            try:
                code = _archive_jurisdiction_code(jurisdiction).lower()
                await _send_broker_signal(
                    "broker_scorecard_signal_people", code, broker_client.request_scorecard_refresh
                )
            except Exception as e:  # noqa: BLE001 -- one state's failure must not stop the others
                logger.warning("broker_scorecard_signal_people_failed", jurisdiction=code, error=str(e))
    except Exception as e:  # noqa: BLE001 -- must never affect the people refresh's own result
        logger.warning("broker_scorecard_signal_people_failed", error=str(e))


_PEOPLE_REFRESH_FAILED_PREFIX = "PEOPLE_REFRESH_FAILED_STATES: "


def _people_refresh_failed_states(stdout: bytes | None, manifest_codes: list[str]) -> list[str] | None:
    """SYNC-302: the states run-people-refresh.sh named as failed, from its one stdout line
    `PEOPLE_REFRESH_FAILED_STATES: <code>,<code>` (manifest codes, comma separated, no spaces; OPEN-1833).

    None when the answer cannot be trusted (no such line, more than one, an empty or malformed list, a code that is not
    in `manifest_codes`): the caller then signals nothing, as before this ticket.
    """
    lines = [ln.rstrip("\r") for ln in (stdout or b"").decode(errors="replace").split("\n")
             if ln.startswith(_PEOPLE_REFRESH_FAILED_PREFIX)]
    if len(lines) != 1:
        return None
    codes = lines[0][len(_PEOPLE_REFRESH_FAILED_PREFIX):].split(",")
    if any(c not in manifest_codes for c in codes):
        return None
    return list(dict.fromkeys(codes))


async def run_people_refresh_job(config: dict | None = None) -> dict[str, Any]:
    """Pull the people repo and run os-people to-database for all states.

    OPEN-882: with `people_refresh.on_fargate` true this launches the refresh as a Fargate task instead (default false: the
    local script below, the one-release rollback); see `people_refresh_task`."""
    if ((config or {}).get("people_refresh") or {}).get("on_fargate", False):
        from ddp_sync.pipelines.people_refresh_task import run_on_fargate

        return await run_on_fargate(config)
    openstates_root = _get_root(config)
    script = os.path.join(openstates_root, "run-people-refresh.sh")
    start_time = datetime.now(timezone.utc)

    logger.info("openstates_people_refresh: starting")
    t = time.monotonic()

    # OPEN-285: os-people (via Django/openstates-core, same as os-update) reads a plain
    # DATABASE_URL env var, defaulting to localhost when unset -- but this container's own
    # environment only carries RDS_HOST/RDS_PORT/RDS_DBNAME/RDS_CREDENTIALS_SECRET_ARN, the
    # same quartet _run_load()/openstates_archive.py already resolve from live rather than a
    # cached value (OPEN-260: RDS's managed-secret rotation goes stale under a cached DATABASE_URL
    # regardless of how recently this process started). Matching that same established pattern
    # here rather than inventing a second way to reach RDS for this one caller.
    rds_url, rds_error = resolve_rds_database_url()
    if rds_error:
        duration = round(time.monotonic() - t, 1)
        error = f"cannot resolve an RDS target: {rds_error}"
        logger.error("openstates_people_refresh: refused", error=error)
        await _write_flow_status("openstates_people_refresh", {
            "flow": "openstates_people_refresh",
            "started_at": start_time.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "status": "failed",
            "error": error,
            "duration_seconds": duration,
        })
        return {"success": False, "error": error, "duration_seconds": duration}

    try:
        # This call site already passed start_new_session=True, which _run_with_group_kill's own
        # docstring explains is not sufficient on its own — it makes the child a process-group
        # leader but nothing then targets that group, so a timeout still orphaned the real work
        # (git pull, os-people to-database across every state). Routed through the helper so the
        # group actually gets killed.
        # OPEN-285 (round 2): run-people-refresh.sh sources activate.sh, which unconditionally
        # does `export DATABASE_URL="${DATABASE_URL_OVERRIDE:-postgresql://...localhost:5433...}"`
        # (OPEN-159's own safety gate, deliberately keyed on the differently-named
        # DATABASE_URL_OVERRIDE so no unrelated service's pre-set DATABASE_URL silently becomes
        # the import target). That gate clobbered the plain DATABASE_URL set below right back to
        # the local-dev default -- confirmed live, all 9 states failed identically even with the
        # resolved RDS URL injected. DATABASE_URL_OVERRIDE is the variable activate.sh actually
        # honors; setting DATABASE_URL too costs nothing and documents intent for a reader who
        # hasn't memorized activate.sh's own precedence.
        returncode, stdout_bytes, stderr_bytes, timed_out, _stalled = await asyncio.to_thread(
            _run_with_group_kill,
            ["/bin/bash", script],
            {**os.environ, "DATABASE_URL": rds_url, "DATABASE_URL_OVERRIDE": rds_url},
            3600,
        )
        duration = round(time.monotonic() - t, 1)

        if timed_out:
            logger.error("openstates_people_refresh: timeout", duration_seconds=duration)
            await _write_flow_status("openstates_people_refresh", {
                "flow": "openstates_people_refresh",
                "started_at": start_time.isoformat(),
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "status": "failed",
                "error": "timeout",
                "duration_seconds": duration,
            })
            await asyncio.to_thread(_alert_scrape_failure, "people refresh", "timed out after 3600s", duration)
            return {"success": False, "error": "timeout", "duration_seconds": duration}

        if returncode != 0:
            stderr_tail = (stderr_bytes or b"").decode(errors="replace")[-500:]
            logger.error(
                "openstates_people_refresh: failed",
                returncode=returncode,
                stderr_tail=stderr_tail,
                duration_seconds=duration,
            )
            await _write_flow_status("openstates_people_refresh", {
                "flow": "openstates_people_refresh",
                "started_at": start_time.isoformat(),
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "status": "failed",
                "error": f"exit_code_{returncode}",
                "duration_seconds": duration,
            })
            await asyncio.to_thread(_alert_scrape_failure, "people refresh", f"exited {returncode}: {stderr_tail[-200:]}", duration)
            # SYNC-302: the script continues past a failed state and names the failed ones on one stdout line; the
            # states that worked still get their scorecard signal. No usable line = nothing signalled (as before).
            # Only exit 1 carries the line's meaning (any other code is an unexpected failure: nothing is signalled).
            manifest_codes = enrollment.manifest_codes("people_refresh", _get_root(config)) or []
            failed_states = _people_refresh_failed_states(stdout_bytes, manifest_codes) if returncode == 1 else None
            if failed_states is not None:
                await _maybe_signal_broker_scorecard_refresh_after_people(
                    config, states=[c for c in manifest_codes if c not in failed_states]
                )
            return {"success": False, "error": f"exit_code_{returncode}", "duration_seconds": duration}

        logger.info("openstates_people_refresh: done", duration_seconds=duration)
        await _write_flow_status("openstates_people_refresh", {
            "flow": "openstates_people_refresh",
            "started_at": start_time.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "status": "completed",
            "duration_seconds": duration,
        })
        await _maybe_signal_broker_scorecard_refresh_after_people(config)
        return {"success": True, "duration_seconds": duration}

    # No `except subprocess.TimeoutExpired` here any more: _run_with_group_kill swallows it and
    # returns timed_out=True, handled inside the try above.
    except Exception as e:
        duration = round(time.monotonic() - t, 1)
        logger.error("openstates_people_refresh: error", error=str(e), duration_seconds=duration)
        # Deliberately NOT alerting here — see the matching note in run_patch_refresh_job.
        return {"success": False, "error": str(e), "duration_seconds": duration}


_PEOPLE_PULL_TIMEOUT_SECONDS = 300


def _people_head(people_dir: str) -> dict[str, str]:
    """Best-effort `git log -1` of the checkout: {"sha": ..., "date": ...} (empty on failure)."""
    try:
        out = subprocess.run(
            ["git", "-C", people_dir, "log", "-1", "--format=%H %cI"],
            capture_output=True, text=True, timeout=30,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        ).stdout.split()
        return {"sha": out[0], "date": out[1]} if len(out) == 2 else {}
    except Exception:
        return {}


def _people_branch(people_dir: str) -> str:
    try:
        return subprocess.run(
            ["git", "-C", people_dir, "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=30,
        ).stdout.strip()
    except Exception:
        return ""


async def run_people_pull_job(config: dict | None = None) -> dict[str, Any]:
    """SYNC-102: fast-forward the people checkout (`git pull --ff-only`), nothing else.

    Unlike run_people_refresh_job this does not import anything into a database; it only keeps
    the on-disk checkout current for readers of that folder (e.g. the broker's roster sync).
    Never rebases, forces, resets, checks out or merges: a checkout that cannot fast-forward
    fails loudly instead of being rewritten. Every failure path writes a `failed` flow status
    and alerts.
    """
    people_dir = os.path.join(_get_root(config), "people")
    start_time = datetime.now(timezone.utc)
    t = time.monotonic()
    logger.info("openstates_people_pull: starting", path=people_dir)

    async def _finish(status: str, error: str | None = None, **extra: Any) -> dict[str, Any]:
        duration = round(time.monotonic() - t, 1)
        record: dict[str, Any] = {
            "flow": "openstates_people_pull",
            "started_at": start_time.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "error": error,
            "duration_seconds": duration,
            "path": people_dir,
            **extra,
        }
        await _write_flow_status("openstates_people_pull", record)
        if status == "failed":
            logger.error("openstates_people_pull: failed", error=error, duration_seconds=duration)
            await asyncio.to_thread(_alert_scrape_failure, "people pull", error or "unknown error", duration)
        return {"success": status in ("completed", "skipped"), "error": error, "duration_seconds": duration, **extra}

    try:
        before = await asyncio.to_thread(_people_head, people_dir)
        # SYNC-234: a checkout pinned to a commit on purpose (detached HEAD) can never fast-forward, and `git pull` there
        # fails with "You are not currently on a branch". That is the operator's choice, not a failed scrape: skip it,
        # say why, and do not alert. (rev-parse --abbrev-ref prints HEAD when detached.)
        if await asyncio.to_thread(_people_branch, people_dir) == "HEAD":
            sha = before.get("sha", "unknown")
            logger.warning("openstates_people_pull: skipped, checkout is on a detached HEAD", head_sha=sha)
            return await _finish(
                "skipped",
                skipped=True,
                reason=(
                    f"the people checkout is on a detached HEAD at {sha[:8]} (pinned to a commit), so it cannot "
                    "fast-forward; not pulled. Check the branch out again (for example origin/main) to resume"
                ),
                head_sha_before=before.get("sha"),
                head_commit_date_before=before.get("date"),
            )
        returncode, stdout_bytes, stderr_bytes, timed_out, _stalled = await asyncio.to_thread(
            _run_with_group_kill,
            ["git", "-C", people_dir, "pull", "--ff-only"],
            {**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            _PEOPLE_PULL_TIMEOUT_SECONDS,
        )
        if timed_out:
            return await _finish("failed", f"timed out after {_PEOPLE_PULL_TIMEOUT_SECONDS}s")
        if returncode != 0:
            tail = (stderr_bytes or b"").decode(errors="replace")[-300:].strip()
            return await _finish("failed", f"exit_code_{returncode}: {tail}")
        after = await asyncio.to_thread(_people_head, people_dir)
        lines = (stdout_bytes or b"").decode(errors="replace").strip().splitlines()
        branch = await asyncio.to_thread(_people_branch, people_dir)
        logger.info("openstates_people_pull: done", head_after=after.get("sha"))
        return await _finish(
            "completed",
            branch=branch,
            summary=lines[-1] if lines else "",
            head_sha_before=before.get("sha"),
            head_commit_date_before=before.get("date"),
            head_sha_after=after.get("sha"),
            head_commit_date_after=after.get("date"),
        )
    except Exception as e:  # git missing, folder missing, Redis down, ...
        return await _finish("failed", f"{type(e).__name__}: {e}")
