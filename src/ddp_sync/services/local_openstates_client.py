"""Local api-v3 archived-text lookup — ddp-infra's
PLAN-bill-document-provenance.md, Phase 8's "Real gap found 2026-07-29/30:
bill_source is always a live-fetched URL, never the archive Phase 1 already
saved" (design decided 2026-07-30).

ddp-open-states permanently archives the full extracted text of every bill
version it scrapes (BillVersionDocument.raw_text, live in production since
2026-07-25). Until OPEN-13 (Digital-Democracy-Project/api-v3#2, merged
2026-07-30, commit 0683aa23) shipped, nothing outside ddp-open-states itself
could read that text back out — every caller, including this pipeline, had
to resolve a live document URL and hand it to LegBot, which re-downloaded
and re-extracted the identical document from scratch on every dispatch.
OPEN-13 exposes that already-archived raw_text on api-v3's single-bill
detail route; this module is the one, narrow client that reads it.

Deliberately NOT the site-wide OPENSTATES_API_BASE cutover
PLAN-local-openstates-migration.md scopes (Pinecone re-keying, VoteBot,
universal ingestion) — that's a much bigger, explicitly out-of-scope
migration. This mirrors ddp-broker-py's own existing shape for "a small,
second client pointed at a local OpenStates instance for one purpose"
(DDPOpenStates / OpenStatesService._get_client_for_jurisdiction,
fetch/interfaces/OpenStates/openstates_service.py:1282-1296) without reusing
any of that (different repo, different auth) — just the same shape.

SYNC-6 (2026-08-11) added a second, narrower reuse of that same shape:
BillSyncService.fetch_bill_from_openstates() (pipelines/bill_sync.py) now
also routes to settings.local_openstates_api_base/local_openstates_api_key
directly (not through this module — different endpoint shape,
/bills/{jurisdiction}/{session}/{bill_id} vs this module's
/bills/ocd-bill/{uuid}), but only for jurisdictions listed in
settings.ddp_openstates_jurisdictions, mirroring
_get_client_for_jurisdiction() itself rather than this module's narrower
archived-text lookup. Still not the universal cutover this docstring
originally disclaimed — just one more jurisdiction-scoped caller of the
same local replica.

Caveat inherited directly from OPEN-13's own scope (api-v3/api/bills.py's
BillPagination.postprocess_includes): raw_text is only populated for a
bill's *latest* version, and only on this single-bill detail endpoint
(never the paginated /bills list/search endpoint). That's sufficient for
bill_summary/bill_pros_cons/bill_impact_analysis/bill_vote_yes_frame/
bill_vote_no_frame/bill_supporting_orgs/bill_opposing_orgs, which only need
a bill's current text — use get_archived_bill_text for those.

bill_changelog needs the *prior* version's text plus a diff, not just
get_archived_bill_text's latest-only raw_text — use
get_archived_changelog_inputs below instead, which reads api-v3's
extended response (ddp-infra "excellent news" fix, 2026-07-30):
diff_from_previous_version is precomputed and permanently stored by
openstates-core's archive_bill_versions() at scrape time (2026-07-20), and
api-v3 now surfaces it, plus the immediately-previous version's own
raw_text, on the same single-bill detail endpoint.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime
from typing import Literal, NamedTuple

import httpx
import structlog

from ddp_sync.config import get_settings
from ddp_sync.services.openstates_route import NoOpenStatesRoute, api_v3

logger = structlog.get_logger()

# Same-box call (Mac Studio, alongside CAMS/LegBot per cams_base_url's own
# convention) -- not a WireGuard hop, so this stays short. A slow/hung local
# api-v3 shouldn't stall bill_source resolution for long before falling back.
_REQUEST_TIMEOUT_SECONDS = 10.0


class CandidateListError(RuntimeError):
    """api-v3 could not list a session's bills (unreachable, rejected, or not JSON). Raised, never turned into an empty
    list, so a run cannot report `bills_considered: 0` for a session it never read (SYNC-244)."""


def _route(jurisdiction: str | None = None) -> tuple[str, str] | None:
    """`(base, key)` of THIS host's api-v3 from `openstates_route.api_v3` (SYNC-157), or None when it has none (already
    alerted once by the route). The per-bill readers use it because they are never-raise optimisations (SYNC-244): on EC2
    `local_openstates_api_base` is the container's own localhost, the real api-v3 is `rds_openstates_api_base`."""
    try:
        return api_v3(get_settings(), jurisdiction)
    except NoOpenStatesRoute:
        return None


def _auth_headers(api_key: str | None) -> dict[str, str]:
    """The api-v3 key as the `x-api-key` header, or nothing when there is none (SYNC-68). Never put it in the
    query string: httpx logs the full url at INFO, so `?apikey=` wrote the real key into every log sink on
    every call. api-v3's `apikey_auth` accepts either form."""
    return {"x-api-key": api_key} if api_key else {}

# SYNC-66: a real production connection hiccup dropped an entire archive run's worth of
# new content from ever reaching LegBot -- the same call, re-tried moments later from the
# same container, succeeded immediately (see resolve_touched_sessions' own docstring).
# Bounded to a small, fixed retry rather than a configurable setting: this addresses one
# specific, confirmed-transient failure mode for one internal call, not a tunable
# operational knob an operator needs to reach for. 3 attempts / a 2s gap is enough to ride
# out a momentary blip without meaningfully delaying archive-completion's own hook (which
# already runs after the archive job itself has finished).
_RESOLVE_SESSIONS_MAX_ATTEMPTS = 3
_RESOLVE_SESSIONS_RETRY_BACKOFF_SECONDS = 2.0


# SYNC-241: the ONE rule for "this bill has text LegBot can read". A bill shell (no version, no text, or a text of page
# markers and a few characters) must never cost a LegBot task or a row. The limit is a content rule, never a label or a state:
# measured on all 97,948 bills of the 32 states on the replica (2026-12-05), 25 stops 3 shells and 0 real bills (the smallest
# real text is 48 characters); 50 would stop 5 real one-sentence repeal bills. Kept here, beside the readers, so a text that
# is not readable is None for every caller at once.
MIN_BILL_TEXT_CHARS = 25
_PAGE_MARKER_LINE = re.compile(r"^\s*(?:\d+\s+)?of\s+\d+\s*$", re.IGNORECASE)  # "2 of 5", or the "of 2" Massachusetts leaves


def bill_text_is_readable(text: object) -> bool:
    """True when `text` has at least MIN_BILL_TEXT_CHARS non-whitespace characters once the lines that are only a page
    marker ("N of M") are removed. Not a string, empty, blank and marker-only text are all unreadable."""
    if not isinstance(text, str):
        return False
    body = "\n".join(line for line in text.splitlines() if not _PAGE_MARKER_LINE.match(line))
    return len("".join(body.split())) >= MIN_BILL_TEXT_CHARS


class TextSourceUnreachable(Exception):
    """SYNC-259: the local api-v3 (the bill text source) did not answer: a connection error, a timeout or a 5xx. Raised only
    by the readers called with `raise_if_unreachable=True`; it is the opposite of "the source answered and has no text"."""


def _unreachable(exc: BaseException | None, status_code: int | None = None) -> TextSourceUnreachable:
    return TextSourceUnreachable(f"api-v3 did not answer ({type(exc).__name__ if exc else f'HTTP {status_code}'})")


