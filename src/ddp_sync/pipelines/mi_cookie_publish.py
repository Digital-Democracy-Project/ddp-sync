"""OPEN-188: mint Michigan's WAF cookies on a schedule and publish them to the shared S3
memory store, so the cloud collector reads a recent cookie instead of calling in for one at
scrape time (PLAN-scraper-execution-migration.md §6, "publish, do not call in").

The original sketch had the cloud collector mint its own cookie before scraping. That creates
two things this design avoids: the collection depends on the publisher being up at that exact
moment, and something must reach *inbound* to mint. Publishing on an independent schedule and
letting the collector pull whenever it runs needs neither -- no inbound path, no availability
coupling at scrape time, and a cookie has a lifetime of its own so a recent one is as good as a
fresh one.

Uses ScrapeBot's existing shipped mint path (scrapebot_client.dispatch_mint_cookies /
write_cookie_cache) -- the same one _maybe_preseed_scrapebot_cookies already uses to warm the
mac's own local cache before a scheduled Michigan scrape. This job does the same mint, on its
own independent schedule, and additionally publishes the result to S3 so a cloud run (which has
no local cache to warm) can read it too.

SYNC-53: publishing used to go through the same sudo-gated wrapper scraper-memory.sh uses for
mac-side writes (SCRAPER_MEMORY_S3_CMD, default a wrapper around
`/usr/local/ddp-db-proxy/s3-openstates-backups.sh`) -- but that wrapper still targets the OLD
`ddp-openstates-backups` bucket, never repointed at `ddp-openstates-scraper-memory` (created
2026-08-29 specifically for scraper memory/working-tier data, precisely so it would NOT be
subject to the backups bucket's own 30-day deletion lifecycle rule). Confirmed live: every
scheduled publish "succeeded" (the wrapper exited 0) while silently writing to a bucket
cloud_collector.py's S3Memory never reads, leaving the real target's copy frozen since the
migration -- ~4 days stale before this was noticed.

Now writes directly via boto3 straight to SCRAPER_MEMORY_S3_BUCKET, the same shape
cloud_collector.py's own S3Memory.store() already uses for this exact bucket (a plain
`upload_file`, no sudo, no intermediate wrapper script to fall out of sync with a bucket
migration again) -- rather than pointing SCRAPER_MEMORY_S3_CMD at a second wrapper script that
would need its own deploy to every host and would reproduce the same "shared indirection can
silently drift" shape this bug already demonstrated once. At the identical cache key
scraper_memory_cache_key("mi", "mi_waf_cookies.json") computes
(`${SCRAPER_MEMORY_PREFIX}/mi/_cache/mi_waf_cookies.json`) -- the same key
cloud_collector.py's own S3Memory.cache_key() and _MI_WAF_COOKIE_GLOB already read from,
so nothing on the reading side needs to change to find what this job writes.
"""

from __future__ import annotations

import asyncio
import os
import tempfile
from datetime import UTC, datetime

import boto3
import structlog
from boto3.exceptions import S3UploadFailedError
from botocore.config import Config

from ddp_sync.services import scrapebot_client
from ddp_sync.slack_alerts import post_alert

logger = structlog.get_logger()

JURISDICTION = "mi"
CACHE_FILENAME = "mi_waf_cookies.json"


def cache_filename(jurisdiction: str) -> str:
    """`<jurisdiction>_waf_cookies.json`: the file name core's CookieProvider cache and the Fargate readers use (SYNC-225)."""
    return f"{jurisdiction}_waf_cookies.json"

# SYNC-53: the bucket cloud_collector.py's own S3Memory already reads MI's published cookie
# from -- see this module's own docstring for why the old sudo-gated wrapper's default no
# longer belongs here.
DEFAULT_SCRAPER_MEMORY_S3_BUCKET = "ddp-openstates-scraper-memory"

