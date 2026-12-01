"""SYNC-218: the Concept shortlist in the policy_statement step (AGENTS-299's LegBot question `policy_concepts`, BROKER-674's
`concept_ids` read and bill title/topics on the work row).

With `POLICY_STATEMENT_CONCEPT_SHORTLIST` on, Jev scores only the Policies under LegBot's top Concepts and a new Policy's Concept
is picked from the same Concepts; any failure falls back to the whole lists. LegBot, the broker and Jev are stand-ins built to the
merged contracts (ddp-agents `policy_walk.policy_concepts_request`, BROKER-674).
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest

from ddp_sync.config import SyncSettings, _concept_shortlist
from ddp_sync.pipelines import policy_statement_dispatch as psd
from ddp_sync.services.broker_client import BrokerClientError
from ddp_sync.services.legbot_client import LegBotDispatchError
from tests.test_sync_183_policy_statement import (  # noqa: F401  (pipeline is a fixture reused below)
    FakeBroker,
    FakeJev,
    JevError,
    _answer,
    _concepts,
    _draft,
    _work,
    pipeline,
    run_step,
)


def _pol(i, concept_id):
    return {"id": i, "label": f"P{i}", "canonical_statement": "", "definition": "", "exclusions": "", "concept_id": concept_id}


class ShortBroker(FakeBroker):
    """FakeBroker plus the BROKER-674 reads: `concept_ids` narrows the Policies (`ignore_filter` models a broker from before it),
    the topics list, and the bill's title and topics on each work row."""

    def __init__(self, *a, ignore_filter=False, fail_filtered=False, fail_topics=False, **k):
        super().__init__(*a, **k)
        self.ignore_filter, self.fail_filtered, self.fail_topics = ignore_filter, fail_filtered, fail_topics
        self.reads: list = []  # the concept_ids of each Policy read (None = the whole list)
        self.work = [{**w, "bill_title": "An act on pay", "bill_topics": ["Government Operations", "Energy"]} for w in self.work]

    async def list_policies(self, concept_ids=None, **kw):
        self.reads.append(concept_ids)
        if concept_ids is not None and self.fail_filtered:
            raise BrokerClientError("ddp-broker-py unreachable")
        if concept_ids is None or self.ignore_filter:
            return list(self.policies)
        return [p for p in self.policies if p["concept_id"] in concept_ids]

    async def list_topics(self, **kw):
        if self.fail_topics:
            raise BrokerClientError("ddp-broker-py unreachable")
        return [{"id": 1, "name": "Government Operations", "slug": "go"}]


@pytest.fixture
def shortlisted(run_step, monkeypatch):
    """go(broker, jev, answers, drafts, n=3) -> (result, policy_concepts mock). `answers` is a list of replies (or exceptions),
    or a callable (statement, draft, bill, concepts) -> reply."""

    async def go(broker, jev, answers, drafts, *, n=3, **settings):
        if callable(answers):
            async def stand_in(statement, draft, bill, concepts, **kw):
                return answers(statement, draft, bill, concepts)
            ask = AsyncMock(side_effect=stand_in)
        else:
            ask = AsyncMock(side_effect=answers)
        monkeypatch.setattr(psd, "dispatch_policy_concepts", ask)
        monkeypatch.setattr(psd, "list_policy_matching_topics", broker.list_topics)
        monkeypatch.setattr("tests.test_sync_183_policy_statement.SyncSettings",
                            lambda: SyncSettings(policy_statement_concept_shortlist=n, **settings))
        result, _ = await run_step(broker, _answer(drafts), jev)
        return result, ask

    return go


def _reply(*ids):
    return {"answer": {"concepts": list(ids), "skipped": 0, "model_name": "gemma", "prompt_version": "1"}, "backend": "mlx"}


