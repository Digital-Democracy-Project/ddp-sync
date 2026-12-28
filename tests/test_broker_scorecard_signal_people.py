"""BROKER-541: after a successful weekly people refresh, ddp-sync tells ddp-broker-py once for each state the refresh
imported (the manifest's `enrollment.people_refresh`), so a roster change reaches that state's scorecards without
waiting for its next scrape. Same switch and sending rules as the after-scrape signal (BROKER-537), its own debounce
name, and it never changes the people refresh's own result.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines.openstates_scrape import run_people_refresh_job
from ddp_sync.services import broker_client
from ddp_sync.services.broker_client import BrokerClientError
from tests import sync157_manifest

ON = {"broker_scorecard_signal": {"enabled": True}}
SETTINGS = SimpleNamespace(ddp_broker_api_base="https://broker.test", ddp_broker_api_token="global-tok", ddp_broker_signal_token="tok")


@pytest.fixture(autouse=True)
def manifest(tmp_path, monkeypatch):
    # three states imported by the weekly refresh, the federal one among them (the manifest spells it "us")
    sync157_manifest.use(tmp_path, monkeypatch, **sync157_manifest.only("enrollment", "people_refresh", ["us", "fl", "ut"]))


class _FakeRedis:
    def __init__(self):
        self.keys: set[str] = set()

    async def set(self, key, value, nx=False, ex=None):
        if nx and key in self.keys:
            return None
        self.keys.add(key)
        return True


@pytest.fixture
def redis():
    fake = _FakeRedis()
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=SimpleNamespace(_client=fake)):
        yield fake


@pytest.fixture
def settings():
    with patch("ddp_sync.config.get_settings", return_value=SETTINGS), patch.object(
        broker_client, "get_settings", return_value=SETTINGS
    ):
        yield SETTINGS


@pytest.fixture
def send():
    with patch("ddp_sync.services.broker_client.request_scorecard_refresh", new=AsyncMock()) as mock:
        yield mock


async def _people_refresh(config, returncode=0, timed_out=False, stdout=b""):
    with patch(
        "ddp_sync.pipelines.openstates_scrape._run_with_group_kill",
        return_value=(returncode, stdout, b"boom" if returncode else b"", timed_out, False),
    ), patch(
        "ddp_sync.pipelines.openstates_scrape.resolve_rds_database_url",
        return_value=("postgresql://rds/openstates", ""),
    ), patch("ddp_sync.pipelines.openstates_scrape._write_flow_status", new=AsyncMock()), patch(
        "ddp_sync.pipelines.openstates_scrape._alert_scrape_failure"
    ):
        return await run_people_refresh_job(config)


def _sent(send):
    return sorted(call.args[0] for call in send.await_args_list)


@pytest.mark.asyncio
async def test_a_successful_refresh_signals_each_state_it_imported_once(settings, redis, send):
    result = await _people_refresh(ON)
    assert result["success"] is True
    assert _sent(send) == ["fl", "us", "ut"]
    assert send.await_count == 3


@pytest.mark.asyncio
@pytest.mark.parametrize("config", [None, {}, {"broker_scorecard_signal": {"enabled": False}}])
async def test_with_the_switch_off_nothing_is_sent(settings, redis, send, config):
    result = await _people_refresh(config)
    assert result["success"] is True
    send.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("returncode,timed_out", [(1, False), (-9, True)])
async def test_a_failed_or_timed_out_refresh_with_no_failed_states_line_sends_nothing(settings, redis, send, returncode, timed_out):
    result = await _people_refresh(ON, returncode=returncode, timed_out=timed_out)
    assert result["success"] is False
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_one_states_failure_does_not_stop_the_others_or_the_job(settings, redis, send):
    async def _send(code):
        if code == "fl":
            raise BrokerClientError("broker down")

    send.side_effect = _send
    result = await _people_refresh(ON)
    assert result == {"success": True, "duration_seconds": result["duration_seconds"]}
    assert _sent(send) == ["fl", "us", "ut"]


@pytest.mark.asyncio
async def test_a_state_whose_code_cannot_be_mapped_does_not_stop_the_others(settings, redis, send):
    real = __import__("ddp_sync.pipelines.openstates_archive", fromlist=["_archive_jurisdiction_code"])._archive_jurisdiction_code

    def _map(code):
        if code == "fl":
            raise ValueError("bad code")
        return real(code)

    with patch("ddp_sync.pipelines.openstates_archive._archive_jurisdiction_code", side_effect=_map):
        result = await _people_refresh(ON)
    assert result["success"] is True
    assert _sent(send) == ["us", "ut"]


@pytest.mark.asyncio
async def test_a_scrape_signal_sent_minutes_before_does_not_swallow_this_one(settings, redis, send):
    """The scrape signal may have read the roster before this import finished: this one has its own debounce name."""
    redis.keys.add("ddp:broker_scorecard_signal:ut")
    await _people_refresh(ON)
    assert "ut" in _sent(send)
    assert {"ddp:broker_scorecard_signal_people:ut", "ddp:broker_scorecard_signal_people:fl",
            "ddp:broker_scorecard_signal_people:us"} <= redis.keys


@pytest.mark.asyncio
async def test_without_a_broker_address_or_token_nothing_is_sent_and_the_job_still_succeeds(redis, send):
    unset = SimpleNamespace(ddp_broker_api_base="", ddp_broker_api_token="global-tok", ddp_broker_signal_token="")
    with patch("ddp_sync.config.get_settings", return_value=unset):
        result = await _people_refresh(ON)
    assert result["success"] is True
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_state_not_enrolled_for_the_people_refresh_is_not_signalled(tmp_path, monkeypatch, settings, redis, send):
    sync157_manifest.use(tmp_path, monkeypatch, **sync157_manifest.only("enrollment", "people_refresh", ["ut"]))
    await _people_refresh(ON)
    assert _sent(send) == ["ut"]


# SYNC-302: exit 1 with the script's `PEOPLE_REFRESH_FAILED_STATES: <codes>` line signals the states that worked.
LINE = b"PEOPLE_REFRESH_FAILED_STATES: "


def _out(codes):
    return b"importing...\n" + LINE + codes + b"\ndone\n"


@pytest.mark.asyncio
async def test_exit_1_with_one_failed_state_signals_the_others_and_never_the_failed_one(settings, redis, send):
    result = await _people_refresh(ON, returncode=1, stdout=_out(b"fl"))
    assert result == {"success": False, "error": "exit_code_1", "duration_seconds": result["duration_seconds"]}
    assert _sent(send) == ["us", "ut"]


@pytest.mark.asyncio
async def test_exit_1_with_two_failed_states_signals_the_remaining_one(settings, redis, send):
    await _people_refresh(ON, returncode=1, stdout=_out(b"fl,us"))
    assert _sent(send) == ["ut"]


@pytest.mark.asyncio
@pytest.mark.parametrize("stdout", [
    b"",
    b"just logs\n",
    LINE + b"\n",  # empty list
    LINE + b"fl, ut\n",  # a space
    LINE + b"fl,,ut\n",  # an empty code
    LINE + b"zz\n",  # not in the manifest list
    LINE + b"fl,zz\n",  # one unknown code spoils the line
    LINE + b"us,fl,ut\n",  # every state failed
    LINE + b"fl\n" + LINE + b"ut\n",  # not exactly one line
    b"x " + LINE + b"fl\n",  # not at the start of a line
])
async def test_exit_1_without_a_usable_line_signals_nothing(settings, redis, send, stdout):
    result = await _people_refresh(ON, returncode=1, stdout=stdout)
    assert result["success"] is False
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_the_failed_states_line_is_ignored_on_exit_0_and_on_a_timeout(settings, redis, send):
    await _people_refresh(ON, returncode=0, stdout=_out(b"fl"))
    assert _sent(send) == ["fl", "us", "ut"]
    send.reset_mock()
    await _people_refresh(ON, returncode=-9, timed_out=True, stdout=_out(b"fl"))
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_exit_1_with_the_switch_off_sends_nothing(settings, redis, send):
    await _people_refresh({"broker_scorecard_signal": {"enabled": False}}, returncode=1, stdout=_out(b"fl"))
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_signal_failure_after_exit_1_does_not_change_the_job_result_status_or_alert(settings, redis, send):
    send.side_effect = BrokerClientError("broker down")
    with patch("ddp_sync.pipelines.openstates_scrape._write_flow_status", new=AsyncMock()) as status, patch(
        "ddp_sync.pipelines.openstates_scrape._alert_scrape_failure"
    ) as alert, patch(
        "ddp_sync.pipelines.openstates_scrape._run_with_group_kill", return_value=(1, _out(b"fl"), b"boom", False, False)
    ), patch(
        "ddp_sync.pipelines.openstates_scrape.resolve_rds_database_url", return_value=("postgresql://rds/openstates", "")
    ):
        result = await run_people_refresh_job(ON)
    assert result == {"success": False, "error": "exit_code_1", "duration_seconds": result["duration_seconds"]}
    assert status.await_args.args[1]["status"] == "failed" and status.await_args.args[1]["error"] == "exit_code_1"
    assert alert.call_args.args[:2] == ("people refresh", "exited 1: boom")
    assert _sent(send) == ["us", "ut"]


@pytest.mark.asyncio
@pytest.mark.parametrize("returncode", [2, 127, 255])
async def test_a_valid_line_with_an_exit_code_other_than_1_signals_nothing(settings, redis, send, returncode):
    result = await _people_refresh(ON, returncode=returncode, stdout=_out(b"fl"))
    assert result == {"success": False, "error": f"exit_code_{returncode}", "duration_seconds": result["duration_seconds"]}
    send.assert_not_awaited()
