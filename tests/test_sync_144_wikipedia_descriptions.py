"""SYNC-144 (with BROKER-411): the monthly Wikipedia paragraph job.

Wikipedia is a `httpx.MockTransport` answering with the answers the broker captured for its own tests (tests/fixtures/wikipedia,
real summary-service answers); the data service and the broker are fakes. No test reaches a real host, and no alert can be sent.
"""

from __future__ import annotations

import asyncio
import json
import re
import tempfile
import textwrap
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.triggers import router
from ddp_sync.config import _load_from_env
from ddp_sync.pipelines import wikipedia_descriptions as wd
from ddp_sync.pipelines.wikipedia_descriptions import (
    USER_AGENT,
    WikipediaUnavailable,
    build_user_agent,
    family_name,
    fetch_summary,
    judge,
    run_wikipedia_descriptions_job,
    trim,
    wikipedia_title,
)
from ddp_sync.scheduler import UpdateScheduler
from ddp_sync.services import broker_client
from ddp_sync.services.openstates_people import OpenStatesPerson

FIXTURES = Path(__file__).parent / "fixtures" / "wikipedia"
_P = "ddp_sync.pipelines.wikipedia_descriptions"


@pytest.fixture(autouse=True)
def _no_contact_by_default():
    """The job reads the host's WIKIPEDIA_CONTACT through get_settings(); a test sets it itself."""
    with patch(f"{_P}.get_settings", return_value=MagicMock(wikipedia_contact="")):
        yield


def _fixture(name: str) -> tuple[int, dict]:
    data = json.loads((FIXTURES / f"{name}.json").read_text())
    return data["status"], data["body"]


def _person(pid: str, name: str, *, wiki: str | None = None, field: str = "sources", other=()) -> OpenStatesPerson:
    urls = [{"url": u} for u in other] + ([{"url": f"https://en.wikipedia.org/wiki/{wiki}"}] if wiki else [])
    return OpenStatesPerson.from_api({"id": pid, "name": name, field: urls})


class _Wikipedia:
    """A MockTransport: title (as the path ends) -> (status, body, headers); records every request."""

    def __init__(self, answers: dict | None = None, default=(200, None, None)):
        self.answers, self.default, self.requests = answers or {}, default, []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        title = request.url.raw_path.decode().rsplit("/", 1)[-1]
        status, body, headers = self.answers.get(title, self.default)
        return httpx.Response(status, json=body if body is not None else {}, headers=headers or {})

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handler))


class _People:
    def __init__(self, by_code: dict, broken=()):
        self.by_code, self.broken, self.asked = by_code, set(broken), []

    async def iter_jurisdiction(self, code):
        self.asked.append(code)
        if code in self.broken:
            raise RuntimeError("data service down")
        for person in self.by_code.get(code, []):
            yield person


class _Sent:
    """A fake broker: records posts; `answers` maps id -> exception or answer."""

    def __init__(self, answers: dict | None = None):
        self.answers, self.posts = answers or {}, []

    async def __call__(self, openstates_id, payload):
        self.posts.append((openstates_id, payload))
        answer = self.answers.get(openstates_id, {"id": openstates_id, "status": "stored", "reason": "", "changed": True})
        if isinstance(answer, Exception):
            raise answer
        return answer


async def _no_sleep(_seconds):
    return None


def _warren_etc():
    return [
        _person("ocd-person/AAAA-1", "Elizabeth Warren", wiki="Elizabeth_Warren"),
        _person("ocd-person/BBBB-2", "Raphael Warnock", wiki="Raphael_Warnock", field="links"),
        _person("ocd-person/CCCC-3", "Nobody Known"),  # no link
        _person("ocd-person/DDDD-4", "John Smith", wiki="John_Smith"),  # disambiguation page
        _person("ocd-person/EEEE-5", "Gone Page", wiki="Nonexistent_Page_Zzqx_404"),  # 404
        _person("ocd-person/FFFF-6", "Mike Johnson", wiki="Mike_Johnson_(American_politician)"),
        _person("ocd-person/0000-7", "Someone Else", wiki="Elizabeth_Warren"),  # the paragraph lacks "Else"
    ]


def _answers():
    out = {}
    for title, name in [("Elizabeth_Warren", "Elizabeth_Warren"), ("Raphael_Warnock", "Raphael_Warnock"),
                        ("John_Smith", "John_Smith"), ("Nonexistent_Page_Zzqx_404", "Nonexistent_Page_Zzqx_404"),
                        ("Mike_Johnson_%28American_politician%29", "Mike_Johnson__28American_politician_29")]:
        status, body = _fixture(name)
        out[title] = (status, body, None)
    return out


async def _run(people, wikipedia=None, sent=None, config=None, **kw):
    wikipedia = wikipedia or _Wikipedia(_answers())
    sent = sent if sent is not None else _Sent()
    with patch(f"{_P}.post_alert") as alert:
        summary = await run_wikipedia_descriptions_job(
            config or {}, people_client=_People({"us": people}), http_client=wikipedia.client(), send=sent,
            sleep=_no_sleep, jurisdictions=["us"], **kw)
    return summary, sent, wikipedia, alert


# ── the broker's rules, copied ────────────────────────────────────────────────────────────


