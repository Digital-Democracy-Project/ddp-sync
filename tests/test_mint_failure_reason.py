"""SYNC-324: the CAMS failure reason (read from the task-status answer the mint poll already gets) reaches the `mint failed` log line and the
alert, for a failed task, a task still running at the wait limit, and a failed task with no reason. Model-free: a fake CAMS client."""

from __future__ import annotations

import time
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from structlog.testing import capture_logs

from ddp_sync.pipelines import mi_cookie_publish as mcp

MISSING = "mint_incomplete: missing required cookies ['x-bni-fpc', 'x-bni-rncf'] (cookies the page held: ['.AspNetCore.Session', 'ARRAffinity'])"
VALUE = "Zm9vYmFyYmF6cXV4Y29va2llVmFsdWU0NTY3ODkwMTIzNA"  # cookie-value shaped: one long opaque run


@dataclass
class _Settings:
    cams_base_url: str = "http://localhost:8000"
    cams_api_token: str = "test-token"
    cams_artifacts_dir: str = "/nonexistent"


def _cams(bodies):
    """A fake httpx.AsyncClient: POST makes a task, each GET answers the next body (then the last one again)."""
    client = AsyncMock()
    post = MagicMock()
    post.json.return_value = {"task_id": "abc12345-task"}
    client.post = AsyncMock(return_value=post)
    left = list(bodies)

    async def _get(*a, **k):
        resp = MagicMock()
        resp.json.return_value = left.pop(0) if len(left) > 1 else left[0]
        return resp

    client.get = AsyncMock(side_effect=_get)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=client)
    cm.__aexit__ = AsyncMock(return_value=False)
    return patch("ddp_sync.services.scrapebot_client.httpx.AsyncClient", return_value=cm)


async def _run(bodies, clock=None):
    alert = patch.object(mcp, "post_alert", return_value=True)
    mono = patch("ddp_sync.services.scrapebot_client.time", SimpleNamespace(monotonic=iter(clock).__next__, time=time.time)) if clock else patch.object(mcp, "JURISDICTION", "mi")
    with patch("ddp_sync.services.scrapebot_client.get_settings", return_value=_Settings()), _cams(bodies), \
            patch("ddp_sync.services.scrapebot_client.asyncio.sleep", new_callable=AsyncMock), mono, alert as posted, capture_logs() as logs:
        result = await mcp.run_mi_cookie_publish_job({})
    return result, logs, posted


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "p")
    mcp._alerted.clear()


def _mint_lines(logs):
    return [e for e in logs if e["event"].startswith("mi_cookie_publish: mint failed")], [e for e in logs if e["event"] == "mi_cookie_publish: publish failed"]


@pytest.mark.asyncio
async def test_failed_with_detail_reaches_log_line_and_alert():
    result, logs, alert = await _run([{"status": "queued"}, {"status": "failed", "error": MISSING}])
    mint, failed = _mint_lines(logs)
    assert result["reason"] == "mint_failed"
    assert "x-bni-fpc" in mint[0]["detail"] and "missing required cookies" in mint[0]["detail"]
    assert "x-bni-fpc" in failed[0]["detail"]
    assert "x-bni-fpc" in alert.call_args.args[0] and "missing required cookies" in alert.call_args.args[0]


@pytest.mark.asyncio
async def test_still_running_at_the_limit_says_so_plainly():
    result, logs, alert = await _run([{"status": "queued"}, {"status": "running"}], clock=[0.0, 0.0, 0.0, 300.0])
    mint, failed = _mint_lines(logs)
    for text in (mint[0]["detail"], failed[0]["detail"], alert.call_args.args[0]):
        assert "wait limit of 240s" in text and "still running" in text and "may still be running" in text
    assert "did not finish within 240.0s" in result["error"]


@pytest.mark.asyncio
async def test_failed_without_detail_says_no_reason_was_given():
    result, logs, alert = await _run([{"status": "failed"}])
    mint, _failed = _mint_lines(logs)
    assert "ended failed and gave no reason" in mint[0]["detail"]
    assert "gave no reason" in alert.call_args.args[0]
    assert result["reason"] == "mint_failed"


@pytest.mark.asyncio
async def test_a_value_shaped_string_and_a_long_text_are_not_logged_or_alerted():
    long_tail = " padding" * 100
    result, logs, alert = await _run([{"status": "failed", "error": f"mint_incomplete: got cookie x-bni-fpc={VALUE}{long_tail}"}])
    mint, failed = _mint_lines(logs)
    everything = repr(logs) + alert.call_args.args[0] + result["error"]
    assert VALUE not in everything
    assert "x-bni-fpc" in mint[0]["detail"]
    assert len(mint[0]["detail"]) <= 300 and len(failed[0]["detail"]) <= 300


@pytest.mark.asyncio
async def test_an_earlier_message_is_not_reported_as_the_reason_for_a_reasonless_failure():
    result, logs, alert = await _run([{"status": "running", "submission_message": "still browsing page 3"}, {"status": "failed"}])
    mint, failed = _mint_lines(logs)
    assert "still browsing" not in repr(logs) + alert.call_args.args[0] + result["error"]
    assert "gave no reason" in mint[0]["detail"] and "gave no reason" in failed[0]["detail"]


@pytest.mark.asyncio
@pytest.mark.parametrize("secret", ["abcdefghij0123456789ABCD", "Zm9vYmFy~YmF6cXV4~Y29va2llVmFsdWU0NTY3ODkw", "user@" + "a" * 30])
async def test_opaque_values_with_other_separators_are_not_shown(secret):
    result, logs, alert = await _run([{"status": "failed", "error": f"mint_incomplete: x-bni-fpc={secret}; x-bni-rncf:{secret}"}])
    assert secret not in repr(logs) + alert.call_args.args[0] + result["error"]