# SYNC-53 pm-review: botocore's default retry mode ("legacy") retries a failed upload up to
# 5 times, each attempt with its own 60s connect + 60s read timeout -- a worst-case wall time
# in the multiple-minutes range, not the single subprocess.run(timeout=60) ceiling this job had
# before. A single attempt (no retries) keeps that same rough ceiling: at most one 60s connect
# + 60s read, matching what the old wrapper call actually bounded.
_S3_CLIENT_CONFIG = Config(retries={"max_attempts": 1})


_alerted: set[tuple[str, str]] = set()  # (jurisdiction, UTC date) already alerted by this process; CAMS dedupes across restarts


async def _report_failure(jurisdiction: str, reason: str, exc: BaseException | None = None, detail: str = "") -> None:
    """OPEN-188: a failed publish leaves one ERROR log line and one Slack alert per jurisdiction per day (`post_alert`, the repo's
    one helper). Only the reason code, the exception CLASS and (SYNC-324) `detail`, CAMS's own short failure text already cut and scrubbed by
    scrapebot_client (cookie names, never a value), go out: never the raw exception text, a cookie value or a secret. Never raises
    and is independent of COOKIE_AGE_ALERT_ENABLED."""
    error_type = type(exc).__name__ if exc is not None else None
    logger.error("mi_cookie_publish: publish failed", job="mi_cookie_publish", jurisdiction=jurisdiction, reason=reason, error_type=error_type,
                 detail=detail or None)
    today = datetime.now(UTC).date().isoformat()
    if (jurisdiction, today) in _alerted:
        return
    text = (f":warning: *WAF cookie publish for `{jurisdiction}` FAILED* (OPEN-188): reason `{reason}`"
            f"{f' ({error_type})' if error_type else ''}"
            f"{f'. Why: {detail}' if detail else ''}. The previously published cookie is unchanged and keeps ageing. "
            "The job retries daily for up to 7 days after the 1st; see the ddp-sync log line `mi_cookie_publish: publish failed`. "
            "A mint that fails at the site itself is not fixed by a retry.")
    try:
        # Remembered only once the alert went out: a Slack failure must not silence the next failure the same day.
        if await asyncio.to_thread(post_alert, text, source="mi_cookie_publish", dedupe_key=f"mi_cookie_publish_failed:{jurisdiction}:{today}"):
            _alerted.add((jurisdiction, today))
    except Exception as alert_exc:  # noqa: BLE001 - alerting must never break the scheduler
        logger.warning("mi_cookie_publish: the failure alert could not be sent", error_type=type(alert_exc).__name__)


def _publish_key(prefix: str, jurisdiction: str = JURISDICTION) -> str:
    """Matches scraper_memory_cache_key's own formula (scraper-memory.sh) and
    S3Memory.cache_key's (cloud_collector.py) exactly -- all three have to agree on this
    string or the publisher and the two readers are talking about different objects."""
    return f"{prefix}/{jurisdiction}/_cache/{cache_filename(jurisdiction)}"


async def run_mi_cookie_publish_job(config: dict | None = None) -> dict:
    """The scheduled Michigan job (OPEN-188): `run_cookie_publish_job("mi")`."""
    return await run_cookie_publish_job(JURISDICTION, config)


