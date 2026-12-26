"""Reads/writes bill data in ddp-broker-py — ddp-infra's
PLAN-bill-document-provenance.md Phases 4 and 8, and
PLAN-bill-concept-polling.md Phase 0.

- write_bill_artifact: the "write to ddp-broker-py" half of Phase 8's step 4;
  see ddp_sync.pipelines.bill_artifact_generation for the other half, the
  Pinecone write.
- get_latest_bill_version / write_bill_version: the read/write pair Phase 4's
  Redis-dropping redesign uses instead of Redis for "have we seen this bill
  version before."
- get_concept_statement_set / create_concept_statement_set: the read/write
  pair for ConceptStatementSet (PLAN-bill-concept-polling.md §0.3, built in
  ddp-broker-py PR #247) — see ddp_sync.pipelines.concept_statement_dispatch
  for the caller.
- ensure_bill_exists: SYNC-21/BROKER-80 (PLAN-local-openstates-migration.md
  §3.6) — the one write allowed to CREATE a Bill row (as an untracked
  stub), called by session_pipeline_runner._process_bill before dispatching
  real LegBot analysis for a bill Voatz/Webflow hasn't already brought in.

Goes through ddp-broker-py's HTTP API rather than a direct DB connection —
ddp-broker-py owns BillVersion/BillArtifact/ConceptStatementSet; this is a
writer, not a second owner of that data, matching the plan's Phase 9 note
preferring the broker API over a direct RDS connection for exactly this
kind of write.
"""

from __future__ import annotations

import asyncio
from urllib.parse import quote

import httpx
import structlog

from ddp_sync.config import get_settings

logger = structlog.get_logger()

_REQUEST_TIMEOUT_SECONDS = 30.0

# BillArtifact.failure_reason's real max_length on the ddp-broker-py side
# (confirmed live, SYNC-29: a 191-character backend-error repr was rejected
# outright with "Ensure this field has no more than 100 characters", losing
# the entire BillArtifact write, not just the excess text in this field).
_FAILURE_REASON_MAX_LENGTH = 100


# SYNC-293: a broker restart or blip answers 502/503/504 for about a second; one such answer used to cost a bill an
# artifact and turn a 2,221-bill walk into "partial". Waits before retry 1 and 2 (3 tries in all). Used only by the
# idempotent calls that name `_request_retrying` below; a 4xx is never retried.
_TRANSIENT_RETRY_DELAYS_S: tuple[float, ...] = (1.0, 3.0)
_TRANSIENT_STATUS_CODES = frozenset({502, 503, 504})
_retry_sleep = asyncio.sleep  # tests replace this: no real waiting


class BrokerClientError(Exception):
    """Raised when a ddp-broker-py request fails outright (bad request, auth
    failure, or the broker being unreachable) — never swallowed into a fake
    success or a silent None."""


async def _request_retrying(send, *, url: str) -> httpx.Response:
    """One request (`send`: a no-argument callable returning the awaitable, e.g. a lambda over `client.post`), sent
    again (after `_TRANSIENT_RETRY_DELAYS_S`) on a 502/503/504 or a connection-level error (SYNC-293). For
    idempotent calls only. After the last try the last answer is returned (the caller's own 4xx/5xx
    handling then reports it, as before) or the last `httpx.RequestError` is raised for the caller to wrap."""
    for delay in (*_TRANSIENT_RETRY_DELAYS_S, None):
        try:
            resp = await send()
        except httpx.RequestError as exc:
            if delay is None:
                raise
            logger.warning("broker_request_retrying", url=url, error=str(exc)[:200], wait_s=delay)
        else:
            if resp.status_code not in _TRANSIENT_STATUS_CODES or delay is None:
                return resp
            logger.warning("broker_request_retrying", url=url, status=resp.status_code, wait_s=delay)
        await _retry_sleep(delay)
    raise AssertionError("unreachable")  # pragma: no cover


# SYNC-43: how LegBot's source_support (AGENTS-80) is recorded on a
# BillArtifact.
#
# AGENTS-80 lets LegBot return a weakly-grounded answer instead of
# withholding it, tagged source_support="inferred" rather than "direct".
# Without somewhere to put that, an inferred artifact is stored looking
# exactly like a directly-supported one -- the content is recovered, but a
# reader cannot tell a figure quoted from the bill apart from a
# characterisation the model supplied.
#
# The marker goes in validation_notes, NOT review_status. review_status
# already defaults to pending_review for every artifact ddp-broker-py
# stores (1278 of 1459 rows in the dev broker), and its write path resets it
# to pending_review on every write by design -- so it does not discriminate
# and could never have been the signal. It is also not caller-writable, on
# purpose: a generating service must not be able to mark its own output
# approved. validation_notes is empty on every existing row, so a note there
# is unambiguous.
#
# The prefix is load-bearing, not decoration -- it is what makes the marker
# queryable, which is SYNC-43's AC4:
#
#     BillArtifact.objects.filter(
#         bill_version__session_code="2026E",
#         validation_notes__startswith="source_support=inferred",
#     )
#
# (session_code lives on BillVersion, not BillArtifact -- the join is
# required, and writing it the obvious way raises FieldError. Verified
# against the dev broker: 1 match out of 198 artifacts for FL 2026E.)
#
# Keep it stable. Anything that reformats this string breaks that query.
_SOURCE_SUPPORT_INFERRED_NOTE = (
    "source_support=inferred: LegBot classified this answer as derived from "
    "the bill text rather than stated in it (AGENTS-80). Needs a human read "
    "before it is treated as quoted fact."
)

# SYNC-47: a bill_changelog answer that set insufficient_information=true
# while also returning real sections_added/removed/modified content used to
# be discarded wholesale (AGENTS-79). It's now published instead, but
# flagged -- the model's own policy_implications text in that shape is
# reliably its refusal rationale, not real analysis, so a reader needs to
# know to weigh the structural sections over the summary. Same
# validation_notes mechanism as source_support=inferred above (empty on
# every existing row, human-editable, not caller-writable elsewhere), and
# queryable the same way:
#
#     BillArtifact.objects.filter(
#         bill_version__session_code="2026E",
#         validation_notes__startswith="flagged_but_populated",
#     )
#
# Deliberately not combined with the source_support note when both could
# apply (AGENTS-80's source_support is populated even on a refusal) -- this
# marker is the more operationally significant one for a row that would
# otherwise have been silently discarded, and combining two independently-
# evolving note formats into one queryable string is bigger scope than this
# ticket's own acceptance criteria ask for.
_INSUFFICIENT_BUT_POPULATED_NOTE = (
    "flagged_but_populated: LegBot set insufficient_information=true but also "
    "returned real added/removed/modified content (SYNC-47). The policy-"
    "implications summary above may only restate the refusal -- read the "
    "structural sections directly before treating this as fully grounded."
)


def _validation_notes_for(source_support: str | None, *, artifact_type: str) -> str:
    """Map LegBot's source_support onto the note stored with the artifact.

    "direct", absent, and unrecognised all produce an empty note, so the row
    is byte-identical to one written before this existed. Only "inferred"
    marks anything -- treating an unrecognised value as direct is LegBot's
    own compatibility rule (AGENTS-80), and the safer direction here would
    arguably be the opposite, but matching the producer matters more than
    picking a different default on the consumer side.

    The two non-inferred cases are logged differently on purpose. An
    unrecognised value is a real anomaly -- a producer/consumer mismatch --
    so it warns. An ABSENT value is simply every artifact until AGENTS-80
    merges, so warning on it would put a line on every artifact of every
    run; it is logged at debug, where it is still countable without
    drowning the signal.
    """
    if source_support == "inferred":
        return _SOURCE_SUPPORT_INFERRED_NOTE
    if source_support == "direct":
        return ""
    if source_support is None:
        logger.debug(
            "AUDIT ddp_sync_source_support_absent",
            artifact_type=artifact_type,
        )
        return ""
    logger.warning(
        "AUDIT ddp_sync_source_support_unusable — treating as direct",
        artifact_type=artifact_type,
        source_support=source_support,
    )
    return ""