async def get_archived_bill_text(bill_openstates_id: str, *, raise_if_unreachable: bool = False) -> str | None:
    """Look up already-archived text for a bill's latest version from the
    local api-v3 instance (ddp-open-states' Phase 1 permanent archive).

    Args:
        bill_openstates_id: bare UUID (no "ocd-bill/" prefix), matching
            ddp-broker-py's Bill.openstates_id / BillVersionSyncService's
            _extract_bill_openstates_id convention -- callers already have
            this on hand, no extra lookup needed to call this function.

    Returns:
        The archived raw_text for the bill's latest version if
        ddp-open-states has already scraped, archived, and extracted it,
        else None. None covers every "not available" case identically --
        not an archived jurisdiction (everything but FL today), an FL bill
        not yet archived, the bill not found at all, local api-v3
        unreachable, or any other request/parsing failure. Deliberately
        never raises: this is a pre-check for an optimization (skip a
        redundant re-fetch LegBot would otherwise do), not a required read
        -- any failure here must fall back to ddp-sync's existing live-URL
        bill_source path exactly as if this function didn't exist, never
        abort artifact generation.

        SYNC-259: `raise_if_unreachable=True` (the artifact dispatch paths) raises TextSourceUnreachable when
        api-v3 did not answer (connection error, timeout, 5xx) instead of returning None, so "api-v3 is down" no
        longer reads as "this bill has no archived text". The default keeps every other caller as it was.
    """
    route = _route()
    if route is None:
        return None
    api_base, api_key = route

    params: dict[str, str] = {"include": "versions"}
    headers = _auth_headers(api_key)

    url = f"{api_base}/bills/ocd-bill/{bill_openstates_id}"

    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, params=params, headers=headers)
    except httpx.RequestError as exc:
        logger.warning(
            "Local api-v3 unreachable -- falling back to live-fetch bill_source",
            bill_openstates_id=bill_openstates_id,
            error=str(exc),
        )
        if raise_if_unreachable:  # SYNC-259: api-v3 did not answer, which is not "no archived text"
            raise _unreachable(exc) from exc
        return None

    if resp.status_code == 404:
        # Bill not present in the local archive at all -- the common case
        # today (non-archived jurisdiction, or never scraped there).
        return None
    if resp.status_code >= 500 and raise_if_unreachable:
        raise _unreachable(None, resp.status_code)
    if resp.status_code >= 400:
        logger.warning(
            "Local api-v3 rejected the bill-detail read -- falling back to "
            "live-fetch bill_source",
            bill_openstates_id=bill_openstates_id,
            status_code=resp.status_code,
        )
        return None

    try:
        data = resp.json()
    except ValueError:
        logger.warning(
            "Local api-v3 returned a non-JSON response -- falling back to "
            "live-fetch bill_source",
            bill_openstates_id=bill_openstates_id,
        )
        return None

    # api-v3's postprocess_includes attaches raw_text to both the latest version's
    # preferred link AND (since the bill_changelog fix, 2026-07-30) the version
    # immediately before it -- so this can no longer just return the first non-empty
    # raw_text found across any version, that risks returning the *previous* version's
    # text instead of latest's. SYNC-16: api-v3 now resolves and orders "latest"/
    # "previous" itself via openstates-core's audited stage classifier (OPEN-92) and
    # returns `versions` with the correctly-ordered entries last -- take versions[-1]
    # directly rather than re-deriving order here via a naive (date, note) sort (the
    # naive sort silently agreed with api-v3's own former bug, OPEN-92's own
    # discovery -- neither side had actually verified the other).
    return _latest_raw_text(data)


def _latest_raw_text(data: dict) -> str | None:
    """The raw_text of the last entry of a bill detail's `versions` (api-v3 orders latest last), else None."""
    versions = data.get("versions") or []
    if not versions:
        return None
    latest = versions[-1]
    for link in latest.get("links") or []:
        raw_text = link.get("raw_text")
        if bill_text_is_readable(raw_text):  # SYNC-241: not just truthy
            return raw_text

    return None


def _version_has_text(version: dict) -> bool:
    """True when a version of a bill detail carries readable text anywhere api-v3 puts it: a link's `raw_text` (a placed
    version) or `archived_raw_text` (an unplaced one, which never gets link-level text)."""
    return any(bill_text_is_readable(link.get("raw_text")) for link in version.get("links") or []) or bill_text_is_readable(
        version.get("archived_raw_text")
    )


def empty_bill_reason(data: dict) -> str | None:
    """Why a bill detail has no readable text for LegBot (SYNC-241), else None. The latest version is the one LegBot is
    handed (`_latest_raw_text`), so it is the one judged. "no_version"; "text_too_short" (it has some, but under
    MIN_BILL_TEXT_CHARS once page markers are removed); and, for a latest version with no link text at all (SYNC-289 splits
    the old single "no_text" by what the rest of the same answer shows): "text_not_exposed" (the latest version's text is
    stored but api-v3 gives it only as `archived_raw_text`, because it is unplaced), "newest_text_pending" (an older version
    has text, the latest has none stored yet) or "no_text" (no version has text anywhere). Same answer, no extra read."""
    versions = data.get("versions") or []
    if not versions:
        return "no_version"
    if _latest_raw_text(data) is not None:
        return None
    latest = versions[-1]
    if any(link.get("raw_text") for link in latest.get("links") or []):
        return "text_too_short"
    if bill_text_is_readable(latest.get("archived_raw_text")):
        return "text_not_exposed"
    if any(_version_has_text(v) for v in versions[:-1]):
        return "newest_text_pending"
    return "no_text"


async def _read_bill_detail(bill_openstates_id: str) -> dict | None:
    """The single-bill detail (`include=versions`) of one bill, or None when api-v3 cannot answer (unreachable, rejecting,
    non-JSON, bill not found). Never raises."""
    route = _route()
    if route is None:
        return None
    api_base, api_key = route
    url = f"{api_base}/bills/ocd-bill/{bill_openstates_id}"
    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, params={"include": "versions"}, headers=_auth_headers(api_key))
        if resp.status_code >= 400:
            return None
        return resp.json()
    except (httpx.RequestError, ValueError):
        return None


async def get_empty_bill_reason(bill_openstates_id: str) -> str | None:
    """`empty_bill_reason` for one bill, read from the same single-bill detail endpoint as the readers around it. None when
    the bill has readable text AND when api-v3 cannot answer (unreachable, rejecting, non-JSON, bill not found): a caller
    skips a bill only on a read that really showed it empty, so an outage changes nothing. Never raises."""
    data = await _read_bill_detail(bill_openstates_id)
    return None if data is None else empty_bill_reason(data)


class BillLightRead(NamedTuple):
    """What a session run learns about a bill from ONE api-v3 read in its light phase (SYNC-273).
    `empty_reason`: as `get_empty_bill_reason`. `changelog_possible`: False only when api-v3 answered and no version
    transition has a computed diff with readable text on both sides (a single-version bill, or a diff not archived yet), so
    LegBot could only answer "not applicable"; True when one has; None when api-v3 could not answer (a caller then changes
    nothing from today's behaviour)."""

    empty_reason: str | None
    changelog_possible: bool | None


async def get_bill_light_read(bill_openstates_id: str) -> BillLightRead:
    """`get_empty_bill_reason` and whether a changelog is possible, from the one read (SYNC-273). Never raises."""
    data = await _read_bill_detail(bill_openstates_id)
    if data is None:
        return BillLightRead(None, None)
    reason = empty_bill_reason(data)
    if reason is not None:
        return BillLightRead(reason, None)  # an empty shell is skipped before anything else: nothing more is asked of it
    try:
        possible = archived_version_transitions(data, bill_openstates_id) is not None
    except (AttributeError, KeyError, TypeError):  # an unexpected shape of a version or link: say "cannot tell", never "impossible"
        logger.warning("changelog_possible_unreadable", bill_openstates_id=bill_openstates_id, exc_info=True)
        possible = None
    return BillLightRead(None, possible)


async def get_bill_version_document_text(
    bill_openstates_id: str, *, version_note: str, version_date: str, source_url: str
) -> str | None:
    """Look up the local replica's raw_text for ONE SPECIFIC version-document row, matched by
    its exact natural key -- OPEN-275's freshness check (ddp-infra
    PLAN-rds-local-postgres-replication.md §7.7). Unlike get_archived_bill_text (always "whatever
    the local replica currently thinks is latest"), this looks up the exact
    (bill_id, version_note, version_date, source_url) tuple the RDS side already resolved as
    latest, so a caller can tell "local doesn't have this bill's newest version at all yet"
    (replication lag) apart from "local's raw_text for this exact row differs from RDS's"
    (a stale in-place reextract) -- get_archived_bill_text's own "latest" alone conflates both,
    since it never compares against a specific already-known-correct key.

    Reads the same single-bill detail endpoint every sibling function in this module reads;
    searches `versions` for the entry matching version_note/version_date, then that entry's
    `links` for one matching source_url with a non-empty raw_text.

    Returns:
        The matching raw_text if found, else None -- covering every "not there" case identically
        (bill not found, no version matching that exact note/date, no link matching that exact
        source_url, that link has no raw_text yet, local api-v3 unreachable/rejecting/non-JSON).
        Never raises, same posture as every other function in this module -- OPEN-275's caller
        treats None as "not ready" and fails closed, it does not need to distinguish why.
    """
    route = _route()
    if route is None:
        return None
    api_base, api_key = route

    params: dict[str, str] = {"include": "versions"}
    headers = _auth_headers(api_key)

    url = f"{api_base}/bills/ocd-bill/{bill_openstates_id}"

    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, params=params, headers=headers)
    except httpx.RequestError as exc:
        logger.warning(
            "Local api-v3 unreachable -- cannot resolve version-document text",
            bill_openstates_id=bill_openstates_id,
            error=str(exc),
        )
        return None

    if resp.status_code >= 400:
        return None

    try:
        data = resp.json()
    except ValueError:
        logger.warning(
            "Local api-v3 returned a non-JSON response -- cannot resolve version-document text",
            bill_openstates_id=bill_openstates_id,
        )
        return None

    for version in data.get("versions") or []:
        if version.get("note") != version_note or version.get("date") != version_date:
            continue
        for link in version.get("links") or []:
            if link.get("url") == source_url:
                raw_text = link.get("raw_text")
                return raw_text if bill_text_is_readable(raw_text) else None  # SYNC-241

    return None


def _why(why: dict | None, reason: str) -> None:
    """SYNC-288: tell a caller that asked (`why`) why a lookup came back empty."""
    if why is not None:
        why["reason"] = reason


