"""Unit tests for SYNC-65's archive-completion LegBot hook.

SYNC-50/SYNC-59 built two scrape-completion hooks (removed by this same ticket,
see git history for `_maybe_trigger_legbot_for_scrape` /
`_maybe_trigger_legbot_for_cloud_scrape`). Both fired immediately after a scrape
succeeded, but LegBot's `_resolve_bill_source()` (`bill_artifact_generation.py`)
only ever reads already-archived, already-extracted text (`get_archived_bill_text`,
OPEN-13) -- it has no live-fetch fallback. Archiving runs on its own separate,
per-jurisdiction weekly schedule with no connection to the scrape schedule, so a
scrape-triggered dispatch routinely lost that race and produced a permanent
`status="failed", failure_reason="no_archived_bill_text"` (SYNC-42's
`retry_failed=False` default means nothing ever retries it).

`_maybe_trigger_legbot_for_archive()` removes the race by triggering off archive
completion instead -- the actual producer of the data LegBot depends on. Its shape
directly mirrors the deleted `_maybe_trigger_legbot_for_scrape`: resolve which
session(s) actually had a bill touched (via `resolve_touched_sessions()`'s own
`updated_since` read), then trigger the SYNC-48 pipeline once per resolved session.

Covers:
  * the flag gate -- disabled means zero calls of any kind, not even session
    resolution
  * one resolved session triggers exactly once, with `include_org_research=False`
    (the same Gate 1 item 4 decision the scrape-side hook already made) and the
    configured artifact_types/limit/concept-statements
  * multiple resolved sessions each trigger once
  * zero resolved sessions triggers nothing
  * a session-resolution exception is swallowed, never propagates to the archive
    job
  * a per-session trigger exception doesn't stop the remaining sessions
  * the `_run_archive_with_hook` wrapper: success (both the local run-archive.sh
    branch and the Fargate cloud_archiver.py branch) invokes the hook, failure
    does not
  * a hook-body exception can never propagate out of `_run_archive_with_hook` and
    replace an already-successful archive job's own result -- same pm-review
    round 1 finding `_run_scrape` already had to fix, applied here from the start
"""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.config import SyncSettings
from ddp_sync.pipelines.openstates_archive import (
    _maybe_trigger_legbot_for_archive,
    _run_archive_with_hook,
)

# SYNC-186: the LegBot gate reads the stand-in manifest (tests/conftest.py), not this host's checkout.
pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")


@pytest.fixture(autouse=True)
def _every_session_open(monkeypatch):
    """SYNC-243's session-date filter has its own tests (test_sync_243_legbot_handoff_session_filter.py); here every
    resolved session passes, so this file keeps testing the hand-off mechanics only."""

    async def _all(_jurisdiction, codes):
        return list(codes)

    monkeypatch.setattr("ddp_sync.pipelines.openstates_archive._sessions_worth_handing_to_legbot", _all)


def _enabled_settings(**overrides) -> SyncSettings:
    """Defaults to the Mac-capable path (cams_api_token set) -- most of this file's
    existing coverage predates the Mac/EC2 split and assumes in-process dispatch.
    See _enabled_ec2_settings() for the non-Mac-capable (WireGuard-hop) path."""
    defaults = dict(
        legbot_scrape_completion_trigger_enabled=True,
        legbot_scrape_completion_trigger_artifact_types=["bill_summary", "bill_changelog"],
        legbot_scrape_completion_trigger_limit=10000,
        legbot_scrape_completion_trigger_include_concept_statements=True,
        legbot_scrape_completion_trigger_resolution_max_bills=500,
        cams_api_token="fake-mac-cams-token",
    )
    defaults.update(overrides)
    return SyncSettings(**defaults)


def _enabled_ec2_settings(**overrides) -> SyncSettings:
    """SYNC-65 (real conflict found by the prod agent, 2026-09-13): the EC2-broker
    instance's own shape -- no cams_api_token, but rds_openstates_api_base and the
    Mac WireGuard target both configured."""
    defaults = dict(
        cams_api_token="",
        rds_openstates_api_base="http://10.0.0.9:8002",
        rds_openstates_api_key="fake-rds-api-key",
        mac_ddp_sync_base_url="http://10.0.0.8:8001",
        mac_ddp_sync_api_key="fake-mac-ddp-sync-key",
    )
    defaults.update(overrides)
    return _enabled_settings(**defaults)