def test_the_article_is_the_first_english_wikipedia_address_in_sources_then_links():
    assert wikipedia_title(_person("x", "A B", wiki="Mike_Johnson_(American_politician)")) == "Mike_Johnson_(American_politician)"
    assert wikipedia_title(_person("x", "A B", wiki="Raphael_Warnock", field="links")) == "Raphael_Warnock"
    assert wikipedia_title(_person("x", "A B", wiki="Jos%C3%A9_Smith")) == "José_Smith"
    only_other = _person("x", "A B", other=["https://es.wikipedia.org/wiki/X", "https://example.com/wiki/X",
                                           "https://en.wikipedia.org/wiki/"])
    assert wikipedia_title(only_other) is None
    both = OpenStatesPerson.from_api({"id": "x", "name": "A B", "sources": [{"url": "https://en.wikipedia.org/wiki/From_Sources"}],
                                      "links": [{"url": "https://en.wikipedia.org/wiki/From_Links"}]})
    assert wikipedia_title(both) == "From_Sources"


def test_family_name_skips_suffixes():
    assert family_name("Martin Luther King Jr.") == "King"
    assert family_name("Ann Smith III") == "Smith"
    assert family_name("") == ""


def test_trim_cuts_at_a_sentence_end_within_1000_characters():
    text = ("A sentence of some length goes right here. " * 40).strip()
    cut = trim(text)
    assert len(cut) <= 1000 and cut.endswith(".") and cut == text[: len(cut)]
    assert trim("Two\nlines   here.") == "Two lines here."
    assert len(trim("word " * 400)) <= 1000


def test_judge_follows_the_broker():
    _, warren = _fixture("Elizabeth_Warren")
    assert judge("Elizabeth Warren", warren)[0] == "found"
    assert judge("Elizabeth Warren", warren)[1].startswith("Elizabeth Ann Warren is an American politician")
    assert judge("Jane Doe", warren) == ("name_missing", "")
    assert judge("Ann Warren", {"type": "standard", "extract": "Ann Warrenton is a legislator."}) == ("name_missing", "")  # whole words only
    assert judge("Elizabeth Warren", {"type": "disambiguation", "extract": "Warren"}) == ("not_an_article", "")
    assert judge("Elizabeth Warren", {}) == ("not_an_article", "")
    assert judge("Elizabeth Warren", {"type": "standard", "extract": "  \n "}) == ("empty", "")
    assert judge("José Núñez", {"type": "standard", "extract": "Jose Nunez is a legislator."})[0] == "found"  # accents folded


# ── Wikipedia: politeness and failure ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_the_request_names_ddp_in_its_user_agent_and_encodes_the_title():
    wiki = _Wikipedia(_answers())
    await fetch_summary(wiki.client(), "Mike_Johnson_(American_politician)", _no_sleep)
    request = wiki.requests[0]
    assert request.headers["user-agent"] == USER_AGENT and "DDP" in USER_AGENT
    assert "@" not in USER_AGENT
    assert request.url.raw_path.decode() == "/api/rest_v1/page/summary/Mike_Johnson_%28American_politician%29"


@pytest.mark.asyncio
async def test_a_missing_page_is_an_empty_answer_and_other_failures_raise():
    assert await fetch_summary(_Wikipedia({"X": (404, {"type": "Internal error"}, None)}).client(), "X", _no_sleep) == {}
    for status in (500, 503, 403):
        with pytest.raises(WikipediaUnavailable):
            await fetch_summary(_Wikipedia({"X": (status, {}, None)}).client(), "X", _no_sleep)


@pytest.mark.asyncio
async def test_a_transport_error_raises_unavailable():
    def boom(request):
        raise httpx.ConnectTimeout("slow")

    with pytest.raises(WikipediaUnavailable):
        await fetch_summary(httpx.AsyncClient(transport=httpx.MockTransport(boom)), "X", _no_sleep)


@pytest.mark.asyncio
@pytest.mark.parametrize(("retry_after", "waited"), [("7", 7.0), (None, 5.0), ("999", 60.0), ("0", 1.0), ("soon", 5.0)])
async def test_a_429_waits_what_retry_after_says_then_asks_again(retry_after, waited):
    answers = [(429, {}, {"Retry-After": retry_after} if retry_after else {}), (200, {"type": "standard"}, {})]
    sleeps, calls = [], []

    def handler(request):
        calls.append(1)
        status, body, headers = answers[min(len(calls) - 1, 1)]
        return httpx.Response(status, json=body, headers=headers)

    async def sleep(seconds):
        sleeps.append(seconds)

    result = await fetch_summary(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "X", sleep)
    assert result == {"type": "standard"} and sleeps == [waited] and len(calls) == 2


@pytest.mark.asyncio
async def test_a_429_that_never_stops_gives_up_after_three_waits():
    wiki = _Wikipedia({"X": (429, {}, {"Retry-After": "2"})})
    sleeps = []

    async def sleep(seconds):
        sleeps.append(seconds)

    with pytest.raises(WikipediaUnavailable):
        await fetch_summary(wiki.client(), "X", sleep)
    assert sleeps == [2.0, 2.0, 2.0] and len(wiki.requests) == 4


