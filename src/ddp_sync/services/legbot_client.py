"""LegBot dispatch client — ddp-agents' PLAN-legbot.md Phase 3 / ddp-infra's
PLAN-bill-document-provenance.md Phase 8.

Calls CAMS's generic task API (bot="legbot", task_type="analyze_bill") to
get a structured answer about a bill's text — the same interface Agent
Smith's own dispatch_legbot tool uses. No CAMS-side code exists specific to
this caller; this is a second caller of an already-general endpoint.

dispatch_bill_question wires LegBot's single-input question types
(summary_500char, pros_cons, etc.); dispatch_bill_changelog wires the
two-input bill_changelog type (old_bill_source + a precomputed diff, see
PLAN-legbot.md Phase 3) — the caller computes the diff, LegBot fetches its
own copy of old_bill_source to build its two-part prompt.

Scope note: this module dispatches and returns LegBot's structured answer
plus which backend produced it. It does NOT write that answer anywhere
durable — see ddp_sync.pipelines.bill_artifact_generation (ddp-infra Phase 8)
for the piece that persists this into ddp-broker-py's BillArtifact (Phase 6)
and Pinecone.
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import hashlib
import json
import time
from pathlib import Path
from typing import Awaitable, Callable

import httpx
import structlog

from ddp_sync.config import get_settings
from ddp_sync.services.local_openstates_client import bill_text_is_readable
from ddp_sync.services.loop_guard import DiskReadTimeout, run_disk_read

logger = structlog.get_logger()

# SYNC-39: the poll interval used to be a module constant of 5 here. It now
# lives on SyncSettings (legbot_poll_interval_seconds), which carries the
# measurements explaining why that number was costing real time.
# Not underscore-prefixed -- SYNC-61's recovery sweep (bill_artifact_
# generation.py) imports this directly, so both places agree on exactly
# which CAMS statuses are terminal rather than maintaining two separate lists.
TERMINAL_STATUSES = ("completed", "failed", "cancelled")


class _TransientPollFailure(Exception):
    """Internal signal (SYNC-60): _poll_task_status_with_retry exhausted its
    retry budget on a transient failure (5xx or a connection-level error).
    Caught by _dispatch_and_await's poll loop and converted into the same
    cancel-on-give-up + LegBotDispatchError path already used for a
    client-side deadline. Deliberately NOT used for a non-retryable error
    (e.g. a 404) -- that propagates directly and unwrapped, exactly as
    before this ticket (its own AC: no behavior change outside the
    connection-failure/5xx cases).
    """


async def _poll_task_status_with_retry(
    client: httpx.AsyncClient, url: str, headers: dict, *, task_id: str,
) -> dict:
    """GET .../tasks/{task_id} once, retrying a TRANSIENT failure against
    the same task_id (SYNC-60).

    Two failure kinds are retried, both self-resolving conditions that
    don't mean the task itself failed:

    * httpx.RequestError -- the request never got a response at all (e.g.
      CAMS's port briefly not accepting connections during a `cams
      reload`).
    * httpx.HTTPStatusError with a 5xx status -- CAMS answered, but with a
      server error (confirmed live 2026-09-11: a burst of near-simultaneous
      polls from a 947-bill backfill hit CAMS's status endpoint with real
      500s 618 times over ~6 minutes; two of the affected bills had
      genuinely finished successfully on CAMS's side, but ddp-sync had
      already given up on the first 500 and never came back to collect
      them).

    A non-5xx HTTPStatusError (e.g. a 404 -- CAMS has no record of this
    task_id) is NOT retried; there's no reason to expect a different answer
    later, and the caller's own existing handling for that should see it
    immediately, same as before this ticket.

    Bounded by legbot_poll_retry_max_attempts short retries at
    legbot_poll_retry_backoff_seconds apart -- exhausting the budget
    re-raises the last error, so a real, sustained outage still falls
    through to _dispatch_and_await's own existing queue-wait/dispatch
    deadline and cancel-on-give-up behavior unchanged, just no longer
    triggered by a single unlucky poll.
    """
    settings = get_settings()
    attempt = 0
    while True:
        try:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code < 500:
                raise
            transient_error: Exception = exc
        except httpx.RequestError as exc:
            transient_error = exc

        attempt += 1
        if attempt >= settings.legbot_poll_retry_max_attempts:
            raise _TransientPollFailure(str(transient_error)) from transient_error
        logger.warning(
            "LegBot status poll hit a transient failure -- retrying same "
            "task_id after a short backoff",
            task_id=task_id, attempt=attempt,
            max_attempts=settings.legbot_poll_retry_max_attempts,
            error=str(transient_error),
        )
        await asyncio.sleep(settings.legbot_poll_retry_backoff_seconds)


async def _cancel_task_best_effort(
    client: httpx.AsyncClient, cams_base_url: str, headers: dict, *,
    task_id: str, question_type: str, reason: str,
) -> None:
    """Best-effort DELETE /api/v1/tasks/{task_id} (SYNC-20) -- shared by
    both ways _dispatch_and_await's poll loop can give up on a task: the
    client-side deadline expiring, and (SYNC-60) a transient status-poll
    failure exhausting its own retry budget. Either way, walking away
    without this leaves the CAMS task running as an orphan no one is
    watching, indefinitely occupying a worker (and, for LegBot, the shared
    MLX slot). A cancel-call failure is logged but never masks or replaces
    the real error the caller is about to raise.
    """
    try:
        cancel_resp = await client.delete(
            f"{cams_base_url}/api/v1/tasks/{task_id}", headers=headers
        )
        cancel_resp.raise_for_status()
        logger.warning(
            f"LegBot task give-up ({reason}) -- cancelled on CAMS",
            task_id=task_id, question_type=question_type,
        )
    except httpx.HTTPError as cancel_exc:
        logger.warning(
            f"LegBot task give-up ({reason}) -- cancel request itself "
            "failed, task may still be running orphaned",
            task_id=task_id, question_type=question_type,
            error=str(cancel_exc),
        )


class LegBotDispatchError(Exception):
    """Raised when a LegBot dispatch fails to produce a usable answer.

    Callers decide how to handle this (skip this bill, retry, alert) — this
    function never swallows a failure into a fake/empty result.
    """


class LegBotInferenceTimeout(LegBotDispatchError):
    """AGENTS-355: the local model began generating (CAMS's mlx_generation_started_at was set) and then did not finish within
    the inference window. Raised ONLY in that branch of `_dispatch_and_await`, with the original message; a queue-wait
    timeout, the legacy no-marker timeout, a poll failure, a failed task and a decline stay plain LegBotDispatchError. It is
    the one error that makes the session pipeline retry the same piece once with Claude (`dispatch_with_claude_fallback`)."""

    def __init__(self, message: str, task_id: str | None = None):
        super().__init__(message)
        self.task_id = task_id


class EmptyBillTextError(LegBotDispatchError):
    """The bill text handed to a bill dispatch is not readable (SYNC-241: under MIN_BILL_TEXT_CHARS once page markers are
    removed). Raised BEFORE a CAMS task exists, so nothing is spent and nothing is written. Every ddp-sync read already
    returns None for such text, so reaching this means a caller skipped that rule: it is logged as a bug."""


def _refuse_unreadable_text(text: str, *, what: str) -> None:
    if not bill_text_is_readable(text):
        logger.error("empty_bill_reached_dispatch", what=what, chars=len(text) if isinstance(text, str) else None)
        raise EmptyBillTextError(f"{what} is not readable bill text (SYNC-241): not dispatched")


# SYNC-166: why LegBot could not judge a logo at all (AGENTS-240 writes it into a failed judge_logo task's record):
# its vision server would not fit in memory, or stayed busy. Neither says anything about the image.
LOGO_JUDGE_UNAVAILABLE_CODES = ("memory_full", "server_busy")


class LegBotUnavailable(LegBotDispatchError):
    """A judge_logo task failed only because LegBot could not run it now (`code`: memory_full or server_busy), not because
    of the image (SYNC-166). Ask again later. A subclass, so a caller that catches LegBotDispatchError is unchanged."""

    def __init__(self, message: str, code: str):
        super().__init__(message)
        self.code = code


def _logo_judge_unavailable_code(task_id: str) -> str | None:
    """The `logo_judge_unavailable` code in a failed task's record (`task_result.json`, which CAMS writes on failure too),
    or None: absent, not one of LOGO_JUDGE_UNAVAILABLE_CODES, or the record missing or unreadable (then the failure stays
    a plain LegBotDispatchError, as before SYNC-166)."""
    settings = get_settings()
    try:
        snapshot = json.loads((Path(settings.cams_artifacts_dir) / task_id / "task_result.json").read_text())
    except (OSError, TypeError, ValueError):
        return None
    code = snapshot.get("logo_judge_unavailable") if isinstance(snapshot, dict) else None
    return code if code in LOGO_JUDGE_UNAVAILABLE_CODES else None


async def get_prompt_pins(*, timeout_seconds: float = 30.0) -> dict:
    """The (prompt_version, prompt_hash) a fresh LegBot answer carries for each bill artifact question type (AGENTS-282,
    SYNC-206): GET /api/v1/legbot/prompt-pins on CAMS, read from the same code and config an answer is stamped from. The
    "redo older versions" run asks it for the CURRENT prompt_version instead of keeping a copy of its own.

    Returns {question_type: {"prompt_version": str, "prompt_hash": str | None}} (bill_topics' hash is None: it covers the
    request's topic list and the answer carries it). Raises LegBotDispatchError when CAMS is unreachable, rejects the read,
    or answers without `pins` (a CAMS that predates AGENTS-282).
    """
    settings = get_settings()
    headers = {"Authorization": f"Bearer {settings.cams_api_token}"}
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.get(f"{settings.cams_base_url}/api/v1/legbot/prompt-pins", headers=headers)
    except httpx.RequestError as exc:
        raise LegBotDispatchError(f"CAMS unreachable reading the prompt pins: {exc}") from exc
    if resp.status_code >= 400:
        raise LegBotDispatchError(f"CAMS rejected the prompt pins read ({resp.status_code}): {resp.text}")
    pins = resp.json().get("pins")
    if not isinstance(pins, dict):
        raise LegBotDispatchError("CAMS answered the prompt pins read without `pins`: it predates AGENTS-282 (reload CAMS)")
    return pins


async def dispatch_bill_question(
    bill_source: str,
    question_type: str,
    *,
    timeout_seconds: float | None = None,
    topic_list: dict | None = None,
    statements: list[str] | None = None,
    request_id: str | None = None,
    redo: dict | None = None,
    force_backend: str | None = None,
    on_task_created: Callable[[str], Awaitable[None]] | None = None,
) -> dict:
    """Dispatch an analyze_bill task to LegBot and return its structured answer.

    Args:
        bill_source: URL to the bill's PDF/HTML, or the raw bill text.
        question_type: one of LegBot's existing question types
            (e.g. "summary_500char", "pros_cons").
        timeout_seconds: how long to poll before giving up. None (the
            default) resolves to settings.legbot_dispatch_timeout_seconds
            at call time.
        topic_list: bill_topics only (SYNC-134 / AGENTS-181): the broker's live list as
            get_bill_topics_taxonomy returns it. Sent as topics, max_topics and
            topics_version; LegBot fails a bill_topics request without them.
        statements: policy_statement only (SYNC-183 / AGENTS-262): the bill's concept statements the writer drafts a Policy
            for, in statement_index order (index 0 is `n` 1). LegBot sees no Policy list.
        request_id (SYNC-140 / AGENTS-201): the caller's id for THIS request. Sent as-is, so a retry
            with the same id is one LegBot run: LegBot answers 200 with the task it already made. The
            id is never made up here, and it belongs to ONE task (LegBot keeps ids per bot, not per
            question type). After a failure a new request needs a new id: a cancelled or failed
            request keeps its id.
        redo: a staff redo of one result: {"reason": one of LegBot's three codes, "note": optional,
            at most 500 characters} (ddp-agents docs/reference/legbot-redo-contract.md). Needs a
            request_id; LegBot refuses a redo without one before any model call.
        force_backend (AGENTS-355): "claude" sends this one task to Claude whatever its size (LegBot's `force_backend`
            payload key); None sends nothing, so the size rule decides as before.
        on_task_created: see dispatch_bill_changelog.

    Returns:
        See _dispatch_and_await.

    Raises:
        LegBotDispatchError: task failed, timed out, or its result couldn't
            be read from disk. A timeout also triggers a best-effort
            DELETE of the CAMS task before raising (SYNC-20) -- see
            _dispatch_and_await's own docstring.
    """
    _refuse_unreadable_text(bill_source, what="bill_source")  # SYNC-241
    payload = {
        "bill_source": bill_source,
        "question_type": question_type,
        "caller": "ddp_sync",
    }
    if topic_list is not None:
        payload["topics"] = list(topic_list["topics"])
        payload["max_topics"] = topic_list["max_topics"]
        payload["topics_version"] = topic_list["version"]
    if statements is not None:
        payload["statements"] = list(statements)
    if force_backend is not None:
        payload["force_backend"] = force_backend
    if redo is not None and request_id is None:
        raise ValueError("a redo needs a request_id (the contract refuses one without)")
    if request_id is not None:
        payload["request_id"] = request_id
    if redo is not None:
        payload["redo"] = {"reason": redo["reason"], **({"note": redo["note"]} if redo.get("note") else {})}
    return await _dispatch_and_await(
        payload,
        question_type=question_type,
        timeout_seconds=timeout_seconds,
        on_task_created=on_task_created,
    )


async def dispatch_bill_changelog(
    old_bill_source: str,
    diff_source: str,
    *,
    diff_format: str = "unified_diff_v1",
    timeout_seconds: float | None = None,
    on_task_created: Callable[[str], Awaitable[None]] | None = None,
    force_backend: str | None = None,
) -> dict:
    """Dispatch a bill_changelog task to LegBot and return its structured answer.

    Args:
        old_bill_source: URL to the prior version's PDF/HTML, or its raw
            text. LegBot fetches its own copy of this (see
            ddp-agents' legbot/handlers.py handle_ingest) to build its
            two-part prompt — the caller does not need to pre-fetch it for
            LegBot's sake, only to compute diff_source below.
        diff_source: a precomputed diff between the prior and new version's
            text. LegBot does not re-derive what changed — it explains the
            impact of the changes the diff already identifies.
        diff_format: must match LegBot's one supported format
            ("unified_diff_v1" — the literal output of Python's
            difflib.unified_diff(), unvalidated against a real fixture
            corpus yet; see PLAN-legbot.md AC11a, deliberately deferred).
        timeout_seconds: how long to poll before giving up. None (the
            default) resolves to settings.legbot_dispatch_timeout_seconds
            at call time.
        on_task_created (SYNC-61): awaited with the CAMS task_id immediately
            after task creation succeeds, before the poll loop begins --
            ddp-sync's own process can die mid-poll (confirmed live: a
            947-bill backfill left 193 finished CAMS answers uncollected
            when the poller crashed, not the task), so recording the task_id
            durably has to happen before any polling, not after. None (the
            default) skips this entirely, matching every caller that
            doesn't need crash recovery. Never blocks or is retried here --
            a callback failure would strand a real dispatch over a
            bookkeeping problem, so it propagates uncaught to the caller
            (who owns the callback and decides how much that failure
            should cost).

    Returns:
        See _dispatch_and_await. answer["insufficient_information"] is True
        both when LegBot's model judged the bill too short/vague to answer,
        and when handle_ingest skipped the task outright (no prior version
        archived, diff unavailable, unsupported diff format, malformed
        diff) — the latter also sets answer["reason"] to one of those four
        skip reasons.

    Raises:
        LegBotDispatchError: task failed, timed out, or its result couldn't
            be read from disk. A timeout also triggers a best-effort
            DELETE of the CAMS task before raising (SYNC-20) -- see
            _dispatch_and_await's own docstring.
    """
    # SYNC-241: the OLD text only. `diff_source` is never tested here: "" is a computed comparison of two readable texts
    # (SYNC-240), a real hop, not an empty bill.
    _refuse_unreadable_text(old_bill_source, what="old_bill_source")
    return await _dispatch_and_await(
        {
            "old_bill_source": old_bill_source,
            "diff_source": diff_source,
            "diff_format": diff_format,
            "question_type": "bill_changelog",
            "caller": "ddp_sync",
            # AGENTS-355: only the fallback retry sends it; None leaves the key out and the size rule decides
            **({"force_backend": force_backend} if force_backend is not None else {}),
        },
        question_type="bill_changelog",
        on_task_created=on_task_created,
        timeout_seconds=timeout_seconds,
    )


async def dispatch_bill_position_verification(
    url: str,
    claim: str,
    *,
    timeout_seconds: float | None = None,
) -> dict:
    """Dispatch a verify_bill_position task to LegBot and return its
    structured answer — ddp-infra's PLAN-bill-document-provenance.md Phase 8,
    "Organization Position Research" (approved 2026-08-01).

    Args:
        url: the citation URL to check the claim against. LegBot fetches
            this itself (a deliberate, documented exception to its general
            fetch-removal — see ddp-agents' legbot/handlers.py:191-230) —
            the caller does not pre-fetch page text.
        claim: a plain-language statement to judge against the fetched page,
            e.g. an organization name + position + bill identity.
        timeout_seconds: how long to poll before giving up. None (the
            default) resolves to settings.legbot_dispatch_timeout_seconds
            at call time.

    Returns:
        See _dispatch_and_await. On a model-produced answer, answer contains
        "verdict" ("confirmed"/"not_confirmed"),
        "insufficient_information", "content_looks_incomplete", and
        "explanation" — no "citation_excerpt"/"page_text" field exists in
        this payload or answer at all.

        Do not read any of those as a bare subscript. When LegBot degrades
        before reaching the model — a backend error, unparseable JSON, an
        unresolved URL — the answer is only
        {"insufficient_information": True, "reason": "..."}: no "verdict",
        no "explanation", and "reason" instead. That shape is normal and
        expected, not a malfunction, and callers must handle it (SYNC-41,
        where a bare answer["verdict"] cost a bill its whole org-research
        pass).

    Raises:
        LegBotDispatchError: task failed, timed out, or its result couldn't
            be read from disk. A timeout also triggers a best-effort
            DELETE of the CAMS task before raising (SYNC-20) -- see
            _dispatch_and_await's own docstring.
    """
    return await _dispatch_and_await(
        {
            "url": url,
            "claim": claim,
            "question_type": "verify_bill_position",
            "caller": "ddp_sync",
        },
        question_type="verify_bill_position",
        timeout_seconds=timeout_seconds,
    )


async def dispatch_describe_organization(
    org_name: str,
    *,
    timeout_seconds: float | None = None,
) -> dict:
    """Dispatch a describe_organization task to LegBot and return its structured answer (SYNC-107).

    The question type is AGENTS-104's (ddp-agents #332): LegBot researches the named organization with
    live web search and answers with the broker Organization's own field names (description, org_type,
    policy_focus_areas, funding, affiliates, website, email, contact_page_url) plus `sources`. The
    payload is the organization name instead of a url and a claim (`context` is optional and unused).

    Returns:
        See _dispatch_and_await. When LegBot cannot answer, the answer carries
        {"insufficient_information": True, ...} and no content fields; callers must not read the
        fields as bare subscripts.

    Raises:
        LegBotDispatchError: task failed, timed out, or its result couldn't be read from disk.
    """
    return await _dispatch_and_await(
        {
            "org_name": org_name,
            "question_type": "describe_organization",
            "caller": "ddp_sync",
        },
        question_type="describe_organization",
        timeout_seconds=timeout_seconds,
    )


# ddp-sync's (and the broker's `logo_source`) names for where a candidate came from, as LegBot's judge_logo names them
# (AGENTS-240, docs/reference/legbot.md); LegBot refuses any other name
JUDGE_LOGO_KINDS = {"commons": "commons", "img": "labelled_img", "schema_org": "schema_logo",
                    "apple_touch_icon": "apple_touch_icon", "og_image": "og_image"}


async def dispatch_judge_logo(
    image_png: bytes,
    org_name: str,
    *,
    parent_name: str | None = None,
    candidate_kind: str,
    source_url: str = "",
    timeout_seconds: float | None = None,
) -> dict:
    """Dispatch a judge_logo task to LegBot and return its structured answer (SYNC-161; the question type is AGENTS-240's).

    LegBot looks at one candidate image and says what it sees; it does not decide. The image is sent as a PNG already
    prepared by ddp-sync (an image with see-through parts drawn on mid-grey, so a white logo is visible; tiny images never
    sent; at most 768 px a side), base64 in `image_b64` (LegBot refuses a PNG over 1024 px a side or 2 MB).
    `candidate_kind` is where it came from: commons, img, schema_org, apple_touch_icon or og_image, sent under LegBot's
    names (`JUDGE_LOGO_KINDS`). `source_url` is the image's address, kept in LegBot's task record so it says what was judged.
    The answer is facts only: {"is_logo", "text_seen", "shows_org", "shows_parent",
    "names_other_org", "reason"}; the acceptance rule stays in ddp-sync (`pipelines.organization_logo.accept_logo`).

    Raises:
        LegBotDispatchError: task failed, timed out, or its result couldn't be read from disk.
    """
    import base64

    return await _dispatch_and_await(
        {
            "image_b64": base64.b64encode(image_png).decode("ascii"),
            "org_name": org_name,
            "parent_name": parent_name or "",
            "candidate_kind": JUDGE_LOGO_KINDS[candidate_kind],
            "source_url": source_url or "",
            "question_type": "judge_logo",
            "caller": "ddp_sync",
        },
        question_type="judge_logo",
        timeout_seconds=timeout_seconds,
    )


async def dispatch_resolve_organization(
    org_name: str,
    candidates: list[dict],
    *,
    citation_url: str = "",
    citation_excerpt: str = "",
    timeout_seconds: float | None = None,
) -> dict:
    """Dispatch a resolve_organization task to LegBot and return its structured answer (SYNC-97).

    LegBot chooses which of `candidates` (existing organizations: id, name, aliases, website, parent,
    chapters) is the same real-world organization as `org_name`, or answers null. The question type is
    AGENTS-112's. The answer is {"choice": <candidate id> | None, "reason": <str>} and may carry a
    `prompt_version`.

    Raises:
        LegBotDispatchError: task failed, timed out, or its result couldn't be read from disk.
    """
    return await _dispatch_and_await(
        {
            "org_name": org_name,
            "citation_url": citation_url,
            "citation_excerpt": citation_excerpt,
            "candidates": candidates,
            "question_type": "resolve_organization",
            "caller": "ddp_sync",
        },
        question_type="resolve_organization",
        timeout_seconds=timeout_seconds,
    )


async def dispatch_resolve_person(
    organization: dict,
    candidates: list[dict],
    *,
    timeout_seconds: float | None = None,
) -> dict:
    """Dispatch a resolve_person task to LegBot and return its answer (SYNC-150; the question type is AGENTS-220).

    `organization` and `candidates` are the broker's person shortlist (`input` and `candidates`, BROKER-441), passed
    through unchanged. LegBot chooses one candidate's string id ("rep:12", "os:<uuid>") or answers null; the answer is
    {"choice", "reason", "model", "prompt_version", "prompt_hash", "insufficient_information": False}. An id LegBot was
    not given, or a reply that is not an answer, fails the task rather than coming back as null.

    Raises:
        LegBotDispatchError: task failed, timed out, or its result couldn't be read from disk.
    """
    return await _dispatch_and_await(
        {
            "organization": organization,
            "candidates": candidates,
            "question_type": "resolve_person",
            "caller": "ddp_sync",
        },
        question_type="resolve_person",
        timeout_seconds=timeout_seconds,
    )


async def dispatch_resolve_policy(
    draft: dict,
    candidates: list[dict],
    *,
    timeout_seconds: float | None = None,
) -> dict:
    """Dispatch a resolve_policy task to LegBot and return its reply (SYNC-199; the question type is AGENTS-272).

    `draft` is {label, statement, definition, exclusions} and `candidates` at most 5 of {id, label, canonical_statement,
    definition, exclusions}: the Policies Jev scored closest to the draft. The reply's "answer" is {"choice": candidate id
    | None, "survivor": "existing" | "draft" | None, "reason", "prompt_version", "prompt_hash", "judge_id", "model_name",
    "unusable"}; an unusable model reply comes back as choice None with unusable True.

    Raises:
        LegBotDispatchError: task failed, timed out, or its result couldn't be read from disk.
    """
    return await _dispatch_and_await(
        {
            "question_type": "resolve_policy",
            "caller": "ddp_sync",
            "draft": draft,
            "candidates": candidates,
        },
        question_type="resolve_policy",
        timeout_seconds=timeout_seconds,
    )


async def dispatch_policy_concepts(
    statement: str,
    draft: dict,
    bill: dict,
    concepts: list[dict],
    *,
    timeout_seconds: float | None = None,
) -> dict:
    """Dispatch a policy_concepts task to LegBot and return its reply (SYNC-218; the question type is AGENTS-299).

    `statement` is the poll statement, `draft` the writer's whole draft, `bill` {title, topics: [names]} and `concepts` the
    Concepts to rank, each {id, topic (name), label, definition}. No jurisdiction, session or bill number is sent (state data
    stays out of the prompt). The reply's "answer" is {"concepts": [up to 8 distinct ids, best first], ...}.

    Raises:
        LegBotDispatchError: task failed, timed out, or its result couldn't be read from disk.
    """
    return await _dispatch_and_await(
        {
            "question_type": "policy_concepts",
            "caller": "ddp_sync",
            "statement": statement,
            "draft": draft,
            "bill": bill,
            "concepts": concepts,
        },
        question_type="policy_concepts",
        timeout_seconds=timeout_seconds,
    )


# AGENTS-268: who is asking and for which bill, told to CAMS in every LegBot task's payload so `cams status` can show it.
# The runners set the bill and how the run started (`legbot_requester`); `requested_by` is this instance's own label.
_REQUESTER: contextvars.ContextVar[dict] = contextvars.ContextVar("legbot_requester", default={})


@contextlib.contextmanager
def legbot_requester(**fields: str | None):
    """Name the run (requested_via, jurisdiction, gov_id, run_id) for every LegBot task created inside the block."""
    token = _REQUESTER.set({**_REQUESTER.get(), **{k: v for k, v in fields.items() if v}})
    try:
        yield
    finally:
        _REQUESTER.reset(token)


_ORIGIN_KEYS = ("requested_by", "requested_via", "jurisdiction", "gov_id", "run_id")


def _with_requester(payload: dict, settings) -> dict:
    """The task payload plus the five origin fields CAMS reads (ddp-agents `_LEGBOT_ORIGIN_KEYS`). A field the builder set
    itself wins over the run's; whichever one ends up in the payload is text, cut to CAMS's 200-character limit, with a
    line break or other control character replaced by a space (CAMS refuses those) and an empty one left out."""
    merged = {"requested_by": settings.legbot_requester_label, **_REQUESTER.get(), **payload}
    for key in _ORIGIN_KEYS:
        if key not in merged:
            continue
        text = "".join(" " if ord(c) < 32 or ord(c) == 127 else c for c in str(merged[key] or ""))[:200].strip()
        if text:
            merged[key] = text
        else:
            del merged[key]
    return merged


async def _dispatch_and_await(
    payload: dict,
    *,
    question_type: str,
    timeout_seconds: float | None,
    on_task_created: Callable[[str], Awaitable[None]] | None = None,
) -> dict:
    """Shared dispatch/poll/read-result mechanics for any analyze_bill payload.

    on_task_created (SYNC-61): see dispatch_bill_changelog's own docstring --
    None (the default) here too, so every caller not passed through is
    unaffected.

    SYNC-20: if the poll loop gives up on timeout, this attempts a
    best-effort DELETE /api/v1/tasks/{task_id} on CAMS before raising --
    without it, the CAMS task keeps running as an orphan no one is
    watching, indefinitely occupying a worker (and, for LegBot, the
    shared MLX slot) even though this caller has already moved on. A
    cancel-call failure is logged but never masks or replaces the
    original LegBotDispatchError. Whether the cancel actually stops the
    work immediately (rather than just updating Redis bookkeeping)
    depends on CAMS's own implementation of that endpoint (ddp-agents'
    AGENTS-16) -- this module doesn't need to know either way, since a
    best-effort cancel is strictly better than none regardless.

    Returns:
        A dict with two keys:
          - "answer": the parsed "answer" dict LegBot's ANALYZE handler
            produced (matches each question type's output_shape,
            config/legbot_questions.yaml).
          - "backend": which router choice served this ("openai"/"mlx"/
            "claude", per ddp-agents' wm_snapshot_keys.py), or None if CAMS
            didn't record one. For the pinned bill artifact types the
            ANSWER itself carries the exact pin since AGENTS-282:
            `model_version`, `prompt_version` and `prompt_hash` (SYNC-206
            passes them on every artifact write; an answer from a LegBot
            that predates AGENTS-282 simply lacks them).
    """
    settings = get_settings()
    if not settings.cams_artifacts_dir:
        raise LegBotDispatchError(
            "CAMS_ARTIFACTS_DIR is not configured — cannot read LegBot's result."
        )
    if timeout_seconds is None:
        timeout_seconds = settings.legbot_dispatch_timeout_seconds
    queue_wait_timeout_seconds = settings.legbot_queue_wait_timeout_seconds

    headers = {"Authorization": f"Bearer {settings.cams_api_token}"}
    create_payload = {
        "bot": "legbot",
        "task_type": "analyze_bill",
        "payload": _with_requester(payload, settings),
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{settings.cams_base_url}/api/v1/tasks", headers=headers, json=create_payload
        )
        request_id = payload.get("request_id")
        if request_id is not None and resp.status_code == 409:
            # AGENTS-201: the id is claimed but its task is not stored yet (a first create still in
            # flight, or a task since pruned). Nothing was queued; LegBot never takes the id over.
            raise LegBotDispatchError(
                f"LegBot has request_id {request_id!r} claimed but no task stored for it (409): "
                "retry in a moment, or send a new request_id"
            )
        resp.raise_for_status()
        task_id = resp.json()["task_id"]
        logger.info(
            "LegBot task dispatched", task_id=task_id, question_type=question_type,
            request_id=request_id,
            # 200 (not 201) is LegBot saying "this request_id already made this task": one run, not two
            reused_existing_task=request_id is not None and resp.status_code == 200,
        )
        if on_task_created is not None:
            # SYNC-61: recorded before any polling, deliberately -- the whole
            # point is surviving this process dying somewhere in the loop
            # below, so the record has to exist before that loop starts, not
            # after it (successfully or not) finishes.
            await on_task_created(task_id)

        # AGENTS-42: two-phase deadline, replacing one flat timeout measured
        # from dispatch. `deadline` starts generous
        # (queue_wait_timeout_seconds) so a task genuinely still queued
        # behind LegBot's single-instance MLX pool (ddp-agents'
        # _MLXInstancePool) isn't cut off before it ever gets a turn -- the
        # exact incident that motivated this (one crashed MLX request wedged
        # the pool; 45 consecutive tasks each burned their full
        # legbot_dispatch_timeout_seconds waiting in queue for a turn that
        # never came, ~14h wasted). The moment a poll response first shows
        # ddp-agents' mlx_generation_started_at marker populated (real
        # inference has begun), `deadline` resets to a fresh
        # timeout_seconds-sized window measured from *that* moment -- the
        # task gets its normal full inference budget starting from when
        # generation genuinely began, not from dispatch.
        #
        # PM review: absence of the key entirely (an older CAMS deployed
        # before this field existed) is deliberately NOT treated the same
        # as the key being present-but-empty (a newer CAMS reporting a real
        # task that simply hasn't started generating yet) -- those are two
        # different situations a mismatched rollout order could otherwise
        # conflate, and only the second one is what queue_wait_timeout_seconds
        # exists to cover. If the key is missing from the response schema
        # entirely, this collapses to *exactly* the old, single flat
        # legbot_dispatch_timeout_seconds-from-dispatch behavior (no
        # generous queue-wait window at all) -- full backward compatibility
        # for a ddp-sync deployed ahead of its paired ddp-agents PR, with no
        # deploy-order requirement between the two repos.
        status = "queued"
        generation_started_seen = False
        legacy_no_marker_field = False
        dispatch_time = time.monotonic()
        deadline = dispatch_time + queue_wait_timeout_seconds
        while time.monotonic() < deadline:
            # SYNC-60: retries a transient connection failure or 5xx against
            # this same task_id -- see _poll_task_status_with_retry's own
            # docstring. A genuine task-level outcome (CAMS reachable,
            # answering 2xx) is completely unaffected by this change.
            try:
                body = await _poll_task_status_with_retry(
                    client,
                    f"{settings.cams_base_url}/api/v1/tasks/{task_id}",
                    headers,
                    task_id=task_id,
                )
            except _TransientPollFailure as exc:
                # Retry budget exhausted -- this is a real, sustained
                # problem (CAMS down for good, or a genuine outage), not a
                # one-off blip. Give up exactly like the client-side
                # deadline below: cancel the orphaned CAMS task and raise
                # LegBotDispatchError, never a raw httpx exception. A non-
                # retryable error (e.g. a 404) is NOT this exception type --
                # it propagates directly out of this function, unwrapped,
                # exactly as before this ticket.
                await _cancel_task_best_effort(
                    client, settings.cams_base_url, headers,
                    task_id=task_id, question_type=question_type,
                    reason="status poll retries exhausted",
                )
                raise LegBotDispatchError(
                    f"LegBot task {task_id} status poll failed after "
                    f"{settings.legbot_poll_retry_max_attempts} attempts: {exc}"
                ) from exc
            status = body["status"]
            if status in TERMINAL_STATUSES:
                break
            if "mlx_generation_started_at" not in body:
                if not legacy_no_marker_field:
                    legacy_no_marker_field = True
                    deadline = dispatch_time + timeout_seconds
                    logger.info(
                        "LegBot task response has no mlx_generation_started_at "
                        "field -- CAMS predates AGENTS-42, falling back to the "
                        "legacy flat dispatch timeout",
                        task_id=task_id, question_type=question_type,
                    )
            elif not generation_started_seen and body.get("mlx_generation_started_at"):
                generation_started_seen = True
                deadline = time.monotonic() + timeout_seconds
                logger.info(
                    "LegBot task MLX generation started -- switching from "
                    "queue-wait to inference timeout",
                    task_id=task_id, question_type=question_type,
                    inference_timeout_seconds=timeout_seconds,
                )
            await asyncio.sleep(settings.legbot_poll_interval_seconds)
        else:
            # SYNC-20: giving up here must not just walk away from the CAMS
            # task -- without this, it keeps running as an orphan no one is
            # watching, indefinitely occupying a worker (and, for LegBot,
            # the shared MLX slot) even though this caller has already
            # decided to treat it as failed. Confirmed live 2026-08-15/16:
            # 4 abandoned tasks sat RUNNING for 45+ minutes and starved a
            # later, correctly-dispatched run's own tasks of worker
            # capacity. Shared with the SYNC-60 retry-exhausted case above
            # -- see _cancel_task_best_effort's own docstring.
            await _cancel_task_best_effort(
                client, settings.cams_base_url, headers,
                task_id=task_id, question_type=question_type,
                reason="timed out client-side",
            )
            if legacy_no_marker_field:
                timeout_desc = (
                    f"legacy dispatch timeout {timeout_seconds}s "
                    f"(CAMS response has no mlx_generation_started_at field)"
                )
            elif generation_started_seen:
                timeout_desc = f"inference timeout {timeout_seconds}s (generation had started)"
            else:
                timeout_desc = f"queue-wait timeout {queue_wait_timeout_seconds}s (generation never started)"
            message = (
                f"LegBot task {task_id} did not finish within its timeout window "
                f"({timeout_desc}) (last status: {status})"
            )
            if generation_started_seen and not legacy_no_marker_field:
                raise LegBotInferenceTimeout(message, task_id=task_id)  # AGENTS-355
            raise LegBotDispatchError(message)

    if status != "completed":
        if question_type == "judge_logo" and status == "failed":
            try:
                code = await run_disk_read(_logo_judge_unavailable_code, task_id)
            except DiskReadTimeout:
                code = None     # an unreadable record is a plain failure, as before SYNC-166
            if code is not None:
                raise LegBotUnavailable(f"LegBot task {task_id} could not judge the logo now ({code})", code)
        raise LegBotDispatchError(f"LegBot task {task_id} ended with status={status}")

    # SYNC-224: the artifacts folder is on an external drive; a read that hangs there must fail this one dispatch, not freeze
    # the whole process (it did, for 6 h 15 min, on 2026-12-02), so it never runs on the event loop.
    try:
        result = await run_disk_read(read_task_result, task_id)
    except DiskReadTimeout as exc:
        raise LegBotDispatchError(f"Could not read task_result.json for {task_id}: {exc}") from exc
    if request_id is not None and result.get("request_id") != request_id:
        # SYNC-140: a result for some other request (or from a CAMS that predates AGENTS-201 and does not
        # echo the id, so it also did not make the request repeat-safe) is ignored, never written.
        raise LegBotDispatchError(
            f"LegBot task {task_id} answered for request_id {result.get('request_id')!r}, not "
            f"{request_id!r}: its result is ignored"
        )
    logger.info(
        "LegBot task completed", task_id=task_id, question_type=question_type,
        insufficient_information=result["answer"].get("insufficient_information"),
    )
    return result


def read_task_result(task_id: str) -> dict:
    """Read a completed CAMS task's result off the shared local disk.

    SYNC-61: factored out of _dispatch_and_await's own tail so the recovery
    path (a stale-dispatch sweep re-checking a task this process never
    polled to completion itself) can read the exact same file the same way,
    without re-deriving this logic. Both processes share CAMS_ARTIFACTS_DIR
    on the same Mac Studio; confirmed the file has no expiry/cleanup, so a
    completed task's result stays readable indefinitely after the fact.

    Deliberately does not check the task's CAMS status itself -- callers
    (both the normal poll loop above and the recovery sweep) already know
    the task is "completed" before calling this; calling it on anything
    else risks reading a stale result left over from a previous attempt at
    the same task_id, or a partially-written file for a still-running one.

    Returns:
        {"answer": ..., "backend": ...} -- same shape _dispatch_and_await
        itself returns on success, plus "request_id" when LegBot wrote one
        into the result (AGENTS-201; absent for a task made without one).

    Raises:
        LegBotDispatchError: the file is missing/unreadable/not valid JSON,
        has no "answer" key, or "answer" is present but not a dict (seen in
        practice: a truncated/corrupted string where CAMS should have
        written a real object) -- every caller downstream (the live poll
        path in _dispatch_and_await below, generate_and_store_bill_
        changelog's own dispatch/recovery calls) treats a returned answer
        as a dict without checking again, so this is the one place that
        needs to guarantee it actually is one.
    """
    settings = get_settings()
    result_path = Path(settings.cams_artifacts_dir) / task_id / "task_result.json"
    try:
        snapshot = json.loads(result_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise LegBotDispatchError(
            f"Could not read task_result.json for {task_id}: {exc}"
        ) from exc

    answer = snapshot.get("answer")
    if answer is None:
        raise LegBotDispatchError(
            f"task_result.json for {task_id} has no 'answer' key: {snapshot}"
        )
    if not isinstance(answer, dict):
        raise LegBotDispatchError(
            f"task_result.json for {task_id} has a non-dict 'answer' "
            f"(got {type(answer).__name__}): {answer!r}"
        )
    out = {"answer": answer, "backend": snapshot.get("backend")}
    if snapshot.get("request_id") is not None:
        out["request_id"] = snapshot["request_id"]
    return out


async def check_task_status(task_id: str) -> dict:
    """One-shot CAMS task status check -- GET /api/v1/tasks/{task_id}.

    SYNC-61: the recovery sweep's own equivalent of _dispatch_and_await's
    poll loop, minus the loop -- it needs to ask CAMS "what happened to
    this task" exactly once per sweep, not wait around for a terminal
    status the way a live dispatch does.

    Returns:
        The raw JSON body CAMS returns, e.g. {"status": "completed", ...}.
        Not narrowed to any particular shape -- the caller only ever reads
        "status" today, but this is the same response the normal poll loop
        already handles, so no information is thrown away here that a
        future caller might need.

    Raises:
        httpx.HTTPStatusError: CAMS returned a non-2xx response (including
            404 for a task_id it has no record of at all).
        httpx.RequestError: CAMS was unreachable.
    """
    settings = get_settings()
    headers = {"Authorization": f"Bearer {settings.cams_api_token}"}
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{settings.cams_base_url}/api/v1/tasks/{task_id}", headers=headers
        )
        resp.raise_for_status()
        return resp.json()


# --- AGENTS-355: one Claude retry when the local model's inference times out -------------------------------------------
# CAMS's answer carries no token usage, so the cost is an ESTIMATE: input from the text size (4 characters per token, the
# value knowledge_base_embedding's _CHARS_PER_TOKEN uses; not imported, that module is unrelated and heavy) and a flat
# output size, at Sonnet 5.5 prices. Reported as "estimated", never as a bill.
CLAUDE_FALLBACK_CHARS_PER_TOKEN = 4
CLAUDE_FALLBACK_OUTPUT_TOKENS = 2_000
CLAUDE_FALLBACK_USD_PER_M_INPUT = 2.0
CLAUDE_FALLBACK_USD_PER_M_OUTPUT = 10.0
_CLAUDE_FALLBACK_BACKEND = "claude"


def estimate_claude_fallback_cost_usd(input_chars: int) -> float:
    """Estimated cost of ONE Claude retry of a piece whose prompt text is `input_chars` characters long."""
    input_tokens = input_chars / CLAUDE_FALLBACK_CHARS_PER_TOKEN
    return round(
        input_tokens * CLAUDE_FALLBACK_USD_PER_M_INPUT / 1e6
        + CLAUDE_FALLBACK_OUTPUT_TOKENS * CLAUDE_FALLBACK_USD_PER_M_OUTPUT / 1e6,
        4,
    )


def _fallback_request_id(request_id: str | None) -> str | None:
    """The retry's own request_id. CAMS keeps one task per (bot, request_id) and answers a repeat with the task it already
    made, so reusing the stalled task's id would hand back the stalled task. None stays None: no id, no dedupe."""
    if request_id is None:
        return None
    new = f"{request_id}.claude-fallback"
    if len(new) > 120:  # CAMS accepts 1-120 of letters, digits and : . _ -
        new = f"{hashlib.sha256(request_id.encode()).hexdigest()[:40]}.claude-fallback"
    return new


async def dispatch_with_claude_fallback(
    call: Callable[[str | None, str | None, Callable[[str], Awaitable[None]] | None], Awaitable[dict]],
    *,
    events: list | None,
    bill: str,
    artifact_type: str,
    input_chars: int,
    request_id: str | None = None,
) -> dict:
    """Run `call(force_backend, request_id, on_task_created)` (the first try passes None for the last two hooks: exactly
    the plain dispatch); on a LegBotInferenceTimeout (and only that) run it ONCE more with force_backend="claude" and a
    new request_id, and return that answer. `events` None = no fallback (a caller
    that did not opt in, or a dry run that makes no call): the timeout propagates as before.

    A failure of the Claude retry (any exception, a second timeout included) is recorded and re-raised: no third try, and
    nothing is written here, so the caller ends it like any failed dispatch. Each event appended to `events`:
    artifact_type, outcome ("succeeded" | "failed"), task ids, request ids, estimated cost, and the retry's error."""
    try:
        return await call(None, request_id, None)  # the plain call: nothing extra reaches the dispatcher
    except LegBotInferenceTimeout as first:
        if events is None:
            raise
        stalled_task_id = first.task_id
        retry_request_id = _fallback_request_id(request_id)
        retry_ids: list[str] = []

        async def _remember_retry(task_id: str) -> None:
            retry_ids.append(task_id)

        event = {
            "artifact_type": artifact_type,
            "bill": bill,
            "stalled_task_id": stalled_task_id,
            "retry_task_id": None,
            "retry_request_id": retry_request_id,
            "estimated_cost_usd": estimate_claude_fallback_cost_usd(input_chars),
            "cost_basis": "estimated",
        }
        logger.warning("legbot_claude_fallback_started", **event, error=str(first))
        try:
            answer = await call(_CLAUDE_FALLBACK_BACKEND, retry_request_id, _remember_retry)
        except Exception as exc:
            event.update(outcome="failed", retry_task_id=retry_ids[-1] if retry_ids else None, error=str(exc))
            events.append(event)
            logger.info("legbot_claude_fallback_outcome", **event)
            raise
        event.update(outcome="succeeded", retry_task_id=retry_ids[-1] if retry_ids else None)
        events.append(event)
        logger.info("legbot_claude_fallback_outcome", **event)
        return answer
