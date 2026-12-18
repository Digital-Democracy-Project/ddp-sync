"""Shared pytest fixtures.

Sets ``asyncio_mode = "auto"`` so we don't need ``@pytest.mark.asyncio`` on
every async test. Also configures structlog into a quiet processor chain so
log noise doesn't clutter test output.
"""

import os

import dotenv
import pytest
import redis
import requests

from ddp_sync import slack_alerts

_REAL_REQUESTS_POST = requests.post


def _refuse_real_sync_redis(cls, *args, **kwargs):
    """Stands in for `redis.Redis.from_url` for the whole test session (SYNC-197). The only code that opens the sync client is
    `inflight_fargate_jobs._get_client`, and it falls back to None (no store) when this raises. Without this, a test that left
    the module's `_client` unset, or a worker thread that outlived its test's fixtures (monkeypatch gives `_client` back as None
    at teardown), reached the real Redis (up on the Mac) and wrote fake archive records that ddp-sync then tried to resume at
    every restart. A test that needs `from_url` patches it itself."""
    raise AssertionError("SYNC-197: a test tried to open a real Redis connection; patch inflight_fargate_jobs._client instead")


redis.Redis.from_url = classmethod(_refuse_real_sync_redis)


class _NoUnreplacedAlertPost:
    """Stands in for `requests` inside `ddp_sync.slack_alerts` for the length of a test (SYNC-148). It behaves as `requests`
    except that `post` fails the test when nothing replaced it: a test that reaches an alert route without faking the HTTP
    call is a test that could page the team. `slack_alerts` catches every `Exception`, so this raises pytest's `Failed`
    (not an `Exception`) to be seen. A test that patches `ddp_sync.slack_alerts.requests.post` or `requests.post` is
    untouched: its replacement is what runs."""

    def __getattr__(self, name):
        return getattr(requests, name)

    def post(self, *args, **kwargs):
        if requests.post is _REAL_REQUESTS_POST:
            pytest.fail(
                "SYNC-148: a test tried to make a real HTTP post through ddp_sync.slack_alerts (an operator alert or a "
                "Slack message). Patch `ddp_sync.slack_alerts.requests.post` in the test.",
                pytrace=False,
            )
        return requests.post(*args, **kwargs)


_ALERT_VARIABLES = (
    "OPERATOR_ALERT_URL", "OPERATOR_ALERT_TOKEN", "OPERATOR_ALERT_VIA_CAMS", "CAMS_API_TOKEN", "SLACK_BOT_TOKEN",
)

# SYNC-148: installed when this file is imported, not only per test, so it also covers test collection (module-level code
# in a test file) and anything still running after a test's fixtures are torn down. pytest imports conftest.py before any
# test module. The alert variables the developer's shell exports are dropped for the whole session; a test that needs one
# sets it with `monkeypatch.setenv`.
for _name in _ALERT_VARIABLES:
    os.environ.pop(_name, None)
# `config._load_from_env()` calls `load_dotenv()`, which walks up from the code's folder: a worktree inside the production
# ddp-sync folder finds that checkout's real `.env` and would put the route and tokens back (the 2026-11-03 3:25 PM false
# "scrape failed for va / mi" alerts). No test needs a `.env`.
def _no_dotenv(*args, **kwargs):
    """Stands in for `dotenv.load_dotenv` for the whole test session (SYNC-148): loads nothing."""
    return False


_NO_DOTENV = _no_dotenv
_NO_UNREPLACED_POST = _NoUnreplacedAlertPost()
dotenv.load_dotenv = _NO_DOTENV
# Whatever route comes back some other way still cannot post: see _NoUnreplacedAlertPost.
slack_alerts.requests = _NO_UNREPLACED_POST