@pytest.mark.asyncio
async def test_no_more_than_four_requests_a_second():
    waits, now = [], [0.0]

    async def sleep(seconds):
        waits.append(round(seconds, 3))
        now[0] += seconds

    throttle = wd.Throttle(4, clock=lambda: now[0], sleep=sleep)
    for _ in range(3):
        await throttle.wait()
    assert waits == [0.25, 0.25]


# ── the run ───────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_a_run_sends_each_result_in_the_brokers_payload_shape():
    summary, sent, wiki, alert = await _run(_warren_etc())
    assert summary["counts"] == {"found": 3, "no_link": 1, "not_an_article": 2, "empty": 0, "name_missing": 1, "unreachable": 0}
    assert summary["skipped"] == 4 and summary["people"] == 7 and summary["stopped"] is None
    posts = {pid: payload for pid, payload in sent.posts}
    assert list(posts) == ["aaaa-1", "bbbb-2", "cccc-3", "dddd-4", "eeee-5", "ffff-6", "0000-7"]  # no ocd-person/, lower case
    for payload in posts.values():
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?\+00:00", payload["fetched_at"])
    warren = posts["aaaa-1"]
    assert set(warren) == {"fetched_at", "text", "article_url", "article_title"}
    assert warren["article_url"] == "https://en.wikipedia.org/wiki/Elizabeth_Warren" and warren["article_title"] == "Elizabeth Warren"
    assert warren["text"] == _fixture("Elizabeth_Warren")[1]["extract"] and len(warren["text"]) <= 1000
    assert posts["cccc-3"] == {"status": "skipped", "skip_reason": "no_link", "fetched_at": posts["cccc-3"]["fetched_at"]}
    assert posts["dddd-4"]["skip_reason"] == "not_an_article" and posts["eeee-5"]["skip_reason"] == "not_an_article"
    assert posts["0000-7"]["skip_reason"] == "name_missing" and "text" not in posts["0000-7"]
    assert summary["sent"] == {"changed": 7, "unchanged": 0}
    alert.assert_not_called()
    assert len(wiki.requests) == 6  # the person with no link costs no request


@pytest.mark.asyncio
async def test_a_dry_run_fetches_and_counts_and_sends_nothing():
    real, _, _, _ = await _run(_warren_etc())
    summary, sent, wiki, alert = await _run(_warren_etc(), dry_run=True)
    assert sent.posts == [] and len(wiki.requests) == 6
    assert summary["counts"] == real["counts"] and summary["skipped"] == real["skipped"] and summary["dry_run"] is True
    assert summary["sent"] == {"changed": 0, "unchanged": 0}
    alert.assert_not_called()


@pytest.mark.asyncio
async def test_a_dry_run_sends_no_alert_even_when_it_stops():
    wiki = _Wikipedia(default=(503, {}, None))
    people = [_person(f"ocd-person/{i}", "Ann Lee", wiki="Ann_Lee") for i in range(15)]
    summary, sent, _, alert = await _run(people, wiki, dry_run=True)
    assert summary["stopped"] == "wikipedia_unavailable" and sent.posts == []
    alert.assert_not_called()


@pytest.mark.asyncio
async def test_a_second_run_changes_nothing_because_the_broker_says_unchanged():
    again = _Sent({pid: {"id": pid, "status": "stored", "reason": "", "changed": False}
                   for pid in ("aaaa-1", "bbbb-2", "cccc-3", "dddd-4", "eeee-5", "ffff-6", "0000-7")})
    summary, _, _, _ = await _run(_warren_etc(), sent=again)
    assert summary["sent"] == {"changed": 0, "unchanged": 7}


@pytest.mark.asyncio
async def test_one_failed_legislator_is_skipped_and_counted_not_a_failed_run():
    sent = _Sent({"bbbb-2": broker_client.BrokerRejected("bad", 400), "cccc-3": broker_client.BrokerClientError("unreachable"),
                  "dddd-4": RuntimeError("boom")})
    summary, sent, _, alert = await _run(_warren_etc(), sent=sent)
    assert summary["post_failed"] == 3 and summary["stopped"] is None and len(sent.posts) == 7
    assert summary["sent"]["changed"] == 4
    alert.assert_not_called()


@pytest.mark.asyncio
async def test_a_person_the_broker_has_no_page_for_is_counted_not_an_error():
    sent = _Sent({"aaaa-1": broker_client.BrokerRejected("no page", 404)})
    summary, _, _, alert = await _run(_warren_etc(), sent=sent)
    assert summary["not_known_to_broker"] == 1 and summary["post_failed"] == 0 and summary["stopped"] is None
    alert.assert_not_called()


@pytest.mark.asyncio
async def test_a_refused_token_stops_the_run_with_one_alert():
    sent = _Sent({"aaaa-1": broker_client.BrokerRejected("no token", 401)})
    summary, sent, _, alert = await _run(_warren_etc(), sent=sent)
    assert summary["stopped"] == "broker_token_refused" and len(sent.posts) == 1 and summary["left"] == 6
    alert.assert_called_once()
    assert "broker_token_refused" in alert.call_args.args[0]


@pytest.mark.asyncio
async def test_a_broker_that_fails_every_post_stops_after_ten_in_a_row():
    people = [_person(f"ocd-person/p{i}", "Ann Lee", wiki="Ann_Lee") for i in range(30)]
    wiki = _Wikipedia({"Ann_Lee": (200, {"type": "standard", "title": "Ann Lee", "extract": "Ann Lee is a legislator."}, None)})
    summary, sent, _, alert = await _run(people, wiki, _Sent({f"p{i}": broker_client.BrokerRejected("down", 503) for i in range(30)}))
    assert summary["stopped"] == "broker_unavailable" and len(sent.posts) == 10 and summary["left"] == 20
    alert.assert_called_once()