def _tree():
    """Three Concepts (100 to 102) with two Policies each; ids 1-2 under 100, 3-4 under 101, 5-6 under 102."""
    return [_pol(i, 100 + (i - 1) // 2) for i in range(1, 7)]


def _scores(draft, table):
    return {(psd.draft_query(draft), f"P{i}"): s for i, s in table.items()}


# ---- off -----------------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_off_by_default_nothing_is_asked_and_the_whole_list_is_read_as_before(run_step, monkeypatch):
    ask = AsyncMock()
    monkeypatch.setattr(psd, "dispatch_policy_concepts", ask)
    d = _draft(n=1)
    broker = ShortBroker(_work(["a"]), _tree(), _concepts())
    result, _ = await run_step(broker, _answer([d]), FakeJev(_scores(d, {5: 0.9})))
    ask.assert_not_awaited()
    assert broker.reads == [None]
    assert result == {"statements": 1, "matched": 1, "created": 0, "excluded": 0, "skipped_reason": None}  # no shortlist keys
    assert broker.writes[0]["policy_id"] == 5 and broker.writes[0]["scores"]["list_size"] == 6


def test_the_setting_parses_safely():
    assert [_concept_shortlist(x) for x in (None, "", "  ", "0", "3", "8", "20", "-1", "x", "2.5")] == [0, 0, 0, 0, 3, 8, 8, 0, 0, 0]
    assert SyncSettings().policy_statement_concept_shortlist == 0


# ---- on ------------------------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_jev_scores_only_the_policies_under_the_shortlisted_concepts_and_the_whole_list_is_never_read(shortlisted):
    d = _draft(n=1)
    jev = FakeJev(_scores(d, {1: 0.4, 3: 0.95, 5: 0.99}))  # P5 would win a whole-list match, but its Concept is not shortlisted
    broker = ShortBroker(_work(["a"]), _tree(), _concepts())
    result, ask = await shortlisted(broker, jev, [_reply(100, 101)], [d])
    seen = {c for _, cands in jev.calls for c in cands}
    assert seen == {"P1", "P2", "P3", "P4"}
    assert broker.reads == [[100, 101]]  # one filtered read, never the whole list
    assert (result["matched"], result["shortlisted"], result["shortlist_fallback"]) == (1, 1, 0)
    (w,) = broker.writes
    assert (w["resolution"], w["policy_id"], w["scores"]["list_size"]) == ("matched", 3, 4)


@pytest.mark.asyncio
async def test_legbot_is_asked_with_the_draft_the_bills_title_and_topics_and_the_concept_list_with_topic_names_and_no_bill_identity(shortlisted):
    d = _draft(n=1)
    broker = ShortBroker(_work(["Raise base pay 4%."]), _tree(), _concepts())
    _, ask = await shortlisted(broker, FakeJev(), [_reply(100)], [d])
    statement, draft, bill, concepts = ask.await_args.args
    assert statement == "Raise base pay 4%." and draft == d
    assert bill == {"title": "An act on pay", "topics": ["Government Operations", "Energy"]}
    assert [c["id"] for c in concepts] == [100, 101, 102]
    assert concepts[0] == {"id": 100, "topic": "Government Operations", "label": "C0", "definition": "cd0"}
    sent = json.dumps([statement, draft, bill, concepts])
    assert not any(token in sent for token in ('"FL"', "HB 1", "2026", "ocd-bill"))  # no jurisdiction, session or bill number


@pytest.mark.asyncio
async def test_repeated_and_unknown_ids_are_dropped_the_order_kept_and_only_the_first_n_used(shortlisted):
    d = _draft(n=1)
    broker = ShortBroker(_work(["a"]), _tree(), _concepts())
    await shortlisted(broker, FakeJev(), [_reply(102, 102, 999, "101", 101, True, 100)], [d], n=2)
    assert broker.reads == [[102, 101]]  # 999 is not in the list, "101" and True are not ids, the repeat counts once, then cut to 2


@pytest.mark.asyncio
async def test_a_new_policys_concept_is_picked_only_among_the_shortlisted_concepts(shortlisted):
    d = _draft(n=1)
    # No Policy scores near the cutoff, so the draft becomes a new Policy; Jev likes Concept 102 best overall but it is not shortlisted.
    jev = FakeJev({(psd.draft_query(d), "C2: cd2"): 0.9, (psd.draft_query(d), "C1: cd1"): 0.6})
    broker = ShortBroker(_work(["a"]), _tree(), _concepts())
    result, _ = await shortlisted(broker, jev, [_reply(100, 101)], [d])
    (w,) = broker.writes
    assert w["resolution"] == "created" and w["created"]["concept_id"] == 101
    concept_calls = [cands for _, cands in jev.calls if any(c.startswith("C") for c in cands)]
    assert concept_calls == [["C0: cd0", "C1: cd1"]]


@pytest.mark.asyncio
async def test_an_excluded_draft_asks_nothing_and_reads_no_policies(shortlisted):
    d = _draft(n=1, not_a_position=True)
    broker = ShortBroker(_work(["a"]), _tree(), _concepts())
    result, ask = await shortlisted(broker, FakeJev(), [], [d])
    ask.assert_not_awaited()
    assert broker.reads == [] and result["excluded"] == 1 and (result["shortlisted"], result["shortlist_fallback"]) == (0, 0)


@pytest.mark.asyncio
async def test_each_draft_is_shortlisted_on_its_own_and_a_policy_created_for_the_first_is_read_for_the_second(shortlisted):
    d1, d2 = _draft(n=1, label="First"), _draft(n=2, label="Second")
    jev = FakeJev({})
    broker = ShortBroker(_work(["a", "b"]), _tree(), _concepts())
    result, ask = await shortlisted(broker, jev, [_reply(100), _reply(100)], [d1, d2])
    assert ask.await_count == 2 and broker.reads == [[100], [100]]
    assert result["created"] == 2
    # the second draft was compared with the two seeded Policies and the one the first draft created (9001)
    assert (broker.writes[1]["scores"]["list_size"], broker.writes[1]["scores"]["best_policy_id"]) == (3, 9001)
    assert broker.policies[-1]["concept_id"] == 100


# ---- every failure falls back to today's behaviour -----------------------------------------------------------------

FALLBACKS = {
    "legbot_fails": dict(answers=[LegBotDispatchError("task failed")]),
    "no_usable_id": dict(answers=[_reply(999, 998)]),
    "empty_answer": dict(answers=[{"answer": {"concepts": []}}]),
    "not_an_answer": dict(answers=[{"answer": None}]),
    "filtered_read_fails": dict(answers=[_reply(100)], broker=dict(fail_filtered=True)),
    "old_broker_ignores_concept_ids": dict(answers=[_reply(100)], broker=dict(ignore_filter=True)),
    "topics_read_fails": dict(answers=[_reply(100)], broker=dict(fail_topics=True)),
}


@pytest.mark.parametrize("case", sorted(FALLBACKS))
@pytest.mark.asyncio
async def test_any_failure_falls_back_to_the_whole_lists_for_that_draft_and_is_counted(shortlisted, case):
    spec = FALLBACKS[case]
    d = _draft(n=1)
    jev = FakeJev(_scores(d, {5: 0.9}))  # the whole-list answer: P5, under a Concept the shortlist would not have shown
    broker = ShortBroker(_work(["a"]), _tree(), _concepts(), **spec.get("broker", {}))
    result, _ = await shortlisted(broker, jev, spec["answers"], [d])
    (w,) = broker.writes
    assert (w["resolution"], w["policy_id"], w["scores"]["list_size"]) == ("matched", 5, 6)
    assert (result["shortlisted"], result["shortlist_fallback"], result["matched"]) == (0, 1, 1)
    assert broker.reads[-1] is None  # the whole list was read, once


@pytest.mark.asyncio
async def test_a_fallback_draft_uses_the_whole_concept_list_for_a_new_policy(shortlisted):
    d = _draft(n=1)
    jev = FakeJev({(psd.draft_query(d), "C2: cd2"): 0.9})
    broker = ShortBroker(_work(["a"]), _tree(), _concepts(), fail_filtered=True)
    await shortlisted(broker, jev, [_reply(100)], [d])
    assert broker.writes[0]["created"]["concept_id"] == 102


@pytest.mark.asyncio
async def test_an_unusable_answer_for_one_draft_does_not_spoil_the_next(shortlisted):
    d1, d2 = _draft(n=1), _draft(n=2)
    jev = FakeJev(_scores(d1, {5: 0.9}) | _scores(d2, {3: 0.9}))
    broker = ShortBroker(_work(["a", "b"]), _tree(), _concepts())
    result, _ = await shortlisted(broker, jev, [_reply(999), _reply(101)], [d1, d2])
    assert [w["policy_id"] for w in broker.writes] == [5, 3]
    assert (result["shortlisted"], result["shortlist_fallback"]) == (1, 1) and broker.reads == [None, [101]]


@pytest.mark.asyncio
async def test_a_jev_failure_still_fails_the_bill_it_is_not_a_fallback(shortlisted):
    class Failing(FakeJev):
        async def score(self, text, candidates):
            raise JevError("jev is down")

    broker = ShortBroker(_work(["a"]), _tree(), _concepts())
    with pytest.raises(JevError):
        await shortlisted(broker, Failing(), [_reply(100)], [_draft(n=1)])
    assert broker.writes == []


@pytest.mark.asyncio
async def test_the_call_has_a_short_timeout_and_a_legbot_failure_stops_the_questions_for_the_rest_of_that_bill_only(shortlisted):
    d1, d2, d3 = _draft(n=1), _draft(n=2), _draft(n=3)
    broker = ShortBroker(_work(["a", "b", "c"]), _tree(), _concepts())
    result, ask = await shortlisted(broker, FakeJev(), [LegBotDispatchError("timed out")], [d1, d2, d3])
    assert ask.await_count == 1 and ask.await_args.kwargs["timeout_seconds"] == psd.POLICY_CONCEPTS_TIMEOUT_SECONDS < 600
    assert (result["shortlisted"], result["shortlist_fallback"], result["created"]) == (0, 3, 3)  # all three drafts still written
    assert broker.reads[0] is None


@pytest.mark.asyncio
async def test_a_broker_failure_does_not_stop_the_questions(shortlisted):
    d1, d2 = _draft(n=1), _draft(n=2)
    broker = ShortBroker(_work(["a", "b"]), _tree(), _concepts(), fail_filtered=True)
    result, ask = await shortlisted(broker, FakeJev(), [_reply(100), _reply(100)], [d1, d2])
    assert ask.await_count == 2 and result["shortlist_fallback"] == 2


@pytest.mark.asyncio
async def test_the_decision_line_logs_the_policies_scored_and_the_calls_seconds(shortlisted):
    from structlog.testing import capture_logs

    d = _draft(n=1)
    broker = ShortBroker(_work(["a"]), _tree(), _concepts())
    with capture_logs() as logs:
        await shortlisted(broker, FakeJev(), [_reply(100)], [d])
    (line,) = [entry for entry in logs if entry["event"] == "policy_statement_decided"]
    assert line["list_size"] == 2 and line["shortlist_concepts"] == 1 and isinstance(line["shortlist_seconds"], float)


@pytest.mark.asyncio
async def test_an_unexpected_error_is_not_swallowed_by_the_fallback(shortlisted):
    broker = ShortBroker(_work(["a"]), _tree(), _concepts())
    with pytest.raises(RuntimeError, match="a bug"):
        await shortlisted(broker, FakeJev(), [RuntimeError("a bug")], [_draft(n=1)])
    assert broker.writes == []


# ---- the run's counters --------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_the_runs_bill_result_carries_the_shortlist_counts(pipeline):
    run, step = pipeline
    step.return_value = {"statements": 3, "matched": 1, "created": 2, "excluded": 0, "shortlisted": 2, "shortlist_fallback": 1,
                         "skipped_reason": None}
    summary = await run(include_policy_statement=True)
    r = summary["results"][0]
    assert (r["policy_statement_shortlisted"], r["policy_statement_shortlist_fallback"]) == (2, 1)


@pytest.mark.asyncio
async def test_a_run_without_the_shortlist_reports_zero_counts(pipeline):
    run, step = pipeline
    summary = await run(include_policy_statement=True)
    r = summary["results"][0]
    assert (r["policy_statement_shortlisted"], r["policy_statement_shortlist_fallback"]) == (0, 0)


# ---- the two clients -----------------------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dispatch_policy_concepts_sends_the_stated_payload_and_no_bill_identity(monkeypatch):
    from ddp_sync.services import legbot_client

    sent = AsyncMock(return_value={"answer": {"concepts": [1]}, "backend": "mlx"})
    monkeypatch.setattr(legbot_client, "_dispatch_and_await", sent)
    await legbot_client.dispatch_policy_concepts("S", {"label": "l"}, {"title": "T", "topics": ["A"]}, [{"id": 1}])
    assert sent.await_args.args[0] == {"question_type": "policy_concepts", "caller": "ddp_sync", "statement": "S",
                                       "draft": {"label": "l"}, "bill": {"title": "T", "topics": ["A"]}, "concepts": [{"id": 1}]}
    assert sent.await_args.kwargs["question_type"] == "policy_concepts"


@pytest.mark.asyncio
async def test_the_policy_read_sends_concept_ids_only_when_given_and_the_topic_read_returns_the_list(monkeypatch):
    from ddp_sync.services import broker_client

    call = AsyncMock(return_value={"results": [], "next_after": None})
    monkeypatch.setattr(broker_client, "_policy_matching_call", call)
    await broker_client.list_policy_matching_policies(concept_ids=[12, 40])
    assert call.await_args.kwargs["params"] == {"concept_ids": "12,40", "after": 0, "limit": broker_client._POLICY_MATCHING_PAGE_SIZE}
    call.reset_mock()
    await broker_client.list_policy_matching_policies()
    assert "concept_ids" not in call.await_args.kwargs["params"]
    call.return_value = {"count": 1, "results": [{"id": 1, "name": "N", "slug": "n"}]}
    assert await broker_client.list_policy_matching_topics() == [{"id": 1, "name": "N", "slug": "n"}]
    call.return_value = {"results": "x"}
    with pytest.raises(BrokerClientError):
        await broker_client.list_policy_matching_topics()
