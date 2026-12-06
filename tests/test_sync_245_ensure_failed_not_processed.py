"""SYNC-245: a bill the broker refused to ensure is not "processed", and the one racy 400 is retried briefly (BROKER-718)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines import session_pipeline_runner as runner
from ddp_sync.pipelines.session_pipeline_runner import run_legbot_pipeline
from ddp_sync.services.broker_client import BrokerClientError

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")

_P = "ddp_sync.pipelines.session_pipeline_runner."
_NO_SESSION = BrokerClientError(
    "ddp-broker-py rejected the ensure-bill-exists request (400): "
    "No LegislativeSession found for jurisdiction='ME' session_code='133R1'"
)
_OTHER_400 = BrokerClientError("ddp-broker-py rejected the ensure-bill-exists request (400): bad chamber_classification")
_VERSION = {"version_date": "2026-06-01", "version_note": "c1", "bill_title": "T",
            "chamber_classification": "lower", "jurisdiction_classification": "state"}


def _candidate(n: int) -> dict:
    return {"gov_id": f"HP {n}", "bill_openstates_id": f"a3afb726-0000-0000-0000-00000000000{n}", "session_code": "133R1",
            "live_url_fallback": None}


@pytest.fixture
def sleeps(monkeypatch):
    waited: list[float] = []

    async def fake_sleep(seconds):
        waited.append(seconds)

    monkeypatch.setattr(runner, "_ensure_retry_sleep", fake_sleep)
    return waited


async def _run(ensure, n=1):
    """Run n bills of an artifact run through the real runner; `ensure` stands in for the broker's ensure call."""
    artifact = AsyncMock(return_value={"status": "complete"})
    with patch(_P + "list_current_session_bill_candidates", new=AsyncMock(return_value=[_candidate(i) for i in range(1, n + 1)])), \
         patch(_P + "get_bill_artifacts", new=AsyncMock(return_value=None)), \
         patch(_P + "get_current_version_identity", new=AsyncMock(return_value=_VERSION)), \
         patch(_P + "get_archived_bill_text", new=AsyncMock(return_value="text")), \
         patch(_P + "ensure_bill_exists", new=ensure), \
         patch(_P + "generate_and_store_bill_artifact", new=artifact), \
         patch(_P + "get_bill_organization_positions_status", new=AsyncMock(return_value={"has_rows": False, "row_count": 0})):
        summary = await run_legbot_pipeline("fl", "133R1", ["bill_summary"], True, limit=10,
                                            include_concept_statements=False, retry_failed=False)
    return summary, artifact


@pytest.mark.asyncio
async def test_a_bill_ending_in_ensure_failed_is_not_counted_processed(sleeps):
    ensure = AsyncMock(side_effect=[BrokerClientError("ddp-broker-py unreachable: boom")] * 2 + [{"bill_id": 1, "created": True}])
    summary, artifact = await _run(ensure, n=3)
    assert summary["bills_considered"] == 3
    assert summary["bills_ensure_failed"] == 2
    assert summary["bills_processed"] == 1  # only the bill the broker ensured
    failed = [r for r in summary["results"] if r["error"]]
    assert len(failed) == 2 and all(r["error"].startswith("ensure_failed") and r["dependency_failure"] == "broker" for r in failed)
    assert artifact.await_count == 1  # and nothing was generated for the other two


@pytest.mark.asyncio
async def test_the_no_session_400_is_retried_then_the_bill_goes_on(sleeps):
    ensure = AsyncMock(side_effect=[_NO_SESSION, _NO_SESSION, {"bill_id": 1, "created": True}])
    summary, artifact = await _run(ensure)
    assert ensure.await_count == 3
    assert sleeps == [2.0, 5.0]  # the waits before retry 1 and 2
    assert (summary["bills_processed"], summary["bills_ensure_failed"]) == (1, 0)
    assert summary["results"][0]["error"] is None and artifact.await_count == 1


@pytest.mark.asyncio
async def test_the_retry_is_bounded_and_then_the_bill_fails_visibly(sleeps):
    ensure = AsyncMock(side_effect=_NO_SESSION)
    summary, artifact = await _run(ensure)
    assert ensure.await_count == 1 + len(runner._ENSURE_RETRY_DELAYS) == 4
    assert sleeps == list(runner._ENSURE_RETRY_DELAYS)
    assert (summary["bills_processed"], summary["bills_ensure_failed"]) == (0, 1)
    assert summary["results"][0]["error"].startswith("ensure_failed: ") and "No LegislativeSession found" in summary["results"][0]["error"]
    artifact.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("error", [
    _OTHER_400,
    BrokerClientError("ddp-broker-py rejected the ensure-bill-exists request (500): No LegislativeSession found"),
    BrokerClientError("ddp-broker-py unreachable: connection refused"),
])
async def test_every_other_error_is_not_retried(sleeps, error):
    ensure = AsyncMock(side_effect=error)
    summary, _ = await _run(ensure)
    assert ensure.await_count == 1 and sleeps == []
    assert (summary["bills_processed"], summary["bills_ensure_failed"]) == (0, 1)


@pytest.mark.asyncio
async def test_a_first_try_success_waits_for_nothing(sleeps):
    ensure = AsyncMock(return_value={"bill_id": 1, "created": True})
    summary, _ = await _run(ensure, n=2)
    assert ensure.await_count == 2 and sleeps == []
    assert (summary["bills_processed"], summary["bills_ensure_failed"]) == (2, 0)


@pytest.mark.asyncio
async def test_the_real_broker_client_error_text_matches_the_retry_rule(sleeps, monkeypatch):
    """pm-review: the retry reads the error text, so prove it against the real `ensure_bill_exists` and a real 400 response."""
    import httpx

    from ddp_sync.services import broker_client

    answers = [
        httpx.Response(400, text="No LegislativeSession found for jurisdiction='ME' session_code='133R1'"),
        httpx.Response(200, json={"bill_id": 7, "created": True}),
    ]
    real_client = httpx.AsyncClient
    monkeypatch.setattr(broker_client.httpx, "AsyncClient", lambda **kw: real_client(
        transport=httpx.MockTransport(lambda request: answers.pop(0))))
    out = await runner._ensure_bill_exists_retrying(
        jurisdiction="ME", session_code="133R1", gov_id="HP 3", title="t", chamber_classification="lower",
        jurisdiction_classification="state", bill_openstates_id="x", broker_api_base="http://broker.test", broker_api_token="t")
    assert out == {"bill_id": 7, "created": True} and sleeps == [2.0] and answers == []