@pytest.mark.asyncio
async def test_a_success_between_failures_resets_the_streak():
    people = [_person(f"ocd-person/p{i}", "Ann Lee", wiki="Ann_Lee") for i in range(30)]
    wiki = _Wikipedia({"Ann_Lee": (200, {"type": "standard", "title": "Ann Lee", "extract": "Ann Lee is a legislator."}, None)})
    failing = {f"p{i}": broker_client.BrokerRejected("down", 503) for i in range(30) if i % 10 != 9}  # nine bad, one good
    summary, sent, _, alert = await _run(people, wiki, _Sent(failing))
    assert summary["stopped"] is None and len(sent.posts) == 30
    alert.assert_not_called()


@pytest.mark.asyncio
async def test_a_wikipedia_outage_does_not_fail_the_run_and_alerts_once():
    people = [_person(f"ocd-person/p{i}", "Ann Lee", wiki="Ann_Lee") for i in range(30)]
    summary, sent, wiki, alert = await _run(people, _Wikipedia(default=(503, {}, None)))
    assert summary["stopped"] == "wikipedia_unavailable" and summary["counts"]["unreachable"] == 10
    assert len(wiki.requests) == 10 and summary["left"] == 20  # it stopped asking
    assert [p["skip_reason"] for _, p in sent.posts] == ["unreachable"] * 10  # reported, so the broker keeps old text
    alert.assert_called_once()
    assert alert.call_args.kwargs["source"] == "wikipedia_descriptions"
    assert re.fullmatch(r"[a-z0-9._-]{1,40}", alert.call_args.kwargs["source"])


@pytest.mark.asyncio
async def test_a_429_that_never_stops_is_an_outage_not_a_crash():
    people = [_person(f"ocd-person/p{i}", "Ann Lee", wiki="Ann_Lee") for i in range(12)]
    summary, _, wiki, alert = await _run(people, _Wikipedia(default=(429, {}, {"Retry-After": "1"})))
    assert summary["stopped"] == "wikipedia_unavailable" and len(wiki.requests) == 40  # 10 people x (1 + 3 retries)
    alert.assert_called_once()


@pytest.mark.asyncio
async def test_a_few_unreachable_pages_are_counted_without_an_alert():
    people = [_person("ocd-person/p1", "Ann Lee", wiki="Ann_Lee"), _person("ocd-person/p2", "Bo Chan", wiki="Bo_Chan")]
    ok = (200, {"type": "standard", "title": "Bo Chan", "extract": "Bo Chan is a legislator."}, None)
    summary, _, _, alert = await _run(people, _Wikipedia({"Ann_Lee": (500, {}, None), "Bo_Chan": ok}))
    assert summary["counts"]["unreachable"] == 1 and summary["counts"]["found"] == 1 and summary["stopped"] is None
    alert.assert_not_called()


_ANN = {"Ann_Lee": (200, {"type": "standard", "title": "Ann Lee", "extract": "Ann Lee is a legislator."}, None)}


@pytest.mark.asyncio
async def test_the_time_bound_covers_a_post_that_hangs():
    async def hangs(openstates_id, payload):
        await asyncio.sleep(30)

    people = [_person(f"ocd-person/p{i}", "Ann Lee", wiki="Ann_Lee") for i in range(5)]
    summary, _, _, alert = await _run(people, _Wikipedia(_ANN), hangs, config={"max_runtime_seconds": 0.2})
    assert summary["stopped"] == "time_limit" and summary["counts"]["found"] == 1 and summary["left"] == 4
    alert.assert_called_once()


@pytest.mark.asyncio
async def test_the_time_bound_covers_a_wikipedia_wait_and_a_stalled_people_list():
    async def long_sleep(seconds):
        await asyncio.sleep(30)

    people = [_person(f"ocd-person/p{i}", "Ann Lee", wiki="Ann_Lee") for i in range(5)]
    wiki = _Wikipedia(default=(429, {}, {"Retry-After": "60"}))
    with patch(f"{_P}.post_alert") as alert:
        summary = await run_wikipedia_descriptions_job(
            {"max_runtime_seconds": 0.2}, people_client=_People({"us": people}), http_client=wiki.client(), send=_Sent(),
            sleep=long_sleep, jurisdictions=["us"])
    assert summary["stopped"] == "time_limit"
    alert.assert_called_once()

    class Stalled:
        async def iter_jurisdiction(self, code):
            await asyncio.sleep(30)
            yield None  # pragma: no cover

    with patch(f"{_P}.post_alert") as alert:
        summary = await run_wikipedia_descriptions_job({"max_runtime_seconds": 0.2}, people_client=Stalled(),
                                                       http_client=_Wikipedia().client(), send=_Sent(), jurisdictions=["us"])
    assert summary["stopped"] == "time_limit" and summary["people"] == 0
    alert.assert_called_once()