async def get_current_version_identity(bill_openstates_id: str, why: dict | None = None) -> dict | None:
    """Resolve a bill's current (latest) version_date/version_note plus its
    title, from the same single-bill detail endpoint get_archived_bill_text
    already reads -- ddp-infra's "Step 1, scoped version" (approved
    2026-08-01 after 3 rounds of /pm-review).

    A real gap found building Step 1's orchestrator, not enumerated by the
    reviewed design as written: list_current_session_bill_candidates
    returns gov_id/bill_openstates_id/session_code/live_url_fallback, but
    generate_and_store_bill_artifact and generate_and_store_bill_changelog
    both require the current version_date/version_note as an explicit
    argument (the natural key they write against), and
    generate_and_store_bill_organization_positions needs bill_title for its
    claim template -- none of which the lister returns. Rather than
    duplicate get_archived_bill_text's own "take versions[-1] as latest"
    logic a third time in this file, this is a small, separate function
    reusing the identical fetch, computing the same `latest` this module
    already computes twice elsewhere, just exposing different fields off it.

    `why` (SYNC-288): an optional dict the caller passes to learn the reason for a None answer; it gets one key, "reason" (for example
    "api-v3 status 404"). Nothing else changes: the return value, the logs and every other caller are as before.

    Returns:
        {"version_date": str, "version_note": str, "bill_title": str,
        "chamber_classification": str, "jurisdiction_classification": str} if
        the bill has at least one version archived, else None -- same
        never-abort posture as get_archived_bill_text: a caller that can't
        resolve this for one bill should skip that bill for this run, not
        abort the whole batch.

        chamber_classification/jurisdiction_classification (SYNC-21,
        PLAN-local-openstates-migration.md §3.6): additive keys, read off the
        same already-parsed `data` this function's other fields already come
        from (`data["from_organization"]["classification"]` /
        `data["jurisdiction"]["classification"]` -- the same two fields
        ddp-broker-py's OpenStatesService._get_chamber_for_bill reads off its
        own bill_data object) -- no new network call, no change to any
        existing key, so every existing caller is unaffected.
    """
    route = _route()
    if route is None:
        _why(why, "no api-v3 route on this host")
        return None
    api_base, api_key = route

    params: dict[str, str] = {"include": "versions"}
    headers = _auth_headers(api_key)

    url = f"{api_base}/bills/ocd-bill/{bill_openstates_id}"

    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, params=params, headers=headers)
    except httpx.RequestError as exc:
        logger.warning(
            "Local api-v3 unreachable -- cannot resolve current version identity",
            bill_openstates_id=bill_openstates_id,
            error=str(exc),
        )
        _why(why, "api-v3 unreachable")
        return None

    if resp.status_code >= 400:
        logger.warning(
            "Local api-v3 rejected the bill-detail read -- cannot resolve "
            "current version identity",
            bill_openstates_id=bill_openstates_id,
            status_code=resp.status_code,
        )
        _why(why, f"api-v3 status {resp.status_code}")
        return None

    try:
        data = resp.json()
    except ValueError:
        logger.warning(
            "Local api-v3 returned a non-JSON response -- cannot resolve "
            "current version identity",
            bill_openstates_id=bill_openstates_id,
        )
        _why(why, "api-v3 sent a non-JSON answer")
        return None

    versions = data.get("versions") or []
    if not versions:
        _why(why, "bill has no versions")
        return None
    # SYNC-16: api-v3 orders `versions` with the correctly-resolved latest entry last
    # (OPEN-92) -- take it directly rather than re-deriving order here.
    latest = versions[-1]

    return {
        "version_date": latest.get("date", ""),
        "version_note": latest.get("note", ""),
        "bill_title": data.get("title", ""),
        "chamber_classification": (data.get("from_organization") or {}).get("classification", ""),
        "jurisdiction_classification": (data.get("jurisdiction") or {}).get("classification", ""),
    }


async def get_archived_changelog_inputs(bill_openstates_id: str) -> dict | None:
    """Look up already-archived old_bill_source + diff_source for bill_changelog, from the
    local api-v3 instance (ddp-open-states' Phase 1 permanent archive).

    Reads the same single-bill detail endpoint get_archived_bill_text does, but pulls the two
    fields bill_changelog specifically needs instead of just latest's raw_text:
    - old_bill_source: the version immediately before latest's own raw_text.
    - diff_source: latest's diff_from_previous_version -- a difflib.unified_diff() of latest's
      text against that same immediately-previous version's text, precomputed and permanently
      stored by openstates-core's archive_bill_versions() at scrape time (2026-07-20), not
      re-derived here.

    Args:
        bill_openstates_id: bare UUID (no "ocd-bill/" prefix), same convention as
            get_archived_bill_text.

    Returns:
        {"old_bill_source": str, "diff_source": str, "old_version_date": str,
        "old_version_note": str, "latest_version_date": str, "latest_version_note": str,
        "versions": list[dict]} if old_bill_source and diff_source are both archived and
        non-empty, else None -- covering
        every "not available" case identically (fewer than two versions, latest not archived,
        previous not archived, no diff computed yet e.g. previous was the first version ever
        archived, local api-v3 unreachable/rejecting/non-JSON, or the bill not found at all).
        The four *_date/*_note fields are the same values api-v3 already resolved as
        "latest"/"previous" (ddp-infra's bill_changelog design, added 2026-08-01; SYNC-16
        stopped re-deriving that resolution on this side) -- surfaced so a caller can
        verify it's generating a changelog for the version api-v3 actually resolved as
        latest, not a stale or different one. Deliberately never raises, same posture as
        get_archived_bill_text:
        this is a pre-check for an optimization, not a required read -- any failure here must
        fall back to bill_version.py's existing live-refetch-and-diff path exactly as if this
        function didn't exist, never abort changelog generation.

        versions (SYNC-30): the bill's complete raw version list as api-v3 returned it (every
        entry, not just latest/previous) -- added so a caller's own BillVersion-ledger backfill
        can cover the bill's full historical depth, not just the one immediately-previous
        version this function's own diff/old_bill_source resolution needs. This function itself
        still only ever resolves ONE version transition (versions[-1]/versions[-2]) for the diff
        -- that part is unchanged and still latest-version-only by construction; only the
        raw list available to backfill from is new.
    """
    route = _route()
    if route is None:
        return None
    api_base, api_key = route

    params: dict[str, str] = {"include": "versions"}
    headers = _auth_headers(api_key)

    url = f"{api_base}/bills/ocd-bill/{bill_openstates_id}"

    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, params=params, headers=headers)
    except httpx.RequestError as exc:
        logger.warning(
            "Local api-v3 unreachable -- falling back to live-refetch changelog inputs",
            bill_openstates_id=bill_openstates_id,
            error=str(exc),
        )
        return None

    if resp.status_code >= 400:
        # Covers 404 (bill not in the local archive at all, the common case today) and any
        # other rejection identically -- both fall back the same way.
        return None

    try:
        data = resp.json()
    except ValueError:
        logger.warning(
            "Local api-v3 returned a non-JSON response -- falling back to live-refetch "
            "changelog inputs",
            bill_openstates_id=bill_openstates_id,
        )
        return None

    versions = data.get("versions") or []
    if len(versions) < 2:
        return None

    # SYNC-16: api-v3 resolves and orders "latest"/"previous" itself via
    # openstates-core's audited stage classifier (OPEN-92) and returns `versions`
    # with those two entries last, in order -- take them directly rather than
    # re-deriving order here via a naive (date, note) sort.
    latest, previous = versions[-1], versions[-2]

    diff_source = latest.get("diff_from_previous_version")
    if not diff_source:
        return None

    old_bill_source = None
    for link in previous.get("links") or []:
        raw_text = link.get("raw_text")
        if raw_text:
            old_bill_source = raw_text
            break
    if not old_bill_source:
        return None

    return {
        "old_bill_source": old_bill_source,
        "diff_source": diff_source,
        "old_version_date": previous.get("date", ""),
        "old_version_note": previous.get("note", ""),
        "latest_version_date": latest.get("date", ""),
        "latest_version_note": latest.get("note", ""),
        "versions": versions,
    }


def _text_link(version: dict) -> dict | None:
    """The link carrying the archived document api-v3 chose for this version --
    the only link it attaches `raw_text` to."""
    for link in version.get("links") or []:
        if bill_text_is_readable(link.get("raw_text")):  # SYNC-241
            return link
    return None


def _baseline_version(versions: list[dict], newer: dict) -> dict | None:
    """The version whose document `newer`'s stored comparison was taken against
    (SYNC-158): the one whose `current_document_id` is `newer`'s
    `diff_baseline_id`, if api-v3 returned that document as its text. None when
    no version did (the baseline was a document api-v3 does not return for any
    version), so the transition is skipped rather than shown against other text.

    The archiver stamps `diff_baseline_id` on every comparison it stores and
    api-v3 returns it (PLAN-state-specific-handling phase 1.2a/b). This replaces
    the inference ddp-sync used to make (SYNC-110's "nearest earlier version
    with a diff", SYNC-164's cross-media exception and the media-type skip):
    one of three copies of that rule. Before the switch, on the Mac replica
    (2026-11-17), every Virginia and Massachusetts bill with a stored comparison
    gave the same transitions both ways (VA 6,194, MA 354), and every stored
    comparison in every state carried a baseline id.
    """
    base = newer.get("diff_baseline_id")
    if base is None or base == newer.get("current_document_id"):  # a document is never its own baseline
        return None
    for version in versions:
        if version.get("current_document_id") == base and _text_link(version):
            return version
    return None


