"""SYNC-144 (with BROKER-411, BROKER-404): the monthly job that fetches each sitting legislator's Wikipedia opening paragraph and
sends it to the broker, which stores and serves it with its credit.

Ramon, 2026-11-02: the fetch lives here, not in the broker's own beat. The rules are the broker's own (ddp-broker-py
`ddpbroker/wikipedia_descriptions.py`, copied here because ddp-sync cannot import it): the article is the first English
Wikipedia address in the person's data-service `sources` (then `links`); the opening paragraph comes from Wikipedia's summary
service, newlines folded and cut at 1,000 characters at a sentence end; a page that is not a standard article, an empty paragraph,
or one that lacks the legislator's family name is reported as skipped with its reason, never as text. A 429 waits what
`Retry-After` says (5 s when it says nothing, between 1 and 60) and asks again, at most 3 times; at most 4 requests a second.

Who: every sitting person of every jurisdiction the manifest enrols in `scrape` (the one list, SYNC-157), read from this host's own
api-v3 through `OpenStatesPeopleClient`. The broker's route answers 404 for a person it has no page for; that is counted, not an error.

Failure rules: one legislator that cannot be fetched or posted is counted and skipped. Wikipedia failing (`max_consecutive_failures`
in a row) or the broker failing that many posts in a row stops the run with `stopped` set; the run is also bounded by
`max_runtime_seconds`. A stopped run or a state whose people could not be read sends ONE alert at the end (`post_alert`, as
CodeBot). Nothing here raises. `dry_run=True` fetches and counts and sends nothing (no post, no alert).
"""

from __future__ import annotations

import asyncio
import re
import time
import unicodedata
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from urllib.parse import quote, unquote, urlparse

import httpx
import structlog

from ddp_sync.config import get_settings
from ddp_sync.services import broker_client
from ddp_sync.services.jurisdiction_enrollment import default_root, enrolled
from ddp_sync.services.openstates_people import OpenStatesPeopleClient, OpenStatesPerson
from ddp_sync.slack_alerts import post_alert

logger = structlog.get_logger()

SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
_UA_NAME = "DDPSync/1.0"
_UA_URL = "https://digitaldemocracyproject.org"
USER_AGENT = f"{_UA_NAME} (Digital Democracy Project; {_UA_URL}) httpx"  # no contact set: the web address only
CHECK_TITLE = "Wikipedia"  # SYNC-305: the fixed article the connectivity check asks for
MAX_LENGTH = 1000  # the broker's limit for a stored paragraph (StaffDescription.MAX_LENGTH)
REQUESTS_PER_SECOND = 4
TIMEOUT_SECONDS = 10.0
RETRIES = 3
DEFAULT_MAX_RUNTIME_SECONDS = 7200
DEFAULT_MAX_CONSECUTIVE_FAILURES = 10
_NAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v", "md", "phd", "esq"}
_RESULT_KEYS = ("found", "no_link", "not_an_article", "empty", "name_missing", "unreachable")


def build_user_agent(contact: str = "") -> str:
    """`name/version (organisation; url; contact) client`. The contact is the host's own optional setting
    (`WIKIPEDIA_CONTACT`), never in code; empty gives exactly `USER_AGENT`. Whitespace (so any line break) is folded out of it."""
    contact = " ".join((contact or "").split())
    if not contact:
        return USER_AGENT
    return f"{_UA_NAME} (Digital Democracy Project; {_UA_URL}; {contact}) httpx"


class WikipediaUnavailable(Exception):
    """Wikipedia did not give a usable answer (an error status, a timeout, or a 429 that outlasted the retries)."""


def wikipedia_title(person: OpenStatesPerson) -> str | None:
    """The article title in one of the person's source or link addresses (the first English Wikipedia article), or None."""
    for link in [*(person.sources or []), *(person.links or [])]:
        if not isinstance(link, dict):
            continue
        parsed = urlparse(str(link.get("url") or ""))
        if parsed.hostname == "en.wikipedia.org" and parsed.path.startswith("/wiki/") and len(parsed.path) > 6:
            return unquote(parsed.path[len("/wiki/"):])
    return None


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))


def family_name(name: str) -> str:
    """The last word of the name that is not a suffix (`Jr.`, `III`): what the opening paragraph must contain."""
    words = [w.strip(".,") for w in (name or "").split()]
    words = [w for w in words if w and _fold(w) not in _NAME_SUFFIXES]
    return words[-1] if words else ""