@pytest.mark.asyncio
async def test_a_bad_yaml_number_is_a_stopped_run_not_an_exception():
    with patch(f"{_P}.post_alert") as alert:
        summary = await run_wikipedia_descriptions_job({"max_runtime_seconds": "soon"}, people_client=_People({}),
                                                       http_client=_Wikipedia().client(), send=_Sent(), jurisdictions=["us"])
    assert summary["stopped"].startswith("error:")
    alert.assert_called_once()


@pytest.mark.asyncio
async def test_a_broker_404_is_an_answer_and_breaks_the_failure_streak():
    people = [_person(f"ocd-person/p{i}", "Ann Lee", wiki="Ann_Lee") for i in range(19)]
    answers = {f"p{i}": broker_client.BrokerRejected("down", 503) for i in range(19) if i != 9}
    answers["p9"] = broker_client.BrokerRejected("no page", 404)  # nine failures, a 404, nine failures
    summary, sent, _, alert = await _run(people, _Wikipedia(_ANN), _Sent(answers))
    assert summary["stopped"] is None and len(sent.posts) == 19 and summary["post_failed"] == 18
    alert.assert_not_called()


@pytest.mark.asyncio
async def test_a_state_whose_people_cannot_be_read_is_counted_and_alerted_once_and_the_rest_still_run():
    wiki = _Wikipedia(_answers())
    people = _People({"wa": [_person("ocd-person/AAAA-1", "Elizabeth Warren", wiki="Elizabeth_Warren")], "ut": []}, broken=["ut"])
    sent = _Sent()
    with patch(f"{_P}.post_alert") as alert:
        summary = await run_wikipedia_descriptions_job({}, people_client=people, http_client=wiki.client(), send=sent,
                                                       sleep=_no_sleep, jurisdictions=["WA", "UT"])
    assert summary["states_failed"] == ["ut"] and summary["counts"]["found"] == 1 and len(sent.posts) == 1
    assert people.asked == ["wa", "ut"]
    alert.assert_called_once()
    assert "ut" in alert.call_args.args[0]


@pytest.mark.asyncio
async def test_the_states_are_the_manifests_scrape_list_with_usa_spelled_us():
    people = _People({"wa": [], "us": []})
    with patch(f"{_P}.enrolled", return_value=["wa", "usa"]) as listed, patch(f"{_P}.post_alert") as alert:
        summary = await run_wikipedia_descriptions_job({}, people_client=people, http_client=_Wikipedia().client(),
                                                       send=_Sent(), sleep=_no_sleep)
    assert listed.call_args.args[0] == "scrape" and people.asked == ["wa", "us"] and summary["stopped"] is None
    alert.assert_not_called()


@pytest.mark.asyncio
async def test_an_unreadable_manifest_looks_at_nobody_and_alerts_once():
    people = _People({})
    with patch(f"{_P}.enrolled", return_value=None), patch(f"{_P}.post_alert") as alert:
        summary = await run_wikipedia_descriptions_job({}, people_client=people, http_client=_Wikipedia().client(),
                                                       send=_Sent(), sleep=_no_sleep)
    assert summary["stopped"] == "manifest_unreadable" and people.asked == []
    alert.assert_called_once()


@pytest.mark.asyncio
async def test_the_limit_narrows_a_rehearsal():
    summary, sent, wiki, _ = await _run(_warren_etc(), limit=2)
    assert summary["people"] == 2 and len(sent.posts) == 2 and len(wiki.requests) == 2


@pytest.mark.asyncio
async def test_nothing_is_ever_raised_to_the_scheduler():
    class Broken:
        async def iter_jurisdiction(self, code):
            raise RuntimeError("x")
            yield  # pragma: no cover

    with patch(f"{_P}.post_alert"):
        summary = await run_wikipedia_descriptions_job({}, people_client=Broken(), http_client=_Wikipedia().client(),
                                                       send=_Sent(), sleep=_no_sleep, jurisdictions=["wa"])
    assert summary["states_failed"] == ["wa"]


# ── the broker call ───────────────────────────────────────────────────────────────────


def _patch_client(client):
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=client)
    cm.__aexit__ = AsyncMock(return_value=False)
    return patch("ddp_sync.services.broker_client.httpx.AsyncClient", return_value=cm)


@pytest.mark.asyncio
async def test_the_broker_call_posts_to_the_route_with_the_service_token():
    client = AsyncMock()
    client.post = AsyncMock(return_value=MagicMock(status_code=200, json=lambda: {"id": "a", "status": "stored", "reason": "", "changed": True}))
    with _patch_client(client):
        answer = await broker_client.write_legislator_wikipedia_description(
            "abc-123", {"text": "t"}, broker_api_base="http://broker", broker_api_token="tok")
    assert answer["changed"] is True
    call = client.post.await_args
    assert call.args[0] == "http://broker/api/legislators/abc-123/wikipedia-description/"
    assert call.kwargs["headers"] == {"Authorization": "Bearer tok"} and call.kwargs["json"] == {"text": "t"}


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [400, 401, 404, 503])
async def test_the_broker_call_raises_rejected_with_the_status(status):
    client = AsyncMock()
    client.post = AsyncMock(return_value=MagicMock(status_code=status, text="no"))
    with _patch_client(client), pytest.raises(broker_client.BrokerRejected) as raised:
        await broker_client.write_legislator_wikipedia_description("a", {}, broker_api_base="http://b", broker_api_token="t")
    assert raised.value.status_code == status and isinstance(raised.value, broker_client.BrokerClientError)


