"""SYNC-298: the after-scrape broker signals present their own token (DDP_BROKER_SIGNAL_TOKEN) and never the global
DDP_BROKER_API_TOKEN, which is a placeholder on the EC2 host. Every other broker caller keeps the global token."""

from __future__ import annotations

import dataclasses
import inspect
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from ddp_sync.config import SyncSettings, get_settings
from ddp_sync.pipelines.openstates_scrape import (
    _maybe_signal_broker_bill_events,
    _maybe_signal_broker_scorecard_refresh,
)
from ddp_sync.services import broker_client
from ddp_sync.services.broker_client import BrokerClientError, get_bill_artifacts
from tests import sync157_manifest

BASE = "https://broker.test"
GLOBAL = "global-placeholder"
SIGNAL = "signal-only"
CFG_EVENTS = {"broker_bill_event_signal": {"enabled": True}}
CFG_SCORECARD = {"broker_scorecard_signal": {"enabled": True}}


def _settings(signal: str):
    return SimpleNamespace(
        ddp_broker_api_base=BASE, ddp_broker_api_token=GLOBAL, ddp_broker_signal_token=signal
    )


@pytest.fixture(autouse=True)
def manifest(tmp_path, monkeypatch):
    sync157_manifest.use(tmp_path, monkeypatch, **sync157_manifest.only("enrollment", "broker_bill_event_signal", ["ut"]))


@pytest.fixture(autouse=True)
def fresh_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def redis():
    fake = SimpleNamespace(set=AsyncMock(return_value=True))
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=SimpleNamespace(_client=fake)):
        yield fake


def _mock_post():
    client = AsyncMock()
    client.__aenter__.return_value = client
    client.post = AsyncMock(return_value=httpx.Response(202, json={}))
    return patch.object(broker_client.httpx, "AsyncClient", return_value=client), client


def _use(settings):
    return patch("ddp_sync.config.get_settings", return_value=settings), patch.object(
        broker_client, "get_settings", return_value=settings
    )


# -- the two signals, end to end through the real sender and the real client --------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "maybe,cfg,name",
    [
        (_maybe_signal_broker_bill_events, CFG_EVENTS, "broker_bill_event_signal"),
        (_maybe_signal_broker_scorecard_refresh, CFG_SCORECARD, "broker_scorecard_signal"),
    ],
)
async def test_global_token_set_and_signal_token_unset_sends_nothing(redis, maybe, cfg, name):
    post, client = _mock_post()
    s1, s2 = _use(_settings(""))
    with s1, s2, post, patch("ddp_sync.pipelines.openstates_scrape.logger") as log:
        await maybe("ut", cfg)
    client.post.assert_not_awaited()
    log.warning.assert_called_once_with(f"{name}_not_configured", jurisdiction="ut")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "maybe,cfg,path",
    [
        (_maybe_signal_broker_bill_events, CFG_EVENTS, "/api/openstates-bill-events/check/"),
        (_maybe_signal_broker_scorecard_refresh, CFG_SCORECARD, "/api/scorecards/refresh-after-scrape/"),
    ],
)
async def test_both_signals_present_the_signal_token_and_not_the_global_one(redis, maybe, cfg, path):
    post, client = _mock_post()
    s1, s2 = _use(_settings(SIGNAL))
    with s1, s2, post:
        await maybe("ut", cfg)
    client.post.assert_awaited_once_with(
        f"{BASE}{path}", headers={"Authorization": f"Bearer {SIGNAL}"}, json={"jurisdiction": "ut"}
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("call", [broker_client.request_bill_event_check, broker_client.request_scorecard_refresh])
async def test_the_client_itself_refuses_to_fall_back_to_the_global_token(call):
    """Even called directly (not through _send_broker_signal) the signal client cannot use the global token."""
    post, client = _mock_post()
    with patch.object(broker_client, "get_settings", return_value=_settings("")), post, pytest.raises(
        BrokerClientError, match="DDP_BROKER_SIGNAL_TOKEN"
    ):
        await call("ut")
    client.post.assert_not_awaited()


# -- every other caller is unchanged ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_another_broker_caller_still_uses_the_global_token():
    client = AsyncMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"found": False}
    client.get = AsyncMock(return_value=response)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=client)
    cm.__aexit__ = AsyncMock(return_value=False)
    with patch.object(broker_client, "get_settings", return_value=_settings(SIGNAL)), patch.object(
        broker_client.httpx, "AsyncClient", return_value=cm
    ):
        await get_bill_artifacts(jurisdiction="FL", session_code="2026F", gov_id="SJR 2F")
    assert client.get.await_args.kwargs["headers"]["Authorization"] == f"Bearer {GLOBAL}"