def trim(text: str) -> str:
    """Newlines folded, at most MAX_LENGTH, cut at the last sentence end that fits, else at a word."""
    text = " ".join((text or "").split())
    if len(text) <= MAX_LENGTH:
        return text
    cut = text[:MAX_LENGTH]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    if end > MAX_LENGTH // 2:
        return cut[:end + 1]
    return cut[:cut.rfind(" ")].rstrip(",;:") + "…"


def judge(name: str, summary: dict) -> tuple[str, str]:
    """(result key, text) for one summary answer: `found` with the trimmed paragraph, or the skip reason with no text."""
    if not summary or summary.get("type") != "standard":
        return "not_an_article", ""
    text = trim(summary.get("extract") or "")
    if not text:
        return "empty", ""
    family = family_name(name)
    if not family or not re.search(rf"(?<!\w){re.escape(_fold(family))}(?!\w)", _fold(text)):
        return "name_missing", ""
    return "found", text


class Throttle:
    """At most `per_second` calls a second (the next one waits)."""

    def __init__(self, per_second: float = REQUESTS_PER_SECOND, clock=time.monotonic, sleep=asyncio.sleep):
        self.gap, self.clock, self.sleep, self.last = 1.0 / per_second, clock, sleep, None

    async def wait(self) -> None:
        now = self.clock()
        if self.last is not None and now - self.last < self.gap:
            await self.sleep(self.gap - (now - self.last))
        self.last = self.clock()