async def write_bill_artifact(
    *,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    version_date: str,
    version_note: str,
    artifact_type: str,
    content: str,
    origin: str = "ai_generated",
    status: str = "complete",
    model_name: str | None = None,
    model_version: str | None = None,
    prompt_version: str | None = None,
    prompt_hash: str | None = None,
    generation_config: dict | None = None,
    failure_stage: str | None = None,
    failure_reason: str | None = None,
    chunk_count: int = 0,
    pinecone_synced_at: str | None = None,
    compare_version_date: str | None = None,
    compare_version_note: str | None = None,
    source_support: str | None = None,
    insufficient_but_populated: bool = False,
    artifact_id: int | None = None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Create or update a BillArtifact row in ddp-broker-py.

    Identifies the target BillVersion by its natural key (bill + version_date
    + version_note) rather than a Django PK ddp-sync has no reason to know —
    ddp-broker-py's API resolves/creates that row itself. Idempotent: the
    same (bill_version, artifact_type) upserts rather than duplicates, matching
    BillArtifact's own uniqueness rule for AI-written rows (BROKER-649,
    migration 0144; the pins below are ordinary fields, not part of the key)
    — safe to retry after a network failure.

    artifact_id (SYNC-62): when the caller already knows the exact row it
    means to update -- dispatch_and_record_bill_artifact's on-demand
    placeholder-then-final-result pattern -- pass the placeholder's own id
    here to resolve directly to that row, bypassing the natural-key lookup
    above entirely. That lookup can't be trusted to reunite the two writes on
    its own once a bill_version already has prior coverage for this
    artifact_type: ddp-broker-py's BROKER-105 revision logic sends both
    writes through a path keyed on review_status rather than any identity
    this client can rely on, so they can permanently diverge into two rows
    (SYNC-62). None (the default) omits the field entirely rather than
    sending it as null, leaving every other caller's payload byte-for-byte
    unchanged.

    compare_version_date/compare_version_note are only ever set by
    generate_and_store_bill_changelog (artifact_type=bill_changelog) — the
    prior version this artifact's changelog diffs against. ddp-broker-py
    resolves them to a BillVersion FK with a strict lookup, scoped to the
    same bill; a non-existent, self-referential, or ambiguous pair is
    rejected with a 400, surfacing here as BrokerClientError same as any
    other rejected write — no special handling needed for it.

    broker_api_base/broker_api_token override the process-wide
    settings.ddp_broker_api_base/ddp_broker_api_token for this one call —
    added for SYNC-10's on-demand single-bill endpoint, which is the one
    caller that must target one of two different ddp-broker-py instances
    (dev vs. prod) per request rather than whichever broker this process is
    configured for. None (the default) preserves every existing caller's
    behavior unchanged.

    failure_reason is truncated to _FAILURE_REASON_MAX_LENGTH here,
    unconditionally, regardless of what any caller passed in -- SYNC-29.
    ddp-broker-py's BillArtifact.failure_reason has a real 100-character
    max_length; a longer value doesn't just lose its own excess text, it
    makes ddp-broker-py reject the entire write (400), silently losing the
    whole BillArtifact row with no trace it was ever attempted. Fixed here,
    the one place every caller's write actually passes through, rather than
    requiring each caller (generate_and_store_bill_artifact,
    generate_and_store_bill_changelog, and any future one) to remember to
    bound it themselves.

    Returns:
        The written row as ddp-broker-py's API reports it, e.g.
        {"id": 42, "created": True}.

    Raises:
        BrokerClientError: ddp-broker-py rejected the write or was unreachable.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot write BillArtifact."
        )

    if failure_reason is not None and len(failure_reason) > _FAILURE_REASON_MAX_LENGTH:
        logger.warning(
            "failure_reason exceeded ddp-broker-py's max_length — truncating",
            bill_openstates_id=bill_openstates_id,
            artifact_type=artifact_type,
            original_length=len(failure_reason),
            max_length=_FAILURE_REASON_MAX_LENGTH,
        )
        failure_reason = failure_reason[:_FAILURE_REASON_MAX_LENGTH]

    payload = {
        "bill_openstates_id": bill_openstates_id,
        "jurisdiction": jurisdiction,
        "session_code": session_code,
        "version_date": version_date,
        "version_note": version_note,
        "artifact_type": artifact_type,
        "content": content,
        "origin": origin,
        "status": status,
        "model_name": model_name,
        "model_version": model_version,
        "prompt_version": prompt_version,
        "prompt_hash": prompt_hash,
        "generation_config": generation_config,
        "failure_stage": failure_stage,
        "failure_reason": failure_reason,
        "chunk_count": chunk_count,
        "pinecone_synced_at": pinecone_synced_at,
        "compare_version_date": compare_version_date,
        "compare_version_note": compare_version_note,
    }
    # SYNC-43: send validation_notes ONLY when there is a marker to write.
    # The field is editable by a human reviewer in ddp-broker-py's admin, so
    # sending "" on every write would let each regeneration silently erase a
    # reviewer's own notes (/pm-review). Omitting it leaves whatever is stored
    # alone -- the broker has no default for it, deliberately.
    #
    # The cost is that a marker set last run survives a run that comes back
    # "direct", so an artifact can stay flagged after it stops being weakly
    # grounded. That is the safe direction: over-flagging costs a human a
    # second look, while the alternative destroys review notes irreversibly.
    # SYNC-47: takes priority over source_support's own note when both could
    # apply -- see that constant's own comment for why they aren't combined.
    if insufficient_but_populated:
        _notes = _INSUFFICIENT_BUT_POPULATED_NOTE
    else:
        _notes = _validation_notes_for(source_support, artifact_type=artifact_type)
    if _notes:
        payload["validation_notes"] = _notes
    # SYNC-62: only sent when a caller actually has a row to target -- see
    # artifact_id's own docstring. Omitted rather than sent as null so every
    # existing caller's payload is unaffected.
    if artifact_id is not None:
        payload["id"] = artifact_id
    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await _request_retrying(
                lambda: client.post(
                    f"{resolved_api_base}/api/bill-artifacts/",
                    headers=headers,
                    json=payload,
                ),
                url="/api/bill-artifacts/",
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the BillArtifact write "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    logger.info(
        "BillArtifact written",
        bill_openstates_id=bill_openstates_id,
        artifact_type=artifact_type,
        artifact_id=result.get("id"),
        created=result.get("created"),
    )
    return result


