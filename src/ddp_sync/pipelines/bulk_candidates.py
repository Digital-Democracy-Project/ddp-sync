"""SYNC-281: the bulk candidate list of a LegBot session run.

The old session run listed every bill of the session and checked each one (3 to 4 calls, about 0.57 s per bill beside another
run: NJ 11,875 and US 20,988 bills took hours while about 0.3 % needed work). `build_bulk_candidates` asks the broker ONE paged
question instead ("which bills of this session lack an artifact for their latest version", BROKER-921,
`GET /api/bill-artifacts/needs-work/`) and the run works only on that list.

Principle: the list may include a bill the per-bill rules then skip (one light read), but must never leave out one they would
work on. So `_process_bill_inner`'s rules are untouched and still run for every listed bill (the safety net), and:
  * the answer is reconciled (`bills_up_to_date + bills_listed_total == session_bills_in_broker`) and compared with api-v3's own
    bill count for the session; a bill the broker does not hold has no row to list, so those bills are found by listing
    api-v3's bills and subtracting the ones the broker answered about (they are walked the old way);
  * any failure (a 404 from a broker without the route, a timeout, a mismatch) raises `BulkCandidatesError`; the caller falls
    back to the full walk with a loud warning (`candidate_mode: "full_walk_fallback"`);
  * a periodic full sweep (decided in `scraper_triggered_legbot`) still walks every bill, and each bulk run re-checks
    `bill_artifact_bulk_audit_bills` random bills it left out (`bulk_candidate_under_inclusion`).
Only the eight non-changelog kinds are asked for. A bill that lacks only a `bill_changelog` or concept statements is found by
the full sweep (a NEW version of a bill makes the eight kinds missing, so it is listed, and then every rule runs for it).
Stale model/prompt pins are not in the list (SYNC-205: a redo is state by state, on request).

No state is named here; one rule for every state (SYNC-157).
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

import structlog

from ddp_sync.config import get_settings
from ddp_sync.services.broker_client import (
    BrokerClientError,
    artifact_counts_as_present,
    get_bill_artifacts,
    list_bill_artifacts_needs_work,
)
from ddp_sync.services.local_openstates_client import (
    count_current_session_bills,
    list_current_session_bill_candidates,
    list_latest_versions,
)
from ddp_sync.services.openstates_route import api_v3

logger = structlog.get_logger()

# The default kinds of the route: every per-version artifact the nightly run writes, except bill_changelog (a later phase: the
# exact compare_version pair check stays the per-bill rule, SYNC-45).
BULK_KINDS = (
    "bill_summary", "bill_impact_analysis", "bill_pros_cons", "bill_vote_yes_frame", "bill_vote_no_frame",
    "bill_supporting_orgs", "bill_opposing_orgs", "bill_topics",
)
BROKER_PAGE_LIMIT = 1000  # the route's maximum
MAX_BROKER_PAGES = 200  # a runaway cursor must end in an error, not an endless loop (US 119 is about 21 pages)
# Bills move between two pages of one answer, so the counts may differ a little; more than this is a broken answer.
RECONCILE_TOLERANCE = 0.005
RECONCILE_MIN_ABSOLUTE = 5
# Labelled estimates in the dry-run line (measured: SYNC-281's scoping note, 2026-12-21).
ESTIMATE_SECONDS_PER_PAGE = 1.0
ESTIMATE_SECONDS_PER_BILL = 0.6


class BulkCandidatesError(RuntimeError):
    """The bulk list could not be built or did not reconcile: the caller falls back to the full walk."""


@dataclass
class BulkCandidates:
    candidates: list[dict]
    stats: dict
    covered: list[dict] = field(default_factory=list)


def bulk_kinds_for(artifact_types: list[str]) -> list[str]:
    """The bulk kinds this run asks for (in the route's order). Empty = the bulk list cannot answer for this run."""
    return [kind for kind in BULK_KINDS if kind in artifact_types]


def _bare_id(raw: str) -> str:
    return str(raw or "").rsplit("/", 1)[-1]


def _candidate(gov_id: str, bill_openstates_id: str, session_code: str) -> dict:
    # Same shape as list_current_session_bill_candidates; no live_url_fallback, like a caller-supplied bill list.
    return {"gov_id": gov_id, "bill_openstates_id": bill_openstates_id, "session_code": session_code,
            "live_url_fallback": ""}


def _effective_needs(needs: list[dict], retry_failed: bool) -> list[dict]:
    """The per-bill rule, applied to the route's answer: a `failed` row (a decline is one) counts as done unless
    `retry_failed`; missing, rejected and unknown_version always need a look (the per-bill rules decide)."""
    return [n for n in needs if n.get("reason") != "failed" or retry_failed]


def _tolerance(total: int) -> int:
    return max(RECONCILE_MIN_ABSOLUTE, int(total * RECONCILE_TOLERANCE))


def _header_int(page: dict, key: str) -> int:
    value = page.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise BulkCandidatesError(f"the needs-work answer has no usable {key}: {value!r}")
    return value


async def _read_broker_rows(jurisdiction: str, session_code: str, kinds: list[str], base: str | None,
                            token: str | None) -> tuple[list[dict], dict, int]:
    """Every page of the needs-work list (with the up-to-date bills too). Returns (rows, first page's header counts, pages)."""
    rows: list[dict] = []
    header: dict | None = None
    after, pages = 0, 0
    while True:
        pages += 1
        if pages > MAX_BROKER_PAGES:
            raise BulkCandidatesError(f"the needs-work list did not end after {MAX_BROKER_PAGES} pages")
        try:
            page = await list_bill_artifacts_needs_work(
                jurisdiction=jurisdiction, session_code=session_code, kinds=kinds, after=after, limit=BROKER_PAGE_LIMIT,
                include_covered=True, broker_api_base=base, broker_api_token=token)
        except BrokerClientError as exc:
            raise BulkCandidatesError(f"needs-work read failed: {exc}") from exc
        if header is None:
            header = {k: _header_int(page, k) for k in ("session_bills_in_broker", "bills_up_to_date", "bills_listed_total")}
        rows.extend(page["results"])
        next_after = page.get("next_after")
        if next_after is None:
            return rows, header, pages
        if not isinstance(next_after, int) or next_after <= after:
            raise BulkCandidatesError(f"the needs-work cursor did not advance (after={after}, next_after={next_after!r})")
        after = next_after


def _reconcile(header: dict, listed_seen: int, covered_seen: int) -> None:
    """The broker's own counts must add up, and must match the rows it sent."""
    in_broker, up_to_date, listed = (header[k] for k in ("session_bills_in_broker", "bills_up_to_date", "bills_listed_total"))
    tolerance = _tolerance(in_broker)
    if abs((up_to_date + listed) - in_broker) > tolerance:
        raise BulkCandidatesError(
            f"needs-work does not reconcile: up_to_date {up_to_date} + listed {listed} != session_bills_in_broker {in_broker}")
    # The listed bills are the work set and are rare, so a percentage of the session could be all of them: fewer rows than
    # the broker says it listed is never tolerated (more rows are only over-inclusion). The up-to-date count may drift a little.
    if listed_seen < listed or abs(covered_seen - up_to_date) > tolerance:
        raise BulkCandidatesError(
            f"needs-work rows do not match its counts: rows listed {listed_seen} / up to date {covered_seen} vs "
            f"bills_listed_total {listed} / bills_up_to_date {up_to_date}")


def _same_version(broker_row: dict, upstream: dict) -> bool:
    """The broker's latest (note, date) equals api-v3's. A date compares by its first ten characters (a date or a datetime)."""
    note_a, note_b = str(broker_row.get("version_note") or "").strip().lower(), str(upstream.get("note") or "").strip().lower()
    date_a, date_b = str(broker_row.get("version_date") or "")[:10], str(upstream.get("date") or "")[:10]
    return note_a == note_b and date_a == date_b


async def _pair_with_upstream(jurisdiction: str, session_code: str, covered: list[dict]) -> list[dict] | None:
    """SYNC-281 (flag): the up-to-date bills whose latest api-v3 version (OPEN-1788) differs from the broker's, so a version
    the broker has not seen is a candidate (`upstream_newer`). None when api-v3 could not answer (the pairing is skipped,
    never a reason to fail the run)."""
    try:
        api_base, api_key = api_v3(get_settings(), jurisdiction)
    except Exception as exc:  # noqa: BLE001 - an additive step: no route means no pairing
        logger.warning("bulk_candidates_upstream_pairing_unavailable", jurisdiction=jurisdiction, error=str(exc))
        return None
    latest = await list_latest_versions(jurisdiction, session_code, api_base=api_base, api_key=api_key)
    if latest is None:
        logger.warning("bulk_candidates_upstream_pairing_unavailable", jurisdiction=jurisdiction,
                       error="api-v3 latest-versions could not be read")
        return None
    return [row for row in covered
            if _bare_id(row["bill_openstates_id"]) in latest
            and not _same_version(row, latest[_bare_id(row["bill_openstates_id"])])]


async def _audit_left_out(jurisdiction: str, session_code: str, kinds: list[str], left_out: list[dict], sample: int,
                          retry_failed: bool, base: str | None, token: str | None) -> tuple[int, list[dict]]:
    """Re-check `sample` random bills the bulk list did NOT include with the per-bill coverage rule (the same status read and
    `artifact_counts_as_present`, `failed` only with retry_failed). Read-only. Returns (checked, the under-included rows):
    the caller adds those to this run's candidates (the per-bill rules then decide) besides the warning."""
    if sample <= 0 or not left_out:
        return 0, []
    checked, under = 0, []
    for row in random.sample(left_out, min(sample, len(left_out))):
        try:
            coverage = await get_bill_artifacts(jurisdiction=jurisdiction, session_code=session_code, gov_id=row["gov_id"],
                                                broker_api_base=base, broker_api_token=token)
        except BrokerClientError:
            continue  # a bill that could not be read proves nothing either way
        checked += 1
        existing = coverage["artifacts"] if coverage else {}
        for kind in kinds:
            entry = existing.get(kind)
            if entry is None or not artifact_counts_as_present(entry) or (entry.get("status") == "failed" and retry_failed):
                under.append(row)
                break
    if under:
        logger.warning("bulk_candidate_under_inclusion", bills=len(under), checked=checked, jurisdiction=jurisdiction,
                       session_code=session_code, gov_ids=[r["gov_id"] for r in under[:10]])
    return checked, under


async def build_bulk_candidates(
    jurisdiction: str, session_code: str, kinds: list[str], *, retry_failed: bool, walk_missing: bool = True,
    broker_api_base: str | None = None, broker_api_token: str | None = None,
) -> BulkCandidates:
    """The bills of one session the run must look at, from the broker's needs-work list (see the module docstring), plus the
    bills the broker does not hold (`walk_missing`; a stats-only dry run passes False and just counts them), plus, behind
    `bill_artifact_upstream_pairing_enabled`, the bills with a newer upstream version. Raises `BulkCandidatesError` (or
    whatever the api-v3 reads raise) when the list cannot be trusted; the caller falls back to the full walk."""
    settings = get_settings()
    started = time.monotonic()
    try:
        per_bill_count = await count_current_session_bills(jurisdiction, session_code=session_code)
    except Exception as exc:
        raise BulkCandidatesError(f"api-v3 bill count failed: {exc}") from exc

    rows, header, pages = await _read_broker_rows(jurisdiction, session_code, kinds, broker_api_base, broker_api_token)
    candidates: list[dict] = []
    covered: list[dict] = []
    known: set[str] = set()
    listed_seen = covered_seen = 0
    for row in rows:
        bill_id = _bare_id(row.get("bill_openstates_id"))
        if not bill_id or not row.get("gov_id"):
            raise BulkCandidatesError("the needs-work list has a bill with no id or gov_id")
        if bill_id in known:
            continue  # the same bill on two pages (a cursor moved under us): kept once
        known.add(bill_id)
        needs = row.get("needs") or []
        if needs:
            listed_seen += 1
        else:
            covered_seen += 1
        if _effective_needs(needs, retry_failed):
            candidates.append(_candidate(row["gov_id"], bill_id, session_code))
        else:
            covered.append({**row, "bill_openstates_id": bill_id})
    _reconcile(header, listed_seen, covered_seen)

    # Bills api-v3 lists that the broker holds no row for cannot be on the broker's list: found by listing api-v3's bills
    # (the old lister, no per-bill checks) and taking away every bill the broker answered about.
    not_in_broker = max(0, per_bill_count - header["session_bills_in_broker"])
    missing_added = 0
    if not_in_broker and walk_missing:
        for bill in await list_current_session_bill_candidates(jurisdiction, session_code=session_code, limit=None):
            if bill["bill_openstates_id"] not in known:
                candidates.append(bill)
                missing_added += 1

    upstream_newer: int | None = None
    if settings.bill_artifact_upstream_pairing_enabled:
        newer = await _pair_with_upstream(jurisdiction, session_code, covered)
        if newer is not None:
            upstream_newer = len(newer)
            newer_ids = {row["bill_openstates_id"] for row in newer}
            candidates.extend(_candidate(row["gov_id"], row["bill_openstates_id"], session_code) for row in newer)
            covered = [row for row in covered if row["bill_openstates_id"] not in newer_ids]

    audited, under_rows = await _audit_left_out(jurisdiction, session_code, kinds, covered, settings.bill_artifact_bulk_audit_bills,
                                           retry_failed, broker_api_base, broker_api_token)
    candidates.extend(_candidate(row["gov_id"], row["bill_openstates_id"], session_code) for row in under_rows)
    under = len(under_rows)
    bulk_size = len(candidates)
    stats = {
        "per_bill_count": per_bill_count, "bulk_size": bulk_size, "session_bills_in_broker": header["session_bills_in_broker"],
        "bills_up_to_date": header["bills_up_to_date"], "bills_listed_total": header["bills_listed_total"],
        "not_in_broker": not_in_broker, "not_in_broker_walked": missing_added, "upstream_newer": upstream_newer,
        "kinds": list(kinds), "broker_pages": pages, "audited": audited, "audit_under_included": under,
        "list_seconds": round(time.monotonic() - started, 1),
        # estimates, not measurements: pages x about 1 s; the listed bills then cost the old per-bill price
        "estimate_bulk_seconds": round(pages * ESTIMATE_SECONDS_PER_PAGE + bulk_size * ESTIMATE_SECONDS_PER_BILL),
        "estimate_per_bill_seconds": round(per_bill_count * ESTIMATE_SECONDS_PER_BILL),
        "estimate_basis": "estimate: pages x 1 s, bills x 0.6 s",
    }
    return BulkCandidates(candidates=candidates, stats=stats, covered=covered)