# ── _maybe_trigger_legbot_for_archive: the flag gate ────────────────────────────────────


@pytest.mark.asyncio
async def test_disabled_flag_skips_session_resolution_entirely(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_settings(legbot_scrape_completion_trigger_enabled=False),
    )
    with patch(
        "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
        new=AsyncMock(),
    ) as mock_resolve:
        await _maybe_trigger_legbot_for_archive("va", datetime.now(timezone.utc))

    mock_resolve.assert_not_awaited()


# ── _maybe_trigger_legbot_for_archive: real resolution → dispatch ──────────────────────


@pytest.mark.asyncio
async def test_one_resolved_session_triggers_once_with_org_research_disabled(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_settings(),
    )
    with (
        patch(
            "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
            new=AsyncMock(return_value=["2026"]),
        ),
        patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
            new=AsyncMock(return_value={"success": True}),
        ) as mock_trigger,
    ):
        await _maybe_trigger_legbot_for_archive("va", datetime.now(timezone.utc))

    mock_trigger.assert_awaited_once_with(
        "VA",
        "2026",
        ["bill_summary", "bill_changelog"],
        False,
        10000,
        include_concept_statements=True,
    )


@pytest.mark.asyncio
async def test_no_trigger_limit_setting_means_no_limit_in_process(monkeypatch):
    """SYNC-103: with the setting unset (None), the Mac's in-process trigger gets None, not a cap."""
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_settings(legbot_scrape_completion_trigger_limit=None),
    )
    with (
        patch(
            "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
            new=AsyncMock(return_value=["194th"]),
        ),
        patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
            new=AsyncMock(return_value={"success": True}),
        ) as mock_trigger,
    ):
        await _maybe_trigger_legbot_for_archive("ma", datetime.now(timezone.utc))

    mock_trigger.assert_awaited_once_with(
        "MA", "194th", ["bill_summary", "bill_changelog"], False, None,
        include_concept_statements=True,
    )


@pytest.mark.asyncio
async def test_wireguard_helper_sends_a_null_limit_when_none_is_configured():
    """SYNC-103: the EC2 relay sends JSON null (not a number, not a missing key) so the Mac's
    endpoint, which requires the key, reads it as 'no limit'."""
    mock_resp = AsyncMock()
    mock_resp.raise_for_status = lambda: None
    mock_resp.json = lambda: {"success": True}
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    from ddp_sync.pipelines.openstates_archive import _trigger_legbot_session_via_mac_wireguard

    with patch("httpx.AsyncClient", return_value=mock_client):
        await _trigger_legbot_session_via_mac_wireguard(
            "US", "119", _enabled_ec2_settings(legbot_scrape_completion_trigger_limit=None)
        )

    body = mock_client.post.await_args.kwargs["json"]
    assert "limit" in body and body["limit"] is None


@pytest.mark.asyncio
async def test_resolution_uses_document_updated_since_not_updated_since(monkeypatch):
    """The actual bug pm-review caught in this ticket's first version:
    archive_bill_versions() (openstates-core) never touches Bill.updated_at,
    only the BillVersionDocument row's own updated_at -- so reusing the
    scrape hook's default `since_param="updated_since"` here would have
    silently resolved zero sessions on every real archive run. Regression
    guard for that specific mistake, not just "resolve_touched_sessions gets
    called" (which every other test in this file already covers)."""
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_settings(),
    )
    with patch(
        "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
        new=AsyncMock(return_value=[]),
    ) as mock_resolve:
        await _maybe_trigger_legbot_for_archive("va", datetime.now(timezone.utc))

    assert mock_resolve.await_args.kwargs["since_param"] == "document_updated_since"


@pytest.mark.asyncio
async def test_multiple_resolved_sessions_each_trigger_once(monkeypatch):
    """The VA/UT-shaped case: two simultaneously active sessions in one
    jurisdiction must both get triggered, not just one."""
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_settings(),
    )
    with (
        patch(
            "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
            new=AsyncMock(return_value=["2026", "2026S1"]),
        ),
        patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
            new=AsyncMock(return_value={"success": True}),
        ) as mock_trigger,
    ):
        await _maybe_trigger_legbot_for_archive("va", datetime.now(timezone.utc))

    assert mock_trigger.await_count == 2
    triggered_sessions = {call.args[1] for call in mock_trigger.await_args_list}
    assert triggered_sessions == {"2026", "2026S1"}