def archived_version_transitions(data: dict, bill_openstates_id: str) -> dict | None:
    """The transitions of `get_archived_version_transitions` (see it for the rules), from an api-v3 bill detail already read
    (`include=versions`). Pure: no request. SYNC-273: the session run asks it once in its light phase to learn, before it takes
    a LegBot slot, whether a bill can have a changelog at all."""
    versions = data.get("versions") or []
    transitions: list[dict] = []
    for newer in versions:
        diff_source = newer.get("diff_from_previous_version")
        if diff_source is None:
            # Either `newer` is itself unclassifiable (api-v3 never attaches
            # a diff to a STAGE_UNKNOWN version) or its true diff-lineage
            # predecessor's text simply isn't archived yet -- either way,
            # nothing to generate for this hop right now.
            #
            # SYNC-240: only None (or the key absent) means "not computed". An
            # empty string is a computed comparison: the text is the same as
            # the baseline's after cleaning (ddp-open-states stores it as ""),
            # a real hop whose changelog says plainly that the law text did
            # not change. It used to be dropped here like None (SYNC-110).
            continue
        older = _baseline_version(versions, newer)
        if older is None:
            logger.info(
                "bill_changelog_transition_skipped_no_baseline_text",
                bill_openstates_id=bill_openstates_id,
                new_version_note=newer.get("note", ""),
                diff_baseline_id=newer.get("diff_baseline_id"),
            )
            continue
        if _text_link(newer) is None:
            # SYNC-241: the new side has no readable text, so this is an empty bill, not a comparison (an all-removed
            # diff against nothing). Nothing is written; the next run reads it again. Only when BOTH texts are readable
            # does an empty `diff_source` mean "no change" (SYNC-240), so this test comes first and never looks at the diff.
            logger.info(
                "bill_changelog_transition_skipped_new_text_unreadable",
                bill_openstates_id=bill_openstates_id,
                new_version_note=newer.get("note", ""),
            )
            continue
        old_link = _text_link(older)
        transitions.append({
            "old_bill_source": old_link["raw_text"],
            "diff_source": diff_source,
            "old_version_date": older.get("date", ""),
            "old_version_note": older.get("note", ""),
            "new_version_date": newer.get("date", ""),
            "new_version_note": newer.get("note", ""),
        })

    if not transitions:
        return None

    return {"transitions": transitions, "versions": versions}


async def get_archived_version_transitions(bill_openstates_id: str, *, raise_if_unreachable: bool = False) -> dict | None:
    """Look up EVERY already-archived version transition for bill_changelog --
    SYNC-44's full-history walk. A sibling of get_archived_changelog_inputs
    above, not a replacement for it: that function still serves
    bill_version.py's separate, Webflow-CMS-driven legacy changelog path
    (out of scope for SYNC-44, and this repo's CLAUDE.md is explicit that
    nothing new should be built on that path), and is otherwise unchanged.

    SYNC-44's bug: get_archived_changelog_inputs (and, before this ticket,
    generate_and_store_bill_changelog) only ever resolves ONE transition --
    versions[-2] -> versions[-1] -- no matter how many versions a bill has.
    For any bill that reached enrollment, that pair is almost always
    engrossed -> enrolled, the typesetting-only step, so the changelog is
    accurate and describes nothing of substance. This function instead
    walks every consecutive pair in api-v3's own `versions` array.

    Per Ramon's correction on this ticket: **do not re-derive version order
    here.** api-v3 already returns `versions` skip-stage-classified and
    ordered (openstates-core's version_sort_key, OPEN-92/OPEN-118) -- unknown
    -stage entries first in their original relative order, then every
    classifiable version in true chronological order, each already carrying
    its own precomputed `diff_from_previous_version` (against its real diff
    -lineage predecessor, not necessarily the literal previous array index)
    and archived `raw_text`. So this function never classifies a version's
    stage itself -- it only walks the array and trusts whichever versions
    api-v3 already attached a diff to. A version api-v3 never diffed (an
    unknown-stage version, a version whose true predecessor's text isn't
    archived yet, or the very first classifiable version, which has nothing to
    diff against by definition) is simply skipped -- self-correcting once the
    missing input actually appears archived on a later run, never guessed at.

    SYNC-110/SYNC-158: the OLD side of a transition is the version whose
    document that diff was taken against, read from api-v3's `diff_baseline_id`
    (`_baseline_version`), not the previous array entry: the entry before a
    version can be one the archiver kept out of the diff lineage (a short
    procedural document, OPEN-224/246). When api-v3 returned no version with that
    document as its text (the baseline was another document of some version),
    the transition is skipped rather than shown against other text.

    Args:
        bill_openstates_id: bare UUID, same convention as
            get_archived_changelog_inputs.

    Returns:
        {"transitions": [...], "versions": versions} if at least one
        transition's old_bill_source and diff_source are both archived (a
        diff_source of "" is a computed comparison of unchanged text, SYNC-240),
        else None -- covering every "not available" case
        identically (no versions at all, exactly one version, no version
        pair with a computed diff yet, local api-v3 unreachable/rejecting/
        non-JSON, or the bill not found), same never-abort, pre-check-not-
        a-required-read posture as get_archived_changelog_inputs.

        Each transition dict: {"old_bill_source", "diff_source",
        "old_version_date", "old_version_note", "new_version_date",
        "new_version_note"} -- shaped like get_archived_changelog_inputs's
        own return value, just per-hop instead of once. Ordered oldest
        -transition-first (api-v3's own array order, walked forward, never
        re-sorted) -- SYNC-26/SYNC-28's compare_version-must-already-exist
        constraint means a caller writing these needs to create each
        transition's own target version before a later transition can name
        it as compare_version, and processing in this order does that
        naturally.

        versions: the bill's complete raw version list, unfiltered and
        untransformed, for a caller's own BillVersion-ledger backfill (same
        purpose SYNC-30 added it to get_archived_changelog_inputs for).
    """
    route = _route()
    if route is None:
        return None
    api_base, api_key = route

    params: dict[str, str] = {"include": "versions"}
    headers = _auth_headers(api_key)

    url = f"{api_base}/bills/ocd-bill/{bill_openstates_id}"

    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, params=params, headers=headers)
    except httpx.RequestError as exc:
        logger.warning(
            "Local api-v3 unreachable -- falling back to live-refetch changelog inputs",
            bill_openstates_id=bill_openstates_id,
            error=str(exc),
        )
        if raise_if_unreachable:  # SYNC-259: not "no transition ready"; see get_archived_bill_text
            raise _unreachable(exc) from exc
        return None

    if resp.status_code >= 500 and raise_if_unreachable:
        raise _unreachable(None, resp.status_code)
    if resp.status_code >= 400:
        # Covers 404 (bill not in the local archive at all) and any other
        # rejection identically -- both fall back the same way.
        return None

    try:
        data = resp.json()
    except ValueError:
        logger.warning(
            "Local api-v3 returned a non-JSON response -- falling back to live-refetch "
            "changelog inputs",
            bill_openstates_id=bill_openstates_id,
        )
        return None

    return archived_version_transitions(data, bill_openstates_id)


# api-v3's own enforced ceiling on a single page's size (confirmed live,
# 2026-08-01: per_page=50 rejected with "invalid per_page, must be in
# [1, 20]"). Used to cap the actual per-request page size regardless of
# what the caller's own `limit` is -- `limit` is a total-candidates cap,
# not a page size (see the pagination fix below).
_API_V3_MAX_PER_PAGE = 20


