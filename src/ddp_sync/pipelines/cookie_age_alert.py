"""SYNC-261: a daily, read-only alert when a published WAF cookie is old or missing.

SYNC-260 found Michigan's published cookie 98 days old with nothing saying so. The publish job
(`mi_cookie_publish.py`) is monthly and best-effort: a failed mint or upload leaves the previous file in place and only
logs. This job looks at the result instead of the job: for every jurisdiction the manifest lists with
`waf.profile: cookie_provider` and `waf.fargate_safe: false` (the cookie can only come from the Mac; the manifest feature
`cookie_published` in jurisdiction_enrollment.py; ddp-sync keeps no list of states), it reads
`<SCRAPER_MEMORY_PREFIX>/<state>/_cache/<state>_waf_cookies.json` (`mi_cookie_publish._publish_key`, the one key formula)
and sends ONE alert per state per day when the object is missing or older than `max_age_days` (default 35).

Age is `_meta.minted_at` (epoch seconds, written by `scrapebot_client.write_cookie_cache`) when present, else the object's
LastModified. A single GET per state. It never mints, never publishes, never raises past the job, and never logs or
sends a cookie value (only the state, the age in days and the key). An unreadable manifest or bucket is logged and
recorded in the status record, not alerted: the drift check (jurisdiction_drift_check.py) is the one that tells people the
manifest cannot be read.

This only says the cookie is old. It does not make the cloud route work (see primitives.md, "WAF cookie publish").
"""

from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any

import boto3
import structlog

from ddp_sync.pipelines.mi_cookie_publish import _S3_CLIENT_CONFIG, DEFAULT_SCRAPER_MEMORY_S3_BUCKET, _publish_key
from ddp_sync.pipelines.openstates_scrape import _get_root, _write_flow_status
from ddp_sync.services import jurisdiction_enrollment as je
from ddp_sync.slack_alerts import post_alert

logger = structlog.get_logger()

FLOW_KEY = "cookie_age_alert"
DEFAULT_MAX_AGE_DAYS = 35


def _s3_client():
    return boto3.client("s3", config=_S3_CLIENT_CONFIG)


def read_cookie_age(state: str, bucket: str, prefix: str, now: datetime, s3_client=None) -> dict[str, Any]:
    """{"state", "key", "status": "read"|"missing"|"unreadable", "age_days": float|None, "source": "minted_at"|"last_modified"|None}.

    One GET. The body is parsed only for `_meta.minted_at`; nothing from it is kept or logged. Never raises."""
    key = _publish_key(prefix, state)
    out: dict[str, Any] = {"state": state, "key": key, "status": "unreadable", "age_days": None, "source": None}
    try:
        resp = (s3_client or _s3_client()).get_object(Bucket=bucket, Key=key)
        body = resp["Body"].read()
        modified = resp.get("LastModified")
    except Exception as exc:  # noqa: BLE001 - classify, never raise
        code = str(((getattr(exc, "response", None) or {}).get("Error") or {}).get("Code", ""))
        if code in ("NoSuchKey", "404", "NotFound"):
            out["status"] = "missing"
        else:
            logger.warning("cookie_age_alert: could not read the published cookie", state=state, error=type(exc).__name__ + (f" {code}" if code else ""))
        return out
    minted = None
    try:
        meta = json.loads(body).get("_meta")
        value = meta.get("minted_at") if isinstance(meta, dict) else None
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
            minted = datetime.fromtimestamp(value, tz=timezone.utc)
            if minted > now + timedelta(days=1):  # a minted_at in the future is corrupt, never "fresh": use LastModified
                minted = None
    except Exception:  # noqa: BLE001 - an unparsable body falls back to LastModified
        minted = None
    if minted is not None:
        when, out["source"] = minted, "minted_at"
    elif isinstance(modified, datetime):
        when, out["source"] = (modified if modified.tzinfo else modified.replace(tzinfo=timezone.utc)), "last_modified"
    else:
        return out
    out["status"] = "read"
    out["age_days"] = (now - when).total_seconds() / 86400  # unrounded: the threshold compares this; only the text rounds
    return out


