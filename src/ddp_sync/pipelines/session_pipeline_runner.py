"""Session-targeted batch runner -- ddp-infra's PLAN-bill-document-provenance.md,
"Step 1, scoped version" (approved 2026-08-01 after 3 rounds of /pm-review).

Not the full 100k-bill backlog job "Processing pipeline shape" describes
elsewhere in that plan -- that job still needs real concurrency control and
weeks of runtime for the full historical corpus, neither of which this
module takes on. This is a much smaller, immediately buildable gap: there
was no way to point this pipeline at "every bill in session X" and have it
fill in whatever's missing -- every one of the 8 BillArtifact types plus
Organization Position Research was a single-bill, single-type manual call.
Motivated directly by trying to do exactly that against FL's real 2026F
session (2026-08-01) and finding the answer was no.

Bounded-concurrency, not sequential -- changed 2026-08-18 after a real live
run confirmed the pipeline processed every bill strictly one at a time,
regardless of real spare capacity. ddp-agents' AGENTS-33/34 shipped a
demand-based, memory-gated MLX-LM/MLX-VLM instance pool specifically to let
CAMS scale up under genuine concurrent load -- but a caller that only ever
has one request in flight can never trigger that pool's scale-up at all, no
matter how much memory is free. `run_legbot_pipeline` runs up to
`SESSION_PIPELINE_CONCURRENCY` (default 1 as of AGENTS-37 -- see
`SyncSettings.session_pipeline_concurrency`'s own docstring for why the
default dropped from this feature's original 4 -- env-configurable higher
once real concurrent MLX-LM throughput is validated) bills' own
`_process_bill` calls at once (`asyncio.Semaphore`-bounded, not unbounded
`asyncio.gather` -- see that setting's own docstring for why an actual cap
still matters even with the pool's own backpressure). Fills only absent
rows -- no freshness/version-currency check against the *upstream* source
this batch's own bill list was itself resolved from (OPEN-193/Fargate,
once that's live). OPEN-275 (services/replica_freshness.py) adds a distinct,
narrower check: whether the Mac's local Postgres replica has caught up to
RDS for the ONE bill about to dispatch, gated behind
`replica_freshness_check_enabled` (default off until that infrastructure
exists).

Called through scraper_triggered_legbot.py (the archive-completion hook and
``POST /trigger/bill-artifact-generation``, api/routes/triggers.py). The weekly ``session_pipeline_batch`` scheduled job that used to call it
directly was removed (SYNC-135).

SYNC-31: ``include_concept_statements`` folds ``ConceptStatementSet``
generation (previously the standalone, since-retired ``concept_statement_
dispatch.py`` weekly job -- see SYNC-32) into this same per-bill batch,
reusing its candidate enumeration and ``ensure_bill_exists()`` call. Kept as
its own boolean option, the same shape as ``include_org_research``, rather
than folded into ``artifact_types``/``ALL_ARTIFACT_TYPES`` -- a
``ConceptStatementSet`` row has no ``BillVersion`` at all and a coarser,
published-only dedup rule (no "failed" status exists for it), neither of
which the generic per-artifact-type coverage loop below (keyed on
``get_bill_artifacts``, which never returns this type) could express
correctly.
"""

from __future__ import annotations

import asyncio
import collections
import contextlib
import resource
import sys
import time
import uuid

import structlog

from ddp_sync.config import get_settings
from ddp_sync.pipelines.bill_artifact_generation import (
    generate_and_store_bill_artifact,
    generate_and_store_bill_changelog,
    is_model_decline,
    regenerate_complete_changelogs,
)
from ddp_sync.pipelines.bulk_candidates import build_bulk_candidates, bulk_kinds_for
from ddp_sync.pipelines.bill_organization_position_research import (
    generate_and_store_bill_organization_positions,
)
from ddp_sync.pipelines.concept_statement_dispatch import (
    dispatch_and_store_concept_statements,
)
from ddp_sync.pipelines.policy_statement_dispatch import dispatch_and_store_policy_statements
from ddp_sync.services import activity, run_pause
from ddp_sync.services.jev_client import JevError
from ddp_sync.services.legbot_client import EmptyBillTextError, LegBotDispatchError, legbot_requester
from ddp_sync.slack_alerts import post_alert
from ddp_sync.services.broker_client import (
    BrokerClientError,
    artifact_counts_as_present,
    ensure_bill_exists,
    get_bill_artifact_coverage_all_versions,
    get_bill_artifacts,
    get_bill_organization_positions_status,
    get_concept_statement_statuses,
    list_polled_bill_ids,
)
from ddp_sync.services.jurisdiction_enrollment import default_root, enrolled
from ddp_sync.services.local_openstates_client import (
    TextSourceUnreachable,
    bill_text_is_readable,
    get_archived_bill_text,
    get_bill_light_read,
    get_current_version_identity,
    list_current_session_bill_candidates,
)
from ddp_sync.services.replica_freshness import check_bill_version_freshness


def _legbot_allowed_codes(settings) -> set[str]:
    """The jurisdictions LegBot may be sent bills for from the replica: each state's `enrollment.legbot_replica` in the
    shared list (ddp-open-states jurisdictions.yaml), the ONE switch a human flips (SYNC-142). SYNC-157 removed the old
    per-host env list and its fallback: when the shared list cannot be read, nothing is dispatched and an alert says so
    (once per process). An EMPTY answer is a real answer and also dispatches nothing."""
    listed = enrolled("legbot_replica", None, default_root())
    if listed is None:
        _alert_legbot_list_unreadable()
        return set()
    return {str(c).upper() for c in listed}


_legbot_list_alerted = False


def _alert_legbot_list_unreadable() -> None:
    global _legbot_list_alerted
    if _legbot_list_alerted:
        return
    _legbot_list_alerted = True
    logger.error("legbot_replica_list_unreadable_dispatching_nothing", root=default_root())
    try:
        from ddp_sync.slack_alerts import post_alert

        post_alert(
            ":warning: ddp-sync (SYNC-157): the jurisdiction manifest cannot say which states LegBot may read from the "
            f"replica (`enrollment.legbot_replica`, under {default_root()}), so no bill is being sent to LegBot. "
            "Pull or fix the ddp-open-states checkout on this host.",
            source="legbot_replica_gate",
            dedupe_key="legbot_replica_gate:unreadable",
        )
    except Exception as exc:  # noqa: BLE001 - the refusal stands even if the alert fails
        logger.warning("legbot_replica_alert_failed", error=str(exc))


logger = structlog.get_logger()

# SYNC-72: process-wide, not per-call -- see get_legbot_line()'s own docstring for why a gate created fresh inside
# run_legbot_pipeline on every call can't bound anything once two calls are in flight at the same time (e.g. two
# jurisdictions' runs overlapping). SYNC-185: a fair, prioritised line, no longer a first-come asyncio.Semaphore.
_legbot_line: LegBotLine | None = None
_check_line: LegBotLine | None = None  # SYNC-209: the small line for the light phase of a bill

# SYNC-79: a plain module-level int, incremented/decremented around the
# line's own acquire/release in _process_bill_bounded below -- not an
# asyncio.Lock-guarded counter, because every mutation here happens with no
# `await` between the check and the update, so nothing can interleave on
# asyncio's single-threaded event loop. Exists to answer, from real logs, a
# question the line alone can't: whether 2 bills' worth of work were ever
# ACTUALLY in flight at once.
_session_pipeline_active_holders = 0

PRIORITY_POLLED = 0  # SYNC-185: a bill that has a voter poll (the broker's has_poll rule)
PRIORITY_OTHER = 1


class LegBotLine:
    """SYNC-185: the Mac's LegBot slots, handed out bill by bill, fairly across runs.

    Same capacity as the semaphore it replaces (session_pipeline_concurrency). When a slot frees it goes to the
    next waiting bill of the highest priority (a polled bill before any other), and within a priority to the RUN
    served longest ago (a run never served yet first; ties in arrival order), each run's bills in their own order.
    A slot taken at once because nobody was waiting counts as that run's turn too. So a run that
    arrives behind a 2,600-bill run starts its first bill when the next slot frees, not after the other run's last
    bill (Ramon, 2026-11-22: US 119 waited ~20 h behind Louisiana).

    A staff single-bill run (run_single_bill_full) never comes here: it already goes first, unchanged.
    No awaits between a check and its update, so asyncio's single thread needs no lock.
    """

    def __init__(self, slots: int):
        self._slots = slots
        self._free = slots
        # priority -> {run_id: waiting futures in that run's order}; dict order (arrival) breaks ties between runs
        self._waiting: dict[int, dict[str, collections.deque]] = {PRIORITY_POLLED: {}, PRIORITY_OTHER: {}}
        self._tick = 0
        self._last_served: dict[str, int] = {}  # run_id -> when it last got a slot; dropped once it has none waiting
        run_pause.register_line(self)  # SYNC-212: a pause is read here (acquire, release) and counted in `pause_state()`

    def _served(self, run_id: str) -> None:
        self._tick += 1
        self._last_served[run_id] = self._tick

    def waiting(self) -> int:
        return sum(len(q) for runs in self._waiting.values() for q in runs.values())

    def waiting_for(self, run_id: str) -> int:
        return sum(len(runs[run_id]) for runs in self._waiting.values() if run_id in runs)

    def held(self) -> int:
        """SYNC-212: places in use right now (a pause is safe when every line holds none)."""
        return self._slots - self._free

    async def acquire(self, run_id: str, priority: int = PRIORITY_OTHER) -> None:
        # SYNC-212: while paused nobody is granted at once, even with a place free: the bill queues, and `grant_waiting` (a
        # release, or the resume) hands the place out in the usual order. SYNC-272: a bill of a held run queues too, and a
        # queue of held runs' bills alone does not stop another run's bill from taking a free place.
        if (self._free > 0 and not self._grantable_waiting() and not run_pause.is_paused()
                and not run_pause.is_run_held(run_id)):
            self._free -= 1
            self._served(run_id)
            return
        fut = asyncio.get_running_loop().create_future()
        self._waiting[priority].setdefault(run_id, collections.deque()).append(fut)
        try:
            await fut
        except asyncio.CancelledError:
            if fut.done() and not fut.cancelled():
                self.release()  # the slot was handed over just as this bill was cancelled: pass it on
            raise

    def _grantable_waiting(self) -> bool:
        """SYNC-272: is any waiting bill of a run that is not held? (A held run's bills wait without blocking the others.)"""
        return any(not run_pause.is_run_held(r) for runs in self._waiting.values() for r in runs)

    def release(self) -> None:
        self._free += 1
        self.grant_waiting()

    def grant_waiting(self) -> None:
        """Hand every free place to the next waiting bill. Nothing is handed out while paused (SYNC-212); `resume` calls this
        on every line, so the bills that waited go on in their normal order."""
        while self._free > 0 and not run_pause.is_paused():
            fut = self._next()
            if fut is None:
                break
            self._free -= 1
            fut.set_result(None)
        if not self.waiting():
            self._last_served.clear()  # nobody waiting: no turn to keep (and no entry left behind by a finished run)

    def _next(self):
        """The next waiting bill: highest priority first; within it the first bill of the run served longest ago. A
        cancelled waiter is skipped, and so is every bill of a held run (SYNC-272)."""
        for priority in (PRIORITY_POLLED, PRIORITY_OTHER):
            runs = self._waiting[priority]
            while True:
                eligible = [r for r in runs if not run_pause.is_run_held(r)]  # SYNC-272: a held run's bills stay queued, in order
                if not eligible:
                    break
                run_id = min(eligible, key=lambda r: self._last_served.get(r, 0))  # min keeps arrival order on ties
                queue = runs[run_id]
                fut = queue.popleft()
                if not queue:
                    del runs[run_id]
                if not fut.done():
                    if any(run_id in waiting for waiting in self._waiting.values()):
                        self._served(run_id)
                    else:
                        self._last_served.pop(run_id, None)  # its last bill: nothing left to be fair to
                    return fut
        return None

    def slot(self, run_id: str, priority: int = PRIORITY_OTHER):
        line = self

        class _Slot:
            async def __aenter__(self):
                await line.acquire(run_id, priority)

            async def __aexit__(self, *exc):
                line.release()
                return False

        return _Slot()


def get_legbot_line() -> LegBotLine:
    """The single, process-wide gate on how many _process_bill calls can be
    in flight across ALL run_legbot_pipeline invocations at once -- not just
    within one call.

    SYNC-72: before this, run_legbot_pipeline created a fresh
    asyncio.Semaphore(session_pipeline_concurrency) on every call, as a
    local variable -- never shared across calls. That correctly bounded any
    ONE call to session_pipeline_concurrency bills in flight, a clean 1:1
    match with CAMS's configured MLX worker count (2) when only one
    jurisdiction's run was active. But run_legbot_pipeline has callers that
    can overlap freely, so two jurisdictions' runs overlapping meant two
    separate semaphores, each independently admitting 2 bills, for a real
    total of 4 competing for CAMS's 2 actual workers.

    Confirmed live (US 119th Congress + MI running concurrently,
    2026-09-20): throughput collapsed from 136.7 bills/hr (US alone) to
    22.6 bills/hr combined, because CAMS's own KV-cache reuse depends on a
    bill's worker staying free until its own next follow-up call arrives.
    With more distinct bills in flight than there are workers, a bill's
    worker gets claimed by a competing bill first, forcing a full prefill
    every follow-up. SYNC-185 keeps that cap and only changes WHICH waiting
    bill gets a freed slot (see LegBotLine).

    Same lazy-singleton idiom as get_redis_store() (services/redis_store.py).
    Safe without a lock: no `await` between the check and the assignment.

    Deliberately does NOT gate run_single_bill_full or
    dispatch_and_record_bill_artifact: a staff member's single-bill request
    goes straight through, which is what puts it first (SYNC-185 confirmed
    and kept this).
    """
    global _legbot_line
    if _legbot_line is None:
        _legbot_line = LegBotLine(get_settings().session_pipeline_concurrency)
    return _legbot_line


def get_check_line() -> LegBotLine:
    """SYNC-209: the small line a bill stands in for its LIGHT phase (the coverage read, the freshness and version lookups, the
    status reads), a few at once (`session_pipeline_check_concurrency`, 4) so the broker and api-v3 are not hit by thousands of
    bills at the same time. The same class as the LegBot line, so polled bills still go first and runs still take turns; a
    separate instance, so a bill that is only checked (already covered, or any bill of a dry run) never waits for a LegBot
    slot. A bill takes a LegBot slot (`get_legbot_line`) only when it reaches model work, see `_BillSlot`. Do not add a third."""
    global _check_line
    if _check_line is None:
        _check_line = LegBotLine(max(1, get_settings().session_pipeline_check_concurrency))
    return _check_line


class _RunStopped(Exception):
    """SYNC-209: raised by `_BillSlot.hold` when the run stopped early (SYNC-196) while the bill waited for its LegBot slot."""