@pytest.mark.asyncio
async def test_zero_resolved_sessions_triggers_nothing(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_settings(),
    )
    with (
        patch(
            "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
            new=AsyncMock(return_value=[]),
        ),
        patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
            new=AsyncMock(),
        ) as mock_trigger,
    ):
        await _maybe_trigger_legbot_for_archive("mi", datetime.now(timezone.utc))

    mock_trigger.assert_not_awaited()


@pytest.mark.asyncio
async def test_resolution_failure_logs_error_not_info_and_triggers_nothing(monkeypatch):
    """SYNC-66: resolve_touched_sessions returning None means resolution itself
    failed (e.g. api-v3 stayed unreachable across every retry) -- this must be
    logged as a real failure (ERROR), not folded into the same INFO-level
    "nothing touched" path a genuine empty result gets. Root cause of the
    production incident this ticket was filed from: both cases used to look
    identical in the logs."""
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_settings(),
    )
    with (
        patch(
            "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
            new=AsyncMock(return_value=None),
        ),
        patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
            new=AsyncMock(),
        ) as mock_trigger,
        patch("ddp_sync.pipelines.openstates_archive.logger") as mock_logger,
    ):
        await _maybe_trigger_legbot_for_archive("us", datetime.now(timezone.utc))

    mock_trigger.assert_not_awaited()
    mock_logger.error.assert_called_once()
    assert mock_logger.error.call_args.args[0] == (
        "archiver_triggered_legbot_session_resolution_failed"
    )
    mock_logger.info.assert_not_called()


# ── _maybe_trigger_legbot_for_archive: failures never propagate ────────────────────────


@pytest.mark.asyncio
async def test_session_resolution_exception_is_swallowed(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_settings(),
    )
    with (
        patch(
            "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
            new=AsyncMock(side_effect=RuntimeError("boom")),
        ),
        patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
            new=AsyncMock(),
        ) as mock_trigger,
    ):
        await _maybe_trigger_legbot_for_archive("mi", datetime.now(timezone.utc))  # must not raise

    mock_trigger.assert_not_awaited()


@pytest.mark.asyncio
async def test_one_session_trigger_exception_does_not_stop_the_next(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_settings(),
    )
    with (
        patch(
            "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
            new=AsyncMock(return_value=["2026", "2026S1"]),
        ),
        patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
            new=AsyncMock(side_effect=[RuntimeError("boom"), {"success": True}]),
        ) as mock_trigger,
    ):
        await _maybe_trigger_legbot_for_archive("va", datetime.now(timezone.utc))  # must not raise

    assert mock_trigger.await_count == 2


# ── _maybe_trigger_legbot_for_archive: EC2 (not Mac-capable) routes over WireGuard ──────
#
# SYNC-65 (real conflict found by the prod agent, 2026-09-13): this ticket's first version
# assumed archiving only ever runs on the Mac's own ddp-sync instance. OPENSTATES_ARCHIVE_
# ENABLED is now also true on the EC2-broker instance (OPEN-192), which has no local CAMS
# server at all -- confirmed directly (CAMS_BASE_URL unset there). These tests cover the
# fix: when cams_api_token isn't configured, resolve sessions via rds_openstates_api_base
# instead of the Mac's local api-v3, and dispatch each session over WireGuard instead of
# calling trigger_scraper_session_pipeline in-process.


@pytest.mark.asyncio
async def test_ec2_resolves_sessions_via_rds_api_base_not_local(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_ec2_settings(),
    )
    with (
        patch(
            "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
            new=AsyncMock(return_value=["2026"]),
        ) as mock_resolve,
        patch(
            "ddp_sync.pipelines.openstates_archive._trigger_legbot_session_via_mac_wireguard",
            new=AsyncMock(),
        ),
    ):
        await _maybe_trigger_legbot_for_archive("us", datetime.now(timezone.utc))

    assert mock_resolve.await_args.kwargs["api_base"] == "http://10.0.0.9:8002"
    assert mock_resolve.await_args.kwargs["api_key"] == "fake-rds-api-key"
    assert mock_resolve.await_args.kwargs["since_param"] == "document_updated_since"


