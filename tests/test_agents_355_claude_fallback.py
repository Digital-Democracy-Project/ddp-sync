"""AGENTS-355: a piece whose local (MLX) inference times out is retried ONCE with Claude and stored like any row.

Montana 2027 SB 77 bill_summary stalled 30 minutes twice and left no row. The retry sends LegBot's
`force_backend: "claude"`; every other failure (queue-wait timeout, legacy timeout, connection error, decline) is unchanged.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines.session_pipeline_runner import run_legbot_pipeline
from ddp_sync.services import legbot_client
from ddp_sync.services.legbot_client import (
    LegBotDispatchError,
    LegBotInferenceTimeout,
    dispatch_bill_changelog,
    dispatch_bill_question,
    dispatch_with_claude_fallback,
)
from tests.test_legbot_client import _FakeSettings, _mock_client, _patch_async_client
from tests.test_session_pipeline_runner import (  # noqa: F401 -- autouse fixtures + patch helpers of the runner's own tests
    _CANDIDATE,
    _default_no_archived_text,
    _patch_coverage,
    _patch_version,
    _reset_session_pipeline_semaphore,
    pytestmark,
)

GA = "ddp_sync.pipelines.bill_artifact_generation"
TEXT = "x" * 40_000
GOOD = {"answer": {"text": "Claude's analysis.", "insufficient_information": False}, "backend": "claude"}


# --- the timeout is told apart cleanly ------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_inference_timeout_is_its_own_error_with_the_old_message_and_task_id(tmp_path):
    mock_client = _mock_client(
        statuses=["queued", "running"], task_id="stalled-1",
        mlx_generation_started_at_by_index={0: "2026-12-15T00:00:00+00:00"},
    )
    with patch("ddp_sync.services.legbot_client.get_settings", return_value=_FakeSettings(
        cams_artifacts_dir=str(tmp_path), legbot_dispatch_timeout_seconds=7.0)
    ), _patch_async_client(mock_client), patch(
        "ddp_sync.services.legbot_client.asyncio.sleep", new_callable=AsyncMock
    ), patch("ddp_sync.services.legbot_client.time.monotonic", side_effect=[0.0, 0.0, 1.0, 2.0, 9.0]):
        with pytest.raises(LegBotInferenceTimeout, match=r"inference timeout 7.0s \(generation had started\)") as info:
            await dispatch_bill_question(TEXT, "bill_summary")
    assert info.value.task_id == "stalled-1"
    assert isinstance(info.value, LegBotDispatchError)  # every existing `except LegBotDispatchError` still works


@pytest.mark.asyncio
async def test_queue_wait_timeout_is_not_an_inference_timeout(tmp_path):
    mock_client = _mock_client(statuses=["queued", "running", "running"])
    with patch("ddp_sync.services.legbot_client.get_settings", return_value=_FakeSettings(
        cams_artifacts_dir=str(tmp_path), legbot_queue_wait_timeout_seconds=120.0)
    ), _patch_async_client(mock_client), patch(
        "ddp_sync.services.legbot_client.asyncio.sleep", new_callable=AsyncMock
    ), patch("ddp_sync.services.legbot_client.time.monotonic", side_effect=[0.0, 0.0, 200.0]):
        with pytest.raises(LegBotDispatchError, match="queue-wait timeout") as info:
            await dispatch_bill_question(TEXT, "bill_summary")
    assert not isinstance(info.value, LegBotInferenceTimeout)


@pytest.mark.asyncio
async def test_legacy_no_marker_timeout_is_not_an_inference_timeout(tmp_path):
    mock_client = _mock_client(statuses=["queued", "running"], omit_generation_field=True)
    with patch("ddp_sync.services.legbot_client.get_settings", return_value=_FakeSettings(
        cams_artifacts_dir=str(tmp_path), legbot_dispatch_timeout_seconds=7.0)
    ), _patch_async_client(mock_client), patch(
        "ddp_sync.services.legbot_client.asyncio.sleep", new_callable=AsyncMock
    ), patch("ddp_sync.services.legbot_client.time.monotonic", side_effect=[0.0, 0.0, 9.0]):
        with pytest.raises(LegBotDispatchError, match="legacy dispatch timeout") as info:
            await dispatch_bill_question(TEXT, "bill_summary")
    assert not isinstance(info.value, LegBotInferenceTimeout)


# --- the key reaches CAMS, and a retry is a NEW task ----------------------------------------------------------------

@pytest.mark.asyncio
async def test_force_backend_is_sent_in_the_task_payload_only_when_asked():
    with patch("ddp_sync.services.legbot_client._dispatch_and_await", new=AsyncMock(return_value=GOOD)) as mock:
        await dispatch_bill_question(TEXT, "bill_summary")
        await dispatch_bill_question(TEXT, "bill_summary", force_backend="claude")
        await dispatch_bill_changelog(TEXT, "diff")
        await dispatch_bill_changelog(TEXT, "diff", force_backend="claude")
    payloads = [c.args[0] for c in mock.await_args_list]
    assert ["force_backend" in p for p in payloads] == [False, True, False, True]
    assert payloads[1]["force_backend"] == payloads[3]["force_backend"] == "claude"


def test_retry_request_id_differs_from_the_stalled_one_and_stays_valid():
    rid = legbot_client._fallback_request_id("redo-123")
    assert rid != "redo-123" and len(rid) <= 120
    assert legbot_client._fallback_request_id("a" * 120) not in ("a" * 120, None) and len(
        legbot_client._fallback_request_id("a" * 120)) <= 120
    assert legbot_client._fallback_request_id(None) is None  # no id sent = CAMS cannot collapse the tasks


@pytest.mark.asyncio
async def test_the_retry_posts_a_second_cams_task_not_the_stalled_one(tmp_path):
    """Two real posts to CAMS: the retry carries force_backend and its own request_id (CAMS would answer 200 with the
    stalled task for a repeated id)."""
    posts = []

    async def fake_dispatch(payload, **kw):
        posts.append(payload)
        if len(posts) == 1:
            raise LegBotInferenceTimeout("stalled", task_id="t1")
        return GOOD

    async def call(force_backend, rid, remember):
        return await dispatch_bill_question(TEXT, "bill_summary", force_backend=force_backend, request_id=rid,
                                            on_task_created=remember)

    events: list = []
    with patch("ddp_sync.services.legbot_client._dispatch_and_await", side_effect=fake_dispatch):
        await dispatch_with_claude_fallback(call, events=events, bill="b", artifact_type="bill_summary",
                                            input_chars=len(TEXT), request_id="req-1")
    assert [p.get("request_id") for p in posts] == ["req-1", "req-1.claude-fallback"]
    assert "force_backend" not in posts[0] and posts[1]["force_backend"] == "claude"


# --- the fallback rules (helper) ------------------------------------------------------------------------------------

def _caller(outcomes):
    calls = []

    async def call(force_backend, rid, remember):
        calls.append(force_backend)
        out = outcomes[len(calls) - 1]
        if isinstance(out, Exception):
            raise out
        return out

    return call, calls


@pytest.mark.asyncio
async def test_inference_timeout_retries_exactly_once_with_claude_and_returns_its_answer():
    call, calls = _caller([LegBotInferenceTimeout("s", task_id="t1"), GOOD])
    events: list = []
    assert await dispatch_with_claude_fallback(call, events=events, bill="b", artifact_type="bill_summary",
                                               input_chars=300_000) is GOOD
    assert calls == [None, "claude"]
    [e] = events
    assert e["outcome"] == "succeeded" and e["stalled_task_id"] == "t1" and e["cost_basis"] == "estimated"
    # 300,000 chars / 4 = 75,000 tokens x $2/M + 2,000 out x $10/M = 0.15 + 0.02
    assert e["estimated_cost_usd"] == pytest.approx(0.17)


@pytest.mark.asyncio
@pytest.mark.parametrize("second", [LegBotInferenceTimeout("again", task_id="t2"), LegBotDispatchError("boom"),
                                    RuntimeError("anything")])
async def test_a_second_failure_is_raised_with_no_third_dispatch(second):
    call, calls = _caller([LegBotInferenceTimeout("s", task_id="t1"), second, GOOD])
    events: list = []
    with pytest.raises(type(second)):
        await dispatch_with_claude_fallback(call, events=events, bill="b", artifact_type="bill_summary", input_chars=10)
    assert calls == [None, "claude"]  # never a third
    assert [e["outcome"] for e in events] == ["failed"]


@pytest.mark.asyncio
@pytest.mark.parametrize("err", [LegBotDispatchError("LegBot task t did not finish ... queue-wait timeout"),
                                 ConnectionError("broker down"), LegBotDispatchError("status=failed")])
async def test_other_errors_do_not_fall_back(err):
    call, calls = _caller([err, GOOD])
    events: list = []
    with pytest.raises(type(err)):
        await dispatch_with_claude_fallback(call, events=events, bill="b", artifact_type="bill_summary", input_chars=10)
    assert calls == [None] and events == []


@pytest.mark.asyncio
async def test_a_decline_is_an_answer_not_an_error_so_it_never_falls_back():
    decline = {"answer": {"insufficient_information": True}, "backend": "mlx"}
    call, calls = _caller([decline, GOOD])
    events: list = []
    assert await dispatch_with_claude_fallback(call, events=events, bill="b", artifact_type="bill_summary",
                                               input_chars=10) is decline
    assert calls == [None] and events == []


@pytest.mark.asyncio
async def test_no_events_list_means_no_fallback():
    call, calls = _caller([LegBotInferenceTimeout("s", task_id="t1"), GOOD])
    with pytest.raises(LegBotInferenceTimeout):
        await dispatch_with_claude_fallback(call, events=None, bill="b", artifact_type="x", input_chars=10)
    assert calls == [None]


# --- through the real store path and the run summary ----------------------------------------------------------------

def _run(types, **kw):
    return run_legbot_pipeline("fl", "2026F", types, False, limit=10, include_concept_statements=False,
                               retry_failed=False, bill_candidates=[dict(_CANDIDATE, gov_id="SB 77")], **kw)


def _stores(dispatch, write=None):
    return (
        patch(f"{GA}.get_archived_bill_text", new=AsyncMock(return_value=TEXT)),
        patch(f"{GA}.dispatch_bill_question", new=dispatch),
        patch(f"{GA}.write_bill_artifact", new=write or AsyncMock(return_value={"id": 1, "created": True})),
    )


@pytest.mark.asyncio
async def test_run_stores_the_claude_retry_and_reports_the_fallback():
    dispatch = AsyncMock(side_effect=[LegBotInferenceTimeout("stalled", task_id="t1"), GOOD])
    p1, p2, p3 = _stores(dispatch)
    with _patch_coverage(None), _patch_version(), p1, p2 as d, p3 as write:
        summary = await _run(["bill_summary"])
    assert [c.kwargs.get("force_backend") for c in d.await_args_list] == [None, "claude"]
    write.assert_awaited_once()
    assert write.await_args.kwargs["status"] == "complete" and write.await_args.kwargs["model_name"] == "claude"
    assert summary["results"][0]["artifacts_generated"] == ["bill_summary"]
    assert summary["artifacts_failed"] == 0
    assert (summary["claude_fallbacks_attempted"], summary["claude_fallbacks_succeeded"],
            summary["claude_fallbacks_failed"]) == (1, 1, 0)
    assert summary["claude_fallback_cost_basis"] == "estimated" and summary["claude_fallback_estimated_cost_usd"] > 0


@pytest.mark.asyncio
async def test_run_second_failure_counts_failed_writes_no_row_and_makes_no_third_dispatch():
    dispatch = AsyncMock(side_effect=[LegBotInferenceTimeout("s", task_id="t1"),
                                      LegBotInferenceTimeout("again", task_id="t2"), GOOD])
    p1, p2, p3 = _stores(dispatch)
    with _patch_coverage(None), _patch_version(), p1, p2 as d, p3 as write:
        summary = await _run(["bill_summary"])
    assert d.await_count == 2
    write.assert_not_awaited()  # no row: a failed row would mean "declined, do not retry"
    assert summary["results"][0]["artifacts_failed"] == ["bill_summary"]
    assert summary["artifacts_failed"] == 1 and summary["results"][0]["artifacts_generated"] == []
    assert (summary["claude_fallbacks_attempted"], summary["claude_fallbacks_succeeded"],
            summary["claude_fallbacks_failed"]) == (1, 0, 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("err", [LegBotDispatchError("queue-wait timeout"), ConnectionError("down")])
async def test_run_other_errors_do_not_fall_back_and_summary_has_no_fallback_keys(err):
    dispatch = AsyncMock(side_effect=[err, GOOD])
    p1, p2, p3 = _stores(dispatch)
    with _patch_coverage(None), _patch_version(), p1, p2 as d, p3 as write:
        summary = await _run(["bill_summary"])
    assert d.await_count == 1
    write.assert_not_awaited()
    assert summary["artifacts_failed"] == 1 and not any(k.startswith("claude_fallback") for k in summary)


@pytest.mark.asyncio
async def test_run_decline_writes_its_failed_row_and_never_falls_back():
    decline = {"answer": {"insufficient_information": True}, "backend": "mlx"}
    p1, p2, p3 = _stores(AsyncMock(return_value=decline))
    with _patch_coverage(None), _patch_version(), p1, p2 as d, p3 as write:
        summary = await _run(["bill_summary"])
    assert d.await_count == 1 and write.await_args.kwargs["status"] == "failed"
    assert not any(k.startswith("claude_fallback") for k in summary)


@pytest.mark.asyncio
async def test_dry_run_makes_no_call_and_never_falls_back():
    p1, p2, p3 = _stores(AsyncMock())
    with _patch_coverage(None), _patch_version(), p1, p2 as d, p3:
        summary = await _run(["bill_summary"], dry_run=True)
    d.assert_not_awaited()
    assert not any(k.startswith("claude_fallback") for k in summary)


@pytest.mark.asyncio
async def test_changelog_is_retried_once_with_claude_and_its_recovery_record_follows_the_live_task():
    """bill_changelog goes through the other dispatcher; its Redis record of the stalled task is dropped before the retry."""
    from tests.test_bill_artifact_generation import _FakeLegbotTaskStore

    store = _FakeLegbotTaskStore()
    seen = []

    async def fake(old_bill_source, diff_source, on_task_created=None, force_backend=None, **_):
        seen.append((force_backend, sorted(store._tasks)))
        await on_task_created(f"task-{len(seen)}")
        if len(seen) == 1:
            raise LegBotInferenceTimeout("stalled", task_id="task-1")
        return GOOD

    from ddp_sync.pipelines.bill_artifact_generation import (
        _dispatch_and_write_changelog,
    )

    events: list = []
    with patch(f"{GA}.dispatch_bill_changelog", new=fake), patch(f"{GA}.get_redis_store", return_value=store), patch(
        f"{GA}._write_changelog_answer", new=AsyncMock(return_value={"status": "complete"})
    ):
        result = await _dispatch_and_write_changelog(
            bill_openstates_id="b", jurisdiction="MT", session_code="2027", version_date="d", version_note="n",
            old_bill_source=TEXT, diff_source="diff", old_version_date="o", old_version_note="o",
            broker_api_base=None, broker_api_token=None, fallback_events=events)
    assert result == {"status": "complete"}
    assert [f for f, _ in seen] == [None, "claude"]
    assert seen[1][1] == []  # the stalled task's record was removed before the retry's was written
    assert [e["outcome"] for e in events] == ["succeeded"] and store._tasks == {}


@pytest.mark.asyncio
async def test_changelog_retry_posts_two_payloads_the_second_forced_and_neither_with_a_request_id():
    """bill_changelog has never sent a request_id (so CAMS has nothing to collapse): the retry is a second, separate task."""
    from ddp_sync.pipelines.bill_artifact_generation import _dispatch_and_write_changelog
    from tests.test_bill_artifact_generation import _FakeLegbotTaskStore

    posts = []

    async def fake_dispatch(payload, *, question_type, timeout_seconds, on_task_created=None):
        posts.append(payload)
        await on_task_created(f"task-{len(posts)}")
        if len(posts) == 2:
            raise LegBotInferenceTimeout("again", task_id="task-2")
        raise LegBotInferenceTimeout("stalled", task_id="task-1")

    events: list = []
    with patch("ddp_sync.services.legbot_client._dispatch_and_await", side_effect=fake_dispatch), patch(
        f"{GA}.get_redis_store", return_value=_FakeLegbotTaskStore()
    ):
        with pytest.raises(LegBotInferenceTimeout):
            await _dispatch_and_write_changelog(
                bill_openstates_id="b", jurisdiction="MT", session_code="2027", version_date="d", version_note="n",
                old_bill_source=TEXT, diff_source="diff", old_version_date="o", old_version_note="o",
                broker_api_base=None, broker_api_token=None, fallback_events=events)
    assert len(posts) == 2  # exactly one retry, never a third
    assert "force_backend" not in posts[0] and posts[1]["force_backend"] == "claude"
    assert all("request_id" not in p for p in posts)
    assert [e["outcome"] for e in events] == ["failed"] and events[0]["retry_task_id"] == "task-2"