async def list_current_session_bill_candidates(
    jurisdiction_iso2: str,
    *,
    session_code: str | None = None,
    limit: int | None,
    listing_stats: dict | None = None,
) -> list[dict]:
    """List bill identities for a jurisdiction's session, read from the
    local api-v3 instance's paginated bill list -- the bill-enumeration half
    of ddp-infra PLAN-bill-concept-polling.md §0.4's scheduled batch
    dispatch job (get_archived_bill_text above is that same job's per-bill
    *text* lookup, called once per candidate this function returns), and
    also the bill-enumeration half of "Step 1, scoped version" (session-
    targeted batch runner, approved 2026-08-01 after 3 rounds of
    /pm-review).

    Deliberately reads the *local*, unthrottled api-v3 instance (same
    host/auth this module already needs for get_archived_bill_text) rather
    than the live, rate-limited v3.openstates.org API bill_sync.py's
    curated Webflow-bill pipeline hits -- this job has no Webflow-curated
    bill list to iterate in the first place (that's the whole point of
    building this on /explore's reach, not BillArtifact's), and there's no
    reason to spend OpenStates' 30k-calls/day quota enumerating identities
    a dependency this file already has can answer for free.

    Args:
        jurisdiction_iso2: two-letter state code (e.g. "fl", "wa"; case
            doesn't matter here -- normalized to uppercase before querying,
            see the real bug fix below).
        session_code: an explicit session identifier (e.g. "2026F"), for
            Step 1's session-targeted use. When omitted (the original,
            still-supported caller in concept_statement_dispatch.py),
            "current session" is resolved via
            OpenStatesSource.get_current_session_identifiers() -- api-v3's
            is_current flag, the same one bill_sync.py's own
            is_current_session_async() reads, not a new
            session-detection mechanism. Fully backward-compatible: the
            existing caller passes nothing, behavior is unchanged.
        limit: maximum number of candidates to return, across however many
            pages that takes -- NOT a single request's page size (see the
            real pagination bug fixed below). None (SYNC-103) means no limit:
            page until api-v3 reports the last page. It is still a required
            argument, so a caller has to choose "no limit" on purpose.
        listing_stats (SYNC-283): an optional dict the caller passes in; it is filled with what the listing saw
            (`pages_fetched`, `duplicates_dropped`, `unique_candidates`, `api_reported_total_items`), so the run's
            end line can say what was listed without a second read. Never changes the returned list. Filled for a call that
            names its session (the session runner's); a call that resolves several current sessions itself leaves it empty.

    Returns:
        A list of dicts, each {"gov_id", "bill_openstates_id", "session_code",
        "live_url_fallback"}. **`gov_id` and `bill_openstates_id` are two
        different identities, not interchangeable** -- fixed 2026-07-30
        after live testing found every real dispatch through this path
        failed `ConceptStatementSet.gov_id`'s `max_length=20` (a bare UUID
        is 36 characters). `gov_id` is the bill's short public identifier
        (`Bill.identifier`, e.g. "SJR 2F"), matching every other `gov_id` in
        this plan (`BillPromotionRequest`, `ConceptStatementSet`, the public
        read/vote API); `bill_openstates_id` is the bare UUID (`ocd-bill/`
        prefix stripped), needed only for `get_archived_bill_text`'s archive
        lookup, which is keyed on that UUID, not the identifier.
        live_url_fallback is the bill's first recorded source URL, handed to
        dispatch_and_store_concept_statements as the live-fetch fallback
        bill_source (used only when get_archived_bill_text finds nothing
        archived for this bill).

        Deliberately does NOT request raw_text here -- that's the
        paginated /bills list's own documented gap (OPEN-13/BROKER-8, see
        get_archived_bill_text's docstring); resolving each candidate's
        actual bill_source (archived vs. live) stays get_archived_bill_text's
        job, not this one's.

        Deduplicated by bill_openstates_id (SYNC-23): a live run found the
        same bill appearing twice in one call's results, traced to this
        function's own pagination sending a shrinking per_page across pages
        (fixed below) -- this dedup is a second, independent safety net
        against api-v3's default sort having no secondary tiebreaker key,
        which could still land a tied-sort-value bill on two pages even with
        per_page held fixed. Dedup only removes a visible duplicate -- if the
        same tie displaces a different, genuinely distinct bill off of every
        page entirely, this function has no way to know that bill exists at
        all, and the returned list can be shorter than `limit` even when
        that many unique bills really exist. `duplicates_dropped` is logged
        as a warning specifically so that residual case is observable rather
        than silent.

        An unresolvable current session returns an empty list. An api-v3 that
        cannot be read (no route, unreachable, a 4xx/5xx, non-JSON) RAISES
        (`NoOpenStatesRoute` / `CandidateListError`, SYNC-244): an empty list
        made a dry run on EC2 say `bills_considered: 0` for sessions holding
        dozens of bills. The only caller, `session_pipeline_runner`, marks the
        run failed on any exception.
    """
    if limit is not None and limit <= 0:
        return []

    resolved_session_code = session_code
    if resolved_session_code is None:
        # Imported locally to avoid a module-level import cycle risk (this
        # module is imported by services/*, ingestion/sources/openstates is
        # imported by pipelines/* -- both are leaves today, but this keeps
        # the dependency direction local and explicit rather than assumed).
        from ddp_sync.ingestion.sources.openstates import OpenStatesSource

        current_codes = await OpenStatesSource().get_current_session_identifiers(
            jurisdiction_iso2
        )
        if not current_codes:
            logger.warning(
                "No current session identifier resolved -- skipping jurisdiction "
                "for this batch run",
                jurisdiction_iso2=jurisdiction_iso2,
            )
            return []
        if len(current_codes) > 1:
            # SYNC-139: more than one current session (a special session running next to
            # the regular one, VA/UT): list each, sharing the one overall limit.
            combined: list[dict] = []
            for code in current_codes:
                remaining = None if limit is None else limit - len(combined)
                if remaining is not None and remaining <= 0:
                    break
                combined += await list_current_session_bill_candidates(
                    jurisdiction_iso2, session_code=code, limit=remaining
                )
            return combined
        resolved_session_code = current_codes[0]

    # SYNC-244: this host's own api-v3 (EC2: the RDS-backed one; the Mac: unchanged), and a failure to read it raises
    # (NoOpenStatesRoute, CandidateListError) instead of returning [] -- an empty list reads as "nothing to do".
    api_base, api_key = api_v3(get_settings(), jurisdiction_iso2)

    url = f"{api_base}/bills"

    # Real, separate bug found live while building Step 1, 2026-08-01: this
    # sent jurisdiction_iso2.lower() ("fl"), but api-v3's own jurisdiction
    # filter (a 2-letter value routes through the `us` package's
    # lookup(abbr=...), which is case-sensitive) only matches the uppercase
    # form -- confirmed live, "fl" returns 0 results, "FL" returns the real
    # 5. This function has shipped and been on a schedule since before this
    # fix (PLAN-bill-concept-polling.md §0.4) -- the existing scheduled
    # caller has likely been silently returning zero candidates every run.
    base_params: dict[str, str] = {"jurisdiction": jurisdiction_iso2.upper()}
    base_params["session"] = resolved_session_code
    # SYNC-165: only real bill types (api-v3's `bill_types_only`, OPEN-519; its rule and its one
    # list live in api-v3's api/bill_types.py, not here). Massachusetts files reports, orders,
    # communications and study requests under bill numbers; they have no bill text, and checking
    # them was about 28% of a Massachusetts pass for nothing (3,151 of 11,932 on 2026-11-15). An
    # api-v3 without the parameter ignores it and lists everything, as before.
    base_params["bill_types_only"] = "true"
    headers = _auth_headers(api_key)

    # Real, separate pagination bug found designing Step 1: per_page=limit
    # was sent as the *page size* to a single GET -- silently under-covering
    # any session with more bills than `limit`. `limit` means total
    # candidates collected across pages, not a per-request page size --
    # loop against api-v3's own pagination.max_page, capped at
    # _API_V3_MAX_PER_PAGE per request (confirmed live: api-v3 rejects
    # per_page > 20).
    #
    # Real, separate duplicate-candidate bug found live 2026-08-18 (SYNC-23):
    # per_page here used to be recomputed every iteration as `limit -
    # len(candidates)`, shrinking on later pages. api-v3's own pagination
    # (api-v3/api/pagination.py Pagination.paginate) computes each request's
    # offset as `(page - 1) * per_page` and `max_page` from THAT SAME
    # request's per_page -- both derived fresh per call, not fixed
    # server-side. Varying per_page across pages while treating `page` as a
    # stable cursor breaks that offset math: e.g. limit=25 against a
    # same-jurisdiction/session total of 22 bills fetches page=1
    # per_page=20 (items 1-20, max_page=ceil(22/20)=2), then page=2
    # per_page=5 (offset=(2-1)*5=5 -- items 6-10, NOT 21-22) -- re-fetching 5
    # bills already collected on page 1 as if they were new. per_page is now
    # decided ONCE, before the loop, and held fixed for every page this call
    # makes, so offset math stays consistent across however many pages are
    # needed. The dedup below is an additional, independent safety net (api-
    # v3's default sort has no secondary tiebreaker key, so bills with a tied
    # sort value could still land on two pages even with per_page held
    # fixed) -- not a substitute for this fix, since the per_page bug above
    # was confirmed as a real, reproducible cause on its own.
    candidates: list[dict] = []
    seen_bill_openstates_ids: set[str] = set()
    duplicates_dropped = 0
    page = 1
    per_page = str(_API_V3_MAX_PER_PAGE if limit is None else min(_API_V3_MAX_PER_PAGE, limit))
    while limit is None or len(candidates) < limit:
        params = dict(base_params)
        params["per_page"] = per_page
        params["page"] = str(page)

        try:
            async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
                resp = await client.get(url, params=params, headers=headers)
        except httpx.RequestError as exc:
            logger.error("api-v3 unreachable for the bill-list read", jurisdiction_iso2=jurisdiction_iso2,
                         api_base=api_base, error=str(exc))
            raise CandidateListError(f"api-v3 at {api_base} unreachable for {jurisdiction_iso2}: {exc}") from exc

        if resp.status_code >= 400:
            logger.error("api-v3 rejected the bill-list read", jurisdiction_iso2=jurisdiction_iso2,
                         api_base=api_base, status_code=resp.status_code)
            raise CandidateListError(
                f"api-v3 at {api_base} answered {resp.status_code} to the bill list for {jurisdiction_iso2}")

        try:
            data = resp.json()
        except ValueError as exc:
            logger.error("api-v3 returned a non-JSON bill-list response", jurisdiction_iso2=jurisdiction_iso2,
                         api_base=api_base)
            raise CandidateListError(
                f"api-v3 at {api_base} sent a non-JSON bill list for {jurisdiction_iso2}") from exc

        for bill in data.get("results", []) or []:
            gov_id = (bill.get("identifier") or "").strip()
            raw_id = bill.get("id", "") or ""
            bill_openstates_id = raw_id.rsplit("/", 1)[-1] if raw_id else ""
            if not gov_id or not bill_openstates_id:
                continue
            if bill_openstates_id in seen_bill_openstates_ids:
                duplicates_dropped += 1
                continue
            seen_bill_openstates_ids.add(bill_openstates_id)
            sources = bill.get("sources") or []
            live_url_fallback = sources[0].get("url", "") if sources else ""
            candidates.append({
                "gov_id": gov_id,
                "bill_openstates_id": bill_openstates_id,
                "session_code": resolved_session_code,
                "live_url_fallback": live_url_fallback,
            })

        pagination = data.get("pagination") or {}
        max_page = pagination.get("max_page", page)
        if page >= max_page or (limit is not None and len(candidates) >= limit):
            break
        page += 1

    if listing_stats is not None:
        listing_stats.update(
            pages_fetched=page, duplicates_dropped=duplicates_dropped, unique_candidates=len(candidates),
            api_reported_total_items=pagination.get("total_items"))
    if duplicates_dropped:
        # Surfaces the residual api-v3 sort-tie case (no secondary
        # tiebreaker key on its default sort) even after the per_page fix
        # above -- dedup silently returning fewer than `limit` unique
        # candidates, with no other signal that api-v3's own pagination is
        # still occasionally unstable, would otherwise be invisible.
        logger.warning(
            "list_current_session_bill_candidates dropped duplicate "
            "candidates across pages",
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=resolved_session_code,
            duplicates_dropped=duplicates_dropped,
            unique_candidates=len(candidates),
            requested_limit=limit,
            pages_fetched=page,
            # From the last page fetched -- lets an operator tell "api-v3
            # genuinely has fewer bills than requested" apart from "enough
            # bills exist but the sort-tie displaced one" at a glance.
            api_reported_total_items=pagination.get("total_items"),
            api_reported_max_page=max_page,
        )

    return candidates if limit is None else candidates[:limit]