async def ensure_bill_exists(
    *,
    jurisdiction: str,
    session_code: str,
    gov_id: str,
    title: str,
    chamber_classification: str,
    jurisdiction_classification: str,
    bill_openstates_id: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Make sure a Bill row exists in ddp-broker-py, creating a minimal
    untracked stub if not -- SYNC-21/BROKER-80
    (ddp-infra PLAN-local-openstates-migration.md §3.6).

    write_bill_artifact/write_bill_organization_position only ever attach to
    an EXISTING Bill row, by design -- this is the one call allowed to
    create one, so a full-session LegBot run isn't silently discarding real
    analysis output for every bill Voatz/Webflow hasn't already brought in.
    The row this creates is `tracked=False`, staying exactly as invisible to
    the curated GET /api/bills/ site and the scorecard pipeline as an
    OpenStates-discovered companion bill already is today; Voatz's or
    Webflow's own existing logic promotes it to tracked=True later if/when
    either independently brings the same bill in, with no special handling
    needed on either side (verified directly against both call sites during
    this design's own review).

    bill_openstates_id: bare OpenStates bill UUID (no `ocd-bill/` prefix),
    stored on the created/matched Bill row as `primary_openstates_id` --
    SYNC-22/BROKER-81. Without this, a Voatz/Webflow curation pass that
    later brings the same bill in via its own OpenStates lookup has no way
    to match it back to the stub this call created, and creates a duplicate
    Bill row instead of promoting the existing one to tracked=True.

    broker_api_base/broker_api_token: optional per-call override, same shape
    as write_bill_artifact's identical parameters.

    Returns:
        {"bill_id": int, "created": bool} as ddp-broker-py reports it.

    Raises:
        BrokerClientError: ddp-broker-py rejected the request (chamber_
            classification/jurisdiction_classification or session_code
            didn't resolve) or was unreachable -- callers treat this as an
            ordinary, expected failure mode (see SYNC-21's own
            "ensure_failed" result category), not a special case.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot ensure Bill exists."
        )

    payload = {
        "jurisdiction": jurisdiction,
        "session_code": session_code,
        "gov_id": gov_id,
        "title": title,
        "chamber_classification": chamber_classification,
        "jurisdiction_classification": jurisdiction_classification,
        "bill_openstates_id": bill_openstates_id,
    }
    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{resolved_api_base}/api/bills/ensure/",
                headers=headers,
                json=payload,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the ensure-bill-exists request "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    logger.info(
        "Bill ensured",
        gov_id=gov_id,
        jurisdiction=jurisdiction,
        session_code=session_code,
        bill_id=result.get("bill_id"),
        created=result.get("created"),
    )
    return result


async def write_bill_organization_position(
    *,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    version_date: str,
    version_note: str,
    invocation_id: str,
    org_name: str,
    position: str,
    citation_url: str,
    citation_excerpt: str = "",
    find_model_name: str | None = None,
    find_model_version: str | None = None,
    find_prompt_version: str | None = None,
    find_prompt_hash: str | None = None,
    find_generation_config: dict | None = None,
    find_code_commit_sha: str | None = None,
    verification_verdict: str = "pending",
    verification_insufficient_information: bool = False,
    verification_content_incomplete: bool = False,
    verification_explanation: str = "",
    verify_model_name: str | None = None,
    verify_model_version: str | None = None,
    verify_prompt_version: str | None = None,
    verify_prompt_hash: str | None = None,
    verify_generation_config: dict | None = None,
    verify_code_commit_sha: str | None = None,
    status: str = "complete",
    failure_stage: str | None = None,
    failure_reason: str | None = None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Create a BillOrganizationPosition row in ddp-broker-py — ddp-infra's
    PLAN-bill-document-provenance.md Phase 8, "Organization Position
    Research" (approved 2026-08-01 after 4 rounds of /pm-review).

    Identifies the target BillVersion by its natural key, same as
    write_bill_artifact. Since SYNC-100 the broker upserts on (bill version,
    organization, position, citation_url): writing the same citation again
    updates that row's verification rather than adding another, and a result
    that is not settled (pending/failed) never replaces a settled one.

    broker_api_base/broker_api_token: optional per-call override, see
    get_bill_artifacts' own docstring for why (SYNC-15).

    Returns:
        {"id": <int>, "result": "created" | "updated" | "unchanged",
        "verification_verdict": <str>} — the row's id, what the write did,
        and the row's verdict as it now stands ("unchanged" means the answer
        was inconclusive and an existing settled row was kept).

    Raises:
        BrokerClientError: ddp-broker-py rejected the write or was
            unreachable.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot write BillOrganizationPosition."
        )

    payload = {
        "bill_openstates_id": bill_openstates_id,
        "jurisdiction": jurisdiction,
        "session_code": session_code,
        "version_date": version_date,
        "version_note": version_note,
        "invocation_id": invocation_id,
        "org_name": org_name,
        "position": position,
        "citation_url": citation_url,
        "citation_excerpt": citation_excerpt,
        "find_model_name": find_model_name,
        "find_model_version": find_model_version,
        "find_prompt_version": find_prompt_version,
        "find_prompt_hash": find_prompt_hash,
        "find_generation_config": find_generation_config,
        "find_code_commit_sha": find_code_commit_sha,
        "verification_verdict": verification_verdict,
        "verification_insufficient_information": verification_insufficient_information,
        "verification_content_incomplete": verification_content_incomplete,
        "verification_explanation": verification_explanation,
        "verify_model_name": verify_model_name,
        "verify_model_version": verify_model_version,
        "verify_prompt_version": verify_prompt_version,
        "verify_prompt_hash": verify_prompt_hash,
        "verify_generation_config": verify_generation_config,
        "verify_code_commit_sha": verify_code_commit_sha,
        "status": status,
        "failure_stage": failure_stage,
        "failure_reason": failure_reason,
    }
    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{resolved_api_base}/api/bill-organization-positions/",
                headers=headers,
                json=payload,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the BillOrganizationPosition write "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    logger.info(
        "BillOrganizationPosition written",
        bill_openstates_id=bill_openstates_id,
        org_name=org_name,
        verification_verdict=verification_verdict,
        position_id=result.get("id"),
    )
    return result