async def run_cookie_publish_job(jurisdiction: str, config: dict | None = None, prefix: str | None = None) -> dict:
    """Mint fresh WAF cookies for `jurisdiction` and publish them to the shared S3 memory store.

    SYNC-225: the one publish path for every jurisdiction ScrapeBot can mint (its registry, in ddp-agents, decides which; an
    unknown one fails the mint and nothing is uploaded). ddp-sync keeps no list of its own. `prefix` (default: the host's
    SCRAPER_MEMORY_PREFIX) lets a person's one-off publish name another prefix; the scheduled Michigan job never passes it.

    Best-effort, matching _maybe_preseed_scrapebot_cookies' own established philosophy: a
    failed mint or publish on one scheduled tick must not raise or crash the scheduler --
    whatever was published last stays in place, and a genuinely stale store is caught by
    cloud_collector.py's own staleness check at read time (OPEN-188's other, gated half),
    not by this job succeeding on every single tick.
    """
    bucket = os.environ.get("SCRAPER_MEMORY_S3_BUCKET", DEFAULT_SCRAPER_MEMORY_S3_BUCKET)
    prefix = prefix or os.environ.get("SCRAPER_MEMORY_PREFIX")
    if not prefix:
        # Matches SourceLock/S3Memory's own refusal (cloud_collector.py) and
        # scraper-memory.sh's SCRAPER_MEMORY_PREFIX requirement -- an unnamespaced key
        # would let this overwrite a different environment's published cookie (OPEN-159/172).
        logger.error(
            "mi_cookie_publish: SCRAPER_MEMORY_PREFIX is not set -- refusing to publish "
            "under an unnamespaced key"
        )
        await _report_failure(jurisdiction, "missing_scraper_memory_prefix")
        return {"success": False, "reason": "missing_scraper_memory_prefix"}

    try:
        mint_result = await scrapebot_client.dispatch_mint_cookies(jurisdiction)
    except scrapebot_client.ScrapeBotDispatchError as e:
        logger.warning(
            "mi_cookie_publish: mint failed, leaving the previously published cookie "
            "(if any) in place",
            error=str(e),
            detail=e.detail or None,
        )
        await _report_failure(jurisdiction, "mint_failed", e, detail=e.detail)
        return {"success": False, "reason": "mint_failed", "error": str(e)}

    # An earlier pm-review already established the "never raises past this point" contract
    # this try/except exists to keep (a malformed mint_result or a write_cookie_cache failure
    # must not crash the scheduler); SYNC-53 extends the same contract to the S3 upload itself
    # (bad/missing credentials, AccessDenied, a network blip). A second pm-review pass caught
    # that upload_file() itself never lets a raw botocore.exceptions.ClientError escape --
    # boto3's own S3Transfer.upload_file wraps any ClientError it hits in
    # boto3.exceptions.S3UploadFailedError (confirmed by reading that method's source), a plain
    # Exception subclass, not a ClientError subclass -- so catching ClientError here would never
    # actually fire, and every real upload failure would fall through to the generic
    # "unexpected_error" branch below instead of "publish_failed". See _S3_CLIENT_CONFIG's own
    # comment for why retries are disabled to keep this call's worst-case wall time close to
    # the old subprocess `timeout=60` ceiling.
    key = _publish_key(prefix, jurisdiction)
    try:
        with tempfile.TemporaryDirectory(prefix="mi-cookie-publish-") as tmp:
            local_path = os.path.join(tmp, cache_filename(jurisdiction))
            scrapebot_client.write_cookie_cache(
                local_path, cookies=mint_result["cookies"], user_agent=mint_result["user_agent"]
            )
            boto3.client("s3", config=_S3_CLIENT_CONFIG).upload_file(local_path, bucket, key)
    except S3UploadFailedError as e:
        logger.error(
            "mi_cookie_publish: publish to S3 failed -- the previously published "
            "cookie (if any) is unchanged",
            bucket=bucket,
            error=str(e),
        )
        await _report_failure(jurisdiction, "publish_failed", e)
        return {"success": False, "reason": "publish_failed", "error": str(e)}
    except Exception as e:  # noqa: BLE001 -- a bad tick must never crash the scheduler
        logger.error(
            "mi_cookie_publish: unexpected error while writing/publishing the cookie -- the "
            "previously published cookie (if any) is unchanged",
            bucket=bucket,
            error=str(e),
        )
        await _report_failure(jurisdiction, "unexpected_error", e)
        return {"success": False, "reason": "unexpected_error", "error": str(e)}

    logger.info("mi_cookie_publish: published fresh WAF cookies", jurisdiction=jurisdiction, bucket=bucket, key=key)
    return {"success": True, "key": key}