@pytest.mark.asyncio
async def test_ec2_dispatches_over_wireguard_not_in_process(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_ec2_settings(),
    )
    with (
        patch(
            "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
            new=AsyncMock(return_value=["2026", "2026S1"]),
        ),
        patch(
            "ddp_sync.pipelines.openstates_archive._trigger_legbot_session_via_mac_wireguard",
            new=AsyncMock(),
        ) as mock_wireguard,
        patch(
            "ddp_sync.pipelines.scraper_triggered_legbot.trigger_scraper_session_pipeline",
            new=AsyncMock(),
        ) as mock_in_process,
    ):
        await _maybe_trigger_legbot_for_archive("us", datetime.now(timezone.utc))

    assert mock_wireguard.await_count == 2
    triggered = {call.args[1] for call in mock_wireguard.await_args_list}
    assert triggered == {"2026", "2026S1"}
    mock_in_process.assert_not_awaited()


@pytest.mark.asyncio
async def test_ec2_skips_entirely_when_rds_api_base_unconfigured(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive.get_settings",
        lambda: _enabled_ec2_settings(rds_openstates_api_base=""),
    )
    with patch(
        "ddp_sync.services.local_openstates_client.resolve_touched_sessions",
        new=AsyncMock(),
    ) as mock_resolve:
        await _maybe_trigger_legbot_for_archive("us", datetime.now(timezone.utc))

    mock_resolve.assert_not_awaited()


@pytest.mark.asyncio
async def test_wireguard_helper_posts_to_the_mac_and_logs_success(monkeypatch):
    mock_resp = AsyncMock()
    mock_resp.raise_for_status = lambda: None
    mock_resp.json = lambda: {"success": True, "run_id": "abc123"}
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    from ddp_sync.pipelines.openstates_archive import _trigger_legbot_session_via_mac_wireguard

    with patch("httpx.AsyncClient", return_value=mock_client):
        await _trigger_legbot_session_via_mac_wireguard(
            "US", "2026", _enabled_ec2_settings()
        )

    call = mock_client.post.await_args
    assert call.args[0] == "http://10.0.0.8:8001/ddp-sync/v1/trigger/bill-artifact-generation"
    assert call.kwargs["headers"]["Authorization"] == "Bearer fake-mac-ddp-sync-key"
    assert call.kwargs["headers"]["X-DDP-Automated-Trigger"] == "true"
    assert call.kwargs["json"] == {
        "jurisdiction_iso2": "US",
        "session_code": "2026",
        "artifact_types": ["bill_summary", "bill_changelog"],
        "include_org_research": False,
        "include_concept_statements": True,
        "limit": 10000,
        "retry_failed": False,
        "dry_run": False,
        "background": True,  # SYNC-162: answered at once, followed by checking back
    }


@pytest.mark.asyncio
async def test_wireguard_helper_no_mac_target_configured_makes_no_call():
    with patch("httpx.AsyncClient") as mock_client_cls:
        from ddp_sync.pipelines.openstates_archive import (
            _trigger_legbot_session_via_mac_wireguard,
        )

        await _trigger_legbot_session_via_mac_wireguard(
            "US", "2026", _enabled_ec2_settings(mac_ddp_sync_base_url="")
        )

    mock_client_cls.assert_not_called()


@pytest.mark.asyncio
async def test_wireguard_helper_no_mac_api_key_configured_makes_no_call():
    """pm-review: a base URL with no key is a distinct, real misconfiguration --
    catch it before ever sending a request guaranteed to come back 401."""
    with patch("httpx.AsyncClient") as mock_client_cls:
        from ddp_sync.pipelines.openstates_archive import (
            _trigger_legbot_session_via_mac_wireguard,
        )

        await _trigger_legbot_session_via_mac_wireguard(
            "US", "2026", _enabled_ec2_settings(mac_ddp_sync_api_key="")
        )

    mock_client_cls.assert_not_called()


@pytest.mark.asyncio
async def test_wireguard_helper_non_dict_json_response_never_raises(monkeypatch):
    """pm-review round 1 found this real bug: the first version's `result.get(
    "success")` sat outside the try block, so a 2xx response whose body wasn't a
    JSON object (null, a list, a bare string) would raise AttributeError past this
    function's own documented never-raise contract."""
    mock_resp = AsyncMock()
    mock_resp.raise_for_status = lambda: None
    mock_resp.json = lambda: ["not", "a", "dict"]
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    from ddp_sync.pipelines.openstates_archive import _trigger_legbot_session_via_mac_wireguard

    with patch("httpx.AsyncClient", return_value=mock_client):
        await _trigger_legbot_session_via_mac_wireguard(
            "US", "2026", _enabled_ec2_settings()
        )  # must not raise