async def count_current_session_bills(jurisdiction_iso2: str, *, session_code: str) -> int:
    """SYNC-281: how many bills api-v3 lists for a session (the bill list's own `total_items`, one request of one row), with
    the SAME filter `list_current_session_bill_candidates` uses (jurisdiction, session, `bill_types_only`): the number the
    old per-bill walk would examine. Raises `NoOpenStatesRoute` / `CandidateListError` like the lister (a count that cannot be
    read must never read as 0)."""
    api_base, api_key = api_v3(get_settings(), jurisdiction_iso2)
    params = {"jurisdiction": jurisdiction_iso2.upper(), "session": session_code, "bill_types_only": "true", "per_page": "1"}
    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
            resp = await client.get(f"{api_base}/bills", params=params, headers=_auth_headers(api_key))
    except httpx.RequestError as exc:
        raise CandidateListError(f"api-v3 at {api_base} unreachable for the {jurisdiction_iso2} bill count: {exc}") from exc
    if resp.status_code >= 400:
        raise CandidateListError(f"api-v3 at {api_base} answered {resp.status_code} to the {jurisdiction_iso2} bill count")
    try:
        total = (resp.json().get("pagination") or {}).get("total_items")
    except (ValueError, AttributeError) as exc:
        raise CandidateListError(f"api-v3 at {api_base} sent a non-JSON bill count for {jurisdiction_iso2}") from exc
    if not isinstance(total, int) or isinstance(total, bool) or total < 0:
        raise CandidateListError(f"api-v3 at {api_base} sent no usable bill count for {jurisdiction_iso2}")
    return total


_LATEST_VERSIONS_PAGE_LIMIT = 500


async def list_latest_versions(jurisdiction_iso2: str, session_code: str, *, api_base: str,
                               api_key: str = "") -> dict[str, dict] | None:
    """SYNC-281 / OPEN-1788: api-v3's latest version of every bill of one session, no raw text: `{bare ocd_bill_id:
    {"note", "date"}}` from `GET /ddp/legbot/latest-versions?jurisdiction=&session=&after=&limit=` (keyset-paged, modelled on
    `/ddp/embedding/ledger`; each result has `ocd_bill_id` and `latest_version {note, date}`, the page has `next_after`).
    A bill with no usable version has `latest_version` null and is left out. Returns None when it cannot be read completely
    (no base, a failed page, a malformed entry, an api-v3 without the route: a 404 is a failed read), never a partial map:
    "not on it" proves nothing from a partial list. Never raises. The api-v3 route has been live since 2026-12-21 (OPEN-1788);
    used only behind `bill_artifact_upstream_pairing_enabled` (off by default)."""
    if not api_base:
        return None
    headers = {"x-api-key": api_key} if api_key else {}
    latest: dict[str, dict] = {}
    after: str | None = None
    while True:
        params = {"jurisdiction": jurisdiction_iso2.upper(), "session": session_code,
                  "limit": str(_LATEST_VERSIONS_PAGE_LIMIT)}
        if after:
            params["after"] = after
        data = await _get_json_with_retry(f"{api_base}/ddp/legbot/latest-versions", params, headers,
                                          {"jurisdiction": jurisdiction_iso2, "after": after})
        results = data.get("results") if data else None
        if not isinstance(results, list):
            return None
        for bill in results:
            try:
                version = bill["latest_version"]
                if version:
                    latest[str(bill["ocd_bill_id"]).rsplit("/", 1)[-1]] = {
                        "note": version.get("note"), "date": version.get("date")}
            except (KeyError, TypeError, AttributeError):
                logger.warning("api-v3 returned a malformed latest-version entry", jurisdiction=jurisdiction_iso2)
                return None
        after = data.get("next_after")
        if not after:
            return latest