class _BillSlot:
    """SYNC-209: one bill's place in the two lines. `begin` takes a place in the check line; `hold` (called just before each real
    LegBot call, after the bill's own skip decisions) gives that place back and takes a LegBot slot, once, kept until `release`
    ends the bill. A bill that only needs checking, and every bill of a dry run, never calls `hold`. Before this the LegBot slot
    was taken before the coverage check, so a long run of skips held the line against short jobs (SYNC-185 reading, 11-29)."""

    def __init__(self, *, line: LegBotLine, check_line: LegBotLine, run_id: str, priority: int, label: str,
                 breaker: _RunBreaker):
        self._line, self._check_line = line, check_line
        self._run_id, self._priority, self._label, self._breaker = run_id, priority, label, breaker
        self._check_held = False
        self._model_held = False
        self._lock = asyncio.Lock()  # a bill's org-research task and its artifact loop can both reach `hold`

    async def begin(self) -> None:
        await self._check_line.acquire(self._run_id, self._priority)
        self._check_held = True

    async def hold(self) -> None:
        global _session_pipeline_active_holders
        async with self._lock:
            if self._model_held:
                return
            # The check place goes back first: a bill waiting for LegBot (possibly for hours behind another run) must not hold
            # a place the other bills' light reads need.
            if self._check_held:
                self._check_held = False
                self._check_line.release()
            await self._line.acquire(self._run_id, self._priority)
            # SYNC-79: the holder count and its log lines are for the LegBot slot, as before; the flag and the counter change
            # together (no await between them) so `release` gives back exactly what was taken.
            self._model_held = True
            _session_pipeline_active_holders += 1
            logger.info(
                "session_pipeline_semaphore_acquired",
                run_id=self._run_id,
                active_holders=_session_pipeline_active_holders,
                configured_concurrency=get_settings().session_pipeline_concurrency,
            )
            activity.bill_started(self._run_id, self._label)  # "in flight" now means: holding a LegBot slot
            if self._breaker.tripped:  # SYNC-196: the run stopped while this bill waited; its model work is not started
                self.release()
                raise _RunStopped()

    def release(self) -> None:
        global _session_pipeline_active_holders
        if self._model_held:
            self._model_held = False
            _session_pipeline_active_holders -= 1
            logger.info(
                "session_pipeline_semaphore_releasing",
                run_id=self._run_id,
                active_holders=_session_pipeline_active_holders,
                configured_concurrency=get_settings().session_pipeline_concurrency,
            )
            self._line.release()
        if self._check_held:
            self._check_held = False
            self._check_line.release()


# The recognized BillArtifact types this plan ships -- matches
# bill_artifact_generation.py's own _ARTIFACT_TYPE_TO_QUESTION_TYPE keys
# (8 types, including bill_topics -- SYNC-1) plus bill_changelog, which
# dispatches through a separate function (generate_and_store_bill_changelog)
# because it needs a prior version's text + diff, not a single bill_source.
# Renamed from ALL_8_ARTIFACT_TYPES (SYNC-38). The count had been wrong since
# bill_changelog joined -- there are nine members, not eight. The old comment
# here deferred the rename to SYNC-1's default-artifact-set flip; SYNC-1 closed
# 2026-08-15 without the rename happening, so the deferral had simply outlived
# the thing it was waiting on.
#
# The count is dropped rather than corrected to nine, so it cannot go stale the
# same way a third time.
#
# Nothing here auto-widens a caller's list to "every recognized type"; each
# caller names its own. The scrape-completion trigger's default
# (config.legbot_scrape_completion_trigger_artifact_types, SYNC-50) names all
# of them, bill_topics included; it applies only where that trigger is enabled,
# and a host's LEGBOT_SCRAPE_COMPLETION_TRIGGER_ARTIFACT_TYPES replaces it.
ALL_ARTIFACT_TYPES = frozenset({
    "bill_summary",
    "bill_pros_cons",
    "bill_vote_yes_frame",
    "bill_vote_no_frame",
    "bill_supporting_orgs",
    "bill_opposing_orgs",
    "bill_impact_analysis",
    "bill_topics",
    "bill_changelog",
})

# SYNC-38: the order these are dispatched in, which is a property of the
# pipeline rather than of however the caller wrote its request body.
#
# ALL_ARTIFACT_TYPES above stays a frozenset -- it exists to validate
# membership, and a set is the right shape for that. But a set has no order,
# so before this constant the dispatch order came from the caller's own
# artifact_types list, and therefore so did which bill's KV cache survived.
#
# The order encodes one rule: everything that can share a bill's prefilled
# cache goes before the one thing that cannot.
#
#   - The 8 standard types all render the same bill text and share its
#     prefix, so after the first call they are cache hits. Measured on VA
#     2026S1 (2026-08-27): 90-100% warm.
#   - concept_statements shares that prefix too, and is dispatched separately
#     (SYNC-31) rather than as an artifact_type -- see the dispatch below.
#   - bill_changelog cannot share it. It builds a two-input prompt (prior
#     version text + diff), so it always takes its own cache key. Running it
#     before concept_statements evicted the bill's cache and made concept
#     statements pay a full prefill: 3 warm out of 20 on that same run,
#     against 90-100% for everything else. It goes last, always.
ARTIFACT_DISPATCH_ORDER: tuple[str, ...] = (
    "bill_summary",
    "bill_pros_cons",
    "bill_vote_yes_frame",
    "bill_vote_no_frame",
    "bill_supporting_orgs",
    "bill_opposing_orgs",
    "bill_impact_analysis",
    "bill_topics",
    # last, and deliberately: its own cache key evicts the bill's.
    "bill_changelog",
)

# The one type above that cannot reuse a bill's prefilled cache. Named rather
# than written as a literal at the two places that care, so the reason lives
# in one place.
_OWN_CACHE_KEY_TYPES = frozenset({"bill_changelog"})

assert set(ARTIFACT_DISPATCH_ORDER) == ALL_ARTIFACT_TYPES, (
    "ARTIFACT_DISPATCH_ORDER and ALL_ARTIFACT_TYPES have drifted apart; a "
    "type recognised but never ordered would silently never dispatch"
)



def _peak_memory_mb() -> float:
    """Peak resident-set size for this process so far, in MB -- stdlib
    `resource` only, no new dependency for this basic metric. ru_maxrss'
    unit differs by platform: bytes on macOS/BSD, KB on Linux.
    """
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024


