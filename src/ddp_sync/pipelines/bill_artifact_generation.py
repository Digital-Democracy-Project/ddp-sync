"""Phase 8 write path — ddp-infra's PLAN-bill-document-provenance.md.

Connects two pieces that already existed separately but were never wired
together: LegBot dispatch (services/legbot_client.py, shipped 2026-07-21,
dispatch-and-return only) and the BillArtifact ledger (ddp-broker-py Phase 6,
merged 2026-07-26). This module is the plan's step 4: write LegBot's result
to ddp-broker-py.

Decided 2026-08-10 (Ramon): this module does NOT also ingest into Pinecone.
LegBot's output already lands in queryable BillArtifact rows VoteBot can
read directly -- re-embedding LegBot's own summary would duplicate the
original "embed the full bill document" design intent for a different
purpose (deep full-text query, not structured artifact lookup) without
serving either well. If VoteBot needs full-bill-text Pinecone search, that
belongs in a new task or an extension of ddp-open-states' bill archiver
(which already owns the full archived text this module's LegBot dispatch
also reads via bill_source resolution below) -- not duplicated here. The
Pinecone primitives (IngestionPipeline, DocumentMetadata, EmbeddingService)
are untouched and still cataloged in primitives.md; this module simply
doesn't call them.

bill_summary/bill_pros_cons/bill_vote_yes_frame/bill_vote_no_frame/
bill_supporting_orgs/bill_opposing_orgs/bill_impact_analysis all dispatch
via generate_and_store_bill_artifact, below -- a single caller-supplied
bill_source, one dispatch_bill_question call each.

bill_changelog is the 8th type, but doesn't fit that shape (it needs a
prior version's text plus a precomputed diff, not a single bill_source)
-- see generate_and_store_bill_changelog, its own function further down
this file, not a branch of generate_and_store_bill_artifact. Until this
was added (ddp-infra's "bill_changelog's missing BillArtifact write path",
approved 2026-08-01 after 5 rounds of /pm-review), bill_changelog's only
caller of dispatch_bill_changelog was bill_version.py's legacy
_generate_and_ingest_changelog, which writes to Pinecone only, never
BillArtifact -- that function is untouched by this change and still
serves whatever the Webflow-CMS sync flow needs it for.

Scope note: this module generates and stores ONE artifact for a caller-
supplied bill version. It does NOT implement Phase 8's step 1 ("find bill
versions that don't have the artifacts they need yet") — that requires
BillVersion rows to actually exist, which is Phase 4's job, not yet built.

bill_source resolution (added 2026-07-30, ddp-infra's "Real gap found
2026-07-29/30" design): before dispatching to LegBot, check whether
ddp-open-states already has archived text for this bill's latest version
(local_openstates_client.get_archived_bill_text, OPEN-13) and use it
directly if present -- skipping the live-fetch-and-re-extract LegBot would
otherwise do for a document ddp-open-states already extracted once. Falls
back to the caller-supplied bill_source (a live URL) unchanged when no
archived text is available, exactly as before this change. Scoped to the
7 single-version artifact types generate_and_store_bill_artifact handles
-- bill_source here is always resolved for a bill's *current* version, so
this never applies to generate_and_store_bill_changelog, which resolves
its own two inputs via get_archived_changelog_inputs instead (no live-
fetch fallback at all -- see that function's own docstring).
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import httpx
import structlog

from ddp_sync.config import get_settings
from ddp_sync.services.broker_client import (
    BrokerClientError,
    artifact_counts_as_present,
    get_bill_artifact_coverage_all_versions,
    get_bill_topics_taxonomy,
    write_bill_artifact,
)
from ddp_sync.services.legbot_client import (
    TERMINAL_STATUSES,
    LegBotDispatchError,
    check_task_status,
    dispatch_bill_changelog,
    dispatch_bill_question,
    dispatch_with_claude_fallback,
    read_task_result,
)
from ddp_sync.services.local_openstates_client import (
    TextSourceUnreachable,
    get_archived_bill_text,
    get_archived_version_transitions,
)
from ddp_sync.services.loop_guard import DiskReadTimeout, run_disk_read
from ddp_sync.services.redis_store import get_redis_store

logger = structlog.get_logger()

# artifact_type -> LegBot question_type (config/legbot_questions.yaml, ddp-agents)
_ARTIFACT_TYPE_TO_QUESTION_TYPE = {
    "bill_summary": "summary_500char",
    "bill_pros_cons": "pros_cons",
    "bill_vote_yes_frame": "vote_yes_frame",
    "bill_vote_no_frame": "vote_no_frame",
    "bill_supporting_orgs": "supporting_orgs",
    "bill_opposing_orgs": "opposing_orgs",
    "bill_impact_analysis": "impact_analysis",
    "bill_topics": "bill_topics",
}

# artifact_types whose answer is already plain text under an answer["text"]
# key (config/legbot_questions.yaml's output_shape) — flattened identically.
_TEXT_ANSWER_ARTIFACT_TYPES = {"bill_summary", "bill_vote_yes_frame", "bill_vote_no_frame"}

# artifact_types whose answer is a single list under answer["org_types"]
# ([{type, reason}, ...], config/legbot_questions.yaml) — flattened identically.
_ORG_TYPES_ANSWER_ARTIFACT_TYPES = {"bill_supporting_orgs", "bill_opposing_orgs"}

# bill_topics' list (SYNC-134): read live from ddp-broker-py's Topic table (`GET /api/bill-topics/taxonomy/`,
# BROKER-314), so a topic staff add in the broker admin is accepted on the next run with no release. Kept per
# broker base for _BILL_TOPICS_CACHE_SECONDS; when a refresh fails, the last list that broker gave is used. With
# no list at all, bill_topics is not generated (BrokerClientError): there is no built-in fallback list. The names
# are display strings, matched trimmed and case-insensitively; `version` is recorded on each row written.
_BILL_TOPICS_CACHE_SECONDS = 300
_bill_topics_cache: dict[str, tuple[float, dict]] = {}


async def _bill_topics_taxonomy(broker_api_base: str | None, broker_api_token: str | None) -> dict:
    """The bill-topics list for this broker: cached, refreshed after _BILL_TOPICS_CACHE_SECONDS.

    Raises:
        BrokerClientError: the broker could not give a list and none was cached for it.
    """
    key = broker_api_base if broker_api_base is not None else get_settings().ddp_broker_api_base
    cached = _bill_topics_cache.get(key)
    if cached is not None and time.monotonic() - cached[0] < _BILL_TOPICS_CACHE_SECONDS:
        return cached[1]
    try:
        taxonomy = await get_bill_topics_taxonomy(broker_api_base=broker_api_base, broker_api_token=broker_api_token)
    except BrokerClientError as exc:
        if cached is None:
            raise BrokerClientError(f"no bill-topics list, bill_topics not generated: {exc}") from exc
        logger.warning("bill_topics_list_refresh_failed_using_cached", version=cached[1]["version"], error=str(exc))
        return cached[1]
    if cached is None or cached[1]["version"] != taxonomy["version"]:
        logger.info("bill_topics_list_loaded", version=taxonomy["version"], topics=len(taxonomy["topics"]),
                    max_topics=taxonomy["max_topics"])
    _bill_topics_cache[key] = (time.monotonic(), taxonomy)
    return taxonomy


class ArchivedVersionMismatchError(Exception):
    """Raised when get_archived_changelog_inputs resolved a different version as
    "latest" than the one the caller asked to generate a changelog for.

    Deliberately never accompanied by any BillArtifact write, successful or
    failed -- see generate_and_store_bill_changelog's own docstring for why.
    """


def _bullet_text(item) -> str:
    """One list item as a sentence (SYNC-202). LegBot's changelog fields are declared as lists of strings, but the model
    sometimes answers a dictionary ({"provision": ..., "change": ...}); printing that gave raw code in the public text.
    A string is returned unchanged. A dictionary becomes "provision: change", skipping a part that is missing or empty, or
    its values in order when it has neither key."""
    if not isinstance(item, dict):
        return str(item)
    if "provision" in item or "change" in item:
        parts = [item.get("provision"), item.get("change")]
    else:
        parts = list(item.values())
    return ": ".join(str(part).strip() for part in parts if part and str(part).strip())


def _bullet_list(items: list) -> str:
    return "\n".join(f"- {_bullet_text(item)}" for item in items) if items else "- None"


def _bill_changelog_content_from_answer(
    answer: dict, *, old_version_note: str, new_version_note: str
) -> str:
    """Flatten LegBot's bill_changelog answer into BillArtifact.content.

    Reuses bill_version.py's own _generate_and_ingest_changelog template
    verbatim (bullet-list helper, section structure) -- ddp-next's real
    BillChangelog.tsx parses content as light Markdown (##/### headings, -
    bullets, **bold**), not JSON, confirmed by reading that component
    directly. old_version_note/new_version_note are caller-side context
    (the two versions being diffed), not part of LegBot's own answer --
    the legacy template also sourced them this way, not from the answer.
    One deliberate difference from that legacy template: no "## What
    Changed: {bill_title}" top-level heading -- generate_and_store_
    bill_changelog has no bill_title parameter (not part of the reviewed
    design), and BillChangelog.tsx already renders its own "What Changed"
    section label above this content, so repeating it here would just be
    redundant.
    """
    return f"""**From:** {old_version_note}
**To:** {new_version_note}

### Sections Added
{_bullet_list(answer.get("sections_added") or [])}

### Sections Removed
{_bullet_list(answer.get("sections_removed") or [])}

### Sections Modified
{_bullet_list(answer.get("sections_modified") or [])}