async def resolve_touched_sessions(
    jurisdiction_iso2: str,
    *,
    since: datetime,
    max_bills_scanned: int,
    api_base: str | None = None,
    api_key: str | None = None,
    since_param: Literal["updated_since", "document_updated_since"] = "updated_since",
) -> list[str] | None:
    """SYNC-50: resolve which session_code(s) actually had a bill touched
    (created or updated) in this jurisdiction since `since`, from an api-v3
    instance's own `updated_since` filter -- real ground truth for
    "what did this scrape run touch", not a guess at "the jurisdiction's
    current session" (which cannot represent more than one session
    simultaneously active -- confirmed real for Virginia and Utah, both of
    which have had two active sessions at once).

    Args:
        jurisdiction_iso2: two-letter state code (e.g. "VA"; normalized to
            uppercase here regardless of what the caller passes, matching
            list_current_session_bill_candidates' own real fix for api-v3's
            case-sensitive jurisdiction filter above).
        since: a real wall-clock floor -- typically the timestamp captured
            immediately before the scrape that just finished was started.
            Passed straight through as `updated_since`; being a few seconds
            early or late is harmless (it only widens or narrows the window
            slightly, never produces a wrong session).
        max_bills_scanned: stop paginating once this many bills have been
            looked at, even if more pages remain -- a safety bound on this
            scan specifically (see SyncSettings.
            legbot_scrape_completion_trigger_resolution_max_bills's own
            docstring), not a limit on anything a caller goes on to dispatch.
        api_base/api_key (SYNC-59): override which api-v3 instance this
            reads from. None (the default) preserves SYNC-50's original
            behavior exactly -- settings.local_openstates_api_base/
            local_openstates_api_key, the Mac Studio's own local read
            replica. Added for OPEN-193's cloud-owned scrape path, which
            loads into RDS rather than local Postgres -- resolving "what did
            this run touch" there needs a read path against RDS instead
            (settings.rds_openstates_api_base, empty/unconfigured until an
            RDS-facing read replica exists -- see that setting's own
            docstring), not the Mac's local instance, which would never see
            RDS-loaded data at all.
        since_param (SYNC-65): which api-v3 `/bills` query param `since` is sent
            as. Defaults to `"updated_since"` (Bill.updated_at) -- the original
            scrape-completion behavior, unchanged. The archive-completion hook
            passes `"document_updated_since"` instead (api-v3 PR #11): a bill's
            scrape doesn't necessarily bump the same timestamp its *archiving*
            does -- `archive_bill_versions()` only ever saves the
            BillVersionDocument row's own `updated_at`, never `Bill.updated_at`
            -- so reusing `updated_since` for an archive-triggered read would
            silently resolve zero sessions on every real run.

    Returns:
        Distinct session_code strings, in first-seen order (the order
        carries no meaning -- callers dispatch per session independently).

        Empty list (`[]`) means resolution genuinely completed and found
        nothing touched, or this call has no api-v3 to check at all
        (`resolved_api_base` unset, or `max_bills_scanned<=0`) -- a
        deliberate no-op, not a failure. Callers should treat this as
        "nothing to do."

        `None` means resolution could not be completed and the truth is
        unknown -- api-v3 stayed unreachable across
        `_RESOLVE_SESSIONS_MAX_ATTEMPTS` attempts, rejected the request, or
        returned a non-JSON or unexpectedly-shaped body, and no session had already been found on
        an earlier page (see the partial-result note below for when a
        later-page failure does NOT produce `None`). SYNC-66: before this,
        this case and a genuine empty result were both just `[]` -- a real
        production connection hiccup against the local api-v3 was silently
        treated identically to "nothing was touched," dropping an entire
        archive run's worth of new content from ever reaching LegBot, logged
        at INFO with no distinguishing signal at all. Callers must treat
        `None` as a real failure (log at ERROR, not the same "nothing to do"
        path as `[]`).

        Still never raises, same never-abort posture as
        list_current_session_bill_candidates above: a resolution failure
        should skip triggering for this scrape, not crash the scrape job
        that already succeeded.

        A failure partway through pagination -- a later page's request
        fails after an earlier page already found a real session, or the
        cap is hit (see the truncation warning below) -- returns whatever
        sessions the earlier pages already found (a real, non-empty list,
        never `None`) rather than discarding them: for pm-review's "does a
        later scrape recover a session missed this way" question -- yes for
        the common case, no in the worst case. An active legislative
        session gets scraped repeatedly for as long as it stays active, so a
        session missed on one run's truncated resolution is very likely to
        be found again (and triggered then) on the next run that touches
        it. The genuine gap is a session that goes dormant for the rest of
        this scrape cycle immediately after being missed -- accepted here
        rather than solved, since solving it needs either raising the cap
        (same failure mode recurs at a larger size) or a reconciliation
        mechanism, which is more machinery than this ticket's scope calls
        for.
    """
    settings = get_settings()
    resolved_api_base = api_base if api_base is not None else settings.local_openstates_api_base
    resolved_api_key = api_key if api_key is not None else settings.local_openstates_api_key
    if not resolved_api_base or max_bills_scanned <= 0:
        return []

    url = f"{resolved_api_base}/bills"
    base_params: dict[str, str] = {
        "jurisdiction": jurisdiction_iso2.upper(),
        since_param: since.isoformat(),
    }
    headers = _auth_headers(resolved_api_key)

    session_codes: list[str] = []
    seen_sessions: set[str] = set()
    bills_scanned = 0
    page = 1
    max_page_seen = 1
    per_page = str(_API_V3_MAX_PER_PAGE)

    while bills_scanned < max_bills_scanned:
        params = dict(base_params)
        params["per_page"] = per_page
        params["page"] = str(page)

        attempt = 1
        while True:
            try:
                async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
                    resp = await client.get(url, params=params, headers=headers)
                break
            except httpx.RequestError as exc:
                if attempt >= _RESOLVE_SESSIONS_MAX_ATTEMPTS:
                    logger.warning(
                        "Local api-v3 unreachable -- cannot resolve touched sessions",
                        jurisdiction_iso2=jurisdiction_iso2,
                        error=str(exc),
                        attempts=attempt,
                    )
                    return session_codes if session_codes else None
                logger.warning(
                    "Local api-v3 unreachable -- retrying touched-sessions read",
                    jurisdiction_iso2=jurisdiction_iso2,
                    error=str(exc),
                    attempt=attempt,
                    max_attempts=_RESOLVE_SESSIONS_MAX_ATTEMPTS,
                )
                await asyncio.sleep(_RESOLVE_SESSIONS_RETRY_BACKOFF_SECONDS)
                attempt += 1

        if resp.status_code >= 400:
            logger.warning(
                "Local api-v3 rejected the touched-sessions read",
                jurisdiction_iso2=jurisdiction_iso2,
                status_code=resp.status_code,
            )
            return session_codes if session_codes else None

        try:
            data = resp.json()
        except ValueError:
            logger.warning(
                "Local api-v3 returned a non-JSON touched-sessions response",
                jurisdiction_iso2=jurisdiction_iso2,
            )
            return session_codes if session_codes else None

        # pm-review (SYNC-66): valid JSON that isn't the expected {"results": [...]}
        # shape -- a bare list/string/null at the top level, or a non-list "results"
        # value -- would otherwise crash this function from `data.get(...)` or
        # `len(results)` despite its own docstring promising it never raises. Treated
        # identically to the non-JSON case right above: same failure class, same
        # None-or-partial-data contract, not a new one.
        if not isinstance(data, dict):
            logger.warning(
                "Local api-v3 returned an unexpected touched-sessions response shape",
                jurisdiction_iso2=jurisdiction_iso2,
                response_type=type(data).__name__,
            )
            return session_codes if session_codes else None

        results = data.get("results") or []
        if not isinstance(results, list):
            logger.warning(
                "Local api-v3 returned a non-list 'results' field",
                jurisdiction_iso2=jurisdiction_iso2,
                results_type=type(results).__name__,
            )
            return session_codes if session_codes else None

        bills_scanned += len(results)
        for bill in results:
            if not isinstance(bill, dict):
                continue
            session = (bill.get("session") or "").strip()
            if session and session not in seen_sessions:
                seen_sessions.add(session)
                session_codes.append(session)

        pagination = data.get("pagination") or {}
        max_page = pagination.get("max_page", page)
        max_page_seen = max_page
        if page >= max_page or not results:
            break
        page += 1
    else:
        # The `while` condition (not a `break`) ended the loop -- the cap was hit while
        # pages potentially still remained. Real gap pm-review round 1 found: a scrape
        # touching more bills than the cap could silently omit a genuinely distinct
        # session sitting on a later page. Not fixed by raising the cap (any fixed cap
        # has the same failure mode at some size) -- surfaced instead, so an operator
        # can tell "resolution completed" from "resolution gave up partway".
        if page <= max_page_seen:
            logger.warning(
                "resolve_touched_sessions hit its bill-scan cap with pages still remaining "
                "-- a distinct session on a later page may have been missed",
                jurisdiction_iso2=jurisdiction_iso2,
                bills_scanned=bills_scanned,
                max_bills_scanned=max_bills_scanned,
                next_page_not_scanned=page,
                max_page_seen=max_page_seen,
            )

    return session_codes


# SYNC-83: the embedding hook's reads. A bill's detail response carries every version's
# archived text plus its votes, so it is far bigger than the calls above.
_EMBEDDING_READ_TIMEOUT_SECONDS = 120.0


async def _get_json_with_retry(url: str, params, headers: dict, log_ctx: dict) -> dict | None:
    """GET `url` and return the parsed JSON object, or None after `_RESOLVE_SESSIONS_MAX_ATTEMPTS`
    connection failures / any 4xx-5xx / a body that is not a JSON object. Never raises."""
    for attempt in range(1, _RESOLVE_SESSIONS_MAX_ATTEMPTS + 1):
        try:
            async with httpx.AsyncClient(timeout=_EMBEDDING_READ_TIMEOUT_SECONDS) as client:
                resp = await client.get(url, params=params, headers=headers)
        except httpx.RequestError as exc:
            logger.warning("api-v3 unreachable", attempt=attempt, error=str(exc), **log_ctx)
            if attempt < _RESOLVE_SESSIONS_MAX_ATTEMPTS:
                await asyncio.sleep(_RESOLVE_SESSIONS_RETRY_BACKOFF_SECONDS)
            continue
        if resp.status_code >= 400:
            logger.warning("api-v3 rejected the read", status_code=resp.status_code, **log_ctx)
            return None
        try:
            data = resp.json()
        except ValueError:
            logger.warning("api-v3 returned a non-JSON body", **log_ctx)
            return None
        return data if isinstance(data, dict) else None
    return None