@pytest.fixture(autouse=True)
def _no_operator_alert_route(monkeypatch):
    """SYNC-132: a developer's environment must not send a test's alert to a real CAMS (or change how many
    posts a test sees). The route's own tests set these back."""
    # SYNC-148: CAMS_API_TOKEN too: it is the route's token when OPERATOR_ALERT_TOKEN is empty (the Mac has no other).
    for name in ("OPERATOR_ALERT_URL", "OPERATOR_ALERT_TOKEN", "OPERATOR_ALERT_VIA_CAMS", "CAMS_API_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    # SYNC-138: nor may the direct fallback post a test's alert to real Slack with a developer's token.
    monkeypatch.delenv("SLACK_BOT_TOKEN", raising=False)
    # SYNC-148: the `.env` loader and the HTTP tripwire are installed once, at import, above; re-asserted here so a test that
    # reloads `slack_alerts` or assigns to either attribute cannot leave the next test unguarded (monkeypatch puts the guard
    # back at teardown, whatever the test did to it).
    monkeypatch.setattr(dotenv, "load_dotenv", _NO_DOTENV)
    monkeypatch.setattr(slack_alerts, "requests", _NO_UNREPLACED_POST)


@pytest.fixture(autouse=True)
def _no_polled_bill_lookup(monkeypatch):
    """SYNC-185: a session run reads its polled bills from the broker at its start; in tests that read answers "none"
    (no network). The line's own tests set it back."""
    from ddp_sync.pipelines import session_pipeline_runner

    async def _none(*args, **kwargs):
        return set()

    monkeypatch.setattr(session_pipeline_runner, "list_polled_bill_ids", _none)


@pytest.fixture(autouse=True)
def _no_empty_bill_lookup(monkeypatch):
    """SYNC-241: a session run and the on-demand route each ask api-v3 once whether the bill is an empty shell. The default
    `LOCAL_OPENSTATES_API_BASE` is this Mac's real api-v3, so without this a test would make a real read per bill; here the
    answer is "not empty" (None). A test of the rule itself calls the function it imported at its top, or sets this back."""
    from ddp_sync.pipelines import session_pipeline_runner
    from ddp_sync.services import local_openstates_client

    async def _not_empty(*args, **kwargs):
        return None

    async def _light(*args, **kwargs):  # SYNC-273: not empty, and "cannot tell" for the changelog (today's behaviour)
        return local_openstates_client.BillLightRead(None, None)

    monkeypatch.setattr(session_pipeline_runner, "get_bill_light_read", _light)
    monkeypatch.setattr(local_openstates_client, "get_bill_light_read", _light)
    monkeypatch.setattr(local_openstates_client, "get_empty_bill_reason", _not_empty)


@pytest.fixture(autouse=True)
def _no_real_cloudwatch_logs(monkeypatch):
    """SYNC-213: a successful Fargate load now reads the load and collection tasks' logs for the run's filing figures, so a
    test that runs one without injecting a logs client would build a real boto3 CloudWatch Logs client and, on a machine with
    AWS credentials, read a real log group. Building one fails here, which the code already treats as an unreadable log
    (`_logs_client` -> `_UnreadableLogs`). A test that patches `boto3.client` itself still wins."""
    import boto3

    real_client = boto3.client

    def _guarded(service_name, *args, **kwargs):
        if service_name == "logs":
            raise RuntimeError("tests never build a real CloudWatch Logs client (SYNC-213)")
        return real_client(service_name, *args, **kwargs)

    monkeypatch.setattr(boto3, "client", _guarded)


@pytest.fixture(autouse=True)
def _no_real_inflight_redis(monkeypatch):
    """SYNC-192: a Fargate archive now writes its in-flight record, so a test that runs one without faking the store would
    reach the developer's real Redis (localhost:6379 is up on the Mac) and leave records a ddp-sync restart would try to
    resume. Every test starts with an empty in-memory store; a test that patches `_client` or `_get_client` still wins."""
    from ddp_sync.pipelines import inflight_fargate_jobs

    class _Hash:
        def __init__(self):
            self.h: dict[str, dict[str, str]] = {}

        def ping(self):
            return True

        def hset(self, key, field, value):
            self.h.setdefault(key, {})[field] = value

        def hget(self, key, field):
            return self.h.get(key, {}).get(field)

        def hdel(self, key, field):
            self.h.get(key, {}).pop(field, None)

        def hgetall(self, key):
            return dict(self.h.get(key, {}))

    monkeypatch.setattr(inflight_fargate_jobs, "_client", _Hash())


@pytest.fixture
def legbot_stand_in_manifest(tmp_path, monkeypatch):
    """SYNC-186: the LegBot gate (`legbot_replica`) now answers on every hand-off and every bill, not only when the
    freshness check is on, so a test of those paths reads the stand-in manifest (tests/sync157_manifest.py), not this
    host's ddp-open-states checkout. A test that sets its own OPENSTATES_ROOT afterwards still wins."""
    from tests import sync157_manifest

    return sync157_manifest.use(tmp_path, monkeypatch)


def pytest_collection_modifyitems(config, items):
    """Auto-mark all coroutine tests with asyncio."""
    for item in items:
        if "asyncio" not in item.keywords and item.get_closest_marker("asyncio") is None:
            # Only mark async test functions
            try:
                import inspect
                func = getattr(item, "function", None)
                if func is not None and inspect.iscoroutinefunction(func):
                    item.add_marker(pytest.mark.asyncio)
            except Exception:
                pass