def test_only_the_signal_client_reads_the_signal_token():
    whole = inspect.getsource(broker_client)
    signal_fn = inspect.getsource(broker_client._post_jurisdiction_signal)
    code = lambda text: re.sub(r'""".*?"""', "", text, flags=re.DOTALL)
    assert len(re.findall(r"settings\.ddp_broker_signal_token", code(whole))) == len(
        re.findall(r"settings\.ddp_broker_signal_token", code(signal_fn))
    ) > 0
    assert "ddp_broker_api_token" not in code(signal_fn)


# -- settings: the env name, both load paths ----------------------------------------------------------------------


def test_the_setting_defaults_empty_and_reads_the_env_name(monkeypatch):
    monkeypatch.delenv("DDP_BROKER_SIGNAL_TOKEN", raising=False)
    with patch("ddp_sync.config._load_from_secrets_manager", return_value=None):
        assert get_settings().ddp_broker_signal_token == ""
        get_settings.cache_clear()
        monkeypatch.setenv("DDP_BROKER_SIGNAL_TOKEN", "from-env")
        assert get_settings().ddp_broker_signal_token == "from-env"


def test_the_env_loader_reads_the_env_name(monkeypatch):
    from ddp_sync.config import _load_from_env

    monkeypatch.setenv("DDP_BROKER_SIGNAL_TOKEN", "from-env")
    assert _load_from_env()["ddp_broker_signal_token"] == "from-env"
    monkeypatch.delenv("DDP_BROKER_SIGNAL_TOKEN")
    assert _load_from_env()["ddp_broker_signal_token"] == ""


def test_on_a_secrets_manager_host_the_container_env_wins_over_a_secret_value(monkeypatch):
    monkeypatch.setenv("DDP_BROKER_SIGNAL_TOKEN", "from-env")
    with patch(
        "ddp_sync.config._load_from_secrets_manager",
        return_value={"api_key": "k", "ddp_broker_signal_token": "stale"},
    ):
        assert get_settings().ddp_broker_signal_token == "from-env"


def test_the_signal_token_is_empty_when_neither_the_env_nor_the_secret_has_it(monkeypatch):
    monkeypatch.delenv("DDP_BROKER_SIGNAL_TOKEN", raising=False)
    with patch("ddp_sync.config._load_from_secrets_manager", return_value={"api_key": "k"}):
        assert get_settings().ddp_broker_signal_token == ""


# -- render-env.sh ------------------------------------------------------------------------------------------------

SCRIPT = Path(__file__).parent.parent / "infrastructure" / "render-env.sh"


def _key_map() -> dict[str, str]:
    text = SCRIPT.read_text()
    block = text[text.index("KEY_MAP = {") : text.index("\n}\n", text.index("KEY_MAP = {"))]
    return dict(re.findall(r'^\s+"([a-z0-9_]+)": "([A-Z0-9_]+)",$', block, re.MULTILINE))


def test_render_env_maps_one_new_secret_key_to_the_signal_env_name():
    mapped = [k for k, v in _key_map().items() if v == "DDP_BROKER_SIGNAL_TOKEN"]
    assert mapped == ["signal_token_ec2"]


def test_the_secret_key_is_not_a_settings_field_so_the_mac_never_copies_it():
    """get_settings() copies every secret key that matches a SyncSettings field; the Mac reads the same secret."""
    fields = {f.name for f in dataclasses.fields(SyncSettings)}
    assert "signal_token_ec2" not in fields
    assert "ddp_broker_signal_token" in fields  # and the field itself is what the env name loads into
    assert "DDP_BROKER_SIGNAL_TOKEN" not in _key_map()  # the env name is a value there, never a secret key


def test_nothing_else_in_the_deploy_files_carries_the_signal_name_or_a_value():
    # no compose file in the repo sets it (env_file supplies it); .env.example carries only a commented, empty line
    example = (Path(__file__).parent.parent / ".env.example").read_text()
    lines = [l for l in example.splitlines() if "DDP_BROKER_SIGNAL_TOKEN" in l and not l.startswith("#")]
    assert lines == []
    assert re.search(r"^# DDP_BROKER_SIGNAL_TOKEN=$", example, re.MULTILINE)