@pytest.mark.asyncio
async def test_wireguard_helper_request_failure_is_swallowed():
    with patch("httpx.AsyncClient", side_effect=RuntimeError("network blew up")):
        from ddp_sync.pipelines.openstates_archive import (
            _trigger_legbot_session_via_mac_wireguard,
        )

        await _trigger_legbot_session_via_mac_wireguard(
            "US", "2026", _enabled_ec2_settings()
        )  # must not raise


# ── SYNC-162: the Mac answers at once; EC2 checks back until the run ends ─────────────


def _mac(post_result, get_results):
    """A fake Mac: the POST answers `post_result` ((status, body) or an exception); each GET answers the next of
    `get_results` ((status, body) or an exception), repeating the last."""
    import httpx

    def answer(item, method):
        if isinstance(item, Exception):
            raise item
        status, body = item
        return httpx.Response(status, json=body, request=httpx.Request(method, "http://10.0.0.8:8001/x"))

    gets = list(get_results)
    client = AsyncMock()
    client.post = AsyncMock(side_effect=lambda *a, **k: answer(post_result, "POST"))

    async def get(*a, **k):
        item = gets.pop(0) if len(gets) > 1 else gets[0]
        return answer(item, "GET")
    client.get = AsyncMock(side_effect=get)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    return client


async def _trigger(client):
    from ddp_sync.pipelines import openstates_archive as oa

    sleep = AsyncMock()
    alert = patch.object(oa, "post_alert")
    with patch("httpx.AsyncClient", return_value=client), patch.object(oa.asyncio, "sleep", new=sleep), \
            alert as mock_alert, patch.object(oa, "logger") as log:
        await oa._trigger_legbot_session_via_mac_wireguard("MA", "194th", _enabled_ec2_settings())
    return sleep, mock_alert, log


def _events(log, level):
    return [c.args[0] for c in getattr(log, level).call_args_list]


@pytest.mark.asyncio
async def test_a_run_longer_than_the_old_hour_ends_as_success_with_no_failure_line_and_no_alert():
    running = (200, {"status": "running", "run_id": "legbot-session-1"})
    done = (200, {"status": "completed", "run_id": "legbot-session-1", "error": None,
                  "result": {"bills_considered": 11932, "bills_processed": 11932}})
    client = _mac((202, {"status": "accepted", "run_id": "legbot-session-1"}), [running] * 88 + [done])  # 88 min
    sleep, alert, log = await _trigger(client)
    assert sum(c.args[0] for c in sleep.await_args_list) > 3600
    assert client.get.await_args.args[0].endswith("/trigger/bill-artifact-generation/legbot-session-1")
    assert "archiver_triggered_legbot_wireguard_result" in _events(log, "info")
    assert "archiver_triggered_legbot_wireguard_trigger_failed" not in _events(log, "error")
    alert.assert_not_called()


@pytest.mark.asyncio
async def test_an_unreachable_mac_alerts_once_with_a_readable_error():
    import httpx

    client = _mac(httpx.ConnectTimeout(""), [(200, {})])
    _sleep, alert, log = await _trigger(client)
    assert alert.call_count == 1
    failed = [c for c in log.error.call_args_list if c.args[0] == "archiver_triggered_legbot_wireguard_trigger_failed"]
    assert len(failed) == 1 and failed[0].kwargs["error"] == "ConnectTimeout (tried 3 times)"   # never an empty error= again
    client.get.assert_not_awaited()


class _FlakyMac:
    """SYNC-292: a Mac whose ddp-sync is restarting: the POST is refused `refusals` times, then answers like `_mac`."""

    def __init__(self, refusals, exc=None):
        import httpx

        self.refusals = refusals
        self.exc = exc or httpx.ConnectError("All connection attempts failed")
        self.client = _mac((202, {"run_id": "r"}), [(200, {"status": "completed", "result": {}})])
        ok = self.client.post.side_effect

        async def post(*a, **k):
            if self.refusals:
                self.refusals -= 1
                raise self.exc
            return ok(*a, **k)
        self.client.post = AsyncMock(side_effect=post)


@pytest.mark.asyncio
async def test_a_refused_connection_is_tried_again_and_a_restarting_mac_loses_nothing():
    mac = _FlakyMac(refusals=2)
    sleep, alert, log = await _trigger(mac.client)
    assert mac.client.post.await_count == 3
    assert [c.args[0] for c in sleep.await_args_list][:2] == [30, 90]   # the real waits, faked: nothing slept for real
    assert "archiver_triggered_legbot_wireguard_result" in _events(log, "info")
    alert.assert_not_called()