@pytest.mark.asyncio
async def test_the_broker_call_raises_client_error_when_unreachable_or_unconfigured():
    client = AsyncMock()
    client.post = AsyncMock(side_effect=httpx.ConnectError("down"))
    with _patch_client(client), pytest.raises(broker_client.BrokerClientError):
        await broker_client.write_legislator_wikipedia_description("a", {}, broker_api_base="http://b", broker_api_token="t")
    with pytest.raises(broker_client.BrokerClientError):
        await broker_client.write_legislator_wikipedia_description("a", {}, broker_api_base="", broker_api_token="t")


# ── one host: the per-host flag, the scheduler, the trigger ───────────────────────────────────


def test_the_host_flag_is_off_unless_the_environment_says_true(monkeypatch):
    monkeypatch.delenv("WIKIPEDIA_DESCRIPTIONS_ENABLED", raising=False)
    assert _load_from_env()["wikipedia_descriptions_enabled"] is False
    monkeypatch.setenv("WIKIPEDIA_DESCRIPTIONS_ENABLED", "true")
    assert _load_from_env()["wikipedia_descriptions_enabled"] is True


def _scheduler(enabled_on_host: bool, yaml_enabled: bool, months: str = "") -> UpdateScheduler:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(textwrap.dedent(f"""
            bill_sync:
              sync_time_utc: "04:00"
            wikipedia_descriptions:
              enabled: {str(yaml_enabled).lower()}
              day_of_month: 3
              sync_time_utc: "05:00"
              {months}
            """))
        path = Path(f.name)
    settings = MagicMock(sync_interval_minutes=30, wikipedia_descriptions_enabled=enabled_on_host)
    return UpdateScheduler(settings=settings, config_path=path)


@pytest.mark.parametrize(("on_host", "in_yaml", "registered"),
                         [(True, True, True), (False, True, False), (True, False, False)])
@pytest.mark.asyncio
async def test_the_job_is_registered_only_when_the_host_and_the_yaml_both_say_so(on_host, in_yaml, registered):
    sched = _scheduler(on_host, in_yaml)
    sched.start()
    try:
        jobs = {j.id: j for j in sched.scheduler.get_jobs()}
        assert ("wikipedia_descriptions" in jobs) is registered
        if registered:
            job = jobs["wikipedia_descriptions"]
            assert job.max_instances == 1
            fields = {f.name: str(f) for f in job.trigger.fields}
            assert fields["day"] == "3" and fields["hour"] == "5" and fields["minute"] == "0"  # monthly, not every N hours
            assert fields["month"] == "*"  # SYNC-305: no `months` key = every month, as before
    finally:
        sched.stop()


def _fire_months(job, year: int = 2027) -> list[int]:
    """The months of `year` in which the job's trigger fires (walks the trigger from 1 Jan)."""
    from datetime import UTC, datetime, timedelta

    now, months = datetime(year, 1, 1, tzinfo=UTC), []
    while (fire := job.trigger.get_next_fire_time(None, now)) is not None and fire.year == year:
        months.append(fire.month)
        now = fire + timedelta(minutes=1)
    return months


@pytest.mark.asyncio
async def test_with_a_months_list_the_job_fires_only_in_those_months():
    """SYNC-305: January, April, July and October, on the chosen day and time; nothing in the other eight months."""
    sched = _scheduler(True, True, months="months: [1, 4, 7, 10]")
    sched.start()
    try:
        job = {j.id: j for j in sched.scheduler.get_jobs()}["wikipedia_descriptions"]
        assert _fire_months(job) == [1, 4, 7, 10]
        assert {f.name: str(f) for f in job.trigger.fields}["month"] == "1,4,7,10"
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_without_a_months_list_the_job_still_fires_every_month():
    sched = _scheduler(True, True)
    sched.start()
    try:
        assert _fire_months({j.id: j for j in sched.scheduler.get_jobs()}["wikipedia_descriptions"]) == list(range(1, 13))
    finally:
        sched.stop()


@pytest.mark.asyncio
async def test_other_monthly_jobs_are_untouched_by_the_months_option():
    """The `months` key changes only blocks that carry it: the funder scrape (monthly, no key) still fires every month."""
    import yaml

    shipped = yaml.safe_load((Path(__file__).parents[1] / "config" / "sync_schedule.yaml").read_text())
    assert "months" not in shipped["grantbot_scrape"]
    assert shipped["grantbot_similarity_refresh"]["months"] == [3, 9]  # the other user of the key, unchanged


def test_the_shipped_yaml_block_is_quarterly_and_bounded():
    import yaml

    block = yaml.safe_load((Path(__file__).parents[1] / "config" / "sync_schedule.yaml").read_text())["wikipedia_descriptions"]
    assert block["enabled"] is True and 1 <= block["day_of_month"] <= 28  # the host flag, not this, turns it on
    # SYNC-305: once a quarter, on a day that is a weekday in every one of those months of 2027 (Wed, Tue, Tue, Wed), mid-morning UTC
    from datetime import date

    assert block["months"] == [1, 4, 7, 10] and block["day_of_month"] == 6 and block["sync_time_utc"] == "11:15"
    assert all(date(2027, m, block["day_of_month"]).weekday() < 5 for m in block["months"])
    assert block["max_runtime_seconds"] > 0 and block["max_consecutive_failures"] > 0 and block["requests_per_second"] <= 4


