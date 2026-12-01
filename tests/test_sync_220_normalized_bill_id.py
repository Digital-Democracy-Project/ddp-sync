"""SYNC-220: the policy_statement step compares the broker's work rows with the requested bill by NORMALIZED id.

The broker stores a bill under "SB119". ddp-sync now ASKS for the normalized id (so a request for "SB 119", the OpenStates identifier as the
12-01 LegBot trial sent it, finds the rows even on a broker that still filters the raw string) and compares the rows it gets back by the
normalized id (so a broker that normalizes, BROKER-675, is not refused either).
"""

from __future__ import annotations

import pytest

from ddp_sync.pipelines import policy_statement_dispatch as psd
from ddp_sync.services.broker_client import BrokerClientError
from tests.test_sync_183_policy_statement import (  # noqa: F401  (run_step is a fixture reused below)
    FakeBroker,
    FakeJev,
    _answer,
    _concepts,
    _draft,
    _policies,
    _work,
    run_step,
)


def test_the_normalization_is_the_brokers_rule():
    assert {psd.normalize_gov_id(x) for x in ("SB 119", "sb-119", "Sb 119", "SB119", " sb 1-19 ")} == {"SB119"}
    assert psd.normalize_gov_id("HB 1") != psd.normalize_gov_id("HB 11")


@pytest.mark.parametrize("requested", ["SB 119", "sb-119", "SB119"])
@pytest.mark.asyncio
async def test_a_spaced_hyphenated_or_lower_case_request_asks_for_and_accepts_the_normalized_id(run_step, requested):
    broker = FakeBroker(_work(["a"], gov_id="SB119"), _policies(1), _concepts())
    result, _ = await run_step(broker, _answer([_draft(n=1)]), FakeJev(), gov_id=requested)
    assert result["skipped_reason"] is None and result["statements"] == 1
    assert len(broker.writes) == 1
    assert broker.work_kwargs["gov_id"] == "SB119"  # the broker stores the normalized id, so that is the id asked for (works on an old broker too)


@pytest.mark.asyncio
async def test_another_bills_rows_are_still_refused_even_when_the_ids_look_alike(run_step):
    for other in ("SB120", "SB 11", "HB119"):
        broker = FakeBroker(_work(["a"], gov_id=other), [], _concepts())
        with pytest.raises(BrokerClientError, match="did not honour gov_id="):
            await run_step(broker, _answer([_draft(n=1)]), FakeJev(), gov_id="SB 119")
        assert broker.writes == []


@pytest.mark.asyncio
async def test_another_sessions_rows_are_still_refused(run_step):
    broker = FakeBroker(_work(["a"], gov_id="SB119", session="2025"), [], _concepts())
    with pytest.raises(BrokerClientError, match="did not honour gov_id="):
        await run_step(broker, _answer([_draft(n=1)]), FakeJev(), gov_id="SB 119")
    assert broker.writes == []