@pytest.mark.asyncio
async def test_a_mac_that_stays_unreachable_is_tried_three_times_then_alerts_once_saying_so():
    import httpx

    mac = _FlakyMac(refusals=99, exc=httpx.ConnectTimeout(""))
    _sleep, alert, _log = await _trigger(mac.client)
    assert mac.client.post.await_count == 3
    assert alert.call_count == 1 and "tried 3 times" in alert.call_args.args[0]


@pytest.mark.asyncio
async def test_one_connect_attempt_is_bounded_while_the_run_may_still_take_an_hour_to_answer():
    import httpx

    mac = _FlakyMac(refusals=0)
    from ddp_sync.pipelines import openstates_archive as oa

    with patch("httpx.AsyncClient", return_value=mac.client) as ctor, patch.object(oa.asyncio, "sleep", new=AsyncMock()), \
            patch.object(oa, "post_alert"):
        await oa._trigger_legbot_session_via_mac_wireguard("MA", "194th", _enabled_ec2_settings())
    timeout = ctor.call_args.kwargs["timeout"]
    assert isinstance(timeout, httpx.Timeout)
    assert timeout.connect <= 15 and timeout.read == 3600.0


@pytest.mark.asyncio
async def test_a_failure_that_is_not_a_connection_error_is_not_retried():
    import httpx

    mac = _FlakyMac(refusals=99, exc=httpx.ReadTimeout("slow"))
    _sleep, alert, _log = await _trigger(mac.client)
    assert mac.client.post.await_count == 1
    assert alert.call_count == 1 and "tried" not in alert.call_args.args[0]


@pytest.mark.asyncio
async def test_a_mac_that_stops_answering_during_the_run_alerts_once():
    import httpx

    from ddp_sync.pipelines import openstates_archive as oa

    client = _mac((202, {"run_id": "r"}), [httpx.ConnectError("no route to host")])
    _sleep, alert, _log = await _trigger(client)
    assert client.get.await_count == oa._MAC_RUN_POLL_FAILURES_ALLOWED
    assert alert.call_count == 1


@pytest.mark.asyncio
async def test_a_few_failed_checks_do_not_give_up_on_the_run():
    import httpx

    done = (200, {"status": "completed", "result": {}})
    client = _mac((202, {"run_id": "r"}), [httpx.ConnectError("blip"), (503, {}), done])
    _sleep, alert, log = await _trigger(client)
    alert.assert_not_called()
    assert "archiver_triggered_legbot_wireguard_result" in _events(log, "info")


@pytest.mark.asyncio
@pytest.mark.parametrize("record", [
    {"status": "failed", "error": "pipeline_error"},
    {"status": "failed", "error": "redis_unavailable"},
    {"status": "lost", "error": "no heartbeat: ddp-sync restarted during the run"},
])
async def test_a_run_that_failed_or_was_lost_alerts_once(record):
    client = _mac((202, {"run_id": "r"}), [(200, {"status": "running"}), (200, record)])
    _sleep, alert, _log = await _trigger(client)
    assert alert.call_count == 1
    assert client.get.await_count == 2      # a final record ends the wait at once


@pytest.mark.asyncio
@pytest.mark.parametrize("error", ["already_running", "trigger_disabled"])
async def test_another_run_going_or_a_paused_trigger_is_a_warning_not_an_alert(error):
    client = _mac((202, {"run_id": "r"}), [(200, {"status": "failed", "error": error})])
    _sleep, alert, log = await _trigger(client)
    alert.assert_not_called()
    assert "archiver_triggered_legbot_wireguard_result" in _events(log, "warning")


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["running", "waiting"])
async def test_a_run_still_going_after_the_longest_wait_is_a_quiet_info_line_not_an_alert(state):
    """SYNC-270: a run longer than the 6 h wait is alive on the Mac and writes its own artifacts: no alert, no error line."""
    from ddp_sync.pipelines import openstates_archive as oa

    client = _mac((202, {"run_id": "r"}), [(200, {"status": state})])
    _sleep, alert, log = await _trigger(client)
    assert client.get.await_count == int(oa._MAC_RUN_MAX_WAIT_SECONDS / oa._MAC_RUN_POLL_SECONDS)
    alert.assert_not_called()
    assert "archiver_triggered_legbot_wireguard_trigger_failed" not in _events(log, "error")
    assert log.error.call_count == 0
    ended = [c for c in log.info.call_args_list if c.args[0] == "archiver_triggered_legbot_wait_ended_run_still_going"]
    assert len(ended) == 1
    assert ended[0].kwargs["run_id"] == "r" and ended[0].kwargs["state"] == state
    assert ended[0].kwargs["session_code"] == "194th" and ended[0].kwargs["hours_waited"] == 6