### Key Policy Implications
{answer.get("policy_implications") or "None noted."}"""


# SYNC-47: fields bill_changelog's own answer shape declares for what
# actually changed -- deliberately excludes policy_implications, which the
# model reliably fills with its own refusal rationale ("the diff does not
# contain the actual text of the new version...") even when it also sets
# insufficient_information=true, rather than with real analysis. Counting
# that field here would treat a refusal's own explanation as evidence the
# answer is usable -- the same shape of trap AGENTS-79's own detector had to
# guard against for source_support.
_CHANGELOG_STRUCTURAL_FIELDS = ("sections_added", "sections_removed", "sections_modified")


def _bill_changelog_has_structural_content(answer: dict) -> bool:
    """True when bill_changelog's answer has real added/removed/modified
    content, regardless of what insufficient_information says (SYNC-47).

    Confirmed live 2026-08-31: 3 of 73 real bill_changelog calls set
    insufficient_information=true while sections_added/sections_removed
    were genuinely populated (Committee-substitute/Governor's-recommendation
    transitions) -- CAMS's own legbot_insufficient_but_populated detector
    fired on all 3. Before this existed, that content was discarded
    wholesale (AGENTS-79); this is what makes it publishable instead.
    """
    return any(answer.get(field) for field in _CHANGELOG_STRUCTURAL_FIELDS)


def _canonicalize_bill_topic(raw_topic: str, canonical_by_fold: dict[str, str]) -> str | None:
    """Match a raw topic string (trimmed, case-insensitive) to its canonical
    name in the list, or None if it isn't a member.
    """
    return canonical_by_fold.get(raw_topic.strip().casefold())


def _filter_bill_topics(answer: dict, *, bill_openstates_id: str, taxonomy: dict) -> tuple[str, list[str]] | None:
    """Deterministic filter/flatten for bill_topics' answer shape (ddp-infra's
    PLAN-legbot.md §27), in the plan's specified order:

    1. canonicalize every raw topic (trimmed, case-insensitive); drop
       duplicates and non-members (each drop logged).
    2. if primary_topic is a valid member absent from the surviving topics,
       prepend it (logged).
    3. cap at the list's max_topics, keeping the primary when one was established
       in step 2.
    4. if primary_topic itself was dropped as a non-member, promote the
       first surviving topic to primary (logged).

    Returns:
        (primary, topics) with primary always a member of topics, or None if
        zero topics survive (the caller records a failed artifact row for
        that case rather than writing empty/misleading content).
    """
    canonical_by_fold = {name.strip().casefold(): name for name in taxonomy["topics"]}
    max_topics = taxonomy["max_topics"]
    topics: list[str] = []
    seen: set[str] = set()
    for raw_topic in answer.get("topics") or []:
        canonical = _canonicalize_bill_topic(raw_topic, canonical_by_fold)
        if canonical is None:
            logger.info(
                "bill_topics_dropped_non_member",
                bill_openstates_id=bill_openstates_id, raw_topic=raw_topic,
            )
            continue
        if canonical in seen:
            logger.info(
                "bill_topics_dropped_duplicate",
                bill_openstates_id=bill_openstates_id, topic=canonical,
            )
            continue
        seen.add(canonical)
        topics.append(canonical)

    raw_primary = answer.get("primary_topic")
    primary = _canonicalize_bill_topic(raw_primary, canonical_by_fold) if raw_primary else None

    if primary is not None and primary not in topics:
        topics.insert(0, primary)
        logger.info(
            "bill_topics_primary_prepended",
            bill_openstates_id=bill_openstates_id, primary_topic=primary,
        )

    if len(topics) > max_topics:
        if primary is not None:
            topics = [primary] + [t for t in topics if t != primary][: max_topics - 1]
        else:
            topics = topics[:max_topics]
        logger.info(
            "bill_topics_truncated",
            bill_openstates_id=bill_openstates_id, kept_topics=topics,
        )

    if primary is None and raw_primary and topics:
        primary = topics[0]
        logger.info(
            "bill_topics_primary_promoted",
            bill_openstates_id=bill_openstates_id, promoted_topic=primary,
            dropped_primary_topic=raw_primary,
        )

    if not topics:
        return None

    return primary or topics[0], topics


def _bill_topics_content(primary: str, topics: list[str]) -> str:
    return f"**Primary:** {primary}\n\n{_bullet_list(topics)}"


def _content_from_answer(artifact_type: str, answer: dict) -> str:
    """Flatten LegBot's structured answer into BillArtifact.content.

    bill_summary/bill_vote_yes_frame/bill_vote_no_frame's answer is already
    plain text. pros_cons/supporting_orgs/opposing_orgs/bill_impact_analysis'
    answers are structured — stored as a JSON string rather than inventing a
    Markdown format the plan doesn't specify; a consumer rendering these
    artifact types should json.loads() the content back.
    """
    if artifact_type in _TEXT_ANSWER_ARTIFACT_TYPES:
        return answer["text"]
    if artifact_type == "bill_pros_cons":
        return json.dumps({"pros": answer["pros"], "cons": answer["cons"]})
    if artifact_type in _ORG_TYPES_ANSWER_ARTIFACT_TYPES:
        return json.dumps({"org_types": answer["org_types"]})
    if artifact_type == "bill_impact_analysis":
        return json.dumps({
            "affected_parties": answer["affected_parties"],
            "fiscal_or_programmatic_effects": answer["fiscal_or_programmatic_effects"],
            "effective_date": answer["effective_date"],
        })
    raise ValueError(f"Unsupported artifact_type for content extraction: {artifact_type}")


def _pin_fields(answer: dict) -> dict:
    """What wrote this answer, as write_bill_artifact's keywords (SYNC-206, AGENTS-282): LegBot stamps every bill artifact
    answer with `model_version` (the backend's exact string), `prompt_version` and `prompt_hash`. An answer without them (a
    LegBot that predates AGENTS-282, or a stored answer from before it) gives None for each: the row then reads as
    "written before pinning" (empty means legacy), exactly as today."""
    return {key: (answer.get(key) or None) for key in ("model_version", "prompt_version", "prompt_hash")}


# SYNC-241: the reason a LegBot that refuses bill text it finds unreadable (ddp-agents INGEST, AGENTS-314) puts on its decline.
# A different reason from `diff_unavailable` (SYNC-240): that one says a comparison could not be made, this one says there
# is no readable bill text at all.
BILL_TEXT_EMPTY_REASON = "bill_text_empty"


def _is_bill_text_empty_decline(answer: object) -> bool:
    """True for a decline whose reason is `bill_text_empty`. Not a failure of any bill: no row is written, so the next run
    asks again (a failed row would count as "present" under the never-regenerate rule, BROKER-130)."""
    return (isinstance(answer, dict) and bool(answer.get("insufficient_information"))
            and answer.get("reason") == BILL_TEXT_EMPTY_REASON)


# SYNC-248: LegBot (AGENTS-315) puts `decline_kind` on every insufficient_information answer: "model_decline" = the model read
# the text and said it cannot answer (a decline), "error" = no model answer existed and the flag only stands in for it.
# The failed row is written exactly as before; the kind only rides back on the return so the run can count a decline apart
# from a failure. Absent (an older LegBot) or any other value reads as a failure: nothing is called a decline without LegBot
# saying so.
DECLINE_KIND_KEY = "decline_kind"
DECLINE_KIND_MODEL = "model_decline"


def _decline_fields(answer: dict) -> dict:
    """`{"decline_kind": "model_decline"}` when LegBot labelled this answer a model decline, else {} (no new key)."""
    return {DECLINE_KIND_KEY: DECLINE_KIND_MODEL} if answer.get(DECLINE_KIND_KEY) == DECLINE_KIND_MODEL else {}


def is_model_decline(result: object) -> bool:
    """True for a `failed` result that LegBot labelled a model decline (see DECLINE_KIND_MODEL)."""
    return (isinstance(result, dict) and result.get("status") == "failed"
            and result.get(DECLINE_KIND_KEY) == DECLINE_KIND_MODEL)


async def _resolve_bill_source(bill_openstates_id: str, *, strict: bool = False) -> str | None:
    """Resolve a bill's current text from ddp-open-states' own archive --
    the only source. No live-URL fallback anymore.

    Checks the local api-v3 instance for already-archived, already-extracted
    text for this bill's latest version (OPEN-13). Returns that text if
    present, so LegBot is always handed real, already-quality-verified
    content -- never a bare URL it would have to fetch and extract itself.

    Removed the previous live_url_fallback behavior (falling back to a
    caller-supplied URL when nothing was archived): LegBot has no business
    ever reaching out to the public internet on its own, and every hour of
    OPEN-48 data-quality work (OPEN-15/33/34/76/85 and whatever lands after)
    exists specifically to make ddp-open-states' Postgres archive the one
    trustworthy source of bill text -- a silent fallback to an unverified
    live fetch would undo that guarantee for exactly the bills that need it
    most (the ones not yet backfilled). Returns None when nothing is
    archived; every caller must skip/fail gracefully rather than dispatch
    with no real text, the same posture generate_and_store_bill_changelog's
    get_archived_changelog_inputs already has.

    SYNC-259: `strict=True` (generate_and_store_bill_artifact) raises TextSourceUnreachable when api-v3 did not
    answer, so the caller records a failure instead of "nothing archived"; None then means only that api-v3
    answered and holds no text. Other callers keep the default.
    """
    if strict:
        archived_text = await get_archived_bill_text(bill_openstates_id, raise_if_unreachable=True)
    else:
        archived_text = await get_archived_bill_text(bill_openstates_id)
    if archived_text:
        logger.info(
            "Using ddp-open-states' archived bill text",
            bill_openstates_id=bill_openstates_id,
        )
        return archived_text
    return None


async def generate_and_store_bill_artifact(
    *,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    version_date: str,
    version_note: str,
    artifact_type: str,
    target_artifact_id: int | None = None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
    request_id: str | None = None,
    redo: dict | None = None,
    write_failed_row: bool = True,
    fallback_events: list | None = None,
) -> dict:
    """Dispatch to LegBot, then persist the result to ddp-broker-py.

    fallback_events (AGENTS-355): a list = opt in to ONE Claude retry when the local model's inference times out
    (legbot_client.dispatch_with_claude_fallback appends one event per fallback to it); the retried answer is stored like
    any other. None (the default, every caller but the session pipeline) = no fallback, a timeout propagates as before.

    write_failed_row (SYNC-206): False for the "redo older versions" run, which writes over a row that already holds a
    good answer. When LegBot cannot answer now (insufficient_information, no valid topics) nothing is written and the
    old row is left alone; the return is {"status": "failed", "kept_existing_row": True}. True (default) is every other
    caller's behavior, unchanged: a failed row is recorded.

    request_id / redo (SYNC-140): the caller's id for this one request and, for a staff redo, its
    reason and note, sent to LegBot unchanged (see legbot_client.dispatch_bill_question). A result
    LegBot answers for another request id is never written. Both default to None: nothing about
    the call changes for any caller that sends neither.

    No bill_source parameter -- removed along with _resolve_bill_source's
    live-URL fallback (see that function's own docstring). This function
    only ever hands LegBot text ddp-open-states has already archived and
    quality-verified; if nothing is archived, it records a failed row
    without ever dispatching, rather than accepting a caller-supplied URL
    it would otherwise fall back to.

    target_artifact_id (SYNC-62): passed straight through to every
    write_bill_artifact call below -- see that function's own artifact_id
    docstring. Every write in this function targets the same
    (version_date, version_note) the caller supplied, so there is exactly
    one row any of them could mean to update; None (the default) preserves
    every existing caller's natural-key-only behavior unchanged.

    Does not touch Pinecone -- decoupled 2026-08-10, see this module's own
    docstring. A LegBot answer flagged insufficient_information is recorded
    as a failed row (failure_stage=generation), not silently dropped, per
    Phase 6's failure-tracking design.

    Genuinely unrecoverable failures — LegBot unreachable/timed out
    (LegBotDispatchError), or ddp-broker-py rejecting/unreachable
    (BrokerClientError) — propagate to the caller rather than being
    swallowed; there's no BillArtifact row to record them on in the second
    case, and no point creating a placeholder failed row from a dispatch
    that produced no answer at all in the first.

    broker_api_base/broker_api_token pass straight through to
    write_bill_artifact -- see that function's own docstring; None (the
    default) preserves this function's existing behavior for every caller
    that doesn't need per-call broker routing (SYNC-9's batch pipeline).

    Returns:
        For "complete"/"failed": the BillArtifact write response as
        ddp-broker-py's API reports it (today, just `id`/`created` -- that
        serializer doesn't echo `status` back), merged with this function's
        own authoritative `status` under the `status` key -- applied last,
        so it always wins over whatever the broker response itself
        contains. SYNC-24: callers (session_pipeline_runner.py's
        `_process_bill`) need to know which of the two actually happened
        without re-deriving it from failure_stage/failure_reason
        themselves. Confirmed both current callers are safe regardless:
        `_process_bill_inner` only ever reads `.get("status")`,
        `dispatch_and_record_bill_artifact` discards the return value
        entirely.

        For "not_applicable" (OPEN-297: no archived text yet -- no
        `id`/`created`, since no write is attempted at all): a bare
        `{"status": "not_applicable"}`. Not a terminal state -- there is no
        persisted row and no attempt record anywhere, so this bill is
        indistinguishable from "never tried" and is re-dispatched on every
        future run regardless of `retry_failed` (contrast a real `failed`
        row, which SYNC-42 deliberately leaves stuck unless the caller
        explicitly opts into `retry_failed=True`).
    """
    if artifact_type not in _ARTIFACT_TYPE_TO_QUESTION_TYPE:
        raise ValueError(f"Unsupported artifact_type for Phase 8 dispatch: {artifact_type}")

    question_type = _ARTIFACT_TYPE_TO_QUESTION_TYPE[artifact_type]
    resolved_bill_source = await _resolve_bill_source(bill_openstates_id, strict=True)
    if resolved_bill_source is None:
        # OPEN-297: this used to attempt a `failed` BillArtifact write here,
        # but write_bill_artifact only ever attaches to an EXISTING Bill row
        # -- and session_pipeline_runner.py's own ensure_bill_exists gate
        # (SYNC-21) deliberately never creates that row while archived_text
        # is falsy, for the exact same reason this function has none to
        # work with. The two checks agreeing was never in question; the bug
        # was this function still trying to write anyway, which
        # ddp-broker-py then rejected with a confusing "No Bill exists"
        # error instead of the real, mundane "nothing archived yet" cause.
        #
        # Fixed the same way generate_and_store_bill_changelog already
        # handles its own "nothing to work with yet" case (SYNC-44/AC4) --
        # log and return status="not_applicable" without attempting any
        # broker write. The caller (session_pipeline_runner.py's per-type
        # dispatch) already has an `elif status == "not_applicable"` branch
        # feeding result["artifacts_not_applicable"], previously reached
        # only via bill_changelog -- no caller-side change needed. A bill
        # naturally falls through to "needs dispatch" again on its next run
        # once real text shows up, rather than being retried forever (no
        # row written) or stuck skipped (a `failed` row, retried only with
        # retry_failed=True, which the standing production runs don't set).
        logger.info(
            "No archived bill text -- not a failure, nothing to write",
            bill_openstates_id=bill_openstates_id,
            artifact_type=artifact_type,
        )
        return {"status": "not_applicable"}

    # SYNC-134: the list comes first, so a broker that cannot give one costs no LegBot call and writes no row.
    taxonomy = None
    generation_config = None
    if artifact_type == "bill_topics":
        taxonomy = await _bill_topics_taxonomy(broker_api_base, broker_api_token)
        generation_config = {"bill_topics_list_version": taxonomy["version"]}

    # The answer is checked against the same list LegBot was given (AGENTS-181 takes it from the request).
    async def _call(force_backend, retry_request_id, on_task_created):
        extra = {"request_id": retry_request_id, "redo": redo} if retry_request_id is not None else {}
        if force_backend is not None:  # AGENTS-355: only the Claude retry sends these two; the first try is unchanged
            extra.update(force_backend=force_backend, on_task_created=on_task_created)
        return await dispatch_bill_question(resolved_bill_source, question_type, topic_list=taxonomy, **extra)

    dispatch_result = await dispatch_with_claude_fallback(
        _call, events=fallback_events, bill=bill_openstates_id, artifact_type=artifact_type,
        input_chars=len(resolved_bill_source), request_id=request_id)
    answer = dispatch_result["answer"]
    model_name = dispatch_result.get("backend")
    if _is_bill_text_empty_decline(answer):  # SYNC-241: before the failed-row branch below
        logger.info("bill_text_empty_declined_by_legbot_nothing_written", bill_openstates_id=bill_openstates_id,
                    artifact_type=artifact_type)
        return {"status": "not_applicable"}
    if taxonomy is not None and answer.get("topics_version") not in (None, taxonomy["version"]):
        logger.warning("bill_topics_list_version_mismatch", bill_openstates_id=bill_openstates_id,
                       sent=taxonomy["version"], answered=answer.get("topics_version"))

    if answer.get("insufficient_information"):
        logger.info(
            "LegBot reported insufficient_information — recording a failed artifact",
            bill_openstates_id=bill_openstates_id,
            artifact_type=artifact_type,
        )
        if not write_failed_row:
            return {"status": "failed", "kept_existing_row": True, **_decline_fields(answer)}
        broker_result = await write_bill_artifact(
            bill_openstates_id=bill_openstates_id,
            jurisdiction=jurisdiction,
            session_code=session_code,
            version_date=version_date,
            version_note=version_note,
            artifact_type=artifact_type,
            content="",
            status="failed",
            failure_stage="generation",
            failure_reason="insufficient_information",
            model_name=model_name,
            **_pin_fields(answer),
            generation_config=generation_config,
            artifact_id=target_artifact_id,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
        return {**broker_result, "status": "failed", **_decline_fields(answer)}

    if artifact_type == "bill_topics":
        filtered = _filter_bill_topics(answer, bill_openstates_id=bill_openstates_id, taxonomy=taxonomy)
        if filtered is None:
            logger.info(
                "bill_topics had zero valid topics -- recording a failed artifact",
                bill_openstates_id=bill_openstates_id,
            )
            if not write_failed_row:
                return {"status": "failed", "kept_existing_row": True}
            broker_result = await write_bill_artifact(
                bill_openstates_id=bill_openstates_id,
                jurisdiction=jurisdiction,
                session_code=session_code,
                version_date=version_date,
                version_note=version_note,
                artifact_type=artifact_type,
                content="",
                status="failed",
                failure_stage="generation",
                failure_reason="no_valid_topics",
                model_name=model_name,
                **_pin_fields(answer),
                generation_config=generation_config,
                artifact_id=target_artifact_id,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
            )
            return {**broker_result, "status": "failed"}
        primary, topics = filtered
        content = _bill_topics_content(primary, topics)
    else:
        content = _content_from_answer(artifact_type, answer)

    broker_result = await write_bill_artifact(
        bill_openstates_id=bill_openstates_id,
        jurisdiction=jurisdiction,
        session_code=session_code,
        version_date=version_date,
        version_note=version_note,
        artifact_type=artifact_type,
        content=content,
        status="complete",
        model_name=model_name,
        **_pin_fields(answer),
        generation_config=generation_config,
        # SYNC-43: AGENTS-80's source_support, recorded rather than dropped.
        # Only "inferred" marks anything -- see _validation_notes_for.
        source_support=answer.get("source_support"),
        artifact_id=target_artifact_id,
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
    )
    return {**broker_result, "status": "complete"}


async def _write_changelog_answer(
    *,
    answer: dict,
    model_name: str | None,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    version_date: str,
    version_note: str,
    old_version_date: str,
    old_version_note: str,
    target_artifact_id: int | None,
    broker_api_base: str | None,
    broker_api_token: str | None,
    write_failed_row: bool = True,
    complete_only: bool = False,
) -> dict:
    """Turn an already-obtained LegBot bill_changelog answer into a written
    BillArtifact -- the processing/write half of _dispatch_and_write_
    changelog below, factored out so SYNC-61's recovery sweep can reuse it
    verbatim for an answer it read off disk instead of one it just
    dispatched. Nothing in this function knows or cares which of those two
    ways the answer arrived; see _dispatch_and_write_changelog's own
    docstring for the split rationale.

    SYNC-61 follow-up: the normal dispatch path's `answer` always comes
    straight from a freshly-parsed CAMS response, but the recovery sweep's
    `answer` comes from a task_result.json written at some earlier time --
    which can itself be corrupted (seen in practice: a truncated/invalid
    JSON string stored where a dict was expected). A malformed answer is
    treated the same way as an unreadable one -- raising the same
    LegBotDispatchError read_task_result itself raises for that case --
    so every caller has exactly one exception type to handle for "this
    stored answer can't be used," rather than this function crashing with
    a bare AttributeError partway through and leaving the caller's own
    try/except (scoped to BrokerClientError) unable to catch it.
    """
    if not isinstance(answer, dict):
        raise LegBotDispatchError(
            f"bill_changelog answer is not a dict (got {type(answer).__name__}) -- "
            "cannot be processed, likely a corrupted stored task_result.json"
        )
    if _is_bill_text_empty_decline(answer):  # SYNC-241: also for a recovered answer; never a failed row
        logger.info("bill_text_empty_declined_by_legbot_nothing_written", bill_openstates_id=bill_openstates_id,
                    artifact_type="bill_changelog", version_note=version_note)
        return {"status": "not_applicable"}
    if complete_only and answer.get("insufficient_information"):
        # SYNC-304: the regeneration of a complete changelog writes only an answer LegBot gives without the flag: not a failed
        # row (write_failed_row), and not SYNC-47's flagged-but-populated row below either. The old row stays.
        logger.info("bill_changelog_regeneration_declined_old_row_kept", bill_openstates_id=bill_openstates_id,
                    version_note=version_note, reason=answer.get("reason"))
        return {"status": "failed", "kept_existing_row": True, **_decline_fields(answer)}
    if answer.get("insufficient_information"):
        # SYNC-47: a flagged answer that still carries real structural
        # content is published, not discarded -- see
        # _bill_changelog_has_structural_content's own docstring for the
        # live evidence this is responding to.
        if _bill_changelog_has_structural_content(answer):
            populated_fields = [
                field for field in _CHANGELOG_STRUCTURAL_FIELDS if answer.get(field)
            ]
            logger.warning(
                "AUDIT sync_bill_changelog_insufficient_but_populated -- "
                "publishing with a review marker instead of discarding (SYNC-47)",
                bill_openstates_id=bill_openstates_id,
                version_note=version_note,
                populated_fields=populated_fields,
            )
            content = _bill_changelog_content_from_answer(
                answer,
                old_version_note=old_version_note,
                new_version_note=version_note,
            )
            broker_result = await write_bill_artifact(
                bill_openstates_id=bill_openstates_id,
                jurisdiction=jurisdiction,
                session_code=session_code,
                version_date=version_date,
                version_note=version_note,
                artifact_type="bill_changelog",
                content=content,
                status="complete",
                model_name=model_name,
                **_pin_fields(answer),
                insufficient_but_populated=True,
                compare_version_date=old_version_date,
                compare_version_note=old_version_note,
                artifact_id=target_artifact_id,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
            )
            return {**broker_result, "status": "complete"}

        logger.info(
            "LegBot reported insufficient_information for bill_changelog -- "
            "recording a failed artifact",
            bill_openstates_id=bill_openstates_id,
            version_note=version_note,
        )
        if not write_failed_row:  # SYNC-206: a redo never replaces a good row with a failed one
            return {"status": "failed", "kept_existing_row": True, **_decline_fields(answer)}
        broker_result = await write_bill_artifact(
            bill_openstates_id=bill_openstates_id,
            jurisdiction=jurisdiction,
            session_code=session_code,
            version_date=version_date,
            version_note=version_note,
            artifact_type="bill_changelog",
            content="",
            status="failed",
            failure_stage="generation",
            failure_reason=answer.get("reason", "insufficient_information"),
            model_name=model_name,
            **_pin_fields(answer),
            compare_version_date=old_version_date,
            compare_version_note=old_version_note,
            artifact_id=target_artifact_id,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
        return {**broker_result, "status": "failed", **_decline_fields(answer)}

    content = _bill_changelog_content_from_answer(
        answer,
        old_version_note=old_version_note,
        new_version_note=version_note,
    )

    try:
        broker_result = await write_bill_artifact(
            bill_openstates_id=bill_openstates_id,
            jurisdiction=jurisdiction,
            session_code=session_code,
            version_date=version_date,
            version_note=version_note,
            artifact_type="bill_changelog",
            content=content,
            status="complete",
            model_name=model_name,
            **_pin_fields(answer),
            source_support=answer.get("source_support"),  # SYNC-43
            compare_version_date=old_version_date,
            compare_version_note=old_version_note,
            artifact_id=target_artifact_id,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
        return {**broker_result, "status": "complete"}
    except BrokerClientError:
        # Distinguishable from other write failures, per this design's own
        # review: includes the compare_version fields that were attempted,
        # so an operator can tell a compare_version FK-resolution failure
        # (api-v3 has archived a version ddp-broker-py's BillVersion table
        # hasn't synced yet -- rare) apart from any other rejection.
        logger.exception(
            "bill_changelog_write_failed",
            bill_openstates_id=bill_openstates_id,
            compare_version_date=old_version_date,
            compare_version_note=old_version_note,
        )
        raise


# SYNC-61: the maximum wall-clock time a single LegBot dispatch could
# legitimately still be in flight -- CAMS's own two-phase deadline
# (legbot_queue_wait_timeout_seconds while queued, then
# legbot_dispatch_timeout_seconds once generation starts), plus a buffer for
# the time this process itself spends between polls and around the HTTP
# calls. A tracked task older than this AND still present means the poller
# that would have deleted its record never got the chance to -- it isn't a
# liveness signal that can go stale on its own the way a heartbeat can, so
# no separate heartbeat mechanism is needed here (contrast SYNC_TASK_PREFIX's
# multi-step sync jobs, which do heartbeat).
_LEGBOT_TASK_STALE_BUFFER_SECONDS = 300


def _broker_api_token_for_base(broker_api_base: str | None) -> str | None:
    """Resolve the right broker_api_token for a given broker_api_base without
    ever persisting the token itself in Redis (SYNC-61 /pm-review: tracking
    records live for up to LEGBOT_TASK_TTL, and a real secret has no business
    sitting in Redis for days when it doesn't need to). There are only ever a
    handful of distinct (base, token) pairs in play -- see
    triggers.py's _resolve_batch_broker_target -- so this just matches the
    recorded base against each configured pair and falls through to the
    process-wide default (None, which write_bill_artifact/etc. already
    resolve to settings.ddp_broker_api_token) if none match.
    """
    if broker_api_base is None:
        return None
    settings = get_settings()
    if broker_api_base == settings.ondemand_broker_api_base_dev:
        return settings.ondemand_broker_api_token_dev
    if broker_api_base == settings.ondemand_broker_api_base_prod:
        return settings.ondemand_broker_api_token_prod
    if broker_api_base == settings.ddp_broker_api_base:
        return settings.ddp_broker_api_token
    return None


async def _dispatch_and_write_changelog(
    *,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    version_date: str,
    version_note: str,
    old_bill_source: str,
    diff_source: str,
    old_version_date: str,
    old_version_note: str,
    target_artifact_id: int | None = None,
    broker_api_base: str | None,
    broker_api_token: str | None,
    write_failed_row: bool = True,
    complete_only: bool = False,
    fallback_events: list | None = None,
) -> dict:
    """Dispatch one already-resolved version transition to LegBot and persist
    it as a bill_changelog BillArtifact attached to version_date/version_note
    (the transition's newer/target version), diffed against old_version_date/
    old_version_note.

    SYNC-44: the write-side body shared by generate_and_store_bill_changelog's
    two callers below (the single latest transition, and its own full-history
    walk) -- both resolve WHICH transition(s) to generate differently, but
    dispatch and persist a single, already-resolved one identically.
    LegBotDispatchError and BrokerClientError propagate uncaught from here;
    since SYNC-177 the walk catches them per transition so one failed
    transition does not stop the bill's others (see that loop's comment).

    target_artifact_id (SYNC-62): passed straight through to write_bill_
    artifact -- see that function's own artifact_id docstring. Only ever
    non-None when THIS transition is the one targeting the caller's own
    on-demand placeholder version -- generate_and_store_bill_changelog's
    own docstring explains why every other transition in its walk always
    passes None here.

    SYNC-61: records this dispatch in ddp-sync's own Redis (via
    dispatch_bill_changelog's on_task_created hook, fired before any
    polling begins) with everything _write_changelog_answer needs to
    finish the job later, then deletes that record once THIS process has
    handled the outcome itself -- success, a normal LegBot/broker failure,
    or any other raised exception all count, since in every one of those
    cases something is still running here to deal with it. Only a genuine
    crash somewhere in dispatch_bill_changelog's poll loop skips the
    delete, which is exactly the situation the recovery sweep
    (recover_stale_legbot_dispatches, below) exists to find later.
    """
    dispatched_task_id: str | None = None
    # SYNC-61 /pm-review: only skipped (left False) when the recovery sweep
    # would still have something real to do with the record -- today that's
    # exactly the BrokerClientError case below, where CAMS genuinely
    # finished but persisting the result failed. Every other outcome this
    # process itself reaches (success, or dispatch_bill_changelog raising
    # LegBotDispatchError -- no completed CAMS answer exists to recover)
    # cleans up its own record as before.
    skip_cleanup = False

    async def _track(task_id: str) -> None:
        nonlocal dispatched_task_id
        dispatched_task_id = task_id
        await get_redis_store().set_legbot_task(
            task_id,
            {
                "artifact_type": "bill_changelog",
                "bill_openstates_id": bill_openstates_id,
                "jurisdiction": jurisdiction,
                "session_code": session_code,
                "version_date": version_date,
                "version_note": version_note,
                "old_version_date": old_version_date,
                "old_version_note": old_version_note,
                "target_artifact_id": target_artifact_id,
                "write_failed_row": write_failed_row,  # SYNC-206: the recovery sweep honours a redo's "keep the old row"
                "complete_only": complete_only,  # SYNC-304: and a regeneration's "write only a clean answer"
                # SYNC-61 /pm-review: broker_api_base is just a URL, but
                # broker_api_token can be a real secret (session_pipeline_
                # runner.py's batch caller resolves one per dev/prod target)
                # -- never persisted here, re-resolved from broker_api_base
                # at recovery time instead (_broker_api_token_for_base), so
                # a secret never has to sit in Redis for LEGBOT_TASK_TTL.
                "broker_api_base": broker_api_base,
                "dispatched_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    try:
        async def _call(force_backend, _request_id, remember):
            nonlocal dispatched_task_id
            if dispatched_task_id is not None:
                # AGENTS-355: the stalled first task is dead (cancelled); its recovery record must not outlive it
                await get_redis_store().delete_legbot_task(dispatched_task_id)
                dispatched_task_id = None

            async def _both(task_id: str) -> None:
                await _track(task_id)
                if remember is not None:
                    await remember(task_id)

            return await dispatch_bill_changelog(
                old_bill_source=old_bill_source,
                diff_source=diff_source,
                on_task_created=_both,
                **({"force_backend": force_backend} if force_backend is not None else {}),
            )

        dispatch_result = await dispatch_with_claude_fallback(
            _call, events=fallback_events, bill=bill_openstates_id, artifact_type="bill_changelog",
            input_chars=len(old_bill_source) + len(diff_source))
        # SYNC-240: an unchanged-text hop ("" diff) is handed to LegBot so it can answer "no change to the law text". A
        # LegBot that does not know that answer yet declines an empty diff as `diff_unavailable` (AGENTS-311 is the fix).
        # That decline is not a real failure of this hop: writing a failed row would count as "present" under the
        # never-regenerate rule (AC2/BROKER-130) and keep the later, correct row from ever being written. So nothing is
        # written, exactly as before this ticket, until LegBot answers.
        declined = dispatch_result.get("answer")
        if (
            diff_source == ""
            and isinstance(declined, dict)
            and declined.get("insufficient_information")
            and declined.get("reason") == "diff_unavailable"
        ):
            logger.info(
                "bill_changelog_empty_diff_declined_by_legbot_nothing_written",
                bill_openstates_id=bill_openstates_id,
                version_note=version_note,
            )
            return {"status": "not_applicable"}
        try:
            return await _write_changelog_answer(
                answer=dispatch_result["answer"],
                model_name=dispatch_result.get("backend"),
                bill_openstates_id=bill_openstates_id,
                jurisdiction=jurisdiction,
                session_code=session_code,
                version_date=version_date,
                version_note=version_note,
                old_version_date=old_version_date,
                old_version_note=old_version_note,
                target_artifact_id=target_artifact_id,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
                write_failed_row=write_failed_row,
                complete_only=complete_only,
            )
        except BrokerClientError:
            # SYNC-61 /pm-review: CAMS already finished this task for real --
            # only persisting the result failed. Deleting the tracking
            # record here (the pre-fix behavior) would discard the one
            # thing that lets the recovery sweep retry the write later
            # without paying for an entirely fresh LegBot dispatch. Still
            # propagates uncaught, same convention as before this ticket.
            skip_cleanup = True
            raise
    finally:
        if dispatched_task_id is not None and not skip_cleanup:
            await get_redis_store().delete_legbot_task(dispatched_task_id)


async def recover_stale_legbot_dispatches(
    *, stale_after_seconds: float | None = None
) -> dict:
    """SYNC-61: sweep ddp-sync's own Redis for tracked LegBot dispatches
    whose in-memory poller never came back, and resolve each one for real
    -- reusing the exact dispatch/poll/read sequence that already runs on
    every normal, successful dispatch -- instead of leaving its BillArtifact
    placeholder stuck or blindly paying for a fresh LegBot call that would
    just re-ask a question CAMS may have already answered.

    Called periodically from app.py's zombie-sync watchdog loop (same
    infrastructure and cadence as the scraper pipeline's own stale-task
    recovery, not a new parallel mechanism -- see that watchdog's own
    docstring).

    For each tracked task old enough that its own dispatcher would almost
    certainly have already given up on it one way or another (see
    _LEGBOT_TASK_STALE_BUFFER_SECONDS -- a live, non-crashed dispatcher
    deletes its own record on every outcome including its own timeout, so a
    record surviving this long is normally a crash; not guaranteed, since a
    Redis delete can itself silently fail, so this age check is eligibility
    to inspect CAMS, not proof of a crash on its own):

    * CAMS reports it completed -> read task_result.json (the same file
      the normal path reads) and write the real content via
      _write_changelog_answer, using the recorded target_artifact_id
      (SYNC-62) to resolve the *original* placeholder, not create a new
      row or touch whatever's queued for it now.
    * CAMS reports it failed/cancelled, or has no record of it at all
      (a 404, distinguished from any other error response) -> write a
      `failed` BillArtifact row instead (same id-targeted resolution), so
      the existing retry_failed mechanism (SYNC-42) picks it up on its own
      terms -- this function never re-dispatches itself.
    * CAMS reports it's still queued/running (or any other non-terminal
      status this code doesn't recognize) -> genuinely still active, or a
      live dispatcher's own cleanup just hasn't happened yet -- leave the
      record in place rather than guessing it's failed.
    * CAMS itself is unreachable, or returns some other error status, or
      reading a completed task's result fails -> leave the record in
      place and try again on the next sweep; logged, never raised, so one
      bad task never blocks the rest of the sweep.

    Either way, once a tracked task is resolved, its Redis record is
    deleted -- this is a working set of in-flight dispatches, not a
    permanent log.

    Returns:
        {"checked": int, "recovered": int, "marked_failed": int} -- counts
        for the caller to log, not acted on by anything itself.
    """
    redis_store = get_redis_store()
    settings = get_settings()
    if stale_after_seconds is None:
        stale_after_seconds = (
            settings.legbot_queue_wait_timeout_seconds
            + settings.legbot_dispatch_timeout_seconds
            + _LEGBOT_TASK_STALE_BUFFER_SECONDS
        )

    checked = 0
    recovered = 0
    marked_failed = 0

    for task_id in await redis_store.get_all_legbot_task_ids():
        record = await redis_store.get_legbot_task(task_id)
        if record is None:
            continue  # already resolved/expired between listing and reading

        try:
            dispatched_at = datetime.fromisoformat(record["dispatched_at"])
        except (KeyError, ValueError):
            logger.warning(
                "recover_stale_legbot_dispatches: record has no valid "
                "dispatched_at -- skipping rather than guessing its age",
                task_id=task_id,
            )
            continue
        age = (datetime.now(timezone.utc) - dispatched_at).total_seconds()
        if age < stale_after_seconds:
            continue  # still plausibly in-flight -- its own dispatcher owns it

        checked += 1
        try:
            status_body = await check_task_status(task_id)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                # CAMS has no record of this task at all -- the AC's other
                # named case alongside an explicit failed/cancelled status,
                # not a transient reachability problem. Must resolve now,
                # same as any other terminal status, or a task CAMS lost
                # entirely would retry forever and never reach
                # retry_failed.
                status_body = {"status": "not_found"}
            else:
                logger.warning(
                    "recover_stale_legbot_dispatches: CAMS returned an "
                    "error status -- will retry on the next sweep",
                    task_id=task_id, error=str(exc),
                )
                continue
        except Exception as exc:  # noqa: BLE001 -- CAMS unreachable, retry next sweep
            logger.warning(
                "recover_stale_legbot_dispatches: could not reach CAMS -- "
                "will retry on the next sweep",
                task_id=task_id, error=str(exc),
            )
            continue

        status = status_body.get("status")
        if status == "completed":
            try:
                result = await run_disk_read(read_task_result, task_id)
            except DiskReadTimeout as exc:
                # SYNC-224: a stalled drive is not a lost result: leave the dispatch as it is and look again next sweep.
                logger.warning(
                    "recover_stale_legbot_dispatches: the result read timed out -- "
                    "will retry on the next sweep",
                    task_id=task_id, error=str(exc),
                )
                continue
            except LegBotDispatchError as exc:
                logger.warning(
                    "recover_stale_legbot_dispatches: CAMS reports completed "
                    "but the result couldn't be read -- marking failed so "
                    "retry_failed can pick it up",
                    task_id=task_id, error=str(exc),
                )
                marked = await _mark_stale_legbot_task_failed(
                    record, reason=f"completed_but_unreadable: {exc}"
                )
                if not marked:
                    continue
                marked_failed += 1
            else:
                logger.info(
                    "recover_stale_legbot_dispatches: recovered a finished "
                    "CAMS answer its own poller never collected",
                    task_id=task_id,
                    bill_openstates_id=record.get("bill_openstates_id"),
                )
                try:
                    await _write_changelog_answer(
                        answer=result["answer"],
                        model_name=result.get("backend"),
                        bill_openstates_id=record["bill_openstates_id"],
                        jurisdiction=record["jurisdiction"],
                        session_code=record["session_code"],
                        version_date=record["version_date"],
                        version_note=record["version_note"],
                        old_version_date=record["old_version_date"],
                        old_version_note=record["old_version_note"],
                        target_artifact_id=record.get("target_artifact_id"),
                        broker_api_base=record.get("broker_api_base"),
                        broker_api_token=_broker_api_token_for_base(record.get("broker_api_base")),
                        write_failed_row=record.get("write_failed_row", True),
                        complete_only=record.get("complete_only", False),
                    )
                except LegBotDispatchError as exc:
                    # The stored answer itself is unusable (e.g. a
                    # corrupted/malformed task_result.json) -- same shape
                    # and same resolution as "completed but unreadable"
                    # above, just caught one step later since read_task_
                    # result succeeded but what it returned didn't parse
                    # as a valid answer. Nothing will fix itself on a
                    # future sweep, so mark failed now rather than retry
                    # forever.
                    logger.warning(
                        "recover_stale_legbot_dispatches: CAMS reports completed "
                        "but the stored answer is malformed -- marking failed so "
                        "retry_failed can pick it up",
                        task_id=task_id, error=str(exc),
                    )
                    marked = await _mark_stale_legbot_task_failed(
                        record, reason=f"completed_but_malformed_answer: {exc}"
                    )
                    if not marked:
                        continue
                    marked_failed += 1
                    # Resolved (as failed) one level deeper than the
                    # unreadable-file case above, so falling through would
                    # hit `recovered += 1` below -- delete here and move on
                    # to the next task instead.
                    await redis_store.delete_legbot_task(task_id)
                    continue
                except BrokerClientError as exc:
                    # Same posture as _mark_stale_legbot_task_failed below --
                    # a write failure here must not crash the rest of the
                    # sweep, and must not delete the record: without a
                    # successful write there is nothing to recover from
                    # next time, so this stale task needs to stay tracked
                    # for a future sweep to retry.
                    logger.error(
                        "recover_stale_legbot_dispatches: recovered answer "
                        "but the write failed -- will retry on the next sweep",
                        task_id=task_id,
                        bill_openstates_id=record.get("bill_openstates_id"),
                        error=str(exc),
                    )
                    continue
                recovered += 1
        elif status in TERMINAL_STATUSES or status == "not_found":
            # A real terminal outcome other than completed (failed/
            # cancelled, or our own synthetic "not_found" for a 404 above)
            # -- genuinely nothing left to wait for.
            logger.warning(
                "recover_stale_legbot_dispatches: CAMS reports this task did "
                "not complete -- marking failed so retry_failed can pick it "
                "up, not re-dispatching here",
                task_id=task_id, cams_status=status,
            )
            marked = await _mark_stale_legbot_task_failed(
                record, reason=f"cams_status={status}"
            )
            if not marked:
                # Couldn't even write the failed row -- leave the record in
                # place so a future sweep retries the whole resolution,
                # rather than losing track of this task entirely.
                continue
            marked_failed += 1
        else:
            # SYNC-61 /pm-review: "queued"/"running", or any future CAMS
            # status this code doesn't recognize yet -- not a terminal
            # outcome, so must NOT be marked failed. Only reachable at all
            # if a live, non-crashed dispatcher's own record survived past
            # its own timeout (its finally block deletes its record on
            # give-up, same as on success) -- e.g. a Redis delete that
            # itself failed, or CAMS genuinely still working past this
            # sweep's stale threshold. Either way, leave it tracked; a
            # future sweep re-checks rather than this one guessing.
            logger.info(
                "recover_stale_legbot_dispatches: CAMS reports this task is "
                "still active -- leaving it tracked for a future sweep",
                task_id=task_id, cams_status=status,
            )
            continue

        await redis_store.delete_legbot_task(task_id)

    return {"checked": checked, "recovered": recovered, "marked_failed": marked_failed}


async def _mark_stale_legbot_task_failed(record: dict, *, reason: str) -> bool:
    """Resolve a recovered dispatch's placeholder to `failed` (id-targeted,
    SYNC-62) so it falls through to the existing retry_failed mechanism
    (SYNC-42) rather than this sweep re-dispatching it itself. Best-effort:
    logged, never raised -- a write failure here just leaves the record for
    the next sweep to try again, same as a CAMS-unreachable failure above.

    Returns:
        True if the failed row was written, False if the write itself
        failed -- the caller uses this to decide whether it's safe to
        delete the Redis tracking record. Deleting it after a failed write
        would lose the only trace of this stale dispatch, since nothing
        else remembers it once it's gone.
    """
    if not record.get("write_failed_row", True):
        # SYNC-206/SYNC-304: this dispatch was a redo over a row that may hold a good answer: it never gets a failed row
        logger.info("recover_stale_legbot_dispatches: a redo's dispatch did not finish -- old row kept, no failed row written",
                    bill_openstates_id=record.get("bill_openstates_id"), reason=reason)
        return True
    try:
        await write_bill_artifact(
            bill_openstates_id=record["bill_openstates_id"],
            jurisdiction=record["jurisdiction"],
            session_code=record["session_code"],
            version_date=record["version_date"],
            version_note=record["version_note"],
            artifact_type=record.get("artifact_type", "bill_changelog"),
            content="",
            status="failed",
            failure_stage="generation",
            failure_reason=f"legbot_dispatch_recovery: {reason}",
            compare_version_date=record.get("old_version_date"),
            compare_version_note=record.get("old_version_note"),
            artifact_id=record.get("target_artifact_id"),
            broker_api_base=record.get("broker_api_base"),
            broker_api_token=_broker_api_token_for_base(record.get("broker_api_base")),
        )
    except BrokerClientError as exc:
        logger.error(
            "recover_stale_legbot_dispatches: could not write the failed "
            "row either -- will retry on the next sweep",
            bill_openstates_id=record.get("bill_openstates_id"),
            error=str(exc),
        )
        return False
    return True


async def generate_and_store_bill_changelog(
    *,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    version_date: str,
    version_note: str,
    gov_id: str | None = None,
    target_artifact_id: int | None = None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
    fallback_events: list | None = None,
) -> dict:
    """Dispatch bill_changelog to LegBot, then persist the result(s) to
    ddp-broker-py -- the 8th BillArtifact type, not part of
    generate_and_store_bill_artifact above because it needs a prior
    version's text plus a precomputed diff, not a single bill_source.

    target_artifact_id (SYNC-62): dispatch_and_record_bill_artifact's
    on-demand placeholder id, passed through to write_bill_artifact -- see
    that function's own artifact_id docstring. This function's own walk
    dispatches whichever transitions are ready, each targeting its own
    (possibly different) BillVersion, so the placeholder's id is only ever
    the right target for the ONE transition whose new_version_date/
    new_version_note matches this call's own version_date/version_note --
    the same match requested_version_written already tracks below. Every
    other transition passes None, since none of them share the
    placeholder's row.

    Does not touch Pinecone -- decoupled 2026-08-10, see this module's own
    docstring.

    ddp-infra's PLAN-bill-document-provenance.md, "bill_changelog's missing
    BillArtifact write path" (approved 2026-08-01 after 5 rounds of
    /pm-review); SYNC-44 (2026-08-28) rewrote this to walk every version
    transition, not just the one immediately before the bill's current
    version.

    SYNC-44 bug this replaces: taking versions[-2]/versions[-1] unconditionally
    means a bill that has reached enrollment always gets a changelog for
    engrossed -> enrolled -- the typesetting-only step -- and never for the
    earlier transitions that actually carried policy content. Confirmed
    against FL 2026E: all six multi-version bills that produced a changelog
    described only whitespace/formatting, with zero genuinely new lines
    across all six.

    Fix: get_archived_version_transitions (services/local_openstates_client.py)
    resolves EVERY transition api-v3 has already archived a diff for, oldest
    -first, and every transition is dispatched and attached to its own
    (newer) BillVersion -- ddp-broker-py already supports this (spiked live
    against the dev broker: two bill_changelog rows coexisted on two
    different versions of the same bill, no schema change needed).

    Each transition's target version must exist as a write target before a
    later transition can name it as compare_version -- ddp-broker-py
    auto-creates a write's own target version but refuses to auto-create a
    referenced compare_version (confirmed live during this ticket's spike:
    "No BillVersion exists for bill=..., compare_version_note=... --
    compare_version must already be synced before it can be referenced").
    Processing oldest-first, after backfilling every version as a ledger
    -only row up front, satisfies this naturally: by the time a transition's
    own compare_version is referenced, either the backfill already created
    it (the very first transition's compare_version) or an earlier iteration
    of this same loop just wrote a real artifact against it.

    AC2 (2026-08-29, /pm-review on the first version of this fix): a bill
    with 3+ versions is only ever re-checked at the OUTER level (session_
    pipeline_runner.py's per-bill coverage check) against its CURRENT latest
    version -- so the moment a bill this pipeline already processed gains a
    new version, the outer gate opens again and this function would
    otherwise re-walk and re-dispatch EVERY transition, including ones that
    already have a complete changelog. Demonstrated live: calling this
    function twice against the same 3-version bill produced 4 LegBot
    dispatches for 2 real transitions. Re-writing an already-`complete`
    changelog isn't just wasted MLX time -- ddp-broker-py's BROKER-105
    revision path queues a fresh review for what the reviewer had already
    approved, so a bill that keeps gaining versions would keep churning its
    entire changelog history back through review, not just its newest hop.

    Fixed by BROKER-130 (merged 2026-08-29): `gov_id`, when provided, is
    used to read artifact coverage across EVERY version of the bill
    (get_bill_artifact_coverage_all_versions, `?versions=all` on the same
    status endpoint the outer single-version coverage check already calls)
    and skip any transition whose target version already carries a
    bill_changelog row of ANY status -- matching this design's existing
    "never regenerate, never overwrite" posture (see
    ArchivedVersionMismatchError below) rather than inventing a new,
    separate retry policy for non-latest versions. `gov_id` is optional
    because it identifies a bill by a different natural key
    (jurisdiction/session/gov_id) than every write in this function uses
    (bill_openstates_id) -- session_pipeline_runner.py's batch callers
    already have it on hand from their own candidate listing and pass it
    through; SYNC-10's on-demand single-bill endpoint (dispatch_and_record_
    bill_artifact) does not carry gov_id in its request body at all today,
    so it keeps this function's pre-BROKER-130 behavior (walk and dispatch
    every transition every call) unchanged -- appropriate for a one-shot,
    explicitly user-triggered dispatch rather than a recurring batch job,
    and not something this ticket's ACs ask to change.

    If every transition is already covered once filtered, this writes
    nothing and returns status="not_applicable" -- the bill is fully caught
    up, which is not a failure any more than its earliest version having
    nothing to diff against is (see below).

    SYNC-46 (2026-08-29): the version-mismatch guard below now compares the
    caller's version against the bill's true latest ARCHIVED version, not
    against transitions[-1]'s own target -- see that check's own comment
    for the live Utah case (SB 59: 6 versions, 5 real archived transitions,
    zero changelogs produced) this fixes. A version can be real and current
    while having no diff of its own; that is not staleness, and previously
    cost a bill its entire changelog history rather than degrading to
    "generate what is ready."

    A bill with no version transition ready yet -- either it has only one
    archived version ever (nothing precedes it to diff against, not a
    failure, just not yet applicable) or its very next transition's diff/
    prior text simply isn't archived -- writes nothing at all and returns
    status="not_applicable" (SYNC-44/AC4), replacing the blanket `failed`/
    "no_archived_changelog_inputs" row this used to write for both cases.
    That row was actively harmful once SYNC-42's retry_failed shipped: a
    bill's permanently-not-applicable first version looked identical to a
    real, retryable failure and got retried forever.

    Raises:
        ArchivedVersionMismatchError: the caller's version_date/version_note
            don't match the bill's TRUE LATEST ARCHIVED version (SYNC-46:
            not transitions[-1]'s own target, which can legitimately lag
            behind when the true latest has no diff of its own) -- a stale
            caller, or the bill has moved on to a newer version since the
            caller looked it up. Deliberately raises *without writing
            anything at all*, not
            a failed row: writing a failed row here would upsert via
            write_bill_artifact's own (bill_version, artifact_type,
            model_version, prompt_version) key, which resolves from this
            call's own (stale) version_date/version_note -- exactly the row
            a real, already-successful changelog for that version might
            already occupy. This is a caller/timing bug, not a "couldn't
            analyze this bill" outcome; there is no correct row to write for
            it, and the one thing that must never happen is silently
            overwriting a good row with a bad one. Safe to simply retry later
            with fresh version info -- since nothing was written, a future
            coverage check still sees this bill as missing bill_changelog and
            will dispatch it again.
        LegBotDispatchError: LegBot unreachable/timed out. SYNC-177: caught
            per transition, so the bill's other transitions are still
            dispatched; re-raised (the first one) after the walk only when
            the caller's own version_date/version_note got no row. When it
            did, the failure is returned as status="failed" instead (see
            Returns).
        BrokerClientError: ddp-broker-py rejected a request or was
            unreachable -- propagates uncaught, same convention as
            generate_and_store_bill_artifact. Two distinct sources when
            `gov_id` is provided: the all-versions coverage read itself
            (including a deliberate raise if the target broker predates
            BROKER-130 and silently ignores `?versions=all` -- see
            get_bill_artifact_coverage_all_versions' own docstring for why
            that must fail loudly rather than look like "nothing covered
            yet"), and a write failing mid-walk, which leaves whichever
            earlier transitions in this same call already wrote
            successfully in place (each is its own natural-key upsert on its
            own version, so nothing is left half-written) -- a later run,
            once the bill's current latest version still shows no
            bill_changelog, re-walks from the start; re-dispatching an
            already-succeeded transition again is a harmless idempotent
            update to that same row, not a duplicate. SYNC-177: a write
            failing mid-walk no longer stops the walk either; it is handled
            exactly like LegBotDispatchError above.

    Returns:
        The BillArtifact write response as ddp-broker-py's API reports it,
        merged with this function's own authoritative `status` ("complete",
        "failed", or "not_applicable") under the `status` key -- same
        enrichment as generate_and_store_bill_artifact's own return value;
        see that function's docstring for why (SYNC-24). Every transition is
        written for real regardless, but this returns the FIRST failing
        transition's own result if any failed, and only the last
        transition's result if every one succeeded -- an earlier version of
        this function returned whichever transition ran last unconditionally,
        which let one failed transition (e.g. LegBot reporting
        insufficient_information) hide behind a later, successful one and
        get reported as "complete" to session_pipeline_runner.py's caller,
        even though a real failed row was left behind with nothing left to
        revisit it (the outer coverage gate only ever looks at the bill's
        current latest version). SYNC-177: a transition that raised counts as
        a failure here too, reported as {"status": "failed", "failure_stage":
        "dispatch_error", "failure_reason": <the error>} with nothing written
        for it.

        SYNC-56: also carries `requested_version_written: False` -- omitted
        entirely otherwise -- when none of the dispatched transitions
        targeted THIS call's own version_date/version_note (the true latest
        version had no diff of its own, SYNC-46). `status` alone can read
        "complete" here purely because an OLDER transition succeeded;
        dispatch_and_record_bill_artifact checks this flag alongside `status`
        for exactly that reason. session_pipeline_runner.py's batch caller
        ignores it -- it never writes a placeholder tied to one specific
        version the way the on-demand endpoint does.
    """
    resolved = await get_archived_version_transitions(bill_openstates_id, raise_if_unreachable=True)  # SYNC-259

    if resolved is None:
        logger.info(
            "No archived version transition ready for bill_changelog yet -- "
            "not a failure, nothing to write",
            bill_openstates_id=bill_openstates_id,
        )
        return {"status": "not_applicable"}

    transitions = resolved["transitions"]

    # SYNC-46: compare against the bill's true latest ARCHIVED version --
    # api-v3's own versions[-1] (SYNC-16/OPEN-92), the same value
    # get_current_version_identity() resolves as "current" for this exact
    # caller -- not against transitions[-1]'s own target. Those two are NOT
    # always the same version: a version can be real and current while
    # having no diff of its own (its predecessor's text is byte-identical,
    # or an extraction gap), in which case it never becomes any
    # transition's target at all. The previous check compared against
    # transitions[-1] and raised in exactly that normal situation --
    # observed live on Utah 2026: SB 59 has 6 versions and 5 archived
    # transitions, all with real diffs, and produced zero changelogs
    # because "Enrolled" (real, current, no diff of its own) didn't match
    # transitions[-1]'s target ("Substitute #2", the last version WITH a
    # diff). Comparing against the true latest fixes this without weakening
    # the guard: a version that isn't even in the bill's archived list at
    # all -- the actual stale/moved-on case this guard exists for -- still
    # fails this comparison and still raises.
    true_latest_version = resolved["versions"][-1]

    if (
        true_latest_version.get("date", "") != version_date
        or true_latest_version.get("note", "") != version_note
    ):
        logger.warning(
            "bill_changelog_archived_version_mismatch",
            bill_openstates_id=bill_openstates_id,
            requested_version_date=version_date,
            requested_version_note=version_note,
            archived_latest_version_date=true_latest_version.get("date", ""),
            archived_latest_version_note=true_latest_version.get("note", ""),
        )
        raise ArchivedVersionMismatchError(
            f"Requested a bill_changelog for version_date={version_date!r}/"
            f"version_note={version_note!r}, but get_archived_version_transitions "
            f"resolved the bill's true latest archived version as "
            f"{true_latest_version.get('date', '')!r}/"
            f"{true_latest_version.get('note', '')!r} -- refusing to write a "
            "changelog under a stale or mismatched version identity."
        )

    # AC2/BROKER-130 (2026-08-29): skip any transition whose target version
    # already carries a bill_changelog, of any status -- never regenerate,
    # never overwrite. Matched by version_note alone: ddp-broker-py's
    # all-versions coverage response doesn't expose version_date per entry
    # (BillVersion.version_date is blank on over half of all rows anyway),
    # and version_note is the natural key that actually distinguishes a
    # bill's own versions from each other in practice. Accepted, documented
    # limitation (raised on /pm-review's second pass): if a single bill ever
    # has two distinct versions sharing an identical note, this could skip a
    # transition that genuinely still needs generating. Not observed in any
    # real bill this ticket's own investigation looked at, and the failure
    # mode if it ever happens is a missed changelog, not a corrupted or
    # wrongly-overwritten one -- the same category of imprecision this
    # module already accepts elsewhere (version_date itself being blank on
    # most real rows). Fixing it properly needs ddp-broker-py to expose a
    # stable per-version identifier in this response, a further BROKER
    # ticket, not more logic here.
    #
    # gov_id is optional -- see this function's own docstring for why. When
    # it's absent (SYNC-10's on-demand endpoint), this is a no-op and every
    # transition is dispatched every call, exactly as before this fix.
    if gov_id is not None:
        coverage = await get_bill_artifact_coverage_all_versions(
            jurisdiction=jurisdiction,
            session_code=session_code,
            gov_id=gov_id,
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
        # .get(..., default) throughout, not direct indexing (/pm-review's
        # second-pass catch): a response missing a key this code didn't
        # explicitly ask ddp-broker-py to guarantee should degrade to "no
        # extra coverage found" for that piece, not crash this bill's whole
        # dispatch with a raw KeyError. The one shape violation that DOES
        # need to fail loudly -- a "found" response with no `versions` key
        # at all, meaning the broker predates BROKER-130 -- is already
        # handled inside get_bill_artifact_coverage_all_versions itself.
        already_covered_notes = {
            entry.get("version_note")
            for entry in (
                (coverage.get("versions") or []) + (coverage.get("unclassified_versions") or [])
            )
            # SYNC-115: a rejected changelog does not cover its transition.
            if artifact_counts_as_present((entry.get("artifacts") or {}).get("bill_changelog"))
        } if coverage is not None else set()

        transitions = [
            t for t in transitions if t["new_version_note"] not in already_covered_notes
        ]
        if not transitions:
            logger.info(
                "Every archived transition already has a bill_changelog -- "
                "nothing new to write",
                bill_openstates_id=bill_openstates_id,
            )
            return {"status": "not_applicable"}

    # SYNC-26 follow-up: run_legbot_pipeline (this call's own caller) never
    # goes through check_and_reingest_version, so a bill this pipeline is
    # generating artifacts for can hit the exact compare_version-FK-
    # resolution 400 SYNC-26 fixed for the daily bill_version_check job --
    # confirmed live against FL 2026E, where run_legbot_pipeline was the
    # actual caller that surfaced the bug report.
    #
    # SYNC-28: the original version of this fix gated the backfill on "does
    # ddp-broker-py's ledger have ANY row at all for this bill" (skipping
    # entirely once one existed), reasoning that a bill with a `latest` row
    # was either genuinely fully synced already, or "already broken" in a
    # way only a separate ddp-broker-py-side management command should
    # touch. That reasoning missed a real, deterministic case: within a
    # single run_legbot_pipeline batch call, bill_changelog runs LAST among
    # a bill's artifact types, and ddp-broker-py's own BillArtifact write
    # endpoint auto-creates a bare BillVersion row for whichever version an
    # EARLIER sibling artifact type (bill_summary, bill_pros_cons, etc.)
    # just wrote -- always the bill's actual current version, never the
    # OLDER compare_version this function itself needs. The per-bill gate
    # saw that sibling-created row, concluded "already has a ledger row,"
    # and skipped backfilling the older version entirely -- so the write
    # below failed 100% of the time for every bill in this shape.
    #
    # Fix: call _backfill_missing_versions unconditionally instead of
    # gating on ledger state at all. Safe to do because
    # _backfill_missing_versions already (a) never re-writes
    # `latest_version`'s own natural key (so it can't touch/duplicate
    # whatever row a sibling artifact type -- or a real prior
    # check_and_reingest_version sync -- already created for the current
    # version), and (b) calls write_bill_version, itself an idempotent
    # natural-key upsert, for the compare_version row -- a no-op if that
    # row already exists, a real (if overdue) creation if it doesn't.
    # _backfill_missing_versions also never raises (best-effort, logs and
    # continues per its own docstring), so a broker hiccup here cannot
    # block the write below -- both properties already have their own
    # dedicated coverage in test_bill_version_history.py (respectively
    # test_backfill_excludes_latest_by_natural_key_not_object_identity and
    # test_backfill_one_bad_version_does_not_block_the_others), not
    # re-verified again here.
    #
    # Known, bounded, accepted trade-off (not a new risk this fix
    # introduces, but stated honestly rather than left implicit): if the
    # compare_version row genuinely has never existed before and is
    # created only now -- after a sibling artifact type's write already
    # created the current version's row moments earlier in this same
    # batch -- its created_at will be later than the current version's.
    # BillVersion.created_at is auto_now_add and ddp-broker-py's own
    # latest_bill_version resolves by -created_at, not version_date, so
    # this can cause get_latest_bill_version's next caller
    # (check_and_reingest_version, the daily live-poll job) to see the
    # older version as "latest" and redundantly re-check/re-ingest a
    # version it already has real data for. That's wasted work, not data
    # loss or a broken artifact -- and it is strictly better than this
    # function's own prior behavior, which failed outright, every time,
    # for every bill in this shape.
    #
    # SYNC-30/SYNC-44: pass resolved["versions"] -- the bill's COMPLETE
    # archived version list -- rather than a synthetic 2-element [old, new]
    # list. A bill with 3+ real versions (confirmed live, FL SB 2506E:
    # Filed -> e1 -> er) needs every older version backfilled as a ledger
    # -only row, not just the one immediately-previous compare_version a
    # single transition would need -- _backfill_missing_versions already
    # loops over every entry in `versions` other than `latest_version`
    # (SYNC-26); passing the real full list here, which
    # get_archived_version_transitions already fetched to resolve every
    # transition, costs no extra I/O.
    from ddp_sync.pipelines.bill_version import BillVersionSyncService

    latest_version_raw = resolved["versions"][-1]
    await BillVersionSyncService._backfill_missing_versions(
        bill_openstates_id=bill_openstates_id,
        jurisdiction_code=jurisdiction,
        session_code=session_code,
        versions=resolved["versions"],
        latest_version={
            "date": latest_version_raw.get("date", ""),
            "note": latest_version_raw.get("note", ""),
        },
        broker_api_base=broker_api_base,
        broker_api_token=broker_api_token,
    )

    # Oldest-first (see this function's own docstring on why order matters
    # here): each transition's target version must exist before the NEXT
    # transition can reference it as compare_version.
    # _backfill_missing_versions above already covers the very first
    # transition's compare_version as a ledger-only row; every later
    # transition's compare_version is a version an earlier iteration of this
    # same loop just wrote a real artifact against.
    #
    # /pm-review caught a real gap in an earlier version of this loop: it
    # kept only the LAST transition's result, so an older transition failing
    # (e.g. LegBot reports insufficient_information) while a later one
    # succeeds reported the whole call as "complete" -- silently hiding a
    # real failed row that nothing revisits afterward (the outer coverage
    # gate only ever looks at the bill's current latest version, which the
    # later, successful transition just made look fully covered). Every
    # transition still gets written for real regardless -- this only changes
    # what status is REPORTED back to the caller when one of them failed.
    first_failure: dict | None = None
    last_result: dict = {"status": "not_applicable"}
    # SYNC-56: whether one of the dispatched transitions actually targets
    # THIS call's own version_date/version_note -- distinct from whatever
    # status ends up reported below. A bill whose true latest version has no
    # diff of its own (SYNC-46) still dispatches whatever earlier transition
    # IS ready, and that transition's own "complete"/"failed" result is not
    # evidence that anything was written under the caller's requested
    # version. dispatch_and_record_bill_artifact's on-demand caller already
    # wrote a `pending` placeholder under that exact version before calling
    # this function -- without this flag, a "complete" result here (from an
    # older transition) satisfies its not_applicable check and leaves that
    # placeholder stuck forever. Observed live: VA HB1070 and UT SB194 each
    # kept a `pending` bill_changelog row 40+ seconds after dispatch, sitting
    # beside the older transition's real, complete row.
    requested_version_written = False
    # SYNC-177: the first transition that RAISED (LegBot timed out or failed,
    # or the broker rejected the write). Before this, that raise left the loop
    # at once and every later transition of the bill went untried -- NC SB1041
    # (2026-11-18): Edition 2's task hit the 1,800 s inference timeout, so
    # Edition 3, Edition 4 and Ratified were never dispatched. Now the loop
    # carries on and the failure is reported after it (see below).
    #
    # A later transition can still be written after an earlier one failed:
    # its compare_version (the failed transition's target) is never the
    # bill's latest version, and _backfill_missing_versions above already
    # wrote every non-latest version as a ledger row -- so the write does not
    # depend on the earlier transition's artifact existing. If that backfill
    # did miss the row, the later write fails on its own and is caught here
    # like any other.
    #
    # Nothing is written for a transition that raised -- the same as before
    # this ticket. Its version keeps no bill_changelog, so the outer coverage
    # gate (_changelog_fully_covered) and the per-transition filter above
    # both offer it again on the next run.
    first_exception: Exception | None = None
    for transition in transitions:
        # SYNC-62: computed before dispatching, not after -- target_artifact_id
        # must only ever reach the one transition targeting the caller's own
        # placeholder version. Passing it to any other transition would tell
        # ddp-broker-py to overwrite an unrelated row that happens to share no
        # relationship with this id at all beyond coincidence.
        is_requested_version = (
            transition["new_version_date"] == version_date
            and transition["new_version_note"] == version_note
        )
        try:
            last_result = await _dispatch_and_write_changelog(
                bill_openstates_id=bill_openstates_id,
                jurisdiction=jurisdiction,
                session_code=session_code,
                version_date=transition["new_version_date"],
                version_note=transition["new_version_note"],
                old_bill_source=transition["old_bill_source"],
                diff_source=transition["diff_source"],
                old_version_date=transition["old_version_date"],
                old_version_note=transition["old_version_note"],
                target_artifact_id=target_artifact_id if is_requested_version else None,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
                fallback_events=fallback_events,
            )
        except (LegBotDispatchError, BrokerClientError) as exc:
            logger.warning(
                "bill_changelog_transition_failed -- carrying on with the "
                "bill's other transitions (SYNC-177)",
                bill_openstates_id=bill_openstates_id,
                version_note=transition["new_version_note"],
                compare_version_note=transition["old_version_note"],
                error=str(exc),
            )
            if first_exception is None:
                first_exception = exc
            if first_failure is None:
                first_failure = {
                    "status": "failed",
                    "failure_stage": "dispatch_error",
                    "failure_reason": str(exc),
                }
            continue
        if is_requested_version:
            # Named "written", not just "targeted": _dispatch_and_write_
            # changelog above either returns after a real write_bill_artifact
            # call (complete, or failed via insufficient_information) or
            # raises (BrokerClientError/LegBotDispatchError) -- there is no
            # path where it returns without one, and a raise skips this line
            # (SYNC-177: `continue` above).
            requested_version_written = True
        if last_result.get("status") != "complete" and (
            first_failure is None
            # SYNC-248: a real failure of a later hop is not hidden behind an earlier hop's decline
            or (is_model_decline(first_failure) and last_result.get("status") == "failed"
                and not is_model_decline(last_result))
        ):
            first_failure = last_result
    if first_exception is not None and not requested_version_written:
        # The caller's own version got no row (its transition raised, or it
        # has no transition of its own, SYNC-46): raise exactly as before,
        # only now after the other transitions were tried. The batch caller
        # records it in artifacts_failed and logs session_pipeline_artifact_
        # dispatch_failed; the on-demand caller resolves its placeholder to
        # failed/dispatch_error. When the caller's own version WAS written,
        # raising would make the on-demand caller overwrite that real row
        # (its placeholder) with a failed one, so the failure is reported as
        # the status above instead -- the batch caller counts any
        # non-complete status in artifacts_failed.
        raise first_exception
    result = first_failure if first_failure is not None else last_result
    if requested_version_written:
        return result
    # Signal the gap to callers that care (today, only
    # dispatch_and_record_bill_artifact) without changing this function's
    # existing return shape for the normal case -- omitted entirely (not set
    # to True) whenever a transition did target the requested version, so
    # every pre-existing caller/test asserting an exact result dict is
    # unaffected.
    return {**result, "requested_version_written": False}


# SYNC-304: a diff longer than this goes to the paid Claude backend inside LegBot (ddp-agents `changelog_mlx_max_diff_tokens`
# 9,500 estimated tokens at `chars_per_token` 3.6 = 34,200 characters, SYNC-120). The regeneration of a complete changelog skips
# such a hop in its first pass, so it makes no paid call. A constant, not a setting; it mirrors the LegBot value and must follow it.
CHANGELOG_REDO_MAX_DIFF_CHARS = 34_200


async def regenerate_complete_changelogs(
    *,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    gov_id: str,
    dry_run: bool,
    hold=None,
    broker_api_base: str | None = None,
    broker_api_token: str | None = None,
) -> dict:
    """SYNC-304: ask LegBot again for every hop of one bill whose stored bill_changelog is COMPLETE, and replace the row only
    with a clean new answer. The normal walk never does this (BROKER-130 never-regenerate); the caller opts in per bill.

    Returns {"planned": [version notes], "regenerated": [...], "kept_after_failure": [...], "skipped_for_size": [...]} (a hop
    is named by the version note it is written against). A hop is planned when api-v3 has a computed comparison for it and the
    broker holds a `complete`, not rejected, changelog on that version; a hop with no row, a failed or pending row is left to
    the normal walk. A hop whose diff is over CHANGELOG_REDO_MAX_DIFF_CHARS is `skipped_for_size`, never asked.
    `dry_run`: nothing is asked or written. `hold`: awaited once before the first model call (the bill's LegBot slot).

    Writes ONLY a complete result: `write_failed_row=False` and `complete_only=True` (a decline, an unreadable answer or a
    flagged-but-populated answer writes nothing), and no Claude retry on a local timeout (no `fallback_events`, so no paid
    call). A LegBot or broker error on a hop is caught, logged and counted `kept_after_failure`; the old row stays.
    Raises TextSourceUnreachable / BrokerClientError when the planning reads fail (nothing asked, nothing written)."""
    out: dict = {"planned": [], "regenerated": [], "kept_after_failure": [], "skipped_for_size": []}
    resolved = await get_archived_version_transitions(bill_openstates_id, raise_if_unreachable=True)
    if resolved is None:
        return out
    coverage = await get_bill_artifact_coverage_all_versions(
        jurisdiction=jurisdiction, session_code=session_code, gov_id=gov_id,
        broker_api_base=broker_api_base, broker_api_token=broker_api_token)
    if coverage is None:
        return out
    complete_notes = set()
    for entry in (coverage.get("versions") or []) + (coverage.get("unclassified_versions") or []):
        row = (entry.get("artifacts") or {}).get("bill_changelog")
        if row is not None and row.get("status") == "complete" and artifact_counts_as_present(row):
            complete_notes.add(entry.get("version_note"))
    todo = []
    for transition in resolved["transitions"]:
        note = transition["new_version_note"]
        if note not in complete_notes:
            continue
        if len(transition["diff_source"]) > CHANGELOG_REDO_MAX_DIFF_CHARS:
            out["skipped_for_size"].append(note)
            continue
        todo.append(transition)
        out["planned"].append(note)
    if dry_run or not todo:
        return out
    if hold is not None:
        await hold()
    for transition in todo:
        note = transition["new_version_note"]
        try:
            result = await _dispatch_and_write_changelog(
                bill_openstates_id=bill_openstates_id, jurisdiction=jurisdiction, session_code=session_code,
                version_date=transition["new_version_date"], version_note=note,
                old_bill_source=transition["old_bill_source"], diff_source=transition["diff_source"],
                old_version_date=transition["old_version_date"], old_version_note=transition["old_version_note"],
                broker_api_base=broker_api_base, broker_api_token=broker_api_token,
                write_failed_row=False, complete_only=True)
        except (LegBotDispatchError, BrokerClientError) as exc:
            logger.warning("bill_changelog_regeneration_error_old_row_kept", bill_openstates_id=bill_openstates_id,
                           version_note=note, error=str(exc))
            out["kept_after_failure"].append(note)
            continue
        if result.get("status") == "complete":
            out["regenerated"].append(note)
        else:  # a decline, an unreadable answer, or "nothing to write": the old row is still there
            logger.info("bill_changelog_regeneration_old_row_kept", bill_openstates_id=bill_openstates_id, version_note=note,
                        status=result.get("status"))
            out["kept_after_failure"].append(note)
    return out


async def dispatch_and_record_bill_artifact(
    *,
    bill_openstates_id: str,
    jurisdiction: str,
    session_code: str,
    version_date: str,
    version_note: str,
    bill_source: str,
    artifact_type: str,
    broker_api_base: str,
    broker_api_token: str,
) -> None:
    """Background-task wrapper for the on-demand single-bill endpoint
    (SYNC-10) -- ddp-infra's PLAN-bill-document-provenance.md, extended for
    on-demand dispatch triggered via ddp-next -> ddp-api -> ddp-sync.

    bill_source is accepted for API-shape stability (the public request
    body still requires it) but no longer passed through to
    generate_and_store_bill_artifact, which dropped its own bill_source
    parameter entirely once _resolve_bill_source stopped falling back to a
    live URL -- see that function's own docstring for why.

    Writes an initial `pending` BillArtifact row before dispatching to
    LegBot, then lets generate_and_store_bill_artifact/
    generate_and_store_bill_changelog update the *same* row once a real
    answer comes back -- so ddp-next can poll ddp-broker-py and observe a
    real pending -> complete/failed transition, per this ticket's AC #3.
    The pending write and the eventual complete/failed write always target
    the same broker_api_base/broker_api_token pair passed in here, so the
    upsert resolves against one broker's own database throughout -- never
    split across the dev/prod pair.

    SYNC-62: "the same row" above used to mean "the same natural key," which
    ddp-broker-py cannot actually guarantee once the bill_version already has
    prior coverage for this artifact_type -- its BROKER-105 revision logic
    resolves a write's target via review_status, not an identity this client
    holds, and the placeholder/final writes could permanently diverge into
    two rows (confirmed live: 44 of 49 stuck-pending rows in one 50-bill
    backfill batch). Fixed by capturing the placeholder's own row id from its
    write response and passing it back on every later write for this same
    dispatch -- including the failure-reconciliation writes below, which had
    exactly the same natural-key gap.

    Never raises: this runs as a fire-and-forget FastAPI BackgroundTasks
    callback with no caller left to propagate an exception to by the time
    it executes. LegBotDispatchError (LegBot unreachable/timed out),
    BrokerClientError (ddp-broker-py rejected the write or was
    unreachable), and ArchivedVersionMismatchError (bill_changelog only --
    normally raised *without* writing anything, to protect a possibly-good
    pre-existing row under the same natural key; that concern doesn't apply
    here, since the only row under this key is the pending placeholder this
    same call just wrote) are all caught and turned into a terminal
    `failed` row instead -- without one, the pending row would be stuck
    forever with nothing left to update it.
    """
    try:
        pending_result = await write_bill_artifact(
            bill_openstates_id=bill_openstates_id,
            jurisdiction=jurisdiction,
            session_code=session_code,
            version_date=version_date,
            version_note=version_note,
            artifact_type=artifact_type,
            content="",
            status="pending",
            broker_api_base=broker_api_base,
            broker_api_token=broker_api_token,
        )
        # SYNC-62: every later write for this dispatch targets this exact row
        # by id -- see this function's own docstring for why the natural key
        # alone can't be trusted to reunite them once the bill_version already
        # has prior coverage for this artifact_type.
        placeholder_id = pending_result.get("id")
    except BrokerClientError as exc:
        # Nothing to update later -- the caller's poll will simply never
        # see a row for this bill+artifact_type, same as if this call had
        # never been dispatched at all.
        logger.exception(
            "dispatch_and_record_bill_artifact_pending_write_failed",
            bill_openstates_id=bill_openstates_id,
            artifact_type=artifact_type,
            error=str(exc),
        )
        return

    try:
        if artifact_type == "bill_changelog":
            changelog_result = await generate_and_store_bill_changelog(
                bill_openstates_id=bill_openstates_id,
                jurisdiction=jurisdiction,
                session_code=session_code,
                version_date=version_date,
                version_note=version_note,
                target_artifact_id=placeholder_id,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
            )
            if (
                changelog_result.get("status") == "not_applicable"
                or changelog_result.get("requested_version_written") is False
            ):
                # SYNC-44: unlike session_pipeline_runner.py's batch caller
                # (which never writes a placeholder row and is happy to
                # leave nothing behind for a not-yet-applicable bill), this
                # caller already wrote a `pending` row above and ddp-next is
                # polling it -- leaving it pending forever would hang that
                # poll. There's no broker-side "not_applicable" status (only
                # pending/processing/complete/failed), so this resolves the
                # placeholder to `failed` with a reason string that reads
                # distinctly from a real generation failure -- this repo has
                # no scheduled retry sweep against this on-demand endpoint,
                # so unlike the batch path's own AC4 concern, there's no
                # retry_failed loop for this to get stuck in.
                #
                # SYNC-56: a "complete"/"failed" status alone is not enough
                # to know this placeholder got resolved -- generate_and_
                # store_bill_changelog dispatches whichever archived
                # transitions are ready, and the bill's true latest version
                # (this placeholder's own version_date/version_note) does not
                # always have one of its own (SYNC-46: no diff of its own
                # yet). When that happens, every real write in this call
                # landed on an OLDER version, requested_version_written comes
                # back False, and this placeholder would otherwise be left
                # `pending` forever even though the overall call "succeeded".
                # failure_reason is left the same either way -- from a
                # ddp-next poller's perspective both mean the same thing: no
                # changelog is coming for the version it asked about.
                await write_bill_artifact(
                    bill_openstates_id=bill_openstates_id,
                    jurisdiction=jurisdiction,
                    session_code=session_code,
                    version_date=version_date,
                    version_note=version_note,
                    artifact_type=artifact_type,
                    content="",
                    status="failed",
                    failure_stage="generation",
                    failure_reason="no_version_transition_available",
                    artifact_id=placeholder_id,
                    broker_api_base=broker_api_base,
                    broker_api_token=broker_api_token,
                )
        else:
            await generate_and_store_bill_artifact(
                bill_openstates_id=bill_openstates_id,
                jurisdiction=jurisdiction,
                session_code=session_code,
                version_date=version_date,
                version_note=version_note,
                artifact_type=artifact_type,
                target_artifact_id=placeholder_id,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
            )
    except (LegBotDispatchError, BrokerClientError, ArchivedVersionMismatchError, TextSourceUnreachable) as exc:
        logger.warning(
            "dispatch_and_record_bill_artifact_dispatch_failed",
            bill_openstates_id=bill_openstates_id,
            artifact_type=artifact_type,
            error=str(exc),
        )
        try:
            await write_bill_artifact(
                bill_openstates_id=bill_openstates_id,
                jurisdiction=jurisdiction,
                session_code=session_code,
                version_date=version_date,
                version_note=version_note,
                artifact_type=artifact_type,
                content="",
                status="failed",
                failure_stage="dispatch_error",
                failure_reason=str(exc),
                artifact_id=placeholder_id,
                broker_api_base=broker_api_base,
                broker_api_token=broker_api_token,
            )
        except BrokerClientError:
            logger.exception(
                "dispatch_and_record_bill_artifact_failed_write_also_failed",
                bill_openstates_id=bill_openstates_id,
                artifact_type=artifact_type,
            )
