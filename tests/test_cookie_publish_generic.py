"""SYNC-225: one cookie publish path for every jurisdiction ScrapeBot can mint (Kansas's first use), plus the one-off trigger.

Cookies here are fakes; a test checks a fake value never reaches a returned error or a log line.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.triggers import router
from ddp_sync.pipelines.mi_cookie_publish import _publish_key, cache_filename, run_cookie_publish_job
from ddp_sync.services.scrapebot_client import ScrapeBotDispatchError

_FAKE_VALUE = "FAKE-COOKIE-VALUE-0123456789"
_KS_MINT = {
    "cookies": [
        {"name": "cf_clearance", "value": _FAKE_VALUE, "expires": 1796000000.5},
        {"name": "__cf_bm", "value": _FAKE_VALUE + "b", "expires": 1795000000},
    ],
    "user_agent": "Mozilla/5.0 fake-ua",
}


def test_key_and_file_name_follow_the_jurisdiction():
    assert cache_filename("ks") == "ks_waf_cookies.json"
    assert _publish_key("dev-probe-ks-1203", "ks") == "dev-probe-ks-1203/ks/_cache/ks_waf_cookies.json"
    assert _publish_key("prod") == "prod/mi/_cache/mi_waf_cookies.json"       # Michigan's key is unchanged


def _capturing_s3():
    """A fake S3 client whose upload_file reads the file while it still exists (the job deletes its temp folder after)."""
    seen = {}
    client = MagicMock()

    def upload_file(path, bucket, key):
        with open(path) as f:
            seen.update(bucket=bucket, key=key, body=json.load(f))

    client.upload_file = upload_file
    return client, seen


@pytest.mark.asyncio
async def test_kansas_publishes_every_cookie_in_the_michigan_shape_under_the_explicit_prefix(monkeypatch):
    monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "prod")          # must NOT be used: the explicit prefix wins
    client, seen = _capturing_s3()
    with patch(
        "ddp_sync.pipelines.mi_cookie_publish.scrapebot_client.dispatch_mint_cookies",
        new_callable=AsyncMock, return_value=_KS_MINT,
    ) as mint, patch("ddp_sync.pipelines.mi_cookie_publish.boto3.client", return_value=client):
        result = await run_cookie_publish_job("ks", prefix="dev-probe-ks-1203")

    mint.assert_awaited_once_with("ks")
    assert result == {"success": True, "key": "dev-probe-ks-1203/ks/_cache/ks_waf_cookies.json"}
    assert seen["key"] == "dev-probe-ks-1203/ks/_cache/ks_waf_cookies.json"
    body = seen["body"]
    assert body["cf_clearance"] == {"value": _FAKE_VALUE, "expires": 1796000000.5}
    assert body["__cf_bm"] == {"value": _FAKE_VALUE + "b", "expires": 1795000000}
    assert body["_meta"]["user_agent"] == "Mozilla/5.0 fake-ua" and body["_meta"]["minted_at"] > 0
    assert set(body) == {"cf_clearance", "__cf_bm", "_meta"}


@pytest.mark.asyncio
async def test_without_an_explicit_prefix_the_hosts_prefix_is_used_and_none_at_all_refuses(monkeypatch):
    client, seen = _capturing_s3()
    monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "dev")
    with patch(
        "ddp_sync.pipelines.mi_cookie_publish.scrapebot_client.dispatch_mint_cookies",
        new_callable=AsyncMock, return_value=_KS_MINT,
    ), patch("ddp_sync.pipelines.mi_cookie_publish.boto3.client", return_value=client):
        assert (await run_cookie_publish_job("ks"))["key"] == "dev/ks/_cache/ks_waf_cookies.json"
    monkeypatch.delenv("SCRAPER_MEMORY_PREFIX")
    with patch(
        "ddp_sync.pipelines.mi_cookie_publish.scrapebot_client.dispatch_mint_cookies", new_callable=AsyncMock
    ) as mint:
        assert await run_cookie_publish_job("ks") == {"success": False, "reason": "missing_scraper_memory_prefix"}
    mint.assert_not_awaited()


@pytest.mark.asyncio
async def test_an_incomplete_mint_uploads_nothing_and_shows_names_not_values(caplog):
    err = ScrapeBotDispatchError("mint_incomplete: missing required cookies ['cf_clearance'] (cookies the page held: ['__cf_bm'])")
    with patch(
        "ddp_sync.pipelines.mi_cookie_publish.scrapebot_client.dispatch_mint_cookies",
        new_callable=AsyncMock, side_effect=err,
    ), patch("ddp_sync.pipelines.mi_cookie_publish.boto3.client") as s3, caplog.at_level("DEBUG"):
        result = await run_cookie_publish_job("ks", prefix="dev-probe-ks-1203")
    s3.assert_not_called()
    assert result["success"] is False and result["reason"] == "mint_failed"
    assert "cf_clearance" in result["error"] and _FAKE_VALUE not in result["error"] and _FAKE_VALUE not in caplog.text


# --- the one-off trigger -----------------------------------------------------------------------------------------------

def _post(path):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "t"
    return TestClient(app).post(path)


def test_the_trigger_starts_a_one_off_publish_with_the_given_prefix():
    run = AsyncMock(return_value={"success": True, "key": "k"})
    with patch("ddp_sync.pipelines.mi_cookie_publish.run_cookie_publish_job", run):
        resp = _post("/trigger/cookie-publish/KS?prefix=dev-probe-ks-1203")
    assert resp.status_code == 202
    assert resp.json() == {"status": "started", "jurisdiction": "ks", "prefix": "dev-probe-ks-1203"}
    run.assert_awaited_once_with("ks", prefix="dev-probe-ks-1203")


@pytest.mark.parametrize("path", [
    "/trigger/cookie-publish/ks",                              # no prefix: there is no default for a one-off
    "/trigger/cookie-publish/ks?prefix=",
    "/trigger/cookie-publish/ks?prefix=a/b",
    "/trigger/cookie-publish/ks?prefix=prod",                  # a production prefix is refused
    "/trigger/cookie-publish/ks?prefix=dev",                   # so is any prefix that is not a probe's
    "/trigger/cookie-publish/ks?prefix=prod-dev-probe-1",      # must START with dev-probe-
    "/trigger/cookie-publish/ks?prefix=dev-probe-",            # and name something after it
    "/trigger/cookie-publish/ks?prefix=dev-probe-ks-1203%0A",  # a trailing newline is not a safe character (`$` would allow it)
    "/trigger/cookie-publish/ks?prefix=..%2Fprod",
    "/trigger/cookie-publish/-ks?prefix=dev-probe-ks-1203",    # SYNC-258: not a two-letter code any more, but it must be a well-formed key
    "/trigger/cookie-publish/ks--x?prefix=dev-probe-ks-1203",
    "/trigger/cookie-publish/k_1?prefix=dev-probe-ks-1203",
    "/trigger/cookie-publish/1k?prefix=dev-probe-ks-1203",
])
def test_the_trigger_refuses_a_missing_or_unsafe_prefix_or_jurisdiction_and_runs_nothing(path):
    run = AsyncMock()
    with patch("ddp_sync.pipelines.mi_cookie_publish.run_cookie_publish_job", run):
        resp = _post(path)
    assert resp.status_code == 422
    run.assert_not_awaited()


def test_the_hosts_own_prefix_is_refused_whatever_it_is(monkeypatch):
    """The rule is not a list of names: whatever SCRAPER_MEMORY_PREFIX this host runs with, a one-off cannot use it."""
    monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "some-real-prefix")
    run = AsyncMock()
    with patch("ddp_sync.pipelines.mi_cookie_publish.run_cookie_publish_job", run):
        resp = _post("/trigger/cookie-publish/ks?prefix=some-real-prefix")
    assert resp.status_code == 422
    run.assert_not_awaited()
