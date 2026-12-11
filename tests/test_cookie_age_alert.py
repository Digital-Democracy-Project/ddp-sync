"""SYNC-261: the daily age alert for published WAF cookies.

A tiny manifest in a temp dir stands in for the ddp-open-states checkout; S3 is a fake `get_object`; alerts go through a
patched `post_alert`; Redis flow status is faked. Contract: fresh = silent; older than the threshold or missing = one alert
per state per day; a state with no cookie profile is ignored; an unreadable manifest or bucket never raises; no cookie
value reaches an alert or a log.
"""

from __future__ import annotations

import io
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import yaml

from ddp_sync.pipelines import cookie_age_alert as caa
from ddp_sync.services import jurisdiction_enrollment as je

SECRET = "s3cr3t-cookie-value"
NOW = datetime.now(timezone.utc)


def _entry(profile="none", fargate_safe=True):
    return {"status": "live", "waf": {"profile": profile, "fargate_safe": fargate_safe}}


MANIFEST = {
    "mi": _entry("cookie_provider", False),
    "zz": _entry("cookie_provider", False),  # a second published-cookie state: the job names none itself
    "fl": _entry("none", True),
    "xx": _entry("cookie_provider", True),   # a cookie the cloud can mint itself: not published from the Mac
}


class _NoSuchKey(Exception):
    response = {"Error": {"Code": "NoSuchKey"}}


class FakeS3:
    """key -> (age_days, minted_at_days or None, body override)."""

    def __init__(self, objects):
        self.objects, self.calls = objects, []

    def get_object(self, Bucket, Key):
        self.calls.append((Bucket, Key))
        if Key not in self.objects:
            raise _NoSuchKey()
        last_modified_days, minted_days = self.objects[Key]
        meta = {"user_agent": "UA"} if minted_days is None else {"user_agent": "UA", "minted_at": (NOW - timedelta(days=minted_days)).timestamp()}
        body = json.dumps({"cookie": {"value": SECRET, "expires": 1}, "_meta": meta}).encode()
        return {"Body": io.BytesIO(body), "LastModified": NOW - timedelta(days=last_modified_days)}


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    je._cache.clear()
    je._logged.clear()
    monkeypatch.delenv("OPENSTATES_ROOT", raising=False)
    monkeypatch.delenv(je.MODE_ENV, raising=False)
    monkeypatch.setenv("SCRAPER_MEMORY_PREFIX", "prod")
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump(MANIFEST))
    monkeypatch.setattr(caa, "_get_root", lambda config: str(tmp_path))


def _run(objects, store=None, config=None):
    """Run the job once; return (result, alert mock, fake status store)."""
    store = {} if store is None else store
    redis = MagicMock()
    redis.get_flow_status = AsyncMock(side_effect=lambda k: store.get(k))
    redis.set_flow_status = AsyncMock(side_effect=lambda k, v: store.__setitem__(k, v))
    fake = FakeS3(objects)
    with patch.object(caa, "_s3_client", return_value=fake), patch.object(caa, "post_alert", return_value=True) as alert, \
            patch("ddp_sync.services.redis_store.get_redis_store", return_value=redis):
        import asyncio
        result = asyncio.run(caa.run_cookie_age_alert(config))
    return result, alert, store, fake


MI = "prod/mi/_cache/mi_waf_cookies.json"
ZZ = "prod/zz/_cache/zz_waf_cookies.json"


def test_fresh_cookies_send_no_alert():
    result, alert, _, _ = _run({MI: (3, 3), ZZ: (10, None)})
    alert.assert_not_called()
    assert result["status"] == "ok" and abs(result["states"]["mi"]["age_days"] - 3.0) < 0.01


def test_36_days_old_alerts_and_35_does_not():
    result, alert, _, _ = _run({MI: (36, 36), ZZ: (30, 30)})
    assert alert.call_count == 1
    text = alert.call_args.args[0]
    assert "`mi`" in text and "36.0 days" in text and MI in text
    assert result["states"]["mi"]["stale"] and not result["states"]["zz"]["stale"]
    _, alert2, _, _ = _run({MI: (34.9, 34.9), ZZ: (1, 1)})
    alert2.assert_not_called()


def test_threshold_comes_from_the_config_default_35():
    _, alert, _, _ = _run({MI: (20, 20), ZZ: (1, 1)}, config={"cookie_age_alert": {"max_age_days": 10}})
    assert alert.call_count == 1


def test_a_missing_object_alerts():
    result, alert, _, _ = _run({MI: (1, 1)})  # zz has no published file
    assert alert.call_count == 1 and "`zz`" in alert.call_args.args[0] and "no published cookie" in alert.call_args.args[0]
    assert result["states"]["zz"]["status"] == "missing"


def test_minted_at_wins_over_last_modified_and_last_modified_is_the_fallback():
    # re-uploaded yesterday (LastModified 1 day) but minted 50 days ago: old
    result, alert, _, _ = _run({MI: (1, 50), ZZ: (40, None)})
    assert result["states"]["mi"]["age_source"] == "minted_at" and abs(result["states"]["mi"]["age_days"] - 50.0) < 0.01
    assert result["states"]["zz"]["age_source"] == "last_modified" and result["states"]["zz"]["stale"]
    assert alert.call_count == 2