@pytest.mark.asyncio
async def test_a_wait_that_ends_on_a_failed_last_check_still_alerts():
    """Alive earlier, but the last check got no answer: not known to be alive, so it is still a failure."""
    import httpx

    from ddp_sync.pipelines import openstates_archive as oa

    n = int(oa._MAC_RUN_MAX_WAIT_SECONDS / oa._MAC_RUN_POLL_SECONDS)
    replies = [(200, {"status": "running"})] * (n - 1) + [httpx.ConnectError("gone")]
    client = _mac((202, {"run_id": "r"}), replies)
    _sleep, alert, log = await _trigger(client)
    assert alert.call_count == 1
    assert "archiver_triggered_legbot_wait_ended_run_still_going" not in _events(log, "info")


@pytest.mark.asyncio
async def test_a_wait_that_ends_on_an_unknown_state_still_alerts():
    client = _mac((202, {"run_id": "r"}), [(200, {"status": "queued"})])
    _sleep, alert, _log = await _trigger(client)
    assert alert.call_count == 1


@pytest.mark.asyncio
async def test_an_older_mac_that_answers_at_the_end_still_works():
    client = _mac((200, {"success": True, "run_id": "abc", "bills_processed": 5}), [(200, {})])
    _sleep, alert, log = await _trigger(client)
    client.get.assert_not_awaited()
    alert.assert_not_called()
    assert "archiver_triggered_legbot_wireguard_result" in _events(log, "info")


@pytest.mark.asyncio
async def test_search_refresh_and_embedding_run_after_a_failed_or_slow_legbot_step(monkeypatch):
    """SYNC-162 item 2: the hooks after LegBot run whether it finished, timed out or failed."""
    from ddp_sync.pipelines import openstates_archive as oa

    monkeypatch.setattr(oa, "_run_archive", AsyncMock(return_value={"success": True}))
    legbot = AsyncMock(side_effect=RuntimeError("LegBot step blew up"))
    refresh, embed = AsyncMock(), AsyncMock()
    with patch.object(oa, "_maybe_trigger_legbot_for_archive", new=legbot), \
            patch.object(oa, "_maybe_refresh_bill_search", new=refresh), \
            patch.object(oa, "_maybe_embed_knowledge_base", new=embed):
        result = await oa._run_archive_with_hook("ma", openstates_root="/tmp/x", config={})
    assert result["success"] is True
    refresh.assert_awaited_once()
    embed.assert_awaited_once()


# ── _run_archive_with_hook: local + Fargate branches, both wired to the hook ───────────


@pytest.mark.asyncio
async def test_local_archive_success_invokes_the_hook(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive._run_archive",
        AsyncMock(return_value={"success": True, "jurisdiction": "mi", "duration_seconds": 1.0}),
    )
    with patch(
        "ddp_sync.pipelines.openstates_archive._maybe_trigger_legbot_for_archive",
        new=AsyncMock(),
    ) as mock_hook:
        result = await _run_archive_with_hook("mi", "/fake/root", config={})

    assert result["success"] is True
    mock_hook.assert_awaited_once()
    assert mock_hook.await_args.args[0] == "mi"


@pytest.mark.asyncio
async def test_fargate_archive_success_invokes_the_hook_too(monkeypatch):
    """use_fargate routes to _run_archive_fargate instead of _run_archive -- the
    hook must fire for that branch identically, not just the local one."""
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive._run_archive_fargate",
        AsyncMock(return_value={"success": True, "jurisdiction": "us", "duration_seconds": 1.0}),
    )
    with patch(
        "ddp_sync.pipelines.openstates_archive._maybe_trigger_legbot_for_archive",
        new=AsyncMock(),
    ) as mock_hook:
        result = await _run_archive_with_hook("us", config={"use_fargate": True})

    assert result["success"] is True
    mock_hook.assert_awaited_once()
    assert mock_hook.await_args.args[0] == "us"