def _post(enabled_on_host: bool, query: str = ""):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    scheduler = MagicMock(_sync_config={"wikipedia_descriptions": {"requests_per_second": 4}})
    with patch("ddp_sync.api.routes.triggers.get_settings",
               return_value=MagicMock(wikipedia_descriptions_enabled=enabled_on_host)), \
            patch("ddp_sync.scheduler.get_scheduler", return_value=scheduler), \
            patch(f"{_P}.run_wikipedia_descriptions_job", new=AsyncMock()) as job:
        resp = TestClient(app).post("/trigger/wikipedia-descriptions" + query)
    return resp, job


def test_the_manual_trigger_is_a_dry_run_unless_told_otherwise():
    resp, job = _post(True)
    assert resp.status_code == 202 and resp.json()["dry_run"] is True
    job.assert_awaited_once_with({"requests_per_second": 4}, dry_run=True, jurisdictions=None, limit=None, trigger="manual")


def test_the_manual_trigger_can_send_and_narrow():
    resp, job = _post(True, "?dry_run=false&jurisdictions=wa,ut&limit=5")
    assert resp.status_code == 202
    job.assert_awaited_once_with({"requests_per_second": 4}, dry_run=False, jurisdictions=["wa", "ut"], limit=5, trigger="manual")


def test_the_manual_trigger_is_refused_on_a_host_that_is_off():
    resp, job = _post(False)
    assert resp.status_code == 409
    job.assert_not_awaited()


# ── the optional contact in the user agent (host setting WIKIPEDIA_CONTACT, never in code) ─────────────────────────


_FAKE_CONTACT = "contact-test.invalid"


def test_with_no_contact_the_user_agent_is_the_web_address_only_text():
    expected = "DDPSync/1.0 (Digital Democracy Project; https://digitaldemocracyproject.org) httpx"
    assert USER_AGENT == expected
    for empty in ("", None, "   ", "\n"):
        assert build_user_agent(empty) == expected


def test_with_a_contact_it_is_added_in_name_version_url_contact_form():
    ua = build_user_agent(_FAKE_CONTACT)
    assert ua == f"DDPSync/1.0 (Digital Democracy Project; https://digitaldemocracyproject.org; {_FAKE_CONTACT}) httpx"
    assert build_user_agent(f" {_FAKE_CONTACT}\r\nX-Evil: 1 ") == build_user_agent(f"{_FAKE_CONTACT} X-Evil: 1")  # no line break gets in


@pytest.mark.asyncio
async def test_the_run_sends_the_hosts_contact_in_every_wikipedia_request():
    people = [_person("ocd-person/AAAA-1", "Elizabeth Warren", wiki="Elizabeth_Warren")]
    for contact, setting, expected in [(_FAKE_CONTACT, "", build_user_agent(_FAKE_CONTACT)),
                                       (None, _FAKE_CONTACT, build_user_agent(_FAKE_CONTACT)),
                                       (None, "", USER_AGENT)]:
        wiki = _Wikipedia(_answers())
        with patch(f"{_P}.get_settings", return_value=MagicMock(wikipedia_contact=setting)), patch(f"{_P}.post_alert"):
            await run_wikipedia_descriptions_job({}, people_client=_People({"us": people}), http_client=wiki.client(),
                                                 send=_Sent(), sleep=_no_sleep, jurisdictions=["us"], contact=contact)
        assert wiki.requests[0].headers["user-agent"] == expected


def test_the_contact_setting_is_empty_unless_the_host_sets_it(monkeypatch):
    monkeypatch.delenv("WIKIPEDIA_CONTACT", raising=False)
    assert _load_from_env()["wikipedia_contact"] == ""
    monkeypatch.setenv("WIKIPEDIA_CONTACT", _FAKE_CONTACT)
    assert _load_from_env()["wikipedia_contact"] == _FAKE_CONTACT


def test_no_email_address_is_hard_coded_in_the_job_or_its_broker_call():
    import inspect

    pattern = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
    sources = {
        "pipelines/wikipedia_descriptions.py": Path(wd.__file__).read_text(),
        "broker_client.write_legislator_wikipedia_description": inspect.getsource(broker_client.write_legislator_wikipedia_description),
        "scripts/wikipedia_descriptions.py": (Path(__file__).parents[1] / "scripts" / "wikipedia_descriptions.py").read_text(),
    }
    for name, text in sources.items():
        assert not pattern.search(text), f"{name} holds something that looks like an email address"


# ── SYNC-305: a cut paragraph is marked adapted ────────────────────────────────────────────────────────────────────────


def _long_summary() -> dict:
    sentence = "Ada Lovelace served in the legislature and wrote many bills. "
    return {"type": "standard", "title": "Ada Lovelace", "extract": sentence * 30,  # about 1,800 characters
            "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Ada_Lovelace"}}}