def test_only_manifest_cookie_provider_states_that_are_not_fargate_safe_are_read():
    _, _, _, fake = _run({MI: (1, 1), ZZ: (1, 1)})
    assert sorted(k for _, k in fake.calls) == [MI, ZZ]  # fl (profile none) and xx (fargate_safe) are never read


def test_the_state_list_is_not_in_the_module():
    import inspect
    src = inspect.getsource(caa)
    assert '"mi"' not in src and "'mi'" not in src


def test_one_alert_per_state_per_day():
    store: dict = {}
    _, alert, _, _ = _run({MI: (40, 40), ZZ: (1, 1)}, store)
    assert alert.call_count == 1
    assert alert.call_args.kwargs["dedupe_key"].startswith("cookie_age_alert:mi:")
    _, again, _, _ = _run({MI: (40, 40), ZZ: (1, 1)}, store)  # same day, same record
    again.assert_not_called()
    # a record from yesterday does not suppress today's alert
    store[caa.FLOW_KEY]["states"]["mi"]["last_alert_date"] = (NOW - timedelta(days=1)).date().isoformat()
    _, next_day, _, _ = _run({MI: (41, 41), ZZ: (1, 1)}, store)
    assert next_day.call_count == 1


def test_a_not_delivered_alert_is_tried_again_the_same_day():
    store: dict = {}
    import asyncio
    redis = MagicMock()
    redis.get_flow_status = AsyncMock(side_effect=lambda k: store.get(k))
    redis.set_flow_status = AsyncMock(side_effect=lambda k, v: store.__setitem__(k, v))
    with patch.object(caa, "_s3_client", return_value=FakeS3({MI: (40, 40), ZZ: (1, 1)})), \
            patch.object(caa, "post_alert", return_value=False), patch("ddp_sync.services.redis_store.get_redis_store", return_value=redis):
        asyncio.run(caa.run_cookie_age_alert({}))
    assert store[caa.FLOW_KEY]["states"]["mi"]["last_alert_date"] is None
    _, retry, _, _ = _run({MI: (40, 40), ZZ: (1, 1)}, store)
    assert retry.call_count == 1


def test_an_unreadable_manifest_does_not_crash_or_alert(monkeypatch, tmp_path):
    monkeypatch.setattr(caa, "_get_root", lambda config: str(tmp_path / "nowhere"))
    result, alert, _, fake = _run({MI: (99, 99)})
    assert result["status"] == "manifest_unreadable" and fake.calls == []
    alert.assert_not_called()


def test_an_unreadable_bucket_does_not_crash_or_alert():
    class Denied(FakeS3):
        def get_object(self, Bucket, Key):
            raise PermissionError("AccessDenied")

    import asyncio
    with patch.object(caa, "_s3_client", return_value=Denied({})), patch.object(caa, "post_alert") as alert, \
            patch("ddp_sync.services.redis_store.get_redis_store", side_effect=RuntimeError("no redis")):
        result = asyncio.run(caa.run_cookie_age_alert({}))
    alert.assert_not_called()
    assert result["states"]["mi"]["status"] == "unreadable"


def test_no_prefix_reads_nothing(monkeypatch):
    monkeypatch.delenv("SCRAPER_MEMORY_PREFIX")
    result, alert, _, fake = _run({MI: (99, 99)})
    assert result["status"] == "no_prefix" and fake.calls == [] and not alert.called


def test_an_unexpected_error_is_swallowed(monkeypatch):
    monkeypatch.setattr(caa.je, "manifest_codes", MagicMock(side_effect=RuntimeError("boom")))
    import asyncio
    assert asyncio.run(caa.run_cookie_age_alert({}))["status"] == "error"


def test_no_cookie_value_reaches_an_alert_or_the_status_record(caplog):
    caplog.set_level("DEBUG")
    result, alert, store, _ = _run({MI: (40, 40), ZZ: (1, 1)})
    assert SECRET not in alert.call_args.args[0]
    assert SECRET not in json.dumps(result) and SECRET not in json.dumps(store, default=str) and SECRET not in caplog.text


def test_the_threshold_is_strictly_greater_than():
    assert not caa._stale({"status": "read", "age_days": 35.0}, 35)
    assert caa._stale({"status": "read", "age_days": 35.1}, 35)
    assert caa._stale({"status": "missing", "age_days": None}, 35)
    assert not caa._stale({"status": "unreadable", "age_days": None}, 35)


def test_a_future_minted_at_is_not_fresh_it_falls_back_to_last_modified():
    # minted_at 30 days in the future (clock skew or corrupt metadata); the object itself was written 40 days ago
    result, alert, _, _ = _run({MI: (40, -30), ZZ: (1, 1)})
    assert result["states"]["mi"]["age_source"] == "last_modified" and result["states"]["mi"]["stale"]
    assert alert.call_count == 1


def test_the_threshold_compares_the_unrounded_age():
    entry = caa.read_cookie_age("mi", "b", "prod", NOW, FakeS3({MI: (35.004, None)}))
    assert entry["age_days"] > 35.0 and caa._stale(entry, 35)