async def write_organization_content(
    *,
    organization_id: int,
    content: dict,
    source: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Save LegBot-written descriptive text onto a broker Organization (SYNC-107 / BROKER-204).

    `content` uses the broker's field names (org_type, description, policy_focus_areas, funding,
    affiliates, website, email, contact_page_url); blank values are dropped before sending. The
    broker writes only fields that are still empty and never replaces text already there.

    broker_api_base/broker_api_token: optional per-call override, see get_bill_artifacts' own
    docstring for why (SYNC-15).

    Returns:
        {"id": <int>, "written": [<field>, ...], "skipped": [<field>, ...]}.

    Raises:
        BrokerClientError: ddp-broker-py rejected the write or was unreachable.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError("DDP_BROKER_API_BASE is not configured — cannot write organization content.")

    payload = {key: value for key, value in content.items() if isinstance(value, str) and value.strip()}
    payload["source"] = source
    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{resolved_api_base}/api/organizations/{organization_id}/content/",
                headers=headers,
                json=payload,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the organization content write ({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    logger.info(
        "Organization content written",
        organization_id=organization_id,
        written=result.get("written"),
        skipped=result.get("skipped"),
    )
    return result


class BrokerRejected(BrokerClientError):
    """The broker answered a write with an error status; `status_code` tells a refused token (401) from an unknown id (404)."""

    def __init__(self, message: str, status_code: int):
        super().__init__(message)
        self.status_code = status_code


async def write_legislator_wikipedia_description(
    openstates_id: str,
    payload: dict,
    *,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Send one legislator's Wikipedia result (SYNC-144 / BROKER-411, `POST /api/legislators/<OpenStates id>/wikipedia-description/`,
    service token). `payload` is `fetched_at` (zone-aware, not in the future) plus either `text` (at most 1,000 characters),
    `article_url` and `article_title`, or `status: "skipped"` with `skip_reason` (no_link, not_an_article, empty, name_missing,
    unreachable). The broker stores it through its own rules; a repeat changes nothing.

    Returns:
        {"id", "status", "reason", "changed"}.

    Raises:
        BrokerRejected: the broker answered 4xx/5xx (400 bad body, 401 token, 404 unknown id, 503 data service unreadable).
        BrokerClientError: the broker was unreachable.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError("DDP_BROKER_API_BASE is not configured — cannot write a Wikipedia description.")

    headers = {"Authorization": f"Bearer {resolved_api_token}"}
    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{resolved_api_base}/api/legislators/{quote(openstates_id, safe='')}/wikipedia-description/",
                headers=headers,
                json=payload,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerRejected(
            f"ddp-broker-py rejected the Wikipedia description write ({resp.status_code}): {resp.text[:300]}",
            resp.status_code,
        )
    return resp.json()


async def get_organization_logo_state(
    organization_id: int,
    *,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """What the logo step reads before it looks (SYNC-161 / BROKER-502, `GET /api/organizations/<pk>/logo/`, service token):
    {"id", "name", "website", "parent": {"id", "name", "has_logo"} | None, "logo": {...}, "needs_logo"}.

    Raises:
        BrokerClientError: ddp-broker-py rejected the read or was unreachable.
    """
    return await _get_organization_json(
        f"/api/organizations/{organization_id}/logo/", None, broker_api_base, broker_api_token
    )


async def list_organizations_needing_logo(
    *,
    limit: int = 100,
    older_than_days: int | None = None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """The organizations the logo step should look at next (BROKER-502, `GET /api/organizations/logo-queue/`): never checked
    first, then the oldest check; with `older_than_days`, also every logo checked longer ago (the refresh).
    {"count", "results": [<logo state>, ...]}.

    Raises:
        BrokerClientError: ddp-broker-py rejected the read or was unreachable.
    """
    params = {"limit": limit}
    if older_than_days is not None:
        params["older_than_days"] = older_than_days
    return await _get_organization_json("/api/organizations/logo-queue/", params, broker_api_base, broker_api_token)


async def write_organization_logo(
    *,
    organization_id: int,
    action: str,
    image: bytes | None = None,
    image_content_type: str = "image/png",
    fields: dict | None = None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Write one result of the logo step (SYNC-161 / BROKER-502, `POST /api/organizations/<pk>/logo/`, service token).

    `action` is `set` (with `image` and `fields` source, source_url, and for Commons license and credit), `parent` (use the
    parent's logo), `none` (looked, nothing better: the current logo stays) or `clear`. `fields` may carry `is_parents` and
    `check` (the judge's answer, a dict; sent as JSON text). The broker checks the picture itself (pictures only, its size
    cap, no SVG) and refuses a logo staff hid (409).

    Returns:
        The broker's state after the write (the same shape as `get_organization_logo_state`).

    Raises:
        BrokerClientError: ddp-broker-py rejected the write or was unreachable.
    """
    import json as _json

    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError("DDP_BROKER_API_BASE is not configured — cannot write an organization logo.")

    data = {"action": action}
    for key, value in (fields or {}).items():
        if value is None:
            continue
        if key == "check":
            data[key] = _json.dumps(value)
        elif isinstance(value, bool):
            data[key] = "true" if value else "false"
        else:
            data[key] = str(value)
    files = None
    if image is not None:
        extension = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp",
                     "image/svg+xml": "svg"}.get(
            image_content_type, "png")
        files = {"image": (f"logo.{extension}", image, image_content_type)}
    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{resolved_api_base}/api/organizations/{organization_id}/logo/",
                headers=headers, data=data, files=files,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the organization logo write ({resp.status_code}): {resp.text}"
        )
    try:
        return resp.json()
    except ValueError as exc:
        raise BrokerClientError("ddp-broker-py returned a non-JSON logo body") from exc


async def _post_jurisdiction_signal(path: str, jurisdiction: str, what: str) -> None:
    """POST `{"jurisdiction": ...}` to one of the broker's after-scrape signal routes with the signal-only token
    (SYNC-298: `ddp_broker_signal_token`; this is the one broker call that never reads the global `ddp_broker_api_token`).
    The broker only queues its work and answers at once. Raises `BrokerClientError` on an unset base/token, an unreachable broker,
    or any non-2xx, a redirect included (pm-review, SYNC-128)."""
    settings = get_settings()
    if not settings.ddp_broker_api_base or not settings.ddp_broker_signal_token:
        raise BrokerClientError("DDP_BROKER_API_BASE/DDP_BROKER_SIGNAL_TOKEN not configured")

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{settings.ddp_broker_api_base}{path}",
                headers={"Authorization": f"Bearer {settings.ddp_broker_signal_token}"},
                json={"jurisdiction": jurisdiction},
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if not resp.is_success:
        raise BrokerClientError(f"ddp-broker-py rejected the {what} ({resp.status_code}): {resp.text[:200]}")


async def request_bill_event_check(jurisdiction: str) -> None:
    """Ask ddp-broker-py to run its bill-event check for one jurisdiction now (SYNC-128 / BROKER-300).

    The broker only queues the check (202) and does the work itself; this returns as soon as it is
    queued. Used by the post-scrape signal in `openstates_scrape._maybe_signal_broker_bill_events`.

    Raises:
        BrokerClientError: DDP_BROKER_API_BASE/DDP_BROKER_SIGNAL_TOKEN unset, the broker unreachable, or any non-2xx,
            a redirect included (400 = a jurisdiction the broker does not check, 401 = bad token,
            503 = its queue is down).
    """
    await _post_jurisdiction_signal("/api/openstates-bill-events/check/", jurisdiction, "bill-event check")


async def request_scorecard_refresh(jurisdiction: str) -> None:
    """Tell ddp-broker-py that this jurisdiction's scrape has finished, so it reads the state's changed bills and roster
    and refreshes the scorecards they change (BROKER-537; the broker's `fetch_jurisdiction_after_scrape`).

    The broker only queues the fetch (202) and answers 200 with `queued: false` for a state it does not track; both are
    success here. Used by the post-scrape signal in `openstates_scrape._maybe_signal_broker_scorecard_refresh`.

    Raises:
        BrokerClientError: DDP_BROKER_API_BASE/DDP_BROKER_SIGNAL_TOKEN unset, the broker unreachable, or any non-2xx, a redirect included
            (400 = a code the broker does not know, 401 = bad token, 404 = a broker without BROKER-537,
            503 = its queue is down).
    """
    await _post_jurisdiction_signal("/api/scorecards/refresh-after-scrape/", jurisdiction, "scorecard refresh")


async def get_bill_topics_taxonomy(
    *,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """The live bill-topics list: `{"version", "max_topics", "topics"}` (SYNC-134 / BROKER-314).

    `GET /api/bill-topics/taxonomy/` with the service token; the broker builds it from its Topic table on
    every call. The base/token overrides work as in write_bill_artifact, so a run against the dev broker
    checks answers against the dev broker's list. The caller caches it (bill_artifact_generation).

    Raises:
        BrokerClientError: base unset, the broker unreachable, any answer but 200 (404 = a broker without
            BROKER-314, 401 = bad token), or a body that is not a usable list. There is no fallback list.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError("DDP_BROKER_API_BASE is not configured — cannot read the bill-topics list.")

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.get(
                f"{resolved_api_base}/api/bill-topics/taxonomy/",
                headers={"Authorization": f"Bearer {resolved_api_token}"},
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code != 200:
        raise BrokerClientError(
            f"ddp-broker-py did not return the bill-topics list ({resp.status_code}): {resp.text[:200]}"
        )
    try:
        data = resp.json()
    except ValueError as exc:
        raise BrokerClientError("ddp-broker-py returned a bill-topics list that is not JSON") from exc
    if not (
        isinstance(data, dict)
        and isinstance(data.get("version"), str) and data["version"]
        and type(data.get("max_topics")) is int and data["max_topics"] >= 1
        and isinstance(data.get("topics"), list) and data["topics"]
        and all(isinstance(name, str) and name.strip() for name in data["topics"])
    ):
        raise BrokerClientError(f"ddp-broker-py returned an unusable bill-topics list: {str(data)[:200]}")
    return {"version": data["version"], "max_topics": data["max_topics"], "topics": list(data["topics"])}


_POLLED_PAGE_SIZE = 200  # the broker's largest page for GET /api/bills/
_POLLED_MAX_PAGES = 50  # 10,000 bills: far above any state's polled count (828 in all on 2026-11-22)


async def list_polled_bill_ids(
    jurisdiction_iso2: str,
    *,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> set[str]:
    """The OpenStates ids of one jurisdiction's bills that have a Voatz poll (SYNC-185), from the broker's one rule
    (BROKER-435 `polled_bills`, a closed poll counts): `GET /api/bills/?has_poll=true&jurisdiction=<iso2>`, page by
    page by number (the answer's own `next` link names the broker's internal host, so it is not followed).

    Raises:
        BrokerClientError: base unset, the broker unreachable, any answer but 200, or a body that is not the list.
            The caller treats a failure as "no bill known to be polled", never as a reason to stop.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError("DDP_BROKER_API_BASE is not configured — cannot read the polled bills.")

    ids: set[str] = set()
    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        for page in range(1, _POLLED_MAX_PAGES + 1):
            try:
                resp = await client.get(
                    f"{resolved_api_base}/api/bills/",
                    params={"has_poll": "true", "jurisdiction": jurisdiction_iso2.upper(),
                            "page": page, "page_size": _POLLED_PAGE_SIZE},
                    headers={"Authorization": f"Bearer {resolved_api_token}"},
                )
            except httpx.RequestError as exc:
                raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc
            if resp.status_code != 200:
                raise BrokerClientError(
                    f"ddp-broker-py did not return the polled bills ({resp.status_code}): {resp.text[:200]}"
                )
            try:
                data = resp.json()
            except ValueError as exc:
                raise BrokerClientError("ddp-broker-py returned a polled-bill list that is not JSON") from exc
            results = data.get("results") if isinstance(data, dict) else None
            if not isinstance(results, list) or type(data.get("count")) is not int:
                raise BrokerClientError(f"ddp-broker-py returned an unusable polled-bill list: {str(data)[:200]}")
            ids.update(r["openstates_id"] for r in results
                       if isinstance(r, dict) and isinstance(r.get("openstates_id"), str) and r["openstates_id"])
            if not results or page * _POLLED_PAGE_SIZE >= data["count"]:
                return ids
    # More bills than the page limit: a partial set would treat the rest as unpolled, so say the list is unusable.
    raise BrokerClientError(f"ddp-broker-py lists more polled bills than {_POLLED_MAX_PAGES} pages for {jurisdiction_iso2}")


async def _post_organization_resolution(
    path: str,
    payload: dict,
    *,
    what: str,
    broker_api_base: str | None,
    broker_api_token: str | None,
    route: str = "organization-resolution",
) -> dict:
    """POST one organization-resolution call (SYNC-97 / BROKER-191) and return its JSON body. `route` is
    "person-resolution" for the person resolution (SYNC-150 / BROKER-441), which has the same three calls.

    Raises BrokerClientError for a missing base URL, an unreachable broker or any status >= 400, so a
    caller can treat every failure the same way (the resolve step never blocks publication).
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(f"DDP_BROKER_API_BASE is not configured — cannot {what}.")
    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{resolved_api_base}/api/{route}/{path}",
                headers={"Authorization": f"Bearer {resolved_api_token}"},
                json=payload,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc
    if resp.status_code >= 400:
        raise BrokerClientError(f"ddp-broker-py rejected the {what} ({resp.status_code}): {resp.text}")
    return resp.json()


async def get_organization_resolution_shortlist(
    *,
    position_id: int,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Open a resolution attempt for one position and get its shortlist (SYNC-97 / BROKER-191).

    The broker decides eligibility (a verified position whose organization is a pipeline-created stub
    and that has not been resolved before) and creates the attempt record.

    Returns:
        {"attempt_id": <int> | None, "candidates": [{"id", "name", "aliases", "website", "parent",
        "chapters"}, ...]}; `attempt_id` is None when the position is not eligible.
    """
    return await _post_organization_resolution(
        "shortlist/",
        {"position_id": position_id},
        what="organization shortlist request",
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
    )


async def report_organization_resolution_answer(
    *,
    attempt_id: int,
    model: str | None,
    resolver_prompt_rev: str | None,
    choice: int | None,
    reason: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Report the model's answer to an attempt, once (SYNC-97 / BROKER-191). `choice` is a candidate
    organization id or None."""
    return await _post_organization_resolution(
        f"attempts/{attempt_id}/answer/",
        {"model": model, "prompt_version": resolver_prompt_rev, "choice": choice, "reason": reason},
        what="organization resolution answer",
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
    )


async def request_organization_resolution_act(
    *,
    attempt_id: int,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Ask the broker to apply an attempt's recorded answer (SYNC-97 / BROKER-191), by attempt id.

    The broker may refuse (its own act setting is off by default, among other checks); a refusal is a
    normal 200 answer, not an error.

    Returns:
        {"acted": <bool>, "reason": <str>, "organization_id": <int> | None}.
    """
    return await _post_organization_resolution(
        f"attempts/{attempt_id}/act/",
        {},
        what="organization resolution act request",
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
    )


async def get_person_resolution_shortlist(
    *,
    organization_id: int,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Ask the broker whether an organization record is really a person and, if it is, open a person-resolution
    attempt and get its shortlist of legislators (SYNC-150 / BROKER-441). The broker's candidate check decides; this
    side never copies its rules.

    Returns:
        {"attempt_id": <int> | None, "candidates": [{"id": "rep:<id>" | "os:<uuid>", "name", "jurisdiction",
        "chamber", "district", "party", "in_office", "left_office", "url", ...}], "input": {"name", "org_type",
        "description", "website", ...} | None, "reason": <str>}; `attempt_id` is None (and `reason` says why) when the
        record is not offered, "the record does not look like a person" among them.
    """
    return await _post_organization_resolution(
        "shortlist/",
        {"organization_id": organization_id},
        what="person shortlist request",
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
        route="person-resolution",
    )


async def report_person_resolution_answer(
    *,
    attempt_id: int,
    model: str | None,
    resolver_prompt_rev: str | None,
    choice: str | None,
    reason: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Report the model's answer to a person-resolution attempt, once (SYNC-150 / BROKER-441; a second answer is a
    409). `choice` is a candidate's string id or None."""
    return await _post_organization_resolution(
        f"attempts/{attempt_id}/answer/",
        {"model": model, "prompt_version": resolver_prompt_rev, "choice": choice, "reason": reason},
        what="person resolution answer",
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
        route="person-resolution",
    )


async def request_person_resolution_act(
    *,
    attempt_id: int,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Ask the broker to link the record to the person its attempt's answer names (SYNC-150 / BROKER-441). The broker
    re-checks every rule and its own act setting (`PERSON_RESOLUTION_ACT_ENABLED`, off by default); a refusal is a
    normal 200 answer, {"acted": False, "reason": ...}.

    Returns:
        {"acted": <bool>, "reason": <str>}.
    """
    return await _post_organization_resolution(
        f"attempts/{attempt_id}/act/",
        {},
        what="person resolution act request",
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
        route="person-resolution",
    )


async def get_latest_bill_version(
    bill_openstates_id: str,
    *,
    broker_api_base: str | None = None,
) -> dict | None:
    """Read the latest version ddp-broker-py has recorded for a bill —
    Phase 4's replacement for a Redis lookup.

    Returns:
        {"version_date", "version_note", "text_url", "media_type",
        "chunk_count"} if a version has been recorded, or None if this bill
        has never been seen before. None is the expected, common first-time
        case, not an error — callers should treat it the same way the old
        Redis-miss path did ("no prior version, so nothing to compare
        against yet").

    broker_api_base overrides the process-wide settings.ddp_broker_api_base
    for this one call, same convention as write_bill_artifact's own
    broker_api_base/broker_api_token override (SYNC-10) — added so
    generate_and_store_bill_changelog's compare_version backfill check
    (SYNC-26 follow-up) can target the same dev/prod broker its caller
    already resolved via X-DDP-Environment, rather than whatever this
    process's global config happens to be. The Bearer token comes from
    settings only — no per-call override, because no caller has needed one
    yet; today's sole caller (bill_version.py's check_and_reingest_version)
    passes no base override either, so base and token always agree. Add the
    same broker_api_token parameter the rest of this module carries before
    giving any caller a base override, or it would send the process-wide
    token to whichever broker the base names.

    Sends Authorization: Bearer for the same reason
    get_concept_statement_set does — see its docstring. This read is
    public on ddp-broker-py itself, but production reaches the broker
    through ddp-api, which authenticates every path (SYNC-40).

    Raises:
        BrokerClientError: ddp-broker-py rejected the request or was
            unreachable — a real failure, distinct from "not found."
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot read BillVersion."
        )

    headers = {"Authorization": f"Bearer {settings.ddp_broker_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.get(
                f"{resolved_api_base}/api/bill-versions/latest/",
                headers=headers,
                params={"bill_openstates_id": bill_openstates_id},
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the BillVersion read "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    if not result.pop("found", False):
        return None
    return result


def broker_valid_url(url: str) -> str:
    """SYNC-247: `url` made acceptable to the broker's URL check, which rejects a space (and other characters a URL may not
    carry) with 400 "Enter a valid URL.". Some legislature sites print links such as
    `https://example.gov/cf_pdf/2025-26 ENGR/SB/SB998 ENGR.PDF`. Unsafe characters are percent-encoded; every
    reserved character and any existing %XX is kept, so a link that was already valid comes back unchanged and encoding
    twice changes nothing. Names no state: any link with a space is treated the same."""
    return quote(url, safe="%:/?#[]@!$&'()*+,;=~") if url else url


async def write_bill_version(
    *,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    version_date: str,
    version_note: str,
    text_url: str = "",
    media_type: str = "",
    chunk_count: int = 0,
    pinecone_ingested: bool = False,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Record a bill version in ddp-broker-py — the write half of Phase 4's
    redesign. Without this, get_latest_bill_version would always return None
    and every bill would look "new" on every run.

    Identifies the target BillVersion by its natural key (bill + version_date
    + version_note), same as write_bill_artifact — idempotent, safe to retry.

    broker_api_base/broker_api_token override the process-wide
    settings.ddp_broker_api_base/ddp_broker_api_token for this one call,
    same convention as write_bill_artifact's own override (SYNC-10) — added
    so generate_and_store_bill_changelog's compare_version backfill (SYNC-26
    follow-up) can target the same dev/prod broker its caller already
    resolved via X-DDP-Environment. None (the default) preserves every
    existing caller's behavior unchanged.

    Returns:
        {"id": ..., "created": bool}.

    Raises:
        BrokerClientError: ddp-broker-py rejected the write (e.g. no matching
            Bill exists yet for this bill_openstates_id) or was unreachable.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot write BillVersion."
        )

    payload = {
        "bill_openstates_id": bill_openstates_id,
        "jurisdiction": jurisdiction,
        "session_code": session_code,
        "version_date": version_date,
        "version_note": version_note,
        "text_url": broker_valid_url(text_url),
        "media_type": media_type,
        "chunk_count": chunk_count,
        "pinecone_ingested": pinecone_ingested,
    }
    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{resolved_api_base}/api/bill-versions/",
                headers=headers,
                json=payload,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the BillVersion write "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    logger.info(
        "BillVersion written",
        bill_openstates_id=bill_openstates_id,
        version_date=version_date,
        version_note=version_note,
        version_id=result.get("id"),
        created=result.get("created"),
    )
    return result


async def get_concept_statement_set(
    *,
    gov_id: str,
    jurisdiction_iso2: str,
    session_code: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict | None:
    """Read the current *published* ConceptStatementSet for a bill, if any
    (ddp-infra PLAN-bill-concept-polling.md §1.1's public read endpoint,
    GET /api/concept-statements/, resolving
    ConceptStatementSet.objects.current(...)).

    Sends Authorization: Bearer, like every other call in this module.
    ddp-broker-py itself does not require auth on this path, and the local
    dev broker on http://localhost:8080 is the bare broker — which is why
    this read shipped without a header and why the omission stayed
    invisible. Production is not the bare broker: it sits behind ddp-api
    at https://api.digitaldemocracyproject.org/broker, which authenticates
    *every* path, so the headerless read returned 401 on every bill of
    every prod-targeted run (SYNC-40). "This endpoint is public" is a fact
    about ddp-broker-py, not about how we reach it — do not drop the
    header again on that reasoning.

    broker_api_base/broker_api_token: optional per-call override, same shape
    as get_bill_artifacts' own (SYNC-10) -- None (the default) preserves
    this function's original behavior for its original caller
    (concept_statement_dispatch.py's now-retired standalone batch job,
    SYNC-32); session_pipeline_runner.py's consolidated path (SYNC-31)
    passes these through so this dedup check lands on the same dev/prod
    broker instance its own writes do.

    Returns:
        None when no *published* set exists yet for this bill identity.
        This does NOT mean "never dispatched" — a set can also exist in
        `pending` or `rejected` status, neither of which this endpoint
        ever surfaces (§0.3's public-read rule: only published sets are
        ever returned publicly). Do NOT use this for dedup: use
        get_concept_statement_statuses, which sees every status (SYNC-85).
        Otherwise, the
        resolved set's fields as ddp-broker-py's API reports them
        (including its own `id`, `statements`, vote tallies, etc).

    Raises:
        BrokerClientError: ddp-broker-py rejected the request or was
            unreachable — a real failure, distinct from "not found."
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot read ConceptStatementSet."
        )

    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.get(
                f"{resolved_api_base}/api/concept-statements/",
                headers=headers,
                params={
                    "gov_id": gov_id,
                    "jurisdiction": jurisdiction_iso2,
                    "session": session_code,
                },
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the ConceptStatementSet read "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    if not result.pop("found", False):
        return None
    return result


# SYNC-85: process-wide, so the "broker predates /status/" fallback below logs
# once per process rather than once per bill (a run checks thousands).
_concept_status_endpoint_missing_logged = False


async def get_concept_statement_statuses(
    *,
    gov_id: str,
    jurisdiction_iso2: str,
    session_code: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> list[str]:
    """Statuses of every ConceptStatementSet that exists for a bill, in any
    state -- ``[]`` when none does (SYNC-85).

    The dedup counterpart of get_bill_artifacts for concept sets: calls
    GET /api/concept-statements/status/ (service-token-authenticated, ddp-
    broker-py), NOT the public GET /api/concept-statements/ that
    get_concept_statement_set reads. That one only ever returns a *published*
    set, so on a broker with review enabled (CONCEPT_STATEMENT_REQUIRE_REVIEW,
    the default) a bill whose sets are all still ``pending`` looked identical
    to one never dispatched, and every pipeline re-run wrote another pending
    set for it.

    Older-broker fallback: a 404 means the broker predates that endpoint (it
    returns ``{"found": false}`` with a 200 for a bill with no sets). Falls
    back to get_concept_statement_set's published-only check -- exactly the
    pre-SYNC-85 behavior, so a not-yet-upgraded broker degrades to the old
    duplicate-pending-set problem rather than breaking the run -- and logs a
    warning once per process.

    Returns:
        Distinct statuses (``"pending"``/``"published"``/``"rejected"``).

    Raises:
        BrokerClientError: ddp-broker-py rejected the request or was
            unreachable -- a real failure, distinct from "no sets."
    """
    global _concept_status_endpoint_missing_logged

    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot read ConceptStatementSet status."
        )

    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await _request_retrying(
                lambda: client.get(
                    f"{resolved_api_base}/api/concept-statements/status/",
                    headers=headers,
                    params={
                        "gov_id": gov_id,
                        "jurisdiction": jurisdiction_iso2,
                        "session": session_code,
                    },
                ),
                url="/api/concept-statements/status/",
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code == 404:
        if not _concept_status_endpoint_missing_logged:
            _concept_status_endpoint_missing_logged = True
            logger.warning(
                "concept_statement_status_endpoint_missing_falling_back_to_published_only",
                broker_api_base=resolved_api_base,
            )
        published = await get_concept_statement_set(
            gov_id=gov_id,
            jurisdiction_iso2=jurisdiction_iso2,
            session_code=session_code,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
        return [] if published is None else ["published"]

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the ConceptStatementSet status read "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    if not result.get("found", False):
        return []
    return list(result.get("statuses", []))


async def create_concept_statement_set(
    *,
    gov_id: str,
    jurisdiction_iso2: str,
    session_code: str,
    statements: list[str],
    source_document_url: str = "",
    model_name: str | None = None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Create a new ConceptStatementSet row (ddp-infra
    PLAN-bill-concept-polling.md §0.3/§0.4) — POST
    /api/concept-statement-sets/, authenticated the same way
    write_bill_artifact already is (Bearer ddp_broker_api_token).

    Unlike write_bill_artifact, this never upserts. ConceptStatementSet is
    immutable-once-created by design (§0.3: "regeneration creates a new
    row, it never edits an existing one") — every call to this function
    creates a brand-new row, always landing in `status="pending"`
    (ddp-broker-py's own default), regardless of whether a set already
    exists for this bill identity. Whether a new row is actually warranted
    is the *caller's* decision (see
    ddp_sync.pipelines.concept_statement_dispatch's dedup note) — this
    function has no opinion and performs no existence check of its own.

    broker_api_base/broker_api_token: optional per-call override, same shape
    as write_bill_artifact's own (SYNC-10) -- see get_concept_statement_set's
    own docstring for why this was added (SYNC-31).

    Returns:
        The created row as ddp-broker-py's API reports it, e.g.
        {"id": 12, "gov_id": ..., "status": "pending", "generated_at": ...}.

    Raises:
        BrokerClientError: ddp-broker-py rejected the write or was
            unreachable.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot write ConceptStatementSet."
        )

    payload = {
        "gov_id": gov_id,
        "jurisdiction_iso2": jurisdiction_iso2,
        "session_code": session_code,
        "statements": statements,
        "source_document_url": source_document_url,
        "model_name": model_name,
    }
    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{resolved_api_base}/api/concept-statement-sets/",
                headers=headers,
                json=payload,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the ConceptStatementSet write "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    logger.info(
        "ConceptStatementSet written",
        gov_id=gov_id,
        jurisdiction_iso2=jurisdiction_iso2,
        session_code=session_code,
        set_id=result.get("id"),
    )
    return result


# SYNC-183: the policy_statement step's calls to the broker's policy-matching routes (BROKER-573 / BROKER-598,
# ddp-broker-py docs/policy-matching.md). Service-token auth, like every other write here.
_POLICY_MATCHING_PAGE_SIZE = 200
_POLICY_MATCHING_MAX_PAGES = 100  # a list longer than this many pages is not a list this step can match against


async def _policy_matching_call(
    method: str,
    path: str,
    *,
    what: str,
    params: dict | None = None,
    payload: dict | None = None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(f"DDP_BROKER_API_BASE is not configured — cannot {what}.")
    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.request(
                method,
                f"{resolved_api_base}/api/policy-matching/{path}",
                headers={"Authorization": f"Bearer {resolved_api_token}"},
                params=params,
                json=payload,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc
    if resp.status_code >= 400:
        raise BrokerClientError(f"ddp-broker-py rejected the {what} ({resp.status_code}): {resp.text[:500]}")
    try:
        body = resp.json()
    except ValueError as exc:
        raise BrokerClientError(f"ddp-broker-py returned a {what} answer that is not JSON") from exc
    if not isinstance(body, dict):
        raise BrokerClientError(f"ddp-broker-py returned an unusable {what} answer: {str(body)[:200]}")
    return body


async def _policy_matching_pages(path: str, *, what: str, params: dict | None = None, **kwargs) -> list[dict]:
    """Every row of a paged policy-matching list (`results` plus `next_after`, null at the end)."""
    rows: list[dict] = []
    after = 0
    for _ in range(_POLICY_MATCHING_MAX_PAGES):
        body = await _policy_matching_call(
            "GET", path, what=what, params={**(params or {}), "after": after, "limit": _POLICY_MATCHING_PAGE_SIZE}, **kwargs
        )
        results = body.get("results")
        if not isinstance(results, list):
            raise BrokerClientError(f"ddp-broker-py returned an unusable {what} answer: {str(body)[:200]}")
        rows.extend(results)
        after = body.get("next_after")
        if after is None:
            return rows
    raise BrokerClientError(f"ddp-broker-py lists more than {_POLICY_MATCHING_MAX_PAGES} pages for the {what}")


async def list_policy_statement_work(
    *,
    gov_id: str,
    jurisdiction_iso2: str,
    session_code: str,
    rubric_version: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> list[dict]:
    """The statements of one bill's current published set that have no current match row (SYNC-183): `GET
    /api/policy-matching/work/?jurisdiction=&gov_id=&session=&rubric_version=`, every page (a concept statement set has no Open
    States id, so a bill is that triple, BROKER-598). Each row is {concept_statement_set_id,
    statement_index, statement_text, jurisdiction, session, gov_id, why}. The broker's own staleness rule decides; this
    side never reads sets or keeps a second record of what was done. No `prompt_hash` is sent: the writer's judge id is
    known only after it has answered, so a re-walk because the prompt moved is not asked for here.

    Raises:
        BrokerClientError: as every call here.
    """
    return await _policy_matching_pages(
        "work/",
        what="policy-matching work list",
        params={"jurisdiction": jurisdiction_iso2.upper(), "gov_id": gov_id, "session": session_code,
                "rubric_version": rubric_version},
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
    )


async def list_policy_matching_policies(
    *, concept_ids: list[int] | None = None, broker_api_base: str | None = None, broker_api_token: str | None = None
) -> list[dict]:
    """Every non-merged Policy, public or not, as {id, label, canonical_statement, definition, exclusions, concept_id,
    definition_version}, ordered by id (BROKER-598 `GET /api/policy-matching/policies/`). Read again for each bill, so a
    Policy created for the previous bill is a candidate. `concept_ids` (SYNC-218, BROKER-674: 1 to 50 ids) keeps only the
    Policies under those Concepts; None is the whole list as before."""
    return await _policy_matching_pages(
        "policies/", what="policy list", params=None if concept_ids is None else {"concept_ids": ",".join(str(i) for i in concept_ids)},
        broker_api_base=broker_api_base, broker_api_token=broker_api_token
    )


async def list_policy_matching_topics(
    *, broker_api_base: str | None = None, broker_api_token: str | None = None
) -> list[dict]:
    """Every active topic as {id, name, slug} (BROKER-573 `GET /api/policy-matching/topics/`, one unpaged answer), the names
    LegBot's `policy_concepts` shows beside each Concept (SYNC-218)."""
    body = await _policy_matching_call(
        "GET", "topics/", what="topic list", broker_api_base=broker_api_base, broker_api_token=broker_api_token
    )
    results = body.get("results")
    if not isinstance(results, list):
        raise BrokerClientError(f"ddp-broker-py returned an unusable topic list answer: {str(body)[:200]}")
    return results


async def list_policy_matching_concepts(
    *, broker_api_base: str | None = None, broker_api_token: str | None = None
) -> list[dict]:
    """Every non-merged Concept as {id, label, definition, exclusions, topic_id}, ordered by id (BROKER-598 `GET
    /api/policy-matching/concepts/`)."""
    return await _policy_matching_pages(
        "concepts/", what="concept list", broker_api_base=broker_api_base, broker_api_token=broker_api_token
    )


async def write_policy_statement_match(
    payload: dict, *, broker_api_base: str | None = None, broker_api_token: str | None = None
) -> dict:
    """One statement's result (BROKER-598 `POST /api/policy-matching/drafts/`): matched, created (a new Policy under an
    existing Concept, cleared by the broker) or excluded. A 409 (a different answer on a current row) raises; this side
    never retries or overwrites."""
    return await _policy_matching_call(
        "POST",
        "drafts/",
        what="policy statement match write",
        payload=payload,
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
    )


async def list_organizations(
    *,
    page: int = 1,
    page_size: int = 200,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """One page of ddp-broker-py's public organization list (BROKER-144's
    GET /api/organizations/, DRF page-number pagination: `count`, `next`, `previous`,
    `results`). SYNC-91 reads organizations from here, never from Webflow. Each result carries
    only `id`, `name`, `slug`, `org_type`, `website`, `url`; the descriptive fields are on the
    detail read (`get_organization`). Sends the Bearer token like every call in this module
    (production reaches the broker through ddp-api, which authenticates every path, SYNC-40).

    Raises:
        BrokerClientError: not configured, unreachable, a non-2xx (a broker that predates
            BROKER-144 answers 404), or a body that is not a page.
    """
    return await _get_organization_json(
        "/api/organizations/", {"page": page, "page_size": page_size},
        broker_api_base, broker_api_token,
    )


async def get_organization(
    organization_id: int | str,
    *,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """The public profile of one organization (GET /api/organizations/<pk>/): the list fields
    plus `description`, `policy_focus_areas`, `funding`, `affiliates`, `email`,
    `contact_page_url`, `also_known_as`, `parent`, `chapters`. Same errors as
    `list_organizations`; a stub that is not public yet is a 404 (a BrokerClientError)."""
    return await _get_organization_json(
        f"/api/organizations/{organization_id}/", None, broker_api_base, broker_api_token
    )


async def _get_organization_json(
    path: str, params: dict | None, broker_api_base: str | None, broker_api_token: str | None
) -> dict:
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError("DDP_BROKER_API_BASE is not configured — cannot read organizations.")

    headers = {"Authorization": f"Bearer {resolved_api_token}"}
    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.get(f"{resolved_api_base}{path}", headers=headers, params=params)
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the organization read ({resp.status_code}): {resp.text}"
        )
    try:
        body = resp.json()
    except ValueError as exc:
        raise BrokerClientError("ddp-broker-py returned a non-JSON organization body") from exc
    if not isinstance(body, dict):
        raise BrokerClientError("ddp-broker-py returned an unexpected organization body")
    return body


def artifact_counts_as_present(entry: dict | None) -> bool:
    """SYNC-115: does a coverage entry from ``/api/bill-artifacts/status/`` mean
    "this artifact already exists, do not write it again"?

    True for any row except one staff REJECTED (BROKER-217 added
    ``review_status`` to the entry). A rejected row counts as missing, so LegBot
    writes it again: ddp-broker-py overwrites a rejected row in place and queues
    a pending revision beside an approved one, so regenerating never destroys
    approved text. ``status`` is deliberately not consulted: ``failed`` handling
    (``retry_failed``) stays exactly where it was. A broker that predates the
    field omits it, which reads as "not rejected", i.e. today's behaviour.
    """
    return entry is not None and entry.get("review_status") != "rejected"


async def get_bill_artifacts(
    *,
    jurisdiction: str,
    session_code: str,
    gov_id: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict | None:
    """Read BillArtifact coverage (any status, including failed) for a bill —
    PLAN-bill-document-provenance.md's "Step 1, scoped version" (approved
    2026-08-01 after 3 rounds of /pm-review).

    Calls GET /api/bill-artifacts/status/, NOT the public .../current/
    endpoint — that one only ever returns status=complete rows, so it
    can't tell "has a failed row" apart from "has no row at all" (a real
    gap found implementing this design, not anticipated by it as written).
    Service-token-authenticated, mirroring the auth split between this
    app's public reads and service-only writes/status checks.

    broker_api_base/broker_api_token: optional per-call override, same shape
    as write_bill_artifact's own (SYNC-10) -- None (the default) preserves
    existing behavior for every caller that doesn't need per-call broker
    routing (SYNC-9's batch pipeline); SYNC-15's single-bill full-run
    endpoint passes these through so its coverage check lands on the same
    dev/prod broker instance its writes do.

    Returns:
        None if no Bill/BillVersion exists for this identity yet (the
        {"found": false} case) -- mirrors get_latest_bill_version's/
        get_concept_statement_set's exact pattern. Otherwise
        {"bill_version_id": int, "artifacts": {artifact_type: {"status": str}}}
        -- every artifact_type with any row at all for this bill's current
        version, keyed by type, regardless of status.

    Raises:
        BrokerClientError: ddp-broker-py rejected the request or was
            unreachable — a real failure, distinct from "not found."
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot read BillArtifact status."
        )

    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.get(
                f"{resolved_api_base}/api/bill-artifacts/status/",
                headers=headers,
                params={"jurisdiction": jurisdiction, "session": session_code, "gov_id": gov_id},
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the BillArtifact status read "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    if not result.pop("found", False):
        return None
    return result


async def get_bill_artifact_coverage_all_versions(
    *,
    jurisdiction: str,
    session_code: str,
    gov_id: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict | None:
    """Read BillArtifact coverage across EVERY version of a bill, not just
    its current latest -- BROKER-130 (merged 2026-08-29), the read SYNC-44's
    own spike identified as the one genuine blocker for generating a
    bill_changelog per version transition without ever regenerating one
    that already exists.

    Calls the same GET /api/bill-artifacts/status/ endpoint get_bill_artifacts
    above does, with `?versions=all` -- an opt-in query param BROKER-130
    added specifically so every existing caller's default (single-version)
    response stays byte-for-byte unchanged.

    Returns:
        None if no Bill/BillVersion exists for this identity at all (the
        {"found": false} case), same convention as get_bill_artifacts.
        Otherwise {"versions": [...], "unclassified_versions": [...]},
        each a list of {"bill_version_id", "version_note", "artifacts":
        {artifact_type: {"status": str, "compare_version_id": int|None}}}.
        `versions` is chronologically ordered oldest-first (ddp-broker-py's
        own stage-aware BillVersionQuerySet.ordered_by_stage(), the same
        classifier api-v3/openstates-core use -- never version_date, which
        is blank on over half of all rows, or insertion order).
        `unclassified_versions` holds versions ddp-broker-py's classifier
        can't place in that lineage at all, kept separate rather than
        interleaved at a guessed position, matching api-v3's own
        `versions` response shape SYNC-44's `get_archived_version_
        transitions` already reads.

    Raises:
        BrokerClientError: ddp-broker-py rejected the request or was
            unreachable -- same as get_bill_artifacts. ALSO raised if the
            response has `"found": true` but no `"versions"` key at all --
            an undeployed ddp-broker-py that predates BROKER-130 silently
            ignores `?versions=all` and returns get_bill_artifacts' own
            single-version shape instead, which looks like a valid,
            *empty* answer rather than an error. Per BROKER-130's own
            closing note, a caller must fail loudly here rather than treat
            a missing `versions` key as "this bill has no other versions
            with coverage" -- the latter would make every already
            -generated transition look unprocessed and get silently
            regenerated on every run, precisely the bug this function
            exists to prevent.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot read BillArtifact status."
        )

    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.get(
                f"{resolved_api_base}/api/bill-artifacts/status/",
                headers=headers,
                params={
                    "jurisdiction": jurisdiction,
                    "session": session_code,
                    "gov_id": gov_id,
                    "versions": "all",
                },
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the all-versions BillArtifact status read "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    if not result.pop("found", False):
        return None
    if "versions" not in result:
        raise BrokerClientError(
            "ddp-broker-py returned a 'found' response with no 'versions' key for "
            "?versions=all -- this broker instance predates BROKER-130 and does not "
            "support the all-versions coverage read yet."
        )
    return result


async def list_stale_bill_artifacts(
    *,
    artifact_type: str,
    prompt_version: str,
    jurisdiction: str,
    session_code: str | None = None,
    gov_id: str | None = None,
    after: int = 0,
    limit: int = 100,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """One page of the broker's "stale artifacts" list (BROKER-649, SYNC-206): complete, AI-written rows of `artifact_type`
    whose stored prompt_version is not `prompt_version` (the CURRENT one; an empty stored version is "legacy"). Calls
    GET /api/bill-artifacts/stale/ (service token). A row staff edited, a person approved or rejected, or that already has
    a queued revision under the current prompt is never listed: the broker decides that, not this client.

    Returns {"results": [{"id", "why", "jurisdiction", "session", "gov_id", "bill_openstates_id", "version_date",
    "version_note", "prompt_version", ...}], "next_after": int | None} -- pass next_after back as `after` for the next page.

    Raises:
        BrokerClientError: ddp-broker-py unreachable or rejected the read. A 404 means a broker that predates BROKER-649.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError("DDP_BROKER_API_BASE is not configured — cannot read the stale BillArtifact list.")

    params = {"artifact_type": artifact_type, "prompt_version": prompt_version, "jurisdiction": jurisdiction,
              "after": after, "limit": limit}
    if session_code:
        params["session"] = session_code
    if gov_id:
        params["gov_id"] = gov_id
    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.get(f"{resolved_api_base}/api/bill-artifacts/stale/",
                                    headers={"Authorization": f"Bearer {resolved_api_token}"}, params=params)
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc
    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the stale BillArtifact read ({resp.status_code}): {resp.text}")
    return resp.json()


async def list_bill_artifacts_needs_work(
    *,
    jurisdiction: str,
    session_code: str,
    kinds: list[str],
    after: int = 0,
    limit: int = 1000,
    include_covered: bool = False,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """SYNC-281: one page of the broker's "needs work" list (BROKER-921): the bills of one session that lack, for their LATEST
    version, an artifact of one of `kinds`. Calls GET /api/bill-artifacts/needs-work/ (service token), same `after` / `limit`
    / `next_after` cursor style as `list_stale_bill_artifacts`. Stale model/prompt pins are NOT in this list (`/stale/` keeps
    them; Ramon, SYNC-205: a redo is state by state, on request).

    Returns {"results": [{"bill_openstates_id", "gov_id", "latest_version_id", "version_note", "version_date",
    "needs": [{"kind", "reason"}]}], "next_after": int | None, "session_bills_in_broker": int, "bills_up_to_date": int,
    "bills_listed_total": int}. `reason` is missing / rejected / failed / unknown_version. With `include_covered` the
    up-to-date bills are returned too, with an empty `needs` (and `version_ordinal`). The three counts are keys of the answer
    (the page header); ddp-sync checks `bills_up_to_date + bills_listed_total == session_bills_in_broker`.

    Raises:
        BrokerClientError: ddp-broker-py unreachable or rejected the read. A 404 means a broker that predates BROKER-921.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError("DDP_BROKER_API_BASE is not configured — cannot read the needs-work BillArtifact list.")

    params = {"jurisdiction": jurisdiction, "session": session_code, "kinds": ",".join(kinds), "after": after,
              "limit": limit}
    if include_covered:
        params["include_covered"] = "true"
    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.get(f"{resolved_api_base}/api/bill-artifacts/needs-work/",
                                    headers={"Authorization": f"Bearer {resolved_api_token}"}, params=params)
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc
    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the needs-work BillArtifact read ({resp.status_code}): {resp.text}")
    try:
        body = resp.json()
    except ValueError as exc:
        raise BrokerClientError("ddp-broker-py returned a non-JSON needs-work body") from exc
    if not isinstance(body, dict) or not isinstance(body.get("results"), list):
        raise BrokerClientError("ddp-broker-py returned an unexpected needs-work body")
    return body


async def get_bill_organization_positions_status(
    *,
    bill_openstates_id: str,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Check whether a bill's organization positions have been researched at
    all yet — PLAN-bill-document-provenance.md's "Step 1, scoped version"
    (approved 2026-08-01 after 3 rounds of /pm-review).

    Calls GET /api/bill-organization-positions/status/. Keyed by
    bill_openstates_id alone (globally unique), not the
    (jurisdiction, session, gov_id) triple most other reads in this module
    use — this status check isn't BillVersion-scoped, see
    BillOrganizationResearchRun's own model docstring for why.

    broker_api_base/broker_api_token: optional per-call override, see
    get_bill_artifacts' own docstring for why (SYNC-15).

    Returns:
        {"has_rows": bool, "row_count": int}. has_rows is true if this bill
        has ever had a completed find_bill_positions run (regardless of how
        many organizations it found) OR already has real
        BillOrganizationPosition rows from before this tracking existed.
        There's no "not found" case here, unlike get_bill_artifacts/
        get_latest_bill_version — a bill with no research at all simply
        reads {"has_rows": False, "row_count": 0}.

    Raises:
        BrokerClientError: ddp-broker-py rejected the request or was
            unreachable.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot read organization-research status."
        )

    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.get(
                f"{resolved_api_base}/api/bill-organization-positions/status/",
                headers=headers,
                params={"bill_openstates_id": bill_openstates_id},
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the organization-research status read "
            f"({resp.status_code}): {resp.text}"
        )

    return resp.json()


async def write_bill_organization_research_run(
    *,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    invocation_id: str,
    positions_found_count: int,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """Record that organization-position research was attempted for a bill —
    PLAN-bill-document-provenance.md's "Step 1, scoped version" (approved
    2026-08-01 after 3 rounds of /pm-review).

    Called by generate_and_store_bill_organization_positions right after
    find_bill_positions returns a real answer, whether it reports zero
    organizations or many — never called if that dispatch itself fails or
    times out, so a transient failure is never mistaken for "researched,
    found nothing."

    broker_api_base/broker_api_token: optional per-call override, see
    get_bill_artifacts' own docstring for why (SYNC-15).

    Returns:
        {"id": <int>} — the created row's id.

    Raises:
        BrokerClientError: ddp-broker-py rejected the write or was
            unreachable.
    """
    settings = get_settings()
    resolved_api_base = broker_api_base if broker_api_base is not None else settings.ddp_broker_api_base
    resolved_api_token = broker_api_token if broker_api_token is not None else settings.ddp_broker_api_token
    if not resolved_api_base:
        raise BrokerClientError(
            "DDP_BROKER_API_BASE is not configured — cannot write BillOrganizationResearchRun."
        )

    payload = {
        "bill_openstates_id": bill_openstates_id,
        "jurisdiction": jurisdiction,
        "session_code": session_code,
        "invocation_id": invocation_id,
        "positions_found_count": positions_found_count,
    }
    headers = {"Authorization": f"Bearer {resolved_api_token}"}

    async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
        try:
            resp = await client.post(
                f"{resolved_api_base}/api/bill-organization-research-runs/",
                headers=headers,
                json=payload,
            )
        except httpx.RequestError as exc:
            raise BrokerClientError(f"ddp-broker-py unreachable: {exc}") from exc

    if resp.status_code >= 400:
        raise BrokerClientError(
            f"ddp-broker-py rejected the BillOrganizationResearchRun write "
            f"({resp.status_code}): {resp.text}"
        )

    result = resp.json()
    logger.info(
        "BillOrganizationResearchRun written",
        bill_openstates_id=bill_openstates_id,
        run_id=result.get("id"),
        positions_found_count=positions_found_count,
    )
    return result