async def fetch_summary(client: httpx.AsyncClient, title: str, sleep=asyncio.sleep, user_agent: str = USER_AGENT) -> dict:
    """Wikipedia's summary answer for one title: the JSON, `{}` for a missing page (404). Raises `WikipediaUnavailable` on any other
    failure. A 429 waits what `Retry-After` says (5 s when it says nothing, at least 1, at most 60) and asks again, up to RETRIES times."""
    for attempt in range(RETRIES + 1):
        try:
            response = await client.get(SUMMARY_URL.format(title=quote(title, safe="")),
                                        headers={"User-Agent": user_agent, "Accept": "application/json"})
        except httpx.HTTPError as exc:
            raise WikipediaUnavailable(type(exc).__name__) from exc
        if response.status_code == 429 and attempt < RETRIES:
            try:
                wait = float(response.headers.get("Retry-After", 5))
            except (TypeError, ValueError):
                wait = 5.0
            await sleep(min(max(wait, 1.0), 60.0))
            continue
        if response.status_code == 404:
            return {}
        if response.status_code != 200:
            raise WikipediaUnavailable(f"HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:
            raise WikipediaUnavailable("not JSON") from exc
    raise WikipediaUnavailable("unreachable")  # pragma: no cover - the loop always returns or raises above


def _was_cut(summary: dict) -> bool:
    """True when the article's opening paragraph is longer than MAX_LENGTH, so `trim` cut it."""
    return len(" ".join(str(summary.get("extract") or "").split())) > MAX_LENGTH


def _payload(result: str, text: str, summary: dict, title: str, fetched_at: str) -> dict:
    """The body the broker's route takes (BROKER-411). `adapted: true` (SYNC-305) only when the paragraph was cut to MAX_LENGTH
    (CC BY-SA asks that a change be indicated); left out otherwise, so an uncut paragraph posts exactly as before."""
    if result != "found":
        return {"status": "skipped", "skip_reason": result, "fetched_at": fetched_at}
    page = ((summary.get("content_urls") or {}).get("desktop") or {}).get("page") or ""
    payload = {
        "fetched_at": fetched_at,
        "text": text,
        "article_url": page or f"https://en.wikipedia.org/wiki/{quote(title, safe='/:()_,-')}",
        "article_title": str(summary.get("title") or title)[:300],
    }
    if _was_cut(summary):
        payload["adapted"] = True
    return payload


async def check_connectivity(http_client: httpx.AsyncClient | None = None, contact: str | None = None) -> dict:
    """SYNC-305: a read-only check that this host can reach Wikipedia. ONE GET of the summary service for a fixed well-known
    article with the job's own user agent; returns `{ok, status, latency_ms, error}`. Writes nothing, calls no broker, sends no alert,
    never retries, never raises (a failure is `ok: false` with the exception class). `ok` means HTTP 200."""
    client = http_client
    started = time.monotonic()
    result: dict = {"ok": False, "status": None, "latency_ms": None, "error": None}
    try:
        user_agent = build_user_agent(get_settings().wikipedia_contact if contact is None else contact)
        client = client or httpx.AsyncClient(timeout=TIMEOUT_SECONDS)
        response = await client.get(SUMMARY_URL.format(title=CHECK_TITLE), headers={"User-Agent": user_agent, "Accept": "application/json"})
        result.update(status=response.status_code, ok=response.status_code == 200)
        if not result["ok"]:
            result["error"] = f"HTTP {response.status_code}"
    except Exception as exc:  # noqa: BLE001 - a check never raises
        result["error"] = type(exc).__name__
    result["latency_ms"] = round((time.monotonic() - started) * 1000)
    if client is not None and client is not http_client:
        try:
            await client.aclose()
        except Exception:  # noqa: BLE001 - closing our own client never changes the answer
            pass
    logger.info("wikipedia_descriptions: connectivity check", **result)
    return result


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


async def _list_people(people: OpenStatesPeopleClient, codes: list[str], summary: dict) -> list[OpenStatesPerson]:
    """Every sitting person of those jurisdictions. A jurisdiction that cannot be read is counted and left out (never a half list of it)."""
    found: list[OpenStatesPerson] = []
    for code in codes:
        try:
            found += [person async for person in people.iter_jurisdiction(code)]
        except Exception as exc:  # noqa: BLE001 - one state's failure never stops the others
            summary["states_failed"].append(code)
            logger.warning("wikipedia_descriptions: people list failed", jurisdiction=code, error=str(exc)[:200])
    return found


def _alert_text(summary: dict) -> str | None:
    problems = []
    if summary["stopped"]:
        problems.append(f"the run stopped early ({summary['stopped']})")
    if summary["states_failed"]:
        problems.append("people could not be read for " + ", ".join(summary["states_failed"]))
    if not problems:
        return None
    counts = ", ".join(f"{k} {summary['counts'][k]}" for k in _RESULT_KEYS)
    return (f":warning: ddp-sync Wikipedia descriptions (SYNC-144): {'; '.join(problems)}. "
            f"Looked at {summary['looked_at']} of {summary['people']} legislators ({counts}); "
            f"{summary['post_failed']} sends failed, {summary['left']} not reached. The next scheduled run starts over.")


async def run_wikipedia_descriptions_job(
    config: dict | None = None,
    *,
    dry_run: bool = False,
    jurisdictions: list[str] | None = None,
    limit: int | None = None,
    trigger: str = "scheduled",
    http_client: httpx.AsyncClient | None = None,
    people_client: OpenStatesPeopleClient | None = None,
    contact: str | None = None,
    send: Callable[[str, dict], Awaitable[dict]] | None = None,
    sleep=asyncio.sleep,
    clock=time.monotonic,
) -> dict:
    """Fetch and send every sitting legislator's Wikipedia paragraph; returns the run summary (also logged as
    `wikipedia_descriptions_summary`). `jurisdictions` and `limit` narrow a rehearsal; `dry_run` sends nothing."""
    config = config or {}
    send = send or broker_client.write_legislator_wikipedia_description
    summary: dict = {
        "trigger": trigger, "dry_run": dry_run, "people": 0, "looked_at": 0, "left": 0,
        "counts": {key: 0 for key in _RESULT_KEYS}, "skipped": 0, "trimmed": 0,
        "sent": {"changed": 0, "unchanged": 0}, "not_known_to_broker": 0, "post_failed": 0,
        "states_failed": [], "stopped": None,
    }
    try:
        max_runtime = float(config.get("max_runtime_seconds", DEFAULT_MAX_RUNTIME_SECONDS))  # inside the try: a bad yaml value is a stopped run
        max_failures = int(config.get("max_consecutive_failures", DEFAULT_MAX_CONSECUTIVE_FAILURES))
        per_second = float(config.get("requests_per_second", REQUESTS_PER_SECOND))
        user_agent = build_user_agent(get_settings().wikipedia_contact if contact is None else contact)
        # the time bound covers the whole run (listing, every Wikipedia wait and retry, every post), not just the gaps between people
        async with asyncio.timeout(max_runtime):
            await _run(summary, dry_run, jurisdictions, limit, http_client, people_client, send, sleep, clock, max_failures,
                       per_second, user_agent)
    except TimeoutError:
        summary["stopped"] = "time_limit"
        summary["left"] = max(summary["people"] - summary["looked_at"], 0)
    except Exception as exc:  # noqa: BLE001 - a bad tick must never crash the scheduler
        summary["stopped"] = f"error: {type(exc).__name__}"
        logger.error("wikipedia_descriptions: run failed", error=str(exc)[:300])
    summary["skipped"] = sum(v for k, v in summary["counts"].items() if k != "found")
    logger.info("wikipedia_descriptions_summary", **summary)
    if not dry_run and (alert := _alert_text(summary)):
        try:
            await asyncio.to_thread(post_alert, alert, source="wikipedia_descriptions",
                                    dedupe_key=f"wikipedia_descriptions:{datetime.now(UTC):%Y-%m}")
        except Exception as exc:  # noqa: BLE001
            logger.warning("wikipedia_descriptions: alert failed", error=str(exc)[:200])
    return summary


async def _run(summary, dry_run, jurisdictions, limit, http_client, people_client, send, sleep, clock, max_failures, per_second,
               user_agent):
    """The listing and the loop of `run_wikipedia_descriptions_job`, filling `summary` as it goes (so a time-out keeps the counts)."""
    codes = [c.lower() for c in jurisdictions] if jurisdictions else None
    if codes is None:
        listed = enrolled("scrape", None, default_root())
        if listed is None:
            summary["stopped"] = "manifest_unreadable"
            codes = []
        else:
            codes = list(dict.fromkeys("us" if c == "usa" else c for c in listed))
    people_source = people_client or OpenStatesPeopleClient(get_settings())
    people = await _list_people(people_source, codes, summary)
    if limit is not None:
        people = people[:limit]
    summary["people"] = len(people)

    own_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=TIMEOUT_SECONDS)
    throttle = Throttle(per_second, clock=clock, sleep=sleep)
    wiki_streak = post_streak = 0
    try:
        for index, person in enumerate(people):
            if wiki_streak >= max_failures:
                summary["stopped"] = "wikipedia_unavailable"
                break
            if post_streak >= max_failures:
                summary["stopped"] = "broker_unavailable"
                break
            summary["looked_at"] = index + 1
            openstates_id = str(person.openstates_id or "").removeprefix("ocd-person/").lower()
            title = wikipedia_title(person)
            result, text, wiki_summary = "no_link", "", {}
            if title is not None:
                await throttle.wait()
                try:
                    wiki_summary = await fetch_summary(client, title, sleep, user_agent)
                    wiki_streak = 0
                    result, text = judge(person.name, wiki_summary)
                except WikipediaUnavailable as exc:
                    wiki_streak += 1
                    result = "unreachable"
                    logger.warning("wikipedia_descriptions: article did not answer", title=title, error=str(exc))
            summary["counts"][result] += 1
            if result == "found" and _was_cut(wiki_summary):  # SYNC-305: how many paragraphs the 1,000-character cut touched
                summary["trimmed"] += 1
            if dry_run or not openstates_id:
                continue
            try:
                answer = await send(openstates_id, _payload(result, text, wiki_summary, title or "", _now_iso()))
                post_streak = 0
                summary["sent"]["changed" if answer.get("changed") else "unchanged"] += 1
            except broker_client.BrokerRejected as exc:
                if exc.status_code == 401:  # every further post would be refused the same way
                    summary["stopped"] = "broker_token_refused"
                    summary["post_failed"] += 1
                    break
                if exc.status_code == 404:  # a person the broker has no page for: not an error, and the broker answered
                    summary["not_known_to_broker"] += 1
                    post_streak = 0
                    continue
                summary["post_failed"] += 1
                post_streak += 1
                logger.warning("wikipedia_descriptions: send refused", openstates_id=openstates_id, error=str(exc)[:200])
            except Exception as exc:  # noqa: BLE001 - one legislator never fails the run
                summary["post_failed"] += 1
                post_streak += 1
                logger.warning("wikipedia_descriptions: send failed", openstates_id=openstates_id, error=str(exc)[:200])
        else:
            # the last legislator may have tipped a streak over the line: still a stopped run (nothing left, but say so)
            if wiki_streak >= max_failures:
                summary["stopped"] = "wikipedia_unavailable"
            elif post_streak >= max_failures:
                summary["stopped"] = "broker_unavailable"
    finally:
        if own_client:
            await client.aclose()
    summary["left"] = summary["people"] - summary["looked_at"] if summary["stopped"] else 0