async def list_touched_bill_ids(
    jurisdiction_iso2: str,
    *,
    since: datetime,
    api_base: str,
    api_key: str = "",
    session: str | None = None,
) -> tuple[list[str], bool] | None:
    """SYNC-83: bare `ocd_bill_id`s (no `ocd-bill/` prefix) of every bill in the jurisdiction
    whose archived documents changed since `since` (api-v3 `document_updated_since`, the same
    param the SYNC-65 LegBot hook reads).

    Returns `(ids, complete)`: `complete` is False when a later page failed, so the caller must
    not advance its watermark. Returns `None` when nothing could be read at all. Never raises.
    There is deliberately no cap: a cap would keep re-listing the same first bills (the ones
    already embedded) and never reach the rest.

    `session` (SYNC-90): restrict to one legislative session identifier (api-v3's own `session`
    filter, which requires the jurisdiction, always given here). A bare epoch `since` lists every
    bill that has any archived document, which is how the backfill enumerates a jurisdiction.
    """
    if not api_base:
        return None
    url = f"{api_base}/bills"
    headers = {"x-api-key": api_key} if api_key else {}
    ids: list[str] = []
    seen: set[str] = set()
    page = 1
    while True:
        params = {
            "jurisdiction": jurisdiction_iso2.upper(),
            "document_updated_since": since.isoformat(),
            "per_page": str(_API_V3_MAX_PER_PAGE),
            "page": str(page),
            # SYNC-190: a draft a bill has replaced is no longer embedded (api-v3's OPEN-870; an older api-v3 ignores it)
            "exclude_introduced_drafts": "true",
        }
        if session:
            params["session"] = session
        data = await _get_json_with_retry(
            url, params, headers, {"jurisdiction": jurisdiction_iso2, "page": page}
        )
        results = data.get("results") if data else None
        if not isinstance(results, list):
            return (ids, False) if ids else None
        for bill in results:
            raw_id = bill.get("id") if isinstance(bill, dict) else None
            if not raw_id:
                continue
            bare = raw_id.removeprefix("ocd-bill/")
            if bare not in seen:
                seen.add(bare)
                ids.append(bare)
        max_page = (data.get("pagination") or {}).get("max_page", page)
        if page >= max_page or not results:
            return ids, True
        page += 1


async def fetch_bill_for_embedding(
    ocd_bill_id: str, *, api_base: str, api_key: str = ""
) -> dict | None:
    """SYNC-83: one bill's detail with versions (ordered by api-v3, each with its archived text,
    `diff_from_previous_version`, `archived_document_id`, `version_stage`, `version_ordinal`)
    and sources. Votes are not requested (SYNC-94: they are not embedded). None on any failure or
    a 404. Never raises."""
    if not api_base:
        return None
    headers = {"x-api-key": api_key} if api_key else {}
    params = [("include", "versions"), ("include", "sources")]
    return await _get_json_with_retry(
        f"{api_base}/bills/ocd-bill/{ocd_bill_id}", params, headers, {"ocd_bill_id": ocd_bill_id}
    )


_LEDGER_PAGE_LIMIT = 500  # api-v3's maximum bills per ledger page


async def list_embedding_ledger(
    jurisdiction_iso2: str, *, api_base: str, api_key: str = "", exclude_introduced_drafts: bool = True
) -> tuple[dict[str, dict[str, str | None]], bool] | None:
    """SYNC-95 / OPEN-319: what api-v3 says the embedder should have written for every bill of a
    jurisdiction that has archived documents: `{bare ocd_bill_id: {archived_document_id (str):
    updated_at (ISO string, or None when the row has none)}}`, from `GET /ddp/embedding/ledger`, which
    chooses each row with the same picker as the bill detail.

    Returns `(ledger, complete)`: `complete` is False when a later page failed (the ledger is then a
    partial list, so "not on it" proves nothing). Returns None when nothing could be read, including an
    api-v3 that does not have the endpoint yet (a 404 is a failed read here). Never raises. Not capped,
    for the same reason as `list_touched_bill_ids`.

    SYNC-190: by default a draft a bill has replaced is left out (api-v3's OPEN-870 `exclude_introduced_drafts`; an older
    api-v3 ignores it), so it is no longer embedded. `exclude_introduced_drafts=False` lists it too (SYNC-191's clean-up
    compares the two lists)."""
    if not api_base:
        return None
    headers = {"x-api-key": api_key} if api_key else {}
    ledger: dict[str, dict[str, str | None]] = {}
    after: str | None = None
    while True:
        params = {"jurisdiction": jurisdiction_iso2.lower(), "limit": str(_LEDGER_PAGE_LIMIT)}
        if exclude_introduced_drafts:
            params["exclude_introduced_drafts"] = "true"
        if after:
            params["after"] = after
        data = await _get_json_with_retry(
            f"{api_base}/ddp/embedding/ledger", params, headers,
            {"jurisdiction": jurisdiction_iso2, "after": after},
        )
        results = data.get("results") if data else None
        if not isinstance(results, list):
            return (ledger, False) if ledger else None
        for bill in results:
            try:
                ledger[bill["ocd_bill_id"]] = {
                    str(d["archived_document_id"]): d.get("updated_at") for d in bill["documents"]
                }
            except (KeyError, TypeError, AttributeError):
                logger.warning("api-v3 returned a malformed ledger entry", jurisdiction=jurisdiction_iso2)
                return (ledger, False) if ledger else None  # a bill we cannot read, we cannot vouch for
        after = data.get("next_after")
        if not after:
            return ledger, True


async def find_bill(jurisdiction_iso2: str, session: str, identifier: str) -> tuple[dict | None, bool]:
    """SYNC-127: the bill a Slack citation thread links to on openstates.org, by (state, session, number),
    from the local api-v3 (`GET /bills/{jurisdiction}/{session}/{bill_id}`).

    Returns (bill, True) with bill = {"bill_openstates_id" (bare uuid), "jurisdiction" (upper ISO2),
    "session_code", "gov_id"}; (None, True) when api-v3 answered that there is no such bill; (None, False)
    when it could not answer (unconfigured, unreachable, an error status, a malformed body), so the caller
    can try again later instead of recording the citation as unmatched. Never raises."""
    route = _route(jurisdiction_iso2)
    if route is None:
        return None, False
    api_base, api_key = route
    url = f"{api_base}/bills/{jurisdiction_iso2.lower()}/{session}/{identifier.replace(' ', '')}"
    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
            resp = await client.get(url, headers=_auth_headers(api_key))
    except httpx.RequestError as exc:
        logger.warning("api-v3 unreachable for a bill lookup", jurisdiction=jurisdiction_iso2, error=str(exc))
        return None, False
    if resp.status_code == 404:
        return None, True
    if resp.status_code >= 400:
        logger.warning("api-v3 rejected a bill lookup", jurisdiction=jurisdiction_iso2, status_code=resp.status_code)
        return None, False
    try:
        data = resp.json()
        bill_id = data["id"]
        gov_id = data["identifier"]
    except (ValueError, KeyError, TypeError):
        logger.warning("api-v3 returned a malformed bill", jurisdiction=jurisdiction_iso2)
        return None, False
    return {
        "bill_openstates_id": bill_id.removeprefix("ocd-bill/"),
        "jurisdiction": jurisdiction_iso2.upper(),
        "session_code": session,
        "gov_id": gov_id,
    }, True


# SYNC-147: the people count gates a scrape, so it gets its own short timeout and at most ONE retry (the shared client's
# defaults, 120 s with 3 attempts, could hold one check for about 6 minutes). Unreadable after that means refuse.
_PEOPLE_COUNT_TIMEOUT_SECONDS = 8.0
_PEOPLE_COUNT_ATTEMPTS = 2
_PEOPLE_COUNT_RETRY_GAP_SECONDS = 1.0


async def count_current_people(jurisdiction: str, *, api_base: str, api_key: str = "") -> int | None:
    """SYNC-147: how many CURRENT legislators api-v3 holds for a jurisdiction (`/people`'s own `total_items`; the jurisdiction
    may be a code in either case or a name). 0 is a real answer (nothing loaded); None means the count could not be read
    (no base URL, api-v3 unreachable, an error status, a body that is not a count). One short timeout, at most one retry.
    Never raises."""
    if not api_base:
        return None
    for attempt in range(1, _PEOPLE_COUNT_ATTEMPTS + 1):
        try:
            async with httpx.AsyncClient(timeout=_PEOPLE_COUNT_TIMEOUT_SECONDS) as http:
                resp = await http.get(
                    f"{api_base}/people", params={"jurisdiction": jurisdiction.upper(), "per_page": "1"},
                    headers={"x-api-key": api_key} if api_key else {},
                )
            if resp.status_code >= 400:
                logger.warning("api-v3 rejected the people count", jurisdiction=jurisdiction, status_code=resp.status_code)
                data = None
            else:
                data = resp.json()
        except Exception as exc:  # noqa: BLE001 - the caller needs the structured "cannot read it" answer, never a 500
            logger.warning("api-v3 people count failed", jurisdiction=jurisdiction, attempt=attempt, error=str(exc))
            data = None
        total = ((data if isinstance(data, dict) else {}).get("pagination") or {}).get("total_items")
        if isinstance(total, int) and not isinstance(total, bool) and total >= 0:
            return total
        if attempt < _PEOPLE_COUNT_ATTEMPTS:
            await asyncio.sleep(_PEOPLE_COUNT_RETRY_GAP_SECONDS)
    return None