@pytest.mark.asyncio
async def test_a_paragraph_cut_at_1000_characters_is_sent_adapted_and_an_uncut_one_is_not():
    people = [_person("ocd-person/LONG-1", "Ada Lovelace", wiki="Ada_Lovelace"),
              _person("ocd-person/AAAA-1", "Elizabeth Warren", wiki="Elizabeth_Warren")]
    answers = {**_answers(), "Ada_Lovelace": (200, _long_summary(), None)}
    _, sent, _, _ = await _run(people, wikipedia=_Wikipedia(answers))
    posts = dict(sent.posts)
    assert len(posts["long-1"]["text"]) <= 1000 and posts["long-1"]["adapted"] is True
    assert "adapted" not in posts["aaaa-1"]  # an uncut paragraph posts exactly as before
    people = [_person("ocd-person/LONG-1", "Nobody Atall", wiki="Ada_Lovelace")]  # name missing -> skipped, never adapted
    _, sent, _, _ = await _run(people, wikipedia=_Wikipedia(answers))
    assert "adapted" not in sent.posts[0][1]


# ── SYNC-305: the read-only connectivity check ─────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_the_connectivity_check_makes_one_get_and_reports_status_and_latency():
    wiki = _Wikipedia(default=(200, {"type": "standard"}, None))
    with patch(f"{_P}.broker_client") as broker, patch(f"{_P}.post_alert") as alert:
        result = await wd.check_connectivity(http_client=wiki.client())
    assert result["ok"] is True and result["status"] == 200 and result["error"] is None and result["latency_ms"] >= 0
    assert len(wiki.requests) == 1 and wiki.requests[0].method == "GET"
    assert wiki.requests[0].url.path.endswith("/page/summary/" + wd.CHECK_TITLE)
    assert wiki.requests[0].headers["User-Agent"] == USER_AGENT
    assert broker.mock_calls == [] and alert.mock_calls == []  # nothing is written, nobody is called or alerted


@pytest.mark.asyncio
@pytest.mark.parametrize(("status", "error"), [(403, "HTTP 403"), (429, "HTTP 429"), (500, "HTTP 500")])
async def test_the_connectivity_check_fails_soft_on_a_bad_status_without_retrying(status, error):
    wiki = _Wikipedia(default=(status, {}, {"Retry-After": "1"}))
    result = await wd.check_connectivity(http_client=wiki.client())
    assert result["ok"] is False and result["status"] == status and result["error"] == error
    assert len(wiki.requests) == 1  # no retry, even on a 429


@pytest.mark.asyncio
async def test_the_connectivity_check_fails_soft_when_the_host_cannot_connect():
    def boom(request):
        raise httpx.ConnectError("no route")

    client = httpx.AsyncClient(transport=httpx.MockTransport(boom))
    result = await wd.check_connectivity(http_client=client)
    assert result == {"ok": False, "status": None, "latency_ms": result["latency_ms"], "error": "ConnectError"}


def test_the_trigger_connectivity_check_answers_200_and_never_starts_the_job_even_with_the_host_flag_off():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    answer = {"ok": True, "status": 200, "latency_ms": 12, "error": None}
    with patch("ddp_sync.api.routes.triggers.get_settings", return_value=MagicMock(wikipedia_descriptions_enabled=False)), \
            patch(f"{_P}.check_connectivity", new=AsyncMock(return_value=answer)) as check, \
            patch(f"{_P}.run_wikipedia_descriptions_job", new=AsyncMock()) as job:
        resp = TestClient(app).post("/trigger/wikipedia-descriptions?connectivity_check=true&dry_run=false")
    assert resp.status_code == 200 and resp.json() == answer
    check.assert_awaited_once()
    job.assert_not_awaited()


@pytest.mark.asyncio
async def test_the_connectivity_check_still_answers_when_setup_or_closing_its_own_client_fails():
    with patch(f"{_P}.get_settings", side_effect=RuntimeError("settings broken")):
        result = await wd.check_connectivity()
    assert result["ok"] is False and result["error"] == "RuntimeError" and result["status"] is None

    class _Client:
        def __init__(self, *a, **k):
            pass

        async def get(self, *a, **k):
            return httpx.Response(200, json={})

        async def aclose(self):
            raise RuntimeError("close failed")

    with patch(f"{_P}.httpx.AsyncClient", _Client):
        result = await wd.check_connectivity()
    assert result["ok"] is True and result["status"] == 200  # a failed close does not change a good answer


@pytest.mark.asyncio
@pytest.mark.parametrize("dry_run", [False, True])
async def test_the_summary_counts_paragraphs_that_were_cut(dry_run):
    """SYNC-305: `trimmed` is how many found paragraphs the 1,000-character cut touched (a dry run counts it too)."""
    people = [_person("ocd-person/LONG-1", "Ada Lovelace", wiki="Ada_Lovelace"),
              _person("ocd-person/AAAA-1", "Elizabeth Warren", wiki="Elizabeth_Warren"),
              _person("ocd-person/0000-7", "Nobody Atall", wiki="Ada_Lovelace")]  # long but name missing: skipped, not counted
    answers = {**_answers(), "Ada_Lovelace": (200, _long_summary(), None)}
    summary, _, _, _ = await _run(people, wikipedia=_Wikipedia(answers), dry_run=dry_run)
    assert summary["counts"]["found"] == 2 and summary["trimmed"] == 1


@pytest.mark.asyncio
async def test_the_summary_says_trimmed_zero_when_nothing_was_cut():
    summary, _, _, _ = await _run(_warren_etc())
    assert summary["trimmed"] == 0