async def _run_org_research(
    *,
    bill_openstates_id: str,
    gov_id: str,
    jurisdiction_iso2: str,
    session_code: str,
    version: dict | None,
    dry_run: bool,
    run_id: str,
    broker_api_base: str | None,
    broker_api_token: str | None,
    force: bool = False,
    hold=None,
) -> dict:
    """One bill's organisation research, as a self-contained unit of work.

    Lifted out of _process_bill unchanged (SYNC-37) so it can run as a task
    alongside the artifact loop instead of blocking it. It returns the three
    result fields it used to assign directly and the caller merges them, so
    the per-bill result dict keeps exactly the shape every downstream reader
    already expects.

    It still catches its own dispatch failures, as it always did -- a bill
    whose organisation research fails keeps its artifacts. That mattered when
    this was inline and matters more now: an exception escaping into a task
    nobody handles becomes an unhandled-exception warning and a silently lost
    result.
    """
    out = {
        "org_research_dispatched": False,
        "org_research_skipped_reason": None,
        "org_research_duration_seconds": None,
        # SYNC-140: the bill version this research used (LegBot never sees a version, so this is the only record of
        # it); None when nothing was researched
        "org_research_version_date": None,
        "org_research_version_note": None,
    }
    if force:
        # SYNC-204: a staff request for one bill. The "already researched" gate is for big batches; it is not asked
        # (nor is the broker's status read), and the result says the override was used.
        out["org_research_forced"] = True
    else:
        try:
            org_status = await get_bill_organization_positions_status(
                bill_openstates_id=bill_openstates_id,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
            )
        except BrokerClientError as exc:
            out["org_research_skipped_reason"] = f"status_check_failed: {exc}"
            return out

        if org_status["has_rows"]:
            out["org_research_skipped_reason"] = "already_researched"
            return out
    if version is not None:
        out["org_research_version_date"] = version["version_date"]
        out["org_research_version_note"] = version["version_note"]
    if dry_run:
        out["org_research_dispatched"] = True
        return out
    if version is None:
        out["org_research_skipped_reason"] = "no_current_version_resolved"
        return out

    if hold is not None:
        await hold()  # SYNC-209: the LegBot slot is taken only now, after the skip decisions above
    org_started = time.monotonic()
    try:
        await generate_and_store_bill_organization_positions(
            bill_openstates_id=bill_openstates_id,
            jurisdiction=jurisdiction_iso2,
            session_code=session_code,
            version_date=version["version_date"],
            version_note=version["version_note"],
            gov_id=gov_id,
            bill_title=version["bill_title"],
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
        out["org_research_dispatched"] = True
    except Exception as exc:
        logger.warning(
            "session_pipeline_org_research_dispatch_failed",
            run_id=run_id, gov_id=gov_id, error=str(exc),
        )
        out["org_research_skipped_reason"] = f"dispatch_failed: {exc}"
    finally:
        out["org_research_duration_seconds"] = round(time.monotonic() - org_started, 3)
    return out


async def _process_bill(
    candidate: dict,
    **kwargs,
) -> dict:
    """One bill, with its organisation-research task guaranteed cleaned up.

    SYNC-37 gave _process_bill_inner a task that outlives individual awaits,
    and a task needs an owner: one that runs on the normal return, on an
    exception, and on the whole run being cancelled mid-bill (which has
    happened, twice, under memory pressure). Rather than wrap 130 lines of
    existing, unchanged bill processing in a try block -- or split it into a
    helper taking fifteen parameters purely to give `finally` a body -- the
    ownership lives here, and the inner function hands the task up through
    `org_holder` the moment it creates one.
    """
    org_holder: dict = {}
    # AGENTS-268: every LegBot task this bill creates (artifacts, org research, concept statements, policy statements)
    # tells CAMS which bill and which kind of run asked for it. Set here, in the one place both entry points pass through.
    requested_via = kwargs.pop("requested_via", None) or "session run"
    try:
        with legbot_requester(requested_via=requested_via, jurisdiction=(kwargs.get("jurisdiction_iso2") or "").upper(),
                              gov_id=candidate.get("gov_id"), run_id=kwargs.get("run_id")):
            return await _process_bill_inner(candidate, org_holder=org_holder, **kwargs)
    finally:
        org_task = org_holder.get("task")
        if org_task is not None:
            # Consume it unconditionally, not only while it is still
            # pending. /pm-review caught the difference: a task that has
            # already finished *with an exception* is `done()`, and skipping
            # it there leaves that exception unretrieved -- an asyncio
            # warning at collection time and a result quietly discarded,
            # which is the exact failure this cleanup exists to prevent.
            if not org_task.done():
                org_task.cancel()
            try:
                await org_task
            except asyncio.CancelledError:
                pass
            except Exception as exc:  # noqa: BLE001
                # Cannot displace whatever exception is already on its way
                # out: an `except` inside `finally` only suppresses what it
                # catches itself. So a bill that failed for its own reason
                # still reports that reason, and a failure belonging to the
                # org task is logged as its own event rather than
                # impersonating the bill's.
                logger.warning(
                    "session_pipeline_org_research_task_failed",
                    run_id=kwargs.get("run_id"),
                    gov_id=candidate.get("gov_id"),
                    error=str(exc),
                )


async def _changelog_fully_covered(
    *,
    jurisdiction: str,
    session_code: str,
    gov_id: str,
    broker_api_base: str | None,
    broker_api_token: str | None,
) -> bool:
    """SYNC-45: is every version that could hold a ``bill_changelog`` already
    holding one?

    ``get_bill_artifacts`` reports on a bill's *current latest* version only, so
    the per-bill gate below saw one ``bill_changelog`` row there and marked the
    type covered -- and ``generate_and_store_bill_changelog``'s own
    per-transition filter (SYNC-44 AC2) lives *inside* the function the gate had
    already decided not to call. Six FL 2026E bills are stuck in exactly that
    state: a changelog of the ``e1 -> er`` typesetting pass, and no changelog of
    the substantive ``Filed -> e1`` transition, permanently.

    A changelog belongs to the newer version of its pair, so the oldest
    classified version can never hold one and every later one can. That is
    answerable from BROKER-130's all-versions response alone -- no api-v3 read
    and no transition walk here, both of which the inner function already does.

    Why ``versions[1:]`` is the exact transition universe and not an
    approximation of it (/pm-review round 1 challenged this, correctly, because
    getting it wrong would make a partially-covered bill look done and the fix
    inert). Two contracts combine:

    * ``get_archived_version_transitions`` walks **api-v3's own array** and
      makes a transition for each version api-v3 already attached a diff to
      (its old side is the version that diff was taken against, SYNC-110, not
      always the entry before it; that does not change which versions are
      targets). It never classifies a stage itself. api-v3 orders that array
      unknown-stage entries first, then classifiable versions chronologically.
    * openstates-core gives an unknown-stage version
      ``diff_from_previous_version=None`` unconditionally -- it "never updates or
      reads a baseline at all" (``archive_bill_versions``). So no unclassified
      version can ever be a transition *target*.

    Together: a transition's target is always a classified version, and never the
    oldest classified one (its diff lineage has no predecessor, so it carries no
    diff either). ``versions[1:]`` over ddp-broker-py's stage-ordered classified
    list is therefore the same set, not a subset of it -- which is why
    ``unclassified_versions`` are excluded here even though the inner filter
    still consults them when deciding what NOT to rewrite. Those are different
    questions: "could this version need a changelog" versus "does this version
    already have one".

    One status subtlety, deliberately matching the inner filter rather than
    improving on it: coverage is judged by artifact *presence*, ignoring status.
    A ``failed`` changelog on a non-latest version therefore reads as covered and
    is never retried, even under ``retry_failed``. That gap is pre-existing in
    SYNC-44's own filter, and the two must agree -- a stricter rule here would
    dispatch a bill the inner filter then declines to act on, every run, forever.
    Fixing it means changing both together and belongs to SYNC-42's territory.

    Deliberately approximate in one direction, and only that one: a version with
    no archived diff cannot produce a changelog at all (SYNC-46), so a bill
    holding one of those never satisfies this check and is re-offered to the
    inner function on every run. That costs one api-v3 read and one broker read
    per run for such a bill, after which the inner filter returns
    ``not_applicable`` -- no model call, no write, no artifact regenerated,
    because SYNC-44's filter is what actually decides. (SYNC-273: the light
    phase now reaches the same answer from the api-v3 read it already made,
    so such a bill never takes a LegBot slot to hear it.) The alternative
    imprecision is the current bug, where a missing changelog is never generated
    at all. Cheap repeated reads beat permanently missing content.

    Returns True (treat as covered, do not dispatch) if the read cannot answer,
    so a broker problem degrades to today's behaviour rather than to
    re-dispatching every bill in a session.
    """
    try:
        coverage = await get_bill_artifact_coverage_all_versions(
            jurisdiction=jurisdiction,
            session_code=session_code,
            gov_id=gov_id,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
    except BrokerClientError as exc:
        # Includes the explicit raise for a ddp-broker-py predating BROKER-130,
        # which is the case that matters most: treating "cannot tell" as "not
        # covered" there would re-offer every bill in the session on every run.
        logger.warning(
            "all-versions changelog coverage read failed -- treating "
            "bill_changelog as covered for this bill",
            gov_id=gov_id,
            error=str(exc),
        )
        return True

    if coverage is None:
        # No Bill/BillVersion at all for this identity. Nothing to be covered
        # for; leave the decision to the existing single-version gate.
        return True

    versions = coverage.get("versions") or []
    if len(versions) < 2:
        # Fewer than two classified versions means no transition exists, so
        # there is nothing a changelog could describe.
        return True

    # `versions` is oldest-first by ddp-broker-py's stage-aware ordering. Skip
    # the oldest: it has no predecessor, so it can never carry a changelog.
    # SYNC-115: a rejected changelog does not count as holding one.
    return all(
        artifact_counts_as_present((entry.get("artifacts") or {}).get("bill_changelog"))
        for entry in versions[1:]
    )


async def _regenerate_changelog_bill(result: dict, candidate: dict, *, jurisdiction_iso2: str, session_code: str, dry_run: bool,
                                     bill_slot: _BillSlot | None, broker_api_base: str | None,
                                     broker_api_token: str | None) -> None:
    """SYNC-304: fill `result` from `regenerate_complete_changelogs` for one bill. The hops go in `changelog_hops_planned` /
    `_regenerated` / `_kept_after_failure` / `_skipped_for_size` (version notes); a dry run lists `planned` and asks nothing. A
    bill that regenerated a hop counts as generated; one with a hop kept after a failure also lands in `artifacts_failed` (the
    old row stands), and a failed planning read does too, with the error. Never raises."""
    gov_id = candidate["gov_id"]
    try:
        out = await regenerate_complete_changelogs(
            bill_openstates_id=candidate["bill_openstates_id"], jurisdiction=jurisdiction_iso2, session_code=session_code,
            gov_id=gov_id, dry_run=dry_run, hold=bill_slot.hold if bill_slot is not None else None,
            broker_api_base=broker_api_base, broker_api_token=broker_api_token)
    except _RunStopped:
        raise
    except Exception as exc:  # noqa: BLE001 -- one bill's failed read must not stop the run; nothing was written for it
        logger.warning("session_pipeline_changelog_regeneration_failed", gov_id=gov_id, error=str(exc))
        result["artifacts_failed"].append("bill_changelog")
        result["error"] = f"changelog_regeneration_failed: {exc}"[:300]
        if isinstance(exc, BrokerClientError):
            result["dependency_failure"] = "broker"
        return
    for key in ("planned", "regenerated", "kept_after_failure", "skipped_for_size"):
        result[f"changelog_hops_{key}"] = out[key]
    if out["regenerated"] or (dry_run and out["planned"]):
        result["artifacts_generated"].append("bill_changelog")
    if out["kept_after_failure"]:
        result["artifacts_failed"].append("bill_changelog")


async def _process_bill_inner(
    candidate: dict,
    *,
    org_holder: dict,
    jurisdiction_iso2: str,
    session_code: str,
    artifact_types: list[str],
    include_org_research: bool,
    include_concept_statements: bool,
    dry_run: bool,
    retry_failed: bool,
    run_id: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
    request_id: str | None = None,
    redo: dict | None = None,
    include_policy_statement: bool = False,
    force_org_research: bool = False,
    bill_slot: _BillSlot | None = None,
    report_unresolved_version: bool = False,
    regenerate_changelog: bool = False,
) -> dict:
    """`regenerate_changelog` (SYNC-304): set only by a run that asked for it (run_legbot_pipeline checks the request). The bill
    then gets ONLY the regeneration of its complete changelog hops (`_regenerate_changelog_bill`), none of the normal per-type logic.

    `report_unresolved_version` (SYNC-288): set only by the staff one-bill run (`run_single_bill_full`). A bill whose current
    version identity cannot be read is then reported as unresolved (`artifacts_unresolved`, `error` "no_version_identity: ...") for
    a real run and a dry run alike, instead of every requested type landing in `artifacts_failed` with no error. The session walk
    never sets it, so its counts, its log lines and `artifacts_failed` are exactly as before."""
    gov_id = candidate["gov_id"]
    bill_openstates_id = candidate["bill_openstates_id"]
    bill_started = time.monotonic()
    result = {
        "gov_id": gov_id,
        "artifacts_generated": [],
        "artifacts_skipped_present": [],
        "artifacts_failed": [],
        "artifacts_declined": [],  # SYNC-248: LegBot read the text and declined (decline_kind=model_decline); not a failure
        "artifacts_skipped_failed_previously": [],
        "artifacts_not_applicable": [],
        **({"artifacts_unresolved": []} if report_unresolved_version else {}),  # SYNC-288: one-bill run only
        "artifact_durations_seconds": {},
        "org_research_dispatched": False,
        "org_research_skipped_reason": None,
        "org_research_duration_seconds": None,
        "org_research_version_date": None,
        "org_research_version_note": None,
        "concept_statements_dispatched": False,
        "concept_statements_skipped_reason": None,
        "concept_statements_duration_seconds": None,
        "concept_statements_failed": False,
        "policy_statement_dispatched": False,
        "policy_statement_skipped_reason": None,
        "policy_statement_duration_seconds": None,
        "policy_statement_failed": False,
        "policy_statement_statements": 0,
        "policy_statement_matched": 0,
        "policy_statement_created": 0,
        "policy_statement_excluded": 0,
        "policy_statement_judged": 0,  # SYNC-199: the judge's counts (all 0 with POLICY_STATEMENT_JUDGE_SHORTLIST=0)
        "policy_statement_judge_filed": 0,
        "policy_statement_judge_replaced": 0,
        "policy_statement_judge_none": 0,
        "policy_statement_shortlisted": 0,  # SYNC-218: drafts narrowed by LegBot's policy_concepts, and drafts that fell back to the whole list
        "policy_statement_shortlist_fallback": 0,
        "changelog_not_possible": False,  # SYNC-273: True when bill_changelog was left out because no changelog can be made (no slot taken)
        "skipped_empty_bill": None,  # SYNC-241/289: "no_version", "no_text", "newest_text_pending", "text_not_exposed" or "text_too_short" when the bill was skipped as an empty shell
        "dependency_failure": None,  # SYNC-196: "jev", "broker", "legbot" or "other" when a dependency failed this bill
        "duration_seconds": None,
        "error": None,
    }

    # OPEN-275: the pre-dispatch replica-freshness check (plan §5/§7.7) -- gated behind an
    # explicit flag, default off (see that setting's own docstring for why: this requires live
    # RDS replication infrastructure that does not exist yet). Checked once per bill, before the
    # coverage read and before any dispatch, and reuses the exact same per-bill "isolated soft
    # failure" mechanism the coverage-check-failure branch right below already uses -- not a new
    # pattern. Deliberately does NOT write any BillArtifact row (unlike the "no archived bill
    # text" case inside generate_and_store_bill_artifact): a row recorded status="failed" only
    # gets retried when the caller explicitly passes retry_failed=True (SYNC-42), which would
    # turn transient replication lag into a bill stuck skipped-as-failed indefinitely. Skipping
    # here instead, with no row written, means the next scheduled run reconsiders this bill
    # exactly as if this attempt never happened.
    settings = get_settings()
    # OPEN-276 (plan §3.6): the publication itself has no per-jurisdiction filter -- once the
    # subscription is live, the local replica can hold rows for a jurisdiction OPEN-193 hasn't
    # actually finished migrating yet (e.g. a partial in-progress load), so trust is gated
    # here, at dispatch, not at the replication layer. Checked first (before the RDS
    # round-trip the freshness check needs) since it's a cheap local membership test -- no
    # reason to query RDS at all for a jurisdiction this dispatch won't trust regardless of
    # what it finds. Same skip-with-no-write posture as the freshness check below: a
    # jurisdiction not yet on the allowlist should be reconsidered on the next scheduled run
    # once it's added, not permanently recorded as failed.
    #
    # SYNC-186: no longer nested inside replica_freshness_check_enabled. The allowlist is the
    # manifest's `legbot_replica` (SYNC-142), the switch a human flips for LegBot; turning the
    # freshness check off must not send a state with LegBot off to LegBot. The archive hook and
    # trigger_scraper_session_pipeline refuse such a state before a run starts; this per-bill
    # check is the last of the three.
    allowlist = _legbot_allowed_codes(settings)
    if jurisdiction_iso2.upper() not in allowlist:
        logger.info(
            "session_pipeline_bill_skipped_jurisdiction_not_on_rds_replica_allowlist",
            jurisdiction_iso2=jurisdiction_iso2.upper(),
            gov_id=gov_id,
        )
        _log_bill_skipped(run_id, gov_id, "jurisdiction_not_on_allowlist")
        result["error"] = (
            f"jurisdiction_not_on_rds_replica_allowlist: {jurisdiction_iso2.upper()}"
        )
        result["duration_seconds"] = time.monotonic() - bill_started
        return result

    if settings.replica_freshness_check_enabled:
        # OPEN-289 follow-up (2026-09-13, Ramon's call): the RDS content-hash round-trip
        # itself is independently toggleable now -- see
        # replica_freshness_content_check_enabled's own docstring in config.py for why. The
        # allowlist gate above still applies regardless of this flag; this only skips the
        # per-bill RDS query on top of that, trusting logical replication's own mechanics.
        if settings.replica_freshness_content_check_enabled:
            freshness = await check_bill_version_freshness(bill_openstates_id)
            if not freshness.is_fresh:
                _log_bill_skipped(run_id, gov_id, "replica_not_fresh", detail=freshness.reason)
                result["error"] = f"replica_not_fresh: {freshness.reason}"
                result["duration_seconds"] = time.monotonic() - bill_started
                return result
        else:
            # pm-review: a bypass with no visible trace invites exactly the "did we actually
            # check this?" confusion this flag's own docstring is trying to prevent -- log it
            # per bill (cheap, this path is already logging elsewhere) and record it on the
            # result so it shows up in the run's own output, not just the process log.
            logger.warning(
                "replica_freshness_content_check_bypassed",
                bill_openstates_id=bill_openstates_id,
                jurisdiction_iso2=jurisdiction_iso2.upper(),
            )
            result["replica_freshness_content_check_bypassed"] = True

    # SYNC-241: an empty bill shell (no version, no text, or text under the readable minimum) is skipped here, before the
    # broker read, the version read and any dispatch. Nothing is written (no failed row, no placeholder), so BROKER-130's
    # never-regenerate rule is never triggered and the next run offers the bill again once its text has arrived. It is
    # a skip, not a failure: a no-version bill used to land in `artifacts_failed` through `session_pipeline_no_version_identity`.
    # One content rule for every state; nothing here reads a label or an enrolment. An api-v3 that cannot answer gives None
    # and the bill goes on exactly as before.
    light = await get_bill_light_read(bill_openstates_id)  # SYNC-273: the same one read also says whether a changelog is possible
    empty_reason = light.empty_reason
    if empty_reason is not None:
        logger.info("skipped_empty_bill", run_id=run_id, gov_id=gov_id, bill_openstates_id=bill_openstates_id,
                    reason=empty_reason)
        _log_bill_skipped(run_id, gov_id, f"empty_bill:{empty_reason}")
        result["skipped_empty_bill"] = empty_reason
        result["duration_seconds"] = time.monotonic() - bill_started
        return result

    if regenerate_changelog:  # SYNC-304: nothing below (coverage gate, other types, org research) applies to this run
        await _regenerate_changelog_bill(
            result, candidate, jurisdiction_iso2=jurisdiction_iso2, session_code=session_code, dry_run=dry_run,
            bill_slot=bill_slot, broker_api_base=broker_api_base, broker_api_token=broker_api_token)
        result["duration_seconds"] = time.monotonic() - bill_started
        return result

    try:
        coverage = await get_bill_artifacts(
            jurisdiction=jurisdiction_iso2,
            session_code=session_code,
            gov_id=gov_id,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
    except BrokerClientError as exc:
        # A coverage-check failure for one bill shouldn't abort the batch --
        # isolated to this bill's own result entry.
        _log_bill_skipped(run_id, gov_id, "coverage_check_failed")
        result["error"] = f"coverage_check_failed: {exc}"
        result["dependency_failure"] = "broker"
        result["duration_seconds"] = time.monotonic() - bill_started
        return result

    existing = coverage["artifacts"] if coverage else {}
    needs_dispatch = []
    for artifact_type in artifact_types:
        entry = existing.get(artifact_type)
        status = (entry or {}).get("status")
        if status is not None and not artifact_counts_as_present(entry):
            # SYNC-115: staff rejected this row, so it counts as missing and is
            # written again (before the failed branch: a rejection is deliberate
            # and needs no retry_failed).
            needs_dispatch.append(artifact_type)
        elif status == "failed":
            # SYNC-42: the only status retry_failed reaches. Before it, a row
            # recorded failed stayed failed forever -- a failure caused by a
            # bug or outage since fixed could only be recovered by deleting
            # rows in the broker by hand.
            if retry_failed:
                needs_dispatch.append(artifact_type)
            else:
                result["artifacts_skipped_failed_previously"].append(artifact_type)
        elif status is not None:
            # SYNC-45: bill_changelog is the one type that is per-TRANSITION
            # rather than per-bill, so a row on the *latest* version does not
            # mean the type is done. Escalate to the all-versions read only
            # here -- when the cheap single-version check already says
            # "covered", which is precisely where the miss hides. A bill whose
            # latest version has no changelog takes the else branch below and
            # costs no extra read at all.
            if artifact_type == "bill_changelog" and not await _changelog_fully_covered(
                jurisdiction=jurisdiction_iso2,
                session_code=session_code,
                gov_id=gov_id,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
            ):
                needs_dispatch.append(artifact_type)
                continue
            # complete, pending, or processing -- has a row, don't retry.
            #
            # SYNC-42 deliberately leaves this branch alone, and keeps it a
            # separate branch rather than folding the two skip buckets
            # together, so that no later edit can widen retry_failed onto
            # `complete` by accident. `complete` must never be dispatched
            # under any flag value.
            #
            # pending/processing are stuck here the same way failed was, and
            # that is knowingly not fixed: `failed` is terminal and
            # unambiguous, while a pending row may be genuinely in flight
            # right now. Retrying those safely needs an age threshold and a
            # way to tell "stuck" from "still running", which is a different
            # design and its own ticket -- not a flag this one can widen.
            result["artifacts_skipped_present"].append(artifact_type)
        else:
            needs_dispatch.append(artifact_type)

    # SYNC-273: a bill whose bill_changelog cannot be made (fewer than two versions, or no transition with a computed diff and
    # readable text yet: `light.changelog_possible` is False, from the api-v3 read above) is not applicable and is not
    # dispatched. LegBot would only answer "not_applicable" (0.024 s, nothing written), but the dispatch first took one of the
    # few LegBot slots, so on 12-16 4,047 of US 119's 6,102 walked bills each waited a median 1.8 hours for a slot to be told
    # that (SYNC-209 had moved the slot to just before each model call, but this call is made before LegBot's own filter
    # answers). Nothing is written, as before; None (api-v3 could not answer) changes nothing from today.
    if "bill_changelog" in needs_dispatch and light.changelog_possible is False:
        needs_dispatch.remove("bill_changelog")
        result["artifacts_not_applicable"].append("bill_changelog")
        result["changelog_not_possible"] = True

    # SYNC-38: canonical order, not the caller's. See ARTIFACT_DISPATCH_ORDER.
    needs_dispatch.sort(key=ARTIFACT_DISPATCH_ORDER.index)
    cache_sharing = [t for t in needs_dispatch if t not in _OWN_CACHE_KEY_TYPES]
    own_cache_key = [t for t in needs_dispatch if t in _OWN_CACHE_KEY_TYPES]


    # Only resolve the bill's current version identity if something actually
    # needs it -- a bill fully covered for every requested artifact_type
    # (and already researched, or org research not requested) never needs
    # this extra lookup.
    version = None
    if needs_dispatch or include_org_research:
        why: dict = {}
        version = await (get_current_version_identity(bill_openstates_id, why=why) if report_unresolved_version
                         else get_current_version_identity(bill_openstates_id))
        if version is None:
            _log_bill_skipped(run_id, gov_id, "no_version_identity")  # the per-piece warning below stays, once per type
            if report_unresolved_version:
                # SYNC-288: a bill with no readable version is a problem the caller must see, in a preview as in a real run: an
                # error (not only a per-type warning) and its own field, never mixed into artifacts_failed (real dispatch failures)
                result["error"] = f"no_version_identity: {why.get('reason') or 'version identity not resolved'}"

    # SYNC-21 (PLAN-local-openstates-migration.md §3.6): make sure a Bill row
    # exists in ddp-broker-py before dispatching any real LegBot analysis for
    # this bill -- write_bill_artifact/write_bill_organization_position only
    # ever attach to an EXISTING Bill row, by design, so without this a real
    # dispatch's output is silently discarded for any bill Voatz/Webflow
    # hasn't already brought in. `version is not None` here already implies
    # needs_dispatch or include_org_research was true above (version is only
    # ever resolved in that case) -- this bill was never going to be
    # skipped, so `ensure` is worth attempting.
    #
    # get_archived_bill_text below is a NEW, additional call, purely as a
    # gate -- generate_and_store_bill_artifact's own internal per-artifact-
    # type archived-text check (_resolve_bill_source) is completely
    # unchanged and still runs exactly as it does today. A bill with version
    # metadata but no archived text yet (most jurisdictions besides FL,
    # today) must never trigger `ensure` or get a stub created for it --
    # placing this check any earlier (e.g. right after
    # get_current_version_identity, before confirming text is actually
    # archived) would do exactly that for most non-FL bills in a session.
    text_seen = False  # SYNC-259: the source showed this bill's text just now
    if not dry_run and version is not None:
        archived_text = await get_archived_bill_text(bill_openstates_id)
        text_seen = bill_text_is_readable(archived_text)  # an unreadable shell is a legitimate not_applicable (SYNC-241)
        if archived_text:
            try:
                await _ensure_bill_exists_retrying(
                    jurisdiction=jurisdiction_iso2,
                    session_code=session_code,
                    gov_id=gov_id,
                    title=version["bill_title"],
                    chamber_classification=version["chamber_classification"],
                    jurisdiction_classification=version["jurisdiction_classification"],
                    bill_openstates_id=bill_openstates_id,
                    broker_api_base=broker_api_base,
                    broker_api_token=broker_api_token,
                )
            except BrokerClientError as exc:
                # Prevents this bill's LegBot dispatch entirely (both
                # artifact generation and org research below) -- a stable,
                # named result category distinct from artifacts_failed's
                # per-artifact-type failures, so a systemic problem (the
                # broker endpoint itself down/misconfigured -- every bill in
                # the run would show this same reason) reads differently
                # from a handful of bills each individually lacking archived
                # text.
                logger.warning(
                    "session_pipeline_ensure_bill_failed",
                    run_id=run_id, gov_id=gov_id, error=str(exc),
                )
                _log_bill_skipped(run_id, gov_id, "ensure_failed")
                result["error"] = f"ensure_failed: {exc}"
                result["dependency_failure"] = "broker"
                result["duration_seconds"] = round(time.monotonic() - bill_started, 3)
                return result

    # SYNC-37: organisation research starts here and is awaited at the very
    # end, instead of running between the artifact loop and concept
    # statements.
    #
    # It used to block. Traced live on the WA 2025-2026 run of 2026-08-27:
    # eight artifacts five seconds apart, every one a warm cache hit, then
    # ~45 seconds of nothing while this bill waited on a network call, then
    # concept_statements paying a full re-read because the idle worker had
    # been correctly given to another bill in the meantime. Six of seven
    # full-artifact bills paid 2-3 prefills instead of one.
    #
    # This is the latest point it can start: `version` has been resolved and
    # `ensure_bill_exists` has run, and both of those can still return early
    # above -- launching before them would leave a task to clean up on paths
    # that currently just return.
    #
    # No new concurrency machinery: run_legbot_pipeline already runs bills
    # concurrently under a Semaphore, and this is one more await on the same
    # loop.
    async def _hold() -> None:
        """SYNC-209: take this bill's LegBot slot (once) right before real model work; no slot for a staff single-bill run
        (`bill_slot` None: it goes straight through, as before)."""
        if bill_slot is not None:
            await bill_slot.hold()

    org_task: asyncio.Task | None = None
    if include_org_research and report_unresolved_version and version is None:
        result["org_research_skipped_reason"] = "no_current_version_resolved"  # SYNC-288: a dry run said "dispatched" here
    elif include_org_research:
        org_task = asyncio.create_task(_run_org_research(
            bill_openstates_id=bill_openstates_id,
            gov_id=gov_id,
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
            version=version,
            dry_run=dry_run,
            run_id=run_id,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
            force=force_org_research,
            hold=_hold,
        ))
        # The wrapper owns cleanup, and it can only clean up a task it can
        # see -- this is the handoff.
        org_holder["task"] = org_task

    # SYNC-38: one dispatch body, invoked in two phases with concept
    # statements between them. A closure rather than a helper taking a dozen
    # parameters purely to relocate code that has not otherwise changed.
    #
    # `continue` became `return`: inside the old loop it meant 'skip to the
    # next artifact_type', which per-artifact is the same thing.
    async def _dispatch_artifact(artifact_type: str) -> None:
        nonlocal text_seen
        if report_unresolved_version and version is None:
            result["artifacts_unresolved"].append(artifact_type)  # SYNC-288: dry run and real run agree; `error` is already set
            return
        if dry_run:
            result["artifacts_generated"].append(artifact_type)
            return  # next artifact_type
        if version is None:
            logger.warning(
                "session_pipeline_no_version_identity",
                run_id=run_id, gov_id=gov_id, artifact_type=artifact_type,
            )
            result["artifacts_failed"].append(artifact_type)
            return  # next artifact_type
        await _hold()  # SYNC-209: a bill that gets here has model work; one that was skipped never did
        dispatch_started = time.monotonic()
        fallback_events: list = []  # AGENTS-355: filled by the dispatch when it retried this piece with Claude
        try:
            if artifact_type == "bill_changelog":
                artifact_result = await generate_and_store_bill_changelog(
                    fallback_events=fallback_events,
                    bill_openstates_id=bill_openstates_id,
                    jurisdiction=jurisdiction_iso2,
                    session_code=session_code,
                    version_date=version["version_date"],
                    version_note=version["version_note"],
                    # AC2/BROKER-130: lets generate_and_store_bill_changelog
                    # skip transitions it has already generated a changelog
                    # for on a NON-latest version, which this caller's own
                    # coverage check above (get_bill_artifacts) cannot see --
                    # that call is scoped to the bill's current latest
                    # version only. gov_id is already on hand from this
                    # bill's own candidate listing.
                    gov_id=gov_id,
                    broker_api_base=broker_api_base,
                    broker_api_token=broker_api_token,
                )
            else:
                artifact_result = await generate_and_store_bill_artifact(
                    fallback_events=fallback_events,
                    bill_openstates_id=bill_openstates_id,
                    jurisdiction=jurisdiction_iso2,
                    session_code=session_code,
                    version_date=version["version_date"],
                    version_note=version["version_note"],
                    artifact_type=artifact_type,
                    broker_api_base=broker_api_base,
                    broker_api_token=broker_api_token,
                    # SYNC-140: only a single-type request carries an id (run_single_bill_full checks that), so
                    # this is the one task the id belongs to; every other pass sends nothing extra
                    **({"request_id": request_id, "redo": redo} if request_id is not None else {}),
                )
            # SYNC-24: a normal (non-raising) return doesn't mean success --
            # generate_and_store_bill_artifact/_changelog deliberately return
            # normally with a written status="failed" row for a legitimate
            # decline (insufficient_information, no_valid_topics), so the
            # actual returned status has to be inspected. Anything other
            # than "complete"/"not_applicable" -- including "failed" or a
            # missing/malformed status from an outdated mock -- is treated
            # as a failure rather than ever being counted as generated.
            #
            # SYNC-44 (OPEN-297): "not_applicable" started as bill_changelog-
            # only -- a bill with no version transition ready yet (its
            # earliest version, or a diff not archived yet) writes no row at
            # all, which is neither a generation nor a failure. See
            # generate_and_store_bill_changelog's own docstring for why this
            # replaced a `failed` row there. OPEN-297 extended the same
            # status to every other artifact_type's own "no archived bill
            # text yet" case (generate_and_store_bill_artifact) for the
            # identical reason -- it used to attempt a `failed` write with
            # no Bill row to attach to (ensure_bill_exists above never
            # creates one while archived_text is falsy), which
            # ddp-broker-py rejected with a confusing "No Bill exists"
            # error instead of the real, mundane cause.
            status = artifact_result.get("status")
            if status == "complete":
                result["artifacts_generated"].append(artifact_type)
            elif status == "not_applicable":
                result["artifacts_not_applicable"].append(artifact_type)
            elif is_model_decline(artifact_result):
                # SYNC-248: the failed row is written as before; only the count differs. LegBot says (AGENTS-315) the model
                # read the text and could not answer, which a retry would not change. No label = a failure, as before.
                result["artifacts_declined"].append(artifact_type)
            else:
                result["artifacts_failed"].append(artifact_type)
        except EmptyBillTextError:
            # SYNC-241: the dispatch refused unreadable text (already logged there as a bug): nothing was sent or written
            result["artifacts_not_applicable"].append(artifact_type)
            text_seen = False  # SYNC-259: the text was refused as unreadable, so this is not-applicable for a real reason
        except Exception as exc:
            # Broad on purpose: LegBotDispatchError, BrokerClientError, and
            # bill_changelog's own ArchivedVersionMismatchError are all
            # "one artifact type's dispatch failed" from this orchestrator's
            # point of view -- no bill_changelog-specific handling needed,
            # per this design's own reasoning for why a version mismatch
            # can't cause a stuck batch (see the PLAN doc).
            logger.warning(
                "session_pipeline_artifact_dispatch_failed",
                run_id=run_id, gov_id=gov_id, artifact_type=artifact_type,
                error=str(exc),
            )
            if isinstance(exc, TextSourceUnreachable):
                result["text_source_unreachable"] = True  # SYNC-259: counted in the run summary
            result["artifacts_failed"].append(artifact_type)
        finally:
            if fallback_events:  # AGENTS-355: kept on the bill's result, summed into the run's end line
                result.setdefault("claude_fallbacks", []).extend(fallback_events)
            result["artifact_durations_seconds"][artifact_type] = round(
                time.monotonic() - dispatch_started, 3
            )
            activity.progress(run_id)  # AGENTS-271: the no-progress alert's clock

    # Phase 1: everything that shares the bill's prefilled cache.
    for artifact_type in cache_sharing:
        await _dispatch_artifact(artifact_type)

    # SYNC-31: ConceptStatementSet generation, folded in from the now-retired
    # standalone concept_statement_dispatch.py weekly job (SYNC-32). No
    # `version` dependency at all -- unlike every other artifact_type/org
    # research above, a ConceptStatementSet row has no BillVersion FK, so
    # this never needs get_current_version_identity to have resolved
    # anything. Its own dedup check (get_concept_statement_statuses) is
    # deliberately coarser than get_bill_artifacts' -- "does a non-rejected
    # set exist at all," with no version-currency concept. SYNC-85: it used
    # to ask only "is there a *published* set" (carried over unchanged from
    # the retired standalone job), which never saw a pending one -- so with
    # review on, every re-run wrote another duplicate pending set per bill.
    # A pending or published set now skips (distinct reasons); a bill whose
    # only sets are rejected is still regenerated. There is also no "failed"
    # ConceptStatementSet status to skip on a later run -- insufficient_information (or no archived text at all)
    # means dispatch_and_store_concept_statements wrote nothing, recorded
    # here as concept_statements_skipped_reason="nothing_to_publish", not as
    # a member of artifacts_failed (which is BillArtifact-status-shaped).
    #
    # SYNC-52: concept_statements_failed added as a narrow, standalone fix -- distinct from
    # this ticket's own blocked full scope (folding concept_statements into ALL_ARTIFACT_TYPES
    # and the shared _dispatch_artifact path, which needs BROKER-133's schema change first).
    # Before this field existed, both branches below only wrote a description into
    # concept_statements_skipped_reason, so a real BrokerClientError/exception and a benign
    # business-logic skip (already_published, nothing_to_publish) were both just "not
    # dispatched" to any caller checking booleans rather than parsing the reason string.
    # concept_statements_failed is set only on the two genuine-exception paths below, so a
    # caller can tell "this needs attention" from "this bill legitimately has nothing to
    # publish" without string-matching concept_statements_skipped_reason's contents.
    if include_concept_statements:
        try:
            existing_concept_statuses = await get_concept_statement_statuses(
                gov_id=gov_id,
                jurisdiction_iso2=jurisdiction_iso2,
                session_code=session_code,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
            )
        except BrokerClientError as exc:
            result["concept_statements_skipped_reason"] = f"status_check_failed: {exc}"
            result["concept_statements_failed"] = True
        else:
            if "published" in existing_concept_statuses:
                result["concept_statements_skipped_reason"] = "already_published"
            elif "pending" in existing_concept_statuses:
                result["concept_statements_skipped_reason"] = "already_exists_pending"
            elif dry_run:
                result["concept_statements_dispatched"] = True
            else:
                await _hold()  # SYNC-209
                concept_started = time.monotonic()
                try:
                    concept_result = await dispatch_and_store_concept_statements(
                        gov_id=gov_id,
                        bill_openstates_id=bill_openstates_id,
                        jurisdiction_iso2=jurisdiction_iso2,
                        session_code=session_code,
                        bill_source=candidate.get("live_url_fallback", ""),
                        broker_api_base=broker_api_base,
                        broker_api_token=broker_api_token,
                    )
                except Exception as exc:
                    logger.warning(
                        "session_pipeline_concept_statements_dispatch_failed",
                        run_id=run_id, gov_id=gov_id, error=str(exc),
                    )
                    result["concept_statements_skipped_reason"] = f"dispatch_failed: {exc}"
                    result["concept_statements_failed"] = True
                else:
                    if concept_result is None:
                        result["concept_statements_skipped_reason"] = "nothing_to_publish"
                    else:
                        result["concept_statements_dispatched"] = True
                finally:
                    result["concept_statements_duration_seconds"] = round(
                        time.monotonic() - concept_started, 3
                    )

    # SYNC-183: policy_statement, right after concept_statements (its input) and before bill_changelog's own cache key.
    # The broker's work list says what needs doing, so there is no coverage read here; a failure is isolated to this bill
    # (policy_statement_failed) the way concept_statements_failed is, and nothing is recorded as "failed" -- the
    # statements simply have no match row, so the next run offers them again (which is also all retry_failed would do).
    if include_policy_statement:
        if not dry_run:
            await _hold()  # SYNC-209: a dry run reads the work list and writes nothing: no slot
        policy_started = time.monotonic()
        try:
            policy_result = await dispatch_and_store_policy_statements(
                gov_id=gov_id,
                bill_openstates_id=bill_openstates_id,
                jurisdiction_iso2=jurisdiction_iso2,
                session_code=session_code,
                dry_run=dry_run,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
            )
        except Exception as exc:
            logger.warning(
                "session_pipeline_policy_statement_failed", run_id=run_id, gov_id=gov_id, error=str(exc),
            )
            result["policy_statement_skipped_reason"] = f"dispatch_failed: {exc}"
            result["policy_statement_failed"] = True
            result["dependency_failure"] = _failure_source(exc)
        else:
            result["policy_statement_skipped_reason"] = policy_result["skipped_reason"]
            result["policy_statement_dispatched"] = policy_result["skipped_reason"] is None
            result["policy_statement_statements"] = policy_result["statements"]
            for kind in ("matched", "created", "excluded", "judged", "judge_filed", "judge_replaced", "judge_none", "shortlisted", "shortlist_fallback"):
                result[f"policy_statement_{kind}"] = policy_result.get(kind, 0)
        finally:
            result["policy_statement_duration_seconds"] = round(time.monotonic() - policy_started, 3)

    # Phase 2: bill_changelog last, after concept statements have used the
    # cache. Its two-input prompt takes its own key, so running it earlier is
    # what made concept_statements pay a full prefill (SYNC-38).
    #
    # This is deliberately NOT wrapped in a try/finally, though /pm-review
    # asked. Moving changelog after the concept block does create a path where
    # it never dispatches -- but only one, and it is not a path where the
    # answer matters. Every *contained* concept failure is caught above
    # (BrokerClientError on the status check, broad Exception on the dispatch),
    # and phase 2 still runs; there is a test for exactly that. The only escape
    # is an unexpected exception from get_concept_statement_statuses, which
    # propagates out of _process_bill, out of asyncio.gather (no
    # return_exceptions) and ends the entire run -- at which point whether this
    # one bill's changelog was written before everything stopped is not a
    # meaningful difference, and the next run's coverage check re-dispatches it
    # anyway. A try/finally awaiting inside a possibly-cancelled scope would be
    # real added risk in exchange for that.
    for artifact_type in own_cache_key:
        await _dispatch_artifact(artifact_type)

    # SYNC-37: collect the organisation research launched before the artifact
    # loop. By now it has almost always finished during work that used to
    # wait for it; if it has not, this is the same wait as before, just at
    # the end. `_run_org_research` handles its own failures and returns the
    # same three fields that used to be assigned inline, so the result dict
    # below is identical in shape and content to what it was.
    if org_task is not None:
        result.update(await org_task)

    # SYNC-259: the source showed this bill's text, yet nothing was generated, found present or failed and every type
    # came back not_applicable: that is a failed bill, not a quiet one.
    if (text_seen and result["artifacts_not_applicable"] and not result["artifacts_generated"]
            and not result["artifacts_failed"] and not result["artifacts_skipped_present"]):
        result["all_not_applicable_with_text"] = True
        logger.warning("session_pipeline_all_not_applicable_with_text", run_id=run_id, gov_id=gov_id)

    result["duration_seconds"] = round(time.monotonic() - bill_started, 3)

    return result


async def run_legbot_pipeline(
    jurisdiction_iso2: str,
    session_code: str,
    artifact_types: list[str],
    include_org_research: bool,
    limit: int | None,
    *,
    include_concept_statements: bool,
    include_policy_statement: bool = False,
    retry_failed: bool,
    dry_run: bool = False,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
    bill_candidates: list[dict] | None = None,
    started_by: str = "trigger",
    candidate_mode: str = "full_sweep",
    regenerate_changelog: bool = False,
) -> dict:
    """Fill in whatever's missing, for every bill in one jurisdiction/session.

    regenerate_changelog (SYNC-304, opt-in, default off): instead of filling what is missing, ask LegBot again for the hops of
    each listed bill whose bill_changelog is already COMPLETE, and replace a row only with a clean new answer
    (`bill_artifact_generation.regenerate_complete_changelogs`). Needs `artifact_types == ["bill_changelog"]`, no other step, an
    explicit `bill_candidates` list (the opt-in list: ddp-sync cannot read when a comparison changed, see primitives.md) and a
    current session of the jurisdiction; anything else is a ValueError before any read. The summary then also carries
    `changelog_hops_planned`, `_regenerated`, `_kept_after_failure` and `_skipped_for_size` (hop counts).

    candidate_mode (SYNC-281): "bulk" works only on the bills the broker's needs-work list names (pipelines/bulk_candidates.py);
    "full_sweep" (the default, what every run did before) lists and checks every bill of the session. A bulk run that cannot
    get a trustworthy list, or that asks for nothing the list can answer, walks the whole session and reports
    `candidate_mode` "full_walk_fallback" (loud WARNING when it failed); an explicit `bill_candidates` list reports
    "explicit_list". The per-bill rules run for every candidate in every mode. The summary carries `candidate_mode` and
    `candidate_stats`.

    bill_candidates (SYNC-63): optional explicit list of bills to process,
    as an alternative to scanning the whole jurisdiction/session for
    candidates via list_current_session_bill_candidates. Each entry is a
    dict with the same shape that scan already returns: {"gov_id",
    "bill_openstates_id"} required and non-empty, "live_url_fallback"
    optional (defaults to "" -- the same default _process_bill_inner's own
    candidate.get already falls back to). None (the default) preserves
    this function's original session-wide-scan behavior for every existing
    caller unchanged. Deduped by bill_openstates_id (keeping the first
    occurrence of each), the same precedent list_current_session_bill_
    candidates' own SYNC-23 dedup already set for the session-scan path --
    a caller-supplied list has no equivalent protection otherwise, and two
    entries for the same bill would each run their own concurrent coverage
    check/dispatch. Every entry is trusted to actually belong to this
    call's own jurisdiction_iso2/session_code -- not independently
    re-verified per entry, the same trust model the session-scan path
    already has (nothing downstream of candidate resolution re-checks a
    candidate's jurisdiction membership either way).

    Root cause this exists to fix: the SYNC-56/60/61/62 incident chain
    (2026-09-10/11) traced back to a 947-bill bill_changelog backfill run by
    calling /trigger/legbot-analyze-bill (the on-demand, single-bill
    endpoint) once per bill from an external script, with no concurrency
    awareness at all -- send-side pacing controls nothing about how many
    dispatches are actually in flight at once, since each call's own poll
    loop runs for potentially minutes. Hundreds ended up genuinely
    concurrent regardless of the delay between sends, which is what
    overloaded CAMS's status-check endpoint. The session-wide scan this
    function already does was not a fit either -- it has no way to target
    "just these specific bills" (SYNC-56's own investigation hit this same
    limitation first; see feedback_ddp_sync_batch_endpoint_limit_scope).
    Every existing safety property this function already has -- bounded
    concurrency via session_pipeline_concurrency, coverage-aware skip
    logic, retry_failed, dry_run -- applies identically here, since
    bill_candidates only changes where the candidate list comes from, not
    anything about how each one is processed (same _process_bill_bounded
    loop below, unmodified).

    When provided, `limit` is NOT used to select or truncate which bills
    are considered -- every entry in bill_candidates is processed. (limit
    is still validated as > 0 below regardless, the same as always, so
    this function's existing "no parameter here has a silent default"
    posture doesn't grow a special case; callers in this mode can pass
    len(bill_candidates) or any other positive value.) `truncated` in the
    return value is always False in this mode -- there is no "more exist
    beyond what was considered" to report when the caller supplied the
    complete list themselves.

    Raises:
        ValueError: any bill_candidates entry is not a dict, or is missing
            a non-empty "gov_id" or "bill_openstates_id" -- checked up
            front, before any dispatch, so a malformed caller-supplied
            list fails loudly and early (and always with this documented
            exception type, even for a direct Python caller bypassing the
            HTTP endpoint's own Pydantic validation) rather than as a
            confusing per-bill KeyError/TypeError deep inside
            _process_bill_inner. (Also raised, unchanged, for the
            pre-existing jurisdiction_iso2/session_code/limit/artifact_types
            validation below, regardless of which candidate-sourcing mode
            is in play.)

    include_policy_statement (SYNC-183) adds the policy_statement step (policy_statement_dispatch.py) after concept_statements:
    the writer drafts a Policy per statement the broker's work list offers, Jev matches each against the broker's current
    Policy list, and the result is written through the broker's service route. Default False here only so the
    post-archive hook, which does not send it, is unchanged; the trigger and a caller choose it. SYNC-193: with it on,
    artifact_types may be empty (a run of the policy_statement step alone, no artifact generated).

    artifact_types, include_org_research, include_concept_statements,
    retry_failed, and limit all have NO default -- the caller must decide
    explicitly, for every parameter with real cost implications.

    retry_failed (SYNC-42) re-dispatches artifacts whose stored status is
    "failed", which without it are skipped forever: nothing in this pipeline
    ever retried a failed row, so a failure caused by a bug, an outage or a
    prompt change since fixed could only be cleared by deleting rows in the
    broker by hand. It reaches "failed" and nothing else. A "complete" row is
    never re-dispatched under any value of this flag.

    A retry REPLACES the failed row rather than adding one. ddp-broker-py finds the row a write lands on by (bill version,
    artifact type) only (BROKER-649, migration 0144), so the pins every write now carries (model_version, prompt_version,
    prompt_hash, from LegBot's answer; SYNC-206) are ordinary fields and a retry under a new prompt replaces the failed row in
    place rather than adding a parallel one. (Before BROKER-649 the key held both versions, which is why ddp-sync used to
    leave them unset; that rule is retired. Do not release this ddp-sync against a broker that predates migration 0144.)
    One call can trigger up to
    11 real dispatches (9 artifacts + org research + concept statements) per
    bill. include_concept_statements is keyword-only (unlike the other
    three, which are positional-or-keyword) -- added after those three
    already had real positional callers (SYNC-9/SYNC-15); every caller must
    still pass it explicitly, just as an explicit keyword rather than a new
    required positional slot spliced into an existing argument order.

    broker_api_base/broker_api_token: optional per-call override threaded to
    every bill's _process_bill call. None (the default) preserves this
    function's existing behavior for its only real caller today (SYNC-9's
    batch pipeline, which always targets the one shared broker instance via
    settings) -- SYNC-15's single-bill full-run endpoint is the first caller
    to pass these explicitly.

    dry_run=True runs the same coverage checks as a real run but skips every
    dispatch call, returning the same result shape with nothing actually
    generated -- lets an operator see real scope before spending anything.
    Not a mandatory first step; just cheap to call.

    Raises:
        ValueError: jurisdiction_iso2/session_code empty, limit <= 0 (None = no limit), or
            artifact_types empty (unless include_policy_statement is true, SYNC-193)/contains an unrecognized type -- ordinary
            function-signature hygiene, checked before any lister/dispatch
            call.

    Basic performance metrics, added for real visibility during the first
    live runs against actual sessions -- wall-clock timing (stdlib `time`)
    and peak RSS (stdlib `resource`, no new dependency): per-dispatch and
    per-bill duration, plus one run-level duration/peak-memory pair.
    Informational only, not a new observability subsystem -- everything is
    plain fields on the same result dict/log events this design already
    specifies, not a separate metrics store.

    Bounded concurrency: up to `SyncSettings.session_pipeline_concurrency`
    (default 1 as of AGENTS-37, env `SESSION_PIPELINE_CONCURRENCY`) bills'
    own _process_bill calls run at once -- see that setting's own docstring
    and this module's own docstring for why the default isn't higher out of
    the box. `session_pipeline_bill_complete` is still logged per-bill, as
    each one actually finishes
    (interleaved under concurrency, not batched at the end).

    Returns:
        {
            "bills_considered": int,   # how many candidates were actually looked at
            "bills_processed": int,    # bills_considered less the bills never started and (SYNC-245) the
                                        # bills whose ensure-bill-exists failed
            "bills_ensure_failed": int,  # SYNC-245: bills the broker refused to ensure (error "ensure_failed: ...")
            "truncated": bool,         # True if more bills exist beyond bills_considered
            "duration_seconds": float, # whole-run wall-clock time
            "peak_memory_mb": float,   # this process' peak RSS so far, at run end
            "claude_fallbacks_attempted": int,   # AGENTS-355: present only when > 0, with _succeeded, _failed,
                                                  # claude_fallback_estimated_cost_usd and claude_fallback_cost_basis
            "results": [               # one entry per bill, in candidate order
                                        # (asyncio.gather preserves input order
                                        # regardless of completion order under
                                        # concurrency)
                {
                    "gov_id": str,
                    "artifacts_generated": [str],  # dispatch returned status="complete"
                    "artifacts_skipped_present": [str],
                    "artifacts_declined": [str],   # SYNC-248: a failed row LegBot labelled decline_kind=model_decline
                                                    # (read the text, could not answer); counted here, NOT in
                                                    # artifacts_failed. No label (an older LegBot) = artifacts_failed.
                    "claude_fallbacks": [dict],    # AGENTS-355: present only when a piece's local inference timed out and
                                                    # was retried once with Claude (artifact_type, outcome, task ids, est. cost)
                    "artifacts_failed": [str],     # SYNC-24: covers BOTH a raised
                                                    # dispatch/persistence exception AND a
                                                    # normal return with a written
                                                    # status="failed" row -- e.g. LegBot
                                                    # legitimately declining via
                                                    # insufficient_information. Both are
                                                    # "this artifact_type produced no
                                                    # usable content" from this summary's
                                                    # point of view; distinguishing an
                                                    # outage from a legitimate decline
                                                    # requires reading the underlying
                                                    # BillArtifact row's own
                                                    # failure_stage/failure_reason.
                    "artifacts_skipped_failed_previously": [str],
                    "artifact_durations_seconds": {artifact_type: float},  # dispatched types only
                    "org_research_dispatched": bool,
                    "org_research_skipped_reason": str | None,
                    "org_research_duration_seconds": float | None,
                    "concept_statements_dispatched": bool,
                    "concept_statements_skipped_reason": str | None,
                    "concept_statements_duration_seconds": float | None,
                    "concept_statements_failed": bool,  # SYNC-52: "an isolated
                                                         # concept-statements failure was
                                                         # observed," not "an attempt was made" --
                                                         # False when include_concept_statements
                                                         # is False too, same as every other
                                                         # concept_statements_* field. True only
                                                         # for a genuine status-check/dispatch
                                                         # exception, never a benign skip
                                                         # (already_published,
                                                         # nothing_to_publish) -- lets a caller
                                                         # tell the two apart without parsing
                                                         # concept_statements_skipped_reason.
                    "policy_statement_dispatched": bool,  # SYNC-183: include_policy_statement only; a dry run
                    "policy_statement_skipped_reason": str | None,  # reports the work list's size, writes nothing
                    "policy_statement_duration_seconds": float | None,
                    "policy_statement_failed": bool,  # an isolated failure of this step, like concept_statements_failed
                    "policy_statement_statements": int,  # statements the broker's work list offered
                    "policy_statement_matched": int, "policy_statement_created": int, "policy_statement_excluded": int,
                    "policy_statement_judged": int, "policy_statement_judge_filed": int,  # SYNC-199
                    "policy_statement_judge_replaced": int, "policy_statement_judge_none": int,
                    "policy_statement_shortlisted": int, "policy_statement_shortlist_fallback": int,  # SYNC-218
                    "duration_seconds": float,  # this bill's total processing time
                    "error": str | None,
                },
                ...
            ],
        }
    """
    if not jurisdiction_iso2:
        raise ValueError("jurisdiction_iso2 is required")
    if not session_code:
        raise ValueError("session_code is required")
    if limit is not None and limit <= 0:
        raise ValueError("limit must be a positive integer, or None for no limit")
    # SYNC-193: policy_statement is switched by its own flag, not by an artifact type, so a run that only wants it names
    # no type. Without the flag an empty list is still refused (the same message as before).
    if not artifact_types and not include_policy_statement:
        raise ValueError("artifact_types must be non-empty")
    unrecognized = set(artifact_types) - ALL_ARTIFACT_TYPES
    if unrecognized:
        raise ValueError(f"Unrecognized artifact_types: {sorted(unrecognized)}")
    if regenerate_changelog:
        await _check_changelog_regeneration_request(
            jurisdiction_iso2, session_code, artifact_types, include_org_research, include_concept_statements,
            include_policy_statement, bill_candidates)
    if bill_candidates is not None:
        # SYNC-63 /pm-review: fail loudly and early on a malformed
        # caller-supplied list, before any dispatch -- the alternative is a
        # confusing KeyError/TypeError deep inside _process_bill_inner for
        # whichever entry happens to be bad, on whichever bill the
        # semaphore gets to first. Checks a non-dict entry explicitly
        # (a bare `"gov_id" not in entry` on e.g. None or an int raises
        # TypeError, not the documented ValueError, for a direct Python
        # caller bypassing the HTTP endpoint's own Pydantic validation) and
        # treats an empty-string value the same as a missing key (an empty
        # gov_id/bill_openstates_id is exactly as useless to every
        # downstream call as an absent one).
        bad_entries = [
            i for i, entry in enumerate(bill_candidates)
            if not isinstance(entry, dict)
            or not entry.get("gov_id")
            or not entry.get("bill_openstates_id")
        ]
        if bad_entries:
            raise ValueError(
                "bill_candidates entries must be dicts with non-empty "
                f"'gov_id' and 'bill_openstates_id' -- bad at index/indices: {bad_entries}"
            )
        # SYNC-63 /pm-review: dedup by bill_openstates_id, same precedent as
        # list_current_session_bill_candidates's own SYNC-23 dedup for the
        # session-scan path -- a caller-supplied list has no equivalent
        # protection otherwise, and duplicate entries would each run their
        # own concurrent coverage check/dispatch for the same bill (wasted
        # work at best, a race against each other's write at worst). Keeps
        # the first occurrence of each id, logged so a caller's own list
        # isn't silently regenerated smaller than what they submitted.
        deduped: list[dict] = []
        seen_ids: set[str] = set()
        duplicates_dropped = 0
        for entry in bill_candidates:
            bill_id = entry["bill_openstates_id"]
            if bill_id in seen_ids:
                duplicates_dropped += 1
                continue
            seen_ids.add(bill_id)
            deduped.append(entry)
        if duplicates_dropped:
            logger.warning(
                "bill_candidates had duplicate bill_openstates_id entries -- "
                "kept first occurrence of each, dropped the rest",
                duplicates_dropped=duplicates_dropped,
            )
        bill_candidates = deduped

    run_id = str(uuid.uuid4())
    run_started = time.monotonic()
    # SYNC-178: visible to `ddp-sync status` while it runs (progress per bill, below), whoever started it.
    activity.start(run_id, "LegBot session pipeline", started_by=started_by, jurisdiction=jurisdiction_iso2,
                   session=session_code, detail="dry run" if dry_run else None)
    logger.info(
        "session_pipeline_run_start",
        run_id=run_id,
        jurisdiction_iso2=jurisdiction_iso2,
        session_code=session_code,
        candidate_mode=("explicit_list" if bill_candidates is not None else candidate_mode),  # SYNC-283: the mode asked for
        artifact_types=list(artifact_types),
        include_org_research=include_org_research,
        include_concept_statements=include_concept_statements,
        include_policy_statement=include_policy_statement,
        limit=limit,
        dry_run=dry_run,
        bill_candidates_count=(len(bill_candidates) if bill_candidates is not None else None),
        peak_memory_mb=round(_peak_memory_mb(), 1),
    )

    try:
        if bill_candidates is not None:
            # SYNC-63: an explicit, caller-supplied list replaces the session-wide
            # scan entirely -- limit does not select or truncate here (every
            # supplied entry is processed), and there's no "more exist beyond
            # what was considered" for truncated to report, since the caller
            # already supplied their own complete list.
            candidates = list(bill_candidates)
            truncated = False
            candidate_mode_used, candidate_stats = "explicit_list", None
        else:
            candidates, candidate_mode_used, candidate_stats = await _list_session_candidates(
                jurisdiction_iso2, session_code, limit, candidate_mode, artifact_types, include_policy_statement,
                retry_failed, dry_run, broker_api_base, broker_api_token)
            truncated = limit is not None and len(candidates) > limit
            if limit is not None:
                candidates = candidates[:limit]
    except BaseException as exc:  # SYNC-178: a run that ends here must not stay "running" in `ddp-sync status`
        # SYNC-268: a kill cancels the run; it reads "cancelled" here, not "failed"
        activity.finish(run_id, "cancelled" if isinstance(exc, asyncio.CancelledError) else "failed", error=type(exc).__name__)
        raise
    bills_considered = len(candidates)
    activity.set_total(run_id, bills_considered)
    # SYNC-281: how the candidates were found, and (bulk, or a dry run) the bulk size beside the per-bill count
    candidate_stats = {"mode": candidate_mode_used, **(candidate_stats or {})}
    if candidate_mode_used == "full_sweep":
        candidate_stats.setdefault("per_bill_count", bills_considered if not truncated else None)
    logger.info("session_pipeline_candidate_stats", run_id=run_id, jurisdiction_iso2=jurisdiction_iso2,
                session_code=session_code, dry_run=dry_run, **candidate_stats)

    # Bounded concurrency (2026-08-18, made process-wide by SYNC-72 on
    # 2026-09-20): several bills' own _process_bill calls run at once
    # instead of strictly one at a time, up to session_pipeline_concurrency
    # -- see this module's own docstring and that setting's docstring for
    # why a caller that only ever has one request in flight can never
    # exercise ddp-agents' AGENTS-33/34 MLX instance pool at all. A
    # semaphore, not a bare asyncio.gather over every candidate at once:
    # _process_bill() fires several non-MLX HTTP calls per bill (broker
    # coverage check, OpenStates lookups, ensure_bill_exists) that a
    # genuinely unbounded fan-out would send all at once for however many
    # bills a session has -- potentially thousands -- for no throughput
    # benefit once only a handful of MLX-LM instances can usefully be busy
    # at the same time.
    #
    # get_legbot_line() (SYNC-72, SYNC-185), not a local
    # asyncio.Semaphore(...) constructed here -- see that function's own
    # docstring for why a semaphore scoped to just this one call can't
    # actually bound anything once a second run_legbot_pipeline call (a
    # different jurisdiction's own scheduled batch, say) is in flight at
    # the same time.
    line = get_legbot_line()
    check_line = get_check_line()  # SYNC-209
    breaker = _RunBreaker(get_settings().policy_statement_stop_after_failures if include_policy_statement else 0)
    polled = (await run_pause.light_read(_polled_bill_ids(jurisdiction_iso2, broker_api_base, broker_api_token))
              if candidates else set())  # SYNC-212: a broker read, so it waits for a resume too

    async def _process_bill_bounded(candidate: dict) -> dict:
        bill_label = str(candidate.get("gov_id") or candidate.get("bill_openstates_id") or "?")
        priority = PRIORITY_POLLED if candidate.get("bill_openstates_id") in polled else PRIORITY_OTHER
        # SYNC-209: the bill's light phase (the coverage read and the other reads) stands in the small check line; a LegBot
        # slot is taken inside `_process_bill_inner`, right before a real model call (`_BillSlot.hold`). A skipped bill and
        # any bill of a dry run never take one. SYNC-79's holder count and log lines are kept, now around the LegBot slot.
        bill_slot = _BillSlot(line=line, check_line=check_line, run_id=run_id, priority=priority, label=bill_label,
                              breaker=breaker)
        try:
            await bill_slot.begin()
            try:
                bill_result = await _process_or_skip(
                    breaker,
                    candidate,
                    jurisdiction_iso2=jurisdiction_iso2,
                    session_code=session_code,
                    artifact_types=artifact_types,
                    include_org_research=include_org_research,
                    include_concept_statements=include_concept_statements,
                    include_policy_statement=include_policy_statement,
                    dry_run=dry_run,
                    retry_failed=retry_failed,
                    run_id=run_id,
                    broker_api_base=broker_api_base,
                    broker_api_token=broker_api_token,
                    requested_via=f"session run ({started_by})",
                    bill_slot=bill_slot,
                    **({"regenerate_changelog": True} if regenerate_changelog else {}),
                )
            except _RunStopped:
                bill_result = _not_started_result(candidate, breaker.reason)
        finally:
            # Gives back whatever the bill still holds (its LegBot slot, or its check place if it never reached model work).
            # Synchronous, so nothing awaits between the release and the record below (SYNC-196).
            bill_slot.release()
        logger.info("session_pipeline_bill_complete", run_id=run_id, **bill_result)
        activity.bill_finished(run_id, bill_label, _bill_outcome(bill_result))
        # SYNC-196: nothing here may `await` before the record. The slot was just released, so the next queued bill is already
        # woken; it runs as soon as this task yields, and must find the run already tripped (a test holds two bills in flight).
        if breaker.record(bill_result):
            logger.warning("session_pipeline_run_stopped_early", run_id=run_id, reason=breaker.reason,
                           first_failure=breaker.first_failure)
            await _alert_run_stopped(breaker, jurisdiction_iso2, session_code, run_id)
        return bill_result

    watchdog = asyncio.create_task(_watch_no_progress(run_id, jurisdiction_iso2, session_code))
    try:
        results = list(await asyncio.gather(*(_process_bill_bounded(c) for c in candidates)))
    except BaseException as exc:
        activity.finish(run_id, "failed", error=type(exc).__name__)
        raise
    finally:
        watchdog.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await watchdog  # gone before the run returns (a test checks no task is left behind)
    # SYNC-196: only a policy_statement run reports failures this way; every other run keeps `status` "completed" as before
    not_started = sum(1 for r in results if r.get("not_started")) if include_policy_statement else 0
    failed_bills = breaker.failed if include_policy_statement else 0
    ensure_failed = sum(1 for r in results if _ensure_failed(r))  # SYNC-245
    if not include_policy_statement or (failed_bills == 0 and not_started == 0):
        status = "completed"
    elif breaker.tripped and failed_bills >= len(results) - not_started:
        status = "failed"  # stopped early and not one bill that started got through
    else:
        status = "partial"
    activity.finish(run_id, "done" if status == "completed" else status, error=breaker.reason)

    summary = {
        "bills_considered": bills_considered,
        "bills_processed": len(results) - not_started - ensure_failed,
        "bills_ensure_failed": ensure_failed,  # SYNC-245: the broker refused to ensure the bill: no artifact, not processed
        "truncated": truncated,
        "candidate_mode": candidate_mode_used,  # SYNC-281: bulk | full_sweep | full_walk_fallback | explicit_list
        "candidate_stats": candidate_stats,
        "duration_seconds": round(time.monotonic() - run_started, 3),
        "peak_memory_mb": round(_peak_memory_mb(), 1),
        "bills_skipped_empty": sum(1 for r in results if r.get("skipped_empty_bill")),  # SYNC-241
        "bills_changelog_not_possible": sum(1 for r in results if r.get("changelog_not_possible")),  # SYNC-273
        # SYNC-248: pieces (artifact types), declined by LegBot and failed, counted apart
        "artifacts_declined": sum(len(r.get("artifacts_declined") or []) for r in results),
        "artifacts_failed": sum(len(r.get("artifacts_failed") or []) for r in results),
        "results": results,
    }
    skipped_by_reason, skipped_bills, skipped_more = _empty_skip_report(results)
    if skipped_by_reason:  # SYNC-289: a run that skipped no empty bill keeps its summary exactly as before
        summary.update(skipped_empty_by_reason=skipped_by_reason, skipped_empty_bills=skipped_bills,
                       skipped_empty_more=skipped_more)
    # SYNC-259: a bill that failed because api-v3 did not answer, or got nothing though its text exists, is counted and
    # makes the run "partial" (every bill: "failed"); a run without such bills keeps its summary exactly as before.
    # AGENTS-355: the Claude retries of locally timed-out pieces; a run with none keeps its summary exactly as before
    fallback_events = [e for r in results for e in (r.get("claude_fallbacks") or [])]
    if fallback_events:
        summary.update(
            claude_fallbacks_attempted=len(fallback_events),
            claude_fallbacks_succeeded=sum(1 for e in fallback_events if e["outcome"] == "succeeded"),
            claude_fallbacks_failed=sum(1 for e in fallback_events if e["outcome"] == "failed"),
            claude_fallback_estimated_cost_usd=round(sum(e["estimated_cost_usd"] for e in fallback_events), 4),
            claude_fallback_cost_basis="estimated",  # CAMS's answer carries no token usage: text size x Sonnet 5.5 prices
        )
    text_unreachable = sum(1 for r in results if r.get("text_source_unreachable"))
    all_na_with_text = sum(1 for r in results if r.get("all_not_applicable_with_text"))
    if text_unreachable or all_na_with_text:
        summary.update(bills_text_source_unreachable=text_unreachable, bills_all_not_applicable_with_text=all_na_with_text)
        if not include_policy_statement:
            summary["status"] = "failed" if text_unreachable + all_na_with_text >= len(results) else "partial"
    if include_policy_statement:  # SYNC-196: the run-level failure report; other runs' summaries are unchanged
        summary.update(status=status, bills_failed=failed_bills, bills_not_started=not_started,
                       stopped_early=breaker.reason, first_failure=breaker.first_failure)
    if regenerate_changelog:  # SYNC-304: hop counts (a changelog is one row per hop); other runs' summaries are unchanged
        summary.update({f"changelog_hops_{key}": sum(len(r.get(f"changelog_hops_{key}") or []) for r in results)
                        for key in ("planned", "regenerated", "kept_after_failure", "skipped_for_size")})
    logger.info(
        "session_pipeline_run_end",
        run_id=run_id,
        bills_considered=bills_considered,
        bills_processed=len(results) - not_started - ensure_failed,
        bills_ensure_failed=ensure_failed,
        truncated=truncated,
        # SYNC-283: what the listing saw, in the one line an operator reads to tell whether a bill could have been offered
        candidate_mode=candidate_mode_used,
        candidates_listed=_raw_listed(candidate_stats, bills_considered),
        unique_candidates=candidate_stats.get("unique_candidates"),
        duplicates_dropped=candidate_stats.get("duplicates_dropped"),
        pages_fetched=candidate_stats.get("pages_fetched"),
        api_reported_total_items=candidate_stats.get("api_reported_total_items"),
        duration_seconds=summary["duration_seconds"],
        peak_memory_mb=summary["peak_memory_mb"],
        bills_skipped_empty=summary["bills_skipped_empty"],
        bills_changelog_not_possible=summary["bills_changelog_not_possible"],
        artifacts_declined=summary["artifacts_declined"],
        artifacts_failed=summary["artifacts_failed"],
        **{k: v for k, v in summary.items() if k.startswith("claude_fallback") or k.startswith("skipped_empty_")
           or k.startswith("changelog_hops_")},
    )
    if not dry_run:
        await _alert_empty_skips(run_id, jurisdiction_iso2, session_code, bills_considered, skipped_by_reason, skipped_bills)
    _warn_if_listing_short(run_id, jurisdiction_iso2, session_code, candidate_stats, limit)
    if include_policy_statement:
        logger.info("session_pipeline_policy_statement_run_status", run_id=run_id, status=status, bills_failed=failed_bills,
                    bills_not_started=not_started, stopped_early=breaker.reason, first_failure=breaker.first_failure)
    return summary


# SYNC-289: a walk that skips many bills as empty looks like a normal run (a whole New York session would skip 99.9% and say
# only "bills_skipped_empty"). The run summary names up to 50 gov_ids per reason, and one alert goes out when the skipped share
# of the bills considered is ABOVE 10%; a run of fewer than 20 bills never alerts. Constants, as SYNC-241's limit is.
EMPTY_SKIP_LISTED_PER_REASON = 50
EMPTY_SKIP_ALERT_SHARE = 0.10
EMPTY_SKIP_ALERT_MIN_BILLS = 20
EMPTY_SKIP_ALERT_LISTED = 10
NO_TEXT_YET_REASON = "no_version"  # a shell with no stored version: shown on its own line, never counted toward the alert


def _empty_skip_report(results: list[dict]) -> tuple[dict, dict, int]:
    """(count per reason, reason -> up to 50 gov_ids in walk order, how many ids were left out) over the bills a run skipped
    as empty (`skipped_empty_bill`). Pure; the skip itself is decided in `_process_bill_inner`."""
    by_reason: dict[str, int] = {}
    bills: dict[str, list[str]] = {}
    more = 0
    for r in results:
        reason = r.get("skipped_empty_bill")
        if not reason:
            continue
        by_reason[reason] = by_reason.get(reason, 0) + 1
        listed = bills.setdefault(reason, [])
        if len(listed) < EMPTY_SKIP_LISTED_PER_REASON:
            listed.append(r.get("gov_id"))
        else:
            more += 1
    return by_reason, bills, more


async def _alert_empty_skips(run_id: str, jurisdiction_iso2: str, session_code: str, bills_considered: int,
                             by_reason: dict, bills: dict) -> None:
    """SYNC-289: one alert for a run whose REAL skipped-empty bills (every reason except `no_version`) are more than
    EMPTY_SKIP_ALERT_SHARE of `bills_considered`, when at least EMPTY_SKIP_ALERT_MIN_BILLS were considered. `no_version` shells
    (no stored version yet; Ramon 2026-12-23: a US bulk walk was 74% of them and alerted falsely every night) are not counted
    toward the share, only shown on their own "no text yet" line. The denominator stays `bills_considered`: the share answers
    "how much of this walk had a real problem". Alert only: what is skipped is unchanged. `post_alert` blocks, so it goes off
    the event loop; it must never fail the run."""
    no_text_yet = by_reason.get(NO_TEXT_YET_REASON, 0)
    real = {r: n for r, n in by_reason.items() if r != NO_TEXT_YET_REASON}
    skipped = sum(real.values())
    if bills_considered < EMPTY_SKIP_ALERT_MIN_BILLS or skipped <= EMPTY_SKIP_ALERT_SHARE * bills_considered:
        return
    first = [g for reason in real for g in bills[reason]][:EMPTY_SKIP_ALERT_LISTED]
    counts = ", ".join(f"{reason} {n}" for reason, n in sorted(real.items()))
    text = (f"LegBot run {run_id} for {jurisdiction_iso2.upper()} {session_code} skipped {skipped} of {bills_considered} bills "
            f"as empty ({skipped / bills_considered:.0%}): {counts}. First bills: {', '.join(first)}. Nothing was generated "
            f"for them: newest_text_pending = the newest version's text is not stored yet; text_not_exposed = the text is "
            f"stored but api-v3 does not show it (versions not placed); no_text = nothing to read. "
            f"No text yet (no stored version, not counted above): {no_text_yet}. The full "
            f"lists (up to 50 per reason) are in the run summary and the session_pipeline_run_end log line.")
    try:
        await asyncio.to_thread(post_alert, text, source="legbot.empty_skips", dedupe_key=f"legbot_empty_skips:{run_id}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("session_pipeline_empty_skips_alert_failed", run_id=run_id, error=str(exc))


def _warn_if_listing_short(run_id: str, jurisdiction_iso2: str, session_code: str, candidate_stats: dict,
                           limit: int | None) -> None:
    """SYNC-283: a whole-session listing (no limit) that holds fewer bills than api-v3 says the session has is a loud WARNING
    with both numbers. It cannot name the missing bills: they were never listed, and finding them would take a second full
    read; the per-bill lines (`session_pipeline_bill_skipped`) carry the gov_ids of the bills that were listed."""
    total = candidate_stats.get("api_reported_total_items")
    unique = candidate_stats.get("unique_candidates")
    if limit is not None or not isinstance(total, int) or isinstance(total, bool) or not isinstance(unique, int):
        return
    if unique < total:
        logger.warning("session_pipeline_candidates_short_of_api_total", run_id=run_id, jurisdiction_iso2=jurisdiction_iso2,
                       session_code=session_code, unique_candidates=unique, api_reported_total_items=total,
                       missing=total - unique, duplicates_dropped=candidate_stats.get("duplicates_dropped"))


def _raw_listed(candidate_stats: dict, bills_considered: int) -> int:
    """SYNC-283: bills api-v3's listing returned (before duplicates were dropped) when the listing says so; otherwise (a bulk or
    explicit-list run, which has no listing stats) the bills the run took on."""
    unique, dropped = candidate_stats.get("unique_candidates"), candidate_stats.get("duplicates_dropped")
    return unique + dropped if isinstance(unique, int) and isinstance(dropped, int) else bills_considered


def _log_bill_skipped(run_id: str | None, gov_id: str, reason: str, **extra) -> None:
    """SYNC-283: ONE line for a bill that was dropped before the per-bill ensure call, with its gov_id and the reason. Added
    beside the older, differently named events (`skipped_empty_bill`, `session_pipeline_ensure_bill_failed`, ...), which are
    unchanged. A bill that was never listed cannot be logged here: it never reached this code."""
    logger.info("session_pipeline_bill_skipped", run_id=run_id, gov_id=gov_id, reason=reason, **extra)


async def _check_changelog_regeneration_request(
    jurisdiction_iso2: str, session_code: str, artifact_types: list[str], include_org_research: bool,
    include_concept_statements: bool, include_policy_statement: bool, bill_candidates: list[dict] | None,
) -> None:
    """SYNC-304: a regeneration run is refused (ValueError, before any bill is read) unless it is exactly: bill_changelog alone,
    an explicit bill list, and a session api-v3 flags current for the jurisdiction (an empty answer = cannot tell = refused)."""
    if list(artifact_types) != ["bill_changelog"] or include_org_research or include_concept_statements or include_policy_statement:
        raise ValueError("regenerate_changelog needs artifact_types ['bill_changelog'] and no other step")
    if not bill_candidates:
        raise ValueError("regenerate_changelog needs an explicit, non-empty bill_candidates list: ddp-sync cannot read which "
                         "comparisons changed, so the caller names the bills")
    from ddp_sync.ingestion.sources.openstates import OpenStatesSource

    current = await OpenStatesSource().get_current_session_identifiers(jurisdiction_iso2)
    if session_code not in current:
        raise ValueError(f"regenerate_changelog is for a current session only: {session_code!r} is not one of "
                         f"{jurisdiction_iso2.upper()}'s current sessions ({current or 'could not be read'})")


async def _list_session_candidates(
    jurisdiction_iso2: str, session_code: str, limit: int | None, candidate_mode: str, artifact_types: list[str],
    include_policy_statement: bool, retry_failed: bool, dry_run: bool, broker_api_base: str | None,
    broker_api_token: str | None,
) -> tuple[list[dict], str, dict | None]:
    """SYNC-281: the run's candidate bills and how they were found: (candidates, mode used, candidate_stats). Up to limit + 1
    candidates come back (the caller computes `truncated` from the extra one).

    "bulk" asks the broker's needs-work list (see bulk_candidates.py). It answers only the bulk kinds of a run without a
    policy_statement step; for any other run it is not applicable, and a list that fails or does not reconcile is not
    trusted: both walk the whole session, as every run did before (`full_walk_fallback`; the failure is a WARNING). A dry run
    that walks the whole session also reads the bulk list (without walking the bills the broker lacks) so one dry run prints
    both numbers (`candidate_stats`)."""
    kinds = bulk_kinds_for(artifact_types)
    applicable = bool(kinds) and not include_policy_statement
    stats: dict | None = None
    listing: dict = {}  # SYNC-283: what the whole-session listing saw (pages, duplicates, api-v3's own total)

    async def full_walk() -> list[dict]:
        # Request limit + 1 so truncated is actually computable: if more than `limit` candidates come back, we know more
        # exist beyond what's considered, without misreporting a specific further count. SYNC-103: with no limit, every
        # candidate is considered and nothing is truncated.
        # SYNC-212: not while paused (api-v3 or the broker may be rebuilding); counted as held while it runs
        return await run_pause.light_read(list_current_session_bill_candidates(
            jurisdiction_iso2, session_code=session_code, limit=None if limit is None else limit + 1,
            listing_stats=listing))

    if candidate_mode == "bulk" and applicable:
        try:
            built = await run_pause.light_read(build_bulk_candidates(
                jurisdiction_iso2, session_code, kinds, retry_failed=retry_failed,
                broker_api_base=broker_api_base, broker_api_token=broker_api_token))
            return built.candidates if limit is None else built.candidates[:limit + 1], "bulk", built.stats
        except Exception as exc:  # noqa: BLE001 - never an empty or partial list: the whole session is walked instead
            logger.warning("bulk_candidates_failed_full_walk_fallback", jurisdiction_iso2=jurisdiction_iso2,
                           session_code=session_code, error=str(exc), error_type=type(exc).__name__)
            walked = await full_walk()
            return walked, "full_walk_fallback", {"fallback_reason": str(exc), **listing}
    if candidate_mode == "bulk":
        logger.info("bulk_candidates_not_applicable_full_walk", jurisdiction_iso2=jurisdiction_iso2, session_code=session_code)
        walked = await full_walk()
        return walked, "full_walk_fallback", {"fallback_reason": "bulk_not_applicable", **listing}
    candidates = await full_walk()
    if dry_run and applicable:
        try:
            built = await run_pause.light_read(build_bulk_candidates(
                jurisdiction_iso2, session_code, kinds, retry_failed=retry_failed, walk_missing=False,
                broker_api_base=broker_api_base, broker_api_token=broker_api_token))
            stats = built.stats
        except Exception as exc:  # noqa: BLE001 - the numbers are a measurement, never a reason to fail the dry run
            stats = {"bulk_error": str(exc)}
    return candidates, "full_sweep", {**(stats or {}), **listing} or None


async def _polled_bill_ids(jurisdiction_iso2: str, broker_api_base: str | None, broker_api_token: str | None) -> set[str]:
    """SYNC-185: the run's polled bills, read once at its start. A broker that cannot answer marks none: the run goes
    on in plain turns, never fails for it."""
    try:
        polled = await list_polled_bill_ids(
            jurisdiction_iso2, broker_api_base=broker_api_base, broker_api_token=broker_api_token
        )
    except Exception as exc:  # noqa: BLE001 -- before the run's own try: anything here must not fail or strand the run
        logger.warning("session_pipeline_polled_bills_unavailable", jurisdiction=jurisdiction_iso2, error=str(exc))
        return set()
    logger.info("session_pipeline_polled_bills", jurisdiction=jurisdiction_iso2, polled=len(polled))
    return polled


async def run_single_bill_full(
    *,
    bill_openstates_id: str,
    jurisdiction_iso2: str,
    session_code: str,
    gov_id: str,
    bill_source: str,
    artifact_types: list[str] | None,
    include_org_research: bool,
    include_concept_statements: bool,
    include_policy_statement: bool = False,
    retry_failed: bool,
    dry_run: bool = False,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
    request_id: str | None = None,
    redo: dict | None = None,
    force_org_research: bool = False,
) -> dict:
    """Run every requested artifact type (default: all of
    ALL_ARTIFACT_TYPES) plus optional org research and concept-statement
    generation for ONE caller-specified bill, in a single call -- SYNC-15
    (include_concept_statements added SYNC-31).

    SYNC-140: an EMPTY artifact_types is allowed when include_org_research is true: organization research
    alone, no result type regenerated. With research off an empty list is still refused. Research is skipped
    as "already_researched" for a bill that has been researched before (that gate is per bill, not per version)
    unless the caller sets force_org_research (SYNC-204: a staff request for one bill; it needs
    include_org_research, skips the gate and the broker's status read, and the result carries
    org_research_forced). The session pipeline never sets it, so a big batch still skips researched bills.
    The broker writes one finding per (bill version, organization, position, citation) as an upsert, so a
    second run adds new organizations and updates the ones it re-checks, not duplicates.

    SYNC-203: the run registers with services.activity while it works, so `ddp-sync status` lists it and says
    a restart is not safe.

    request_id / redo (SYNC-140; ddp-agents docs/reference/legbot-redo-contract.md): the caller's id for this
    request and, for a staff redo of one result, its reason and note. They belong to ONE LegBot task (LegBot
    keeps ids per bot, so one id cannot cover several types), so they need exactly one artifact type, and not
    bill_changelog, which is one task per version change. redo needs a request_id. A rejected row is already
    regenerated (SYNC-115); nothing here forces a present result to be redone.

    The single-bill counterpart to run_legbot_pipeline: that function lists
    candidates across a whole jurisdiction/session and loops _process_bill
    over each; this function skips the listing step entirely and calls
    _process_bill directly with one caller-built candidate, since the caller
    already knows exactly which bill they want. Reuses _process_bill's
    existing coverage-check skip logic unchanged -- this is not a
    force-regenerate mode, already-present artifacts are still skipped.

    artifact_types: None means "all of them" (ALL_ARTIFACT_TYPES) -- the
    one place in this module a missing value gets a real default rather than
    being rejected, since "run everything for this bill" is this function's
    whole reason to exist. An empty list is still rejected, same as
    run_legbot_pipeline, since that's never a meaningful request either way.

    gov_id: required, not derived from bill_openstates_id -- _process_bill's
    coverage check (get_bill_artifacts) is keyed by (jurisdiction, session,
    gov_id), not by bill_openstates_id alone, so this can't be skipped or
    inferred without an extra lookup this function deliberately avoids (the
    caller already has this from wherever they got bill_openstates_id).

    Raises:
        ValueError: bill_openstates_id/jurisdiction_iso2/session_code/gov_id/
            bill_source empty, or artifact_types contains an unrecognized
            type -- same signature-hygiene discipline as run_legbot_pipeline.

    Returns:
        _process_bill's own per-bill result dict (see run_legbot_pipeline's
        docstring for its shape) plus "run_id".
    """
    if not bill_openstates_id:
        raise ValueError("bill_openstates_id is required")
    if not jurisdiction_iso2:
        raise ValueError("jurisdiction_iso2 is required")
    if not session_code:
        raise ValueError("session_code is required")
    if not gov_id:
        raise ValueError("gov_id is required")
    if not bill_source:
        raise ValueError("bill_source is required")

    resolved_artifact_types = (
        list(ALL_ARTIFACT_TYPES) if artifact_types is None else artifact_types
    )
    if not resolved_artifact_types and not include_org_research:
        raise ValueError("artifact_types must be non-empty unless include_org_research is true")
    if force_org_research and not include_org_research:
        raise ValueError("force_org_research needs include_org_research")
    unrecognized = set(resolved_artifact_types) - ALL_ARTIFACT_TYPES
    if unrecognized:
        raise ValueError(f"Unrecognized artifact_types: {sorted(unrecognized)}")
    if redo is not None and request_id is None:
        raise ValueError("redo needs a request_id")
    if request_id is not None:
        if len(resolved_artifact_types) != 1:
            raise ValueError("request_id and redo belong to one LegBot task: send exactly one artifact type")
        if resolved_artifact_types == ["bill_changelog"]:
            raise ValueError(
                "request_id and redo are not supported for bill_changelog yet: it is generated once per "
                "version change, so one request id cannot cover it"
            )

    run_id = str(uuid.uuid4())
    logger.info(
        "single_bill_full_run_start",
        run_id=run_id,
        bill_openstates_id=bill_openstates_id,
        jurisdiction_iso2=jurisdiction_iso2,
        session_code=session_code,
        gov_id=gov_id,
        artifact_types=resolved_artifact_types,
        include_org_research=include_org_research,
        include_concept_statements=include_concept_statements,
        include_policy_statement=include_policy_statement,
        dry_run=dry_run,
        request_id=request_id,
        redo_reason=(redo or {}).get("reason"),
        force_org_research=force_org_research,
    )
    # SYNC-203: visible to `ddp-sync status` while it runs (and a restart is not "safe" meanwhile), like a session run.
    activity.start(run_id, "LegBot single-bill run", started_by="trigger", jurisdiction=jurisdiction_iso2,
                   session=session_code, total=1, detail=f"{gov_id} (dry run)" if dry_run else gov_id)

    candidate = {
        "gov_id": gov_id,
        "bill_openstates_id": bill_openstates_id,
        "live_url_fallback": bill_source,
    }
    try:
        activity.bill_started(run_id, gov_id)
        result = await _process_bill(
            candidate,
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
            artifact_types=resolved_artifact_types,
            include_org_research=include_org_research,
            include_concept_statements=include_concept_statements,
            include_policy_statement=include_policy_statement,
            dry_run=dry_run,
            retry_failed=retry_failed,
            run_id=run_id,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
            force_org_research=force_org_research,
            report_unresolved_version=True,  # SYNC-288
            requested_via="staff single-bill run",
            **({"request_id": request_id, "redo": redo} if request_id is not None else {}),
        )
        activity.bill_finished(run_id, gov_id, _bill_outcome(result))
    except BaseException as exc:  # anything after `start`, a crash or a cancelled request, must not stay "running"
        activity.finish(run_id, "failed", error=type(exc).__name__)
        raise
    activity.finish(run_id, "done" if not result.get("error") else "failed", error=result.get("error"))
    result["run_id"] = run_id
    logger.info("single_bill_full_run_end", run_id=run_id, **{k: v for k, v in result.items() if k != "run_id"})
    return result




# SYNC-245: the broker answers 400 "No LegislativeSession found" to a caller that races the session row's first creation
# (BROKER-718). Waits before retry 1, 2 and 3, the same shape as `jev_client._RETRY_DELAYS`: a blip, not an outage.
_ENSURE_RETRY_DELAYS = (2.0, 5.0, 10.0)
_NO_SESSION_400 = "(400)"
_NO_SESSION_TEXT = "No LegislativeSession found"


async def _ensure_retry_sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)  # one name for tests to replace, so none of them waits


async def _ensure_bill_exists_retrying(**kwargs) -> dict:
    """SYNC-245: `ensure_bill_exists`, asked again (after `_ENSURE_RETRY_DELAYS`) only when the broker answered that one 400.
    Any other error, and the same 400 after the last retry, is raised as before."""
    for delay in _ENSURE_RETRY_DELAYS:
        try:
            return await ensure_bill_exists(**kwargs)
        except BrokerClientError as exc:
            if _NO_SESSION_400 not in str(exc) or _NO_SESSION_TEXT not in str(exc):
                raise
            logger.warning("session_pipeline_ensure_bill_retry", gov_id=kwargs.get("gov_id"), wait_seconds=delay, error=str(exc))
        await _ensure_retry_sleep(delay)
    return await ensure_bill_exists(**kwargs)


def _ensure_failed(bill_result: dict) -> bool:
    """SYNC-245: the broker refused to ensure this bill, so nothing was generated for it."""
    return str(bill_result.get("error") or "").startswith("ensure_failed")


def _failure_source(exc: BaseException) -> str:
    """SYNC-196: which dependency a policy_statement failure came from, for the run's stop-early rule."""
    if isinstance(exc, JevError):
        return "jev"
    if isinstance(exc, BrokerClientError):
        return "broker"
    if isinstance(exc, LegBotDispatchError):
        return "legbot"
    return "other"


class _RunBreaker:
    """SYNC-196: the stop-early rule of one policy_statement run. A bill that fails on a dependency (`dependency_failure`)
    extends a streak of the same source; any bill without one resets it; `limit` in a row trips it (0 = never). Once tripped,
    bills not yet started are not started (`_process_or_skip`); bills already finished stay written, and a re-run offers
    only statements with no match row, so nothing is repeated or duplicated."""

    def __init__(self, limit: int):
        self.limit = limit
        self.source: str | None = None
        self.streak = 0
        self.failed = 0
        self.reason: str | None = None
        self.first_failure: str | None = None

    @property
    def tripped(self) -> bool:
        return self.reason is not None

    def record(self, bill_result: dict) -> bool:
        """Count one finished bill; True when this bill tripped the rule."""
        if bill_result.get("not_started"):
            return False
        source = bill_result.get("dependency_failure")
        if source is None:
            self.source, self.streak = None, 0
            return False
        self.failed += 1
        if self.first_failure is None:
            detail = bill_result.get("policy_statement_skipped_reason") or bill_result.get("error") or ""
            self.first_failure = f"{source}: {detail}"[:300]
        self.streak = self.streak + 1 if source == self.source else 1
        self.source = source
        if self.limit and self.streak >= self.limit and not self.tripped:
            self.reason = f"{source} failed {self.streak} bills in a row"
            return True
        return False


def _not_started_result(candidate: dict, reason: str | None) -> dict:
    """SYNC-196: the result of a bill the run never started because it had stopped early."""
    return {"gov_id": candidate.get("gov_id"), "bill_openstates_id": candidate.get("bill_openstates_id"),
            "not_started": True, "stopped_early": reason, "dependency_failure": None, "error": None}


async def _process_or_skip(breaker: _RunBreaker, candidate: dict, **kwargs) -> dict:
    if breaker.tripped:
        return _not_started_result(candidate, breaker.reason)
    return await _process_bill(candidate, **kwargs)


async def _alert_run_stopped(breaker: _RunBreaker, jurisdiction_iso2: str, session_code: str, run_id: str) -> None:
    """SYNC-196: one alert when a run stops early (the dedupe key is the state and session, as for the archive alerts).
    `post_alert` blocks, so it goes off the event loop; it must never fail the run."""
    text = (f"A policy_statement run for {jurisdiction_iso2.upper()} {session_code} stopped early: {breaker.reason}. "
            f"First failure: {breaker.first_failure}. Bills that finished are kept; re-run the same bills when it is back "
            f"(only statements without a match row are offered). Run {run_id}.")
    try:
        await asyncio.to_thread(post_alert, text, source="policy_statement.run_stopped",
                                dedupe_key=f"policy_statement_run_stopped:{jurisdiction_iso2.upper()}:{session_code}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("session_pipeline_run_stopped_alert_failed", run_id=run_id, error=str(exc))


# AGENTS-271: on 2026-11-26 a Colima relink left two CAMS tasks at "running"; both bill slots waited on them, nothing was
# written for 29 min 43 s, and the run record's `updated_at` kept moving, so nothing looked wrong. Alert only: nothing is
# cancelled or restarted (ddp-sync's own 1,800 s inference timeout still ends the wait).
NO_PROGRESS_ALERT_SECONDS = 600
NO_PROGRESS_CHECK_SECONDS = 60


async def _watch_no_progress(run_id: str, jurisdiction_iso2: str, session_code: str, *,
                             alert_after: float = NO_PROGRESS_ALERT_SECONDS,
                             interval: float = NO_PROGRESS_CHECK_SECONDS) -> None:
    """One alert per quiet stretch when a run with bills in flight has finished no artifact and no bill for `alert_after`
    seconds. A run with nothing in flight (queued behind another run's bills, SYNC-185) is not quiet, it is waiting its turn.
    A later stretch, after progress resumed, alerts again. Never raises; ends when cancelled."""
    alerted_at = None  # the `last_progress_ts` the alert was for
    while True:
        await asyncio.sleep(interval)
        try:
            entry = activity.snapshot(run_id)
            if entry is None or not entry["current"]:
                continue
            quiet = activity.clock() - entry["last_progress_ts"]
            if quiet < alert_after or alerted_at == entry["last_progress_ts"]:
                continue
            text = (f"LegBot run {run_id} for {jurisdiction_iso2.upper()} {session_code} is still running but has written "
                    f"nothing for {int(quiet // 60)} min. Bills in flight: {', '.join(entry['current'])}. Likely cause: "
                    f"CAMS tasks stuck at 'running' (AGENTS-271). Nothing was stopped; ddp-sync's own 1,800 s timeout "
                    f"ends each wait.")
            logger.warning("session_pipeline_no_progress", run_id=run_id, quiet_seconds=int(quiet), bills=entry["current"])
            await asyncio.to_thread(post_alert, text, source="legbot.no_progress",
                                    dedupe_key=f"legbot_no_progress:{run_id}")
            alerted_at = entry["last_progress_ts"]  # only once it was sent: a failed send is tried again at the next check
        except Exception as exc:  # noqa: BLE001 -- an alert must never touch the run
            logger.warning("session_pipeline_no_progress_alert_failed", run_id=run_id, error=str(exc))


def _bill_outcome(bill_result: dict) -> str:
    """SYNC-178: one bill's result as `ddp-sync status` counts it: "failed" (an error or a failed result type),
    "generated" (LegBot wrote at least one result type), else "skipped" (nothing was needed)."""
    if bill_result.get("skipped_empty_bill"):  # SYNC-241: an empty shell is a skip, whatever else the result holds
        return "skipped"
    if (bill_result.get("error") or bill_result.get("artifacts_failed") or bill_result.get("policy_statement_failed")
            or bill_result.get("all_not_applicable_with_text")):
        return "failed"
    if bill_result.get("artifacts_generated") or bill_result.get("policy_statement_statements"):
        return "generated"
    if bill_result.get("artifacts_declined"):  # SYNC-248: LegBot declined every piece it was asked: not a failure, not a skip
        return "declined"
    return "skipped"