@pytest.mark.asyncio
async def test_failed_archive_skips_the_hook(monkeypatch):
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive._run_archive",
        AsyncMock(return_value={"success": False, "jurisdiction": "mi", "error": "boom"}),
    )
    with patch(
        "ddp_sync.pipelines.openstates_archive._maybe_trigger_legbot_for_archive",
        new=AsyncMock(),
    ) as mock_hook:
        result = await _run_archive_with_hook("mi", "/fake/root", config={})

    assert result["success"] is False
    mock_hook.assert_not_awaited()


@pytest.mark.asyncio
async def test_hook_exception_never_replaces_a_successful_archive_result(monkeypatch):
    """Same pm-review round 1 finding _run_scrape's own wrapper had to fix: the
    whole post-success block must be wrapped, not just relying on the hook's own
    internal try/excepts (which don't cover get_settings() or a lazy import)."""
    monkeypatch.setattr(
        "ddp_sync.pipelines.openstates_archive._run_archive",
        AsyncMock(return_value={"success": True, "jurisdiction": "mi", "duration_seconds": 1.0}),
    )
    with patch(
        "ddp_sync.pipelines.openstates_archive._maybe_trigger_legbot_for_archive",
        new=AsyncMock(side_effect=RuntimeError("settings blew up")),
    ):
        result = await _run_archive_with_hook("mi", "/fake/root", config={})  # must not raise

    assert result["success"] is True


# ---- SYNC-314: the "did not complete" alert says what the SYNC-259 counts mean (wording only) ----

def _partial_run(**summary):
    return (200, {"status": "partial", "run_id": "r", "error": None,
                  "result": {"bills_considered": 17, "bills_processed": 17, **summary}})


@pytest.mark.asyncio
async def test_a_partial_run_from_bills_with_text_but_no_answers_names_the_count_in_the_alert():
    client = _mac((202, {"run_id": "r"}), [_partial_run(bills_all_not_applicable_with_text=8, not_in_broker=17)])
    _sleep, alert, _log = await _trigger(client)
    assert alert.call_count == 1  # severity and trigger unchanged: still one alert
    text = alert.call_args.args[0]
    assert "did not complete" in text
    assert "8 bills got nothing though their text exists (all artifacts insufficient_information)" in text
    assert "of 17 bills considered" in text
    assert "{'bills_considered'" not in text and "not_in_broker" not in text  # no raw summary dump
    assert text == (":warning: LegBot after the MA archive (session 194th) did not complete: the Mac's LegBot run ended partial: "
                    "8 bills got nothing though their text exists (all artifacts insufficient_information) "
                    "(of 17 bills considered)")


def test_the_specialized_alert_text_keeps_the_500_character_cap():
    from ddp_sync.pipelines import openstates_archive as oa

    text = oa._mac_run_ending_text(None, {"status": "partial", "bills_all_not_applicable_with_text": 1,
                                          "bills_considered": "9" * 900})
    assert "got nothing though their text exists" in text  # the new branch ran, not the fallback
    assert len(text) <= 500


@pytest.mark.asyncio
async def test_a_run_that_failed_with_an_error_keeps_the_error_even_when_the_counts_are_there():
    failed = (200, {"status": "failed", "run_id": "r", "error": "pipeline_error",
                    "result": {"bills_considered": 5, "bills_all_not_applicable_with_text": 5, "bills_text_source_unreachable": 1}})
    _s, alert, _l = await _trigger(_mac((202, {"run_id": "r"}), [failed]))
    text = alert.call_args.args[0]
    assert "pipeline_error" in text and "got nothing" not in text


@pytest.mark.asyncio
async def test_a_partial_run_names_unreachable_text_too_and_other_endings_keep_the_old_wording():
    client = _mac((202, {"run_id": "r"}), [_partial_run(bills_text_source_unreachable=3)])
    _s, alert, _l = await _trigger(client)
    assert "3 bills could not be read because the text source did not answer" in alert.call_args.args[0]

    failed = (200, {"status": "failed", "run_id": "r", "error": "pipeline_error", "result": {}})
    _s, alert, _l = await _trigger(_mac((202, {"run_id": "r"}), [failed]))
    assert "the Mac's LegBot run ended without success: 'pipeline_error'" in alert.call_args.args[0]

    bare = (200, {"status": "partial", "run_id": "r", "error": None, "result": {"bills_considered": 2}})
    _s, alert, _l = await _trigger(_mac((202, {"run_id": "r"}), [bare]))
    assert "ended without success" in alert.call_args.args[0]  # no counts: the old text