def _stale(entry: dict[str, Any], max_age_days: float) -> bool:
    return entry["status"] == "missing" or (entry["status"] == "read" and entry["age_days"] > max_age_days)


def _alert_text(entry: dict[str, Any], max_age_days: float) -> str:
    state = entry["state"]
    if entry["status"] == "missing":
        what = f"There is no published cookie at `{entry['key']}`."
    else:
        what = f"The published cookie at `{entry['key']}` is {entry['age_days']:.1f} days old (alert after {max_age_days:g})."
    return (f":warning: *WAF cookie for `{state}` is stale* (SYNC-261). {what} "
            "The Mac publish job should write it monthly; check that it ran. A new cookie does not by itself make a cloud run work.")


async def run_cookie_age_alert(config: dict | None = None) -> dict[str, Any]:
    """Check every manifest state whose cookie is published, record the outcome, alert once per state per day. Never raises."""
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    try:
        cfg = (config or {}).get("cookie_age_alert") or {}
        max_age_days = float(cfg.get("max_age_days", DEFAULT_MAX_AGE_DAYS))
        root = _get_root(config)
        states = je.manifest_codes("cookie_published", root)
        if states is None:
            logger.warning("cookie_age_alert: the manifest cannot say which states publish a cookie", root=root)
            result = {"flow": FLOW_KEY, "status": "manifest_unreadable", "checked_at": now.isoformat(), "states": {}}
            await _write_flow_status(FLOW_KEY, result)
            return result
        bucket = os.environ.get("SCRAPER_MEMORY_S3_BUCKET", DEFAULT_SCRAPER_MEMORY_S3_BUCKET)
        prefix = os.environ.get("SCRAPER_MEMORY_PREFIX")
        if not prefix:
            logger.error("cookie_age_alert: SCRAPER_MEMORY_PREFIX is not set -- nothing to read")
            result = {"flow": FLOW_KEY, "status": "no_prefix", "checked_at": now.isoformat(), "states": {}}
            await _write_flow_status(FLOW_KEY, result)
            return result

        previous: dict = {}
        try:
            from ddp_sync.services.redis_store import get_redis_store

            previous = (await get_redis_store().get_flow_status(FLOW_KEY) or {}).get("states", {})
        except Exception as exc:  # noqa: BLE001 - de-duplication must not stop the check
            logger.warning("cookie_age_alert: could not read the previous status", error=str(exc))

        records: dict[str, Any] = {}
        for state in states:
            entry = await asyncio.to_thread(read_cookie_age, state, bucket, prefix, now)
            last = (previous.get(state) or {}).get("last_alert_date")
            alerted = False
            if _stale(entry, max_age_days) and last != today:
                alerted = await asyncio.to_thread(
                    post_alert, _alert_text(entry, max_age_days), source="cookie_age_alert", dedupe_key=f"cookie_age_alert:{state}:{today}")
            records[state] = {"status": entry["status"], "age_days": entry["age_days"], "age_source": entry["source"],
                              "stale": _stale(entry, max_age_days), "last_alert_date": today if alerted else last}
            (logger.warning if records[state]["stale"] else logger.info)(
                "cookie_age_alert: checked", state=state, status=entry["status"], age_days=entry["age_days"], alerted=alerted)
        result = {"flow": FLOW_KEY, "status": "stale" if any(r["stale"] for r in records.values()) else "ok",
                  "checked_at": now.isoformat(), "max_age_days": max_age_days, "states": records}
        await _write_flow_status(FLOW_KEY, result)
        return result
    except Exception as exc:  # noqa: BLE001 - a bad tick must never crash the scheduler
        logger.error("cookie_age_alert: failed", error=str(exc))
        return {"flow": FLOW_KEY, "status": "error", "error": str(exc)}
