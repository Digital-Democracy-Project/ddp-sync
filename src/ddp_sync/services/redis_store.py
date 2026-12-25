"""Redis client wrapper for shared state.

Provides:
- Sync task state and heartbeat tracking
- Sync checkpoint tracking for crash resume
- Active jurisdiction tracking
- Bill version cache (90-day TTL)
- Graceful fallback: all methods no-op when Redis is unavailable
"""

import asyncio
import json
import time
from contextlib import asynccontextmanager
from typing import Optional

import structlog

from ddp_sync.config import get_settings

logger = structlog.get_logger()

# Redis key constants
ACTIVE_JURISDICTIONS_KEY = "ddp:active_jurisdictions"
SYNC_CHECKPOINT_PREFIX = "ddp:sync:checkpoint:"
SYNC_CHECKPOINT_TTL = 86400  # 24 hours
BILL_VERSION_PREFIX = "ddp:bill_version:"
BILL_VERSION_TTL = 86400 * 90  # 90 days
# SYNC-83: per-jurisdiction watermark of the last knowledge-base embedding run that left no
# work undone (an ISO timestamp); the next run rescans from there, which is the repair path.
KB_EMBED_WATERMARK_PREFIX = "ddp:kb_embed:since:"
KB_EMBED_WATERMARK_TTL = 86400 * 30  # 30 days
# SYNC-90: per-jurisdiction-and-stage checkpoint of the knowledge-base backfill (a JSON object).
KB_BACKFILL_CHECKPOINT_PREFIX = "ddp:kb_backfill:"
KB_BACKFILL_CHECKPOINT_TTL = 86400 * 90  # 90 days
# SYNC-281: per-(jurisdiction, session) time of the last LegBot full sweep that finished (an ISO timestamp). NO expiry on
# purpose: an expiry shorter than the sweep interval would read as "never swept" and make every run a sweep, and the
# interval itself is a setting (`bill_artifact_full_sweep_days`); the key is a few bytes per session.
LEGBOT_FULL_SWEEP_PREFIX = "ddp:legbot_full_sweep:"
# SYNC-294: the periodic full walk of a cloud-owned state. `ddp:full_walk_done:<state>` holds the ISO time of the last walk that
# finished (no expiry, like the LegBot sweep key: an expiry shorter than the interval would read as "never walked");
# `ddp:full_walk_slot` is one short-lived marker, set when any state's walk starts, so two walks never start within the spacing.
FULL_WALK_DONE_PREFIX = "ddp:full_walk_done:"
FULL_WALK_SLOT_KEY = "ddp:full_walk_slot"
BILL_STATUS_PREFIX = "ddp:bill_status:"
BILL_STATUS_TTL = 86400 * 90  # 90 days
FLOW_STATUS_PREFIX = "ddp:flow:"
FLOW_STATUS_TTL = 86400 * 7  # 7 days


class RedisStore:
    """Thin wrapper around redis.asyncio for shared state."""

    def __init__(self):
        self._client = None

    @property
    def is_available(self) -> bool:
        return self._client is not None

    async def connect(self):
        """Connect to Redis. Called from app.py lifespan startup, and again by
        `reconnect_until_available` while it is down (SYNC-160)."""
        client = None
        try:
            import redis.asyncio as aioredis

            settings = get_settings()
            client = aioredis.from_url(
                settings.redis_url,
                decode_responses=True,
            )
            # Verify connectivity before publishing the client: a retry can run while the app is
            # serving, and a caller must never see a client whose ping has not succeeded (SYNC-160).
            await client.ping()
            self._client = client
            logger.info("Redis connected", url=settings.redis_url)
        except Exception as e:
            logger.warning(
                "Redis unavailable — falling back to in-memory state",
                error=str(e),
            )
            self._client = None
            if client is not None:
                try:
                    await client.close()
                except Exception:
                    pass

    async def disconnect(self):
        """Disconnect from Redis. Called from app.py lifespan shutdown."""
        if self._client:
            try:
                await self._client.close()
            except Exception:
                pass
            self._client = None
            logger.info("Redis disconnected")

    # -- Pub/sub publish --

    async def publish(self, channel: str, message: str) -> int:
        """Publish a message on a Redis pub/sub channel.

        Returns the number of subscribers that received the message (0 if Redis
        is down or no subscribers). Failures are logged but never raised — pub/sub
        delivery is fire-and-forget by design (subscribers handle missed events
        via reconciliation on startup).
        """
        if not self._client:
            return 0
        try:
            return int(await self._client.publish(channel, message))
        except Exception as e:
            logger.warning("Redis: publish failed", channel=channel, error=str(e))
            return 0

    # -- Sync task storage --

    SYNC_TASK_PREFIX = "ddp:sync:task:"
    SYNC_TASK_TTL = 86400  # 24 hours

    async def set_sync_task(self, task_id: str, task_data: dict):
        """Store sync task state in Redis with TTL."""
        if not self._client:
            return
        try:
            await self._client.set(
                f"{self.SYNC_TASK_PREFIX}{task_id}",
                json.dumps(task_data),
                ex=self.SYNC_TASK_TTL,
            )
        except Exception as e:
            logger.error("Redis: failed to set sync task", task_id=task_id, error=str(e))

    async def get_sync_task(self, task_id: str) -> dict | None:
        """Retrieve sync task state from Redis."""
        if not self._client:
            return None
        try:
            data = await self._client.get(f"{self.SYNC_TASK_PREFIX}{task_id}")
            if data:
                return json.loads(data)
        except Exception as e:
            logger.error("Redis: failed to get sync task", task_id=task_id, error=str(e))
        return None

    # -- Background verify-org-citations runs (SYNC-106) --
    #
    # Its own namespace on purpose: NOT SYNC_TASK_PREFIX, which _zombie_sync_watchdog scans and
    # auto-resumes, and NOT LEGBOT_TASK_PREFIX, which the LegBot recovery sweep scans. A run record
    # here is progress for a caller to read (how far, which verdicts, finished or not), nothing
    # restarts it.

    VERIFY_RUN_PREFIX = "ddp:verify_org_citations:run:"
    VERIFY_RUN_TTL = 86400 * 7

    async def set_verify_run(self, run_id: str, run_data: dict) -> None:
        """Record (or update) a background verify-org-citations run's progress."""
        if not self._client:
            return
        try:
            await self._client.set(
                f"{self.VERIFY_RUN_PREFIX}{run_id}", json.dumps(run_data), ex=self.VERIFY_RUN_TTL
            )
        except Exception as e:
            logger.error("Redis: failed to set verify run", run_id=run_id, error=str(e))

    async def get_verify_run(self, run_id: str) -> dict | None:
        """A background verify-org-citations run's recorded progress, or None."""
        if not self._client:
            return None
        try:
            data = await self._client.get(f"{self.VERIFY_RUN_PREFIX}{run_id}")
            if data:
                return json.loads(data)
        except Exception as e:
            logger.error("Redis: failed to get verify run", run_id=run_id, error=str(e))
        return None

    # -- Background LegBot session runs (SYNC-162) --

    LEGBOT_SESSION_RUN_PREFIX = "ddp:legbot_session:run:"
    LEGBOT_SESSION_RUN_TTL = 86400 * 7

    async def set_legbot_session_run(self, run_id: str, run_data: dict) -> None:
        """Record (or update) a background /trigger/bill-artifact-generation run (SYNC-162)."""
        if not self._client:
            return
        try:
            await self._client.set(
                f"{self.LEGBOT_SESSION_RUN_PREFIX}{run_id}", json.dumps(run_data), ex=self.LEGBOT_SESSION_RUN_TTL
            )
        except Exception as e:
            logger.error("Redis: failed to set LegBot session run", run_id=run_id, error=str(e))

    async def create_legbot_session_run(self, run_id: str, run_data: dict) -> bool:
        """SYNC-280: record a run ONLY if none exists under this id (one atomic Redis `SET NX`): True for the one caller that made it,
        False for every other, so two requests with the same id can never both start the run. False too when Redis is unavailable."""
        if not self._client:
            return False
        try:
            created = await self._client.set(
                f"{self.LEGBOT_SESSION_RUN_PREFIX}{run_id}", json.dumps(run_data), ex=self.LEGBOT_SESSION_RUN_TTL, nx=True
            )
            return bool(created)
        except Exception as e:
            logger.error("Redis: failed to create LegBot run", run_id=run_id, error=str(e))
            return False

    async def get_legbot_session_run(self, run_id: str) -> dict | None:
        """A background LegBot session run's record, or None."""
        if not self._client:
            return None
        try:
            data = await self._client.get(f"{self.LEGBOT_SESSION_RUN_PREFIX}{run_id}")
            if data:
                return json.loads(data)
        except Exception as e:
            logger.error("Redis: failed to get LegBot session run", run_id=run_id, error=str(e))
        return None

    # -- Slack #legislation citations already handled (SYNC-127) --
    #
    # One set of Slack message timestamps (a message's id within its channel), no expiry: a late reply
    # or an edit can arrive long after a "last seen" time, so the record is per message, not a watermark.

    SLACK_CITATIONS_PROCESSED_KEY = "ddp:slack_citations:processed"

    async def get_processed_slack_citations(self, message_ts: list[str]) -> set[str] | None:
        """Of `message_ts`, the ones already handled. None (never an empty set) when Redis is down or the
        read failed, so a caller cannot mistake an outage for "nothing handled yet" and resend everything."""
        if not self._client:
            return None
        if not message_ts:
            return set()
        try:
            flags = await self._client.smismember(self.SLACK_CITATIONS_PROCESSED_KEY, message_ts)
        except Exception as e:
            logger.error("Redis: failed to read processed Slack citations", error=str(e))
            return None
        return {ts for ts, flag in zip(message_ts, flags) if flag}

    async def mark_slack_citations_processed(self, message_ts: list[str]) -> bool:
        """Record `message_ts` as handled. Returns False when it could not be written."""
        if not self._client or not message_ts:
            return not message_ts
        try:
            await self._client.sadd(self.SLACK_CITATIONS_PROCESSED_KEY, *message_ts)
        except Exception as e:
            logger.error("Redis: failed to record processed Slack citations", error=str(e))
            return False
        return True

    # -- LegBot dispatch tracking (SYNC-61) --
    #
    # Sibling namespace to SYNC_TASK_PREFIX above, same shape of problem: an
    # in-flight LegBot dispatch's only record used to be one async task's own
    # process memory, so a ddp-sync crash mid-poll left nothing anywhere
    # connecting a stuck bill back to its CAMS task_id -- confirmed live in a
    # 947-bill backfill where 193 of 723 dispatched tasks had already
    # finished on CAMS's side, untouched, hours after ddp-sync's own poller
    # died. Recorded at dispatch time (before polling begins, so it survives
    # a crash anywhere in the poll loop) and deleted once the SAME process
    # finishes handling the dispatch, one way or another -- a record still
    # present after the dispatch's own maximum possible lifetime has elapsed
    # means the poller that would have deleted it never got the chance to.
    #
    # No heartbeat, unlike SYNC_TASK_PREFIX's multi-step sync jobs: a LegBot
    # dispatch is one bounded operation with its own real timeout
    # (legbot_queue_wait_timeout_seconds + legbot_dispatch_timeout_seconds),
    # so "old enough to be stale" is just age against that ceiling, not a
    # separately-maintained liveness signal.

    LEGBOT_TASK_PREFIX = "ddp:legbot:task:"
    # 7 days: a generous backstop, not the primary cleanup mechanism (that's
    # the recovery sweep's own explicit delete once it resolves a record).
    # Long enough that a sweep briefly failing (CAMS/Redis both down at once)
    # doesn't lose the record before the next sweep 30 minutes later; short
    # enough that a record nobody ever resolves doesn't accumulate forever.
    LEGBOT_TASK_TTL = 86400 * 7

    async def set_legbot_task(self, task_id: str, task_data: dict) -> None:
        """Record an in-flight LegBot dispatch, keyed by its CAMS task_id."""
        if not self._client:
            return
        try:
            await self._client.set(
                f"{self.LEGBOT_TASK_PREFIX}{task_id}",
                json.dumps(task_data),
                ex=self.LEGBOT_TASK_TTL,
            )
        except Exception as e:
            logger.error("Redis: failed to set legbot task", task_id=task_id, error=str(e))

    async def get_legbot_task(self, task_id: str) -> dict | None:
        """Retrieve a tracked LegBot dispatch's recorded context, or None."""
        if not self._client:
            return None
        try:
            data = await self._client.get(f"{self.LEGBOT_TASK_PREFIX}{task_id}")
            if data:
                return json.loads(data)
        except Exception as e:
            logger.error("Redis: failed to get legbot task", task_id=task_id, error=str(e))
        return None

    async def delete_legbot_task(self, task_id: str) -> None:
        """Remove a LegBot dispatch's tracking record -- called once this
        process has handled the dispatch's outcome itself (success, a
        normal failure, or a raised exception the caller goes on to handle),
        so the recovery sweep never needs to look at it. Never raises: a
        failed delete just means the record outlives its usefulness until
        its TTL expires, not a correctness problem for the dispatch itself.
        """
        if not self._client:
            return
        try:
            await self._client.delete(f"{self.LEGBOT_TASK_PREFIX}{task_id}")
        except Exception as e:
            logger.error("Redis: failed to delete legbot task", task_id=task_id, error=str(e))

    async def get_all_legbot_task_ids(self) -> list[str]:
        """List every currently-tracked LegBot task_id, for the recovery
        sweep to check. Same KEYS-based enumeration _zombie_sync_watchdog
        already uses for SYNC_TASK_PREFIX -- consistent with the existing
        pattern rather than a new scanning mechanism, and this namespace is
        a small working set (in-flight dispatches only, not a permanent
        log), not the large keyspace KEYS is normally risky against.
        """
        if not self._client:
            return []
        try:
            keys = await self._client.keys(f"{self.LEGBOT_TASK_PREFIX}*")
            return [
                (k.decode() if isinstance(k, bytes) else k).removeprefix(self.LEGBOT_TASK_PREFIX)
                for k in keys
            ]
        except Exception as e:
            logger.error("Redis: failed to list legbot tasks", error=str(e))
            return []

    # -- Sync checkpoint tracking --

    async def add_sync_checkpoint(self, task_id: str, item_id: str):
        """Record a completed item ID for a sync task (SADD + TTL refresh)."""
        if not self._client:
            return
        try:
            key = f"{SYNC_CHECKPOINT_PREFIX}{task_id}"
            await self._client.sadd(key, item_id)
            await self._client.expire(key, SYNC_CHECKPOINT_TTL)
        except Exception as e:
            logger.error("Redis: failed to add sync checkpoint", task_id=task_id, error=str(e))

    async def get_sync_checkpoints(self, task_id: str) -> set[str]:
        """Get all completed item IDs for a sync task."""
        if not self._client:
            return set()
        try:
            return await self._client.smembers(f"{SYNC_CHECKPOINT_PREFIX}{task_id}")
        except Exception as e:
            logger.error("Redis: failed to get sync checkpoints", task_id=task_id, error=str(e))
            return set()

    async def copy_sync_checkpoints(self, from_task_id: str, to_task_id: str) -> int:
        """Copy checkpoints from a previous task to a new one for resume.

        Returns the number of checkpoints copied.
        """
        if not self._client:
            return 0
        try:
            src_key = f"{SYNC_CHECKPOINT_PREFIX}{from_task_id}"
            dst_key = f"{SYNC_CHECKPOINT_PREFIX}{to_task_id}"
            # COPY command (Redis 6.2+). Fall back to SUNIONSTORE if unavailable.
            try:
                await self._client.copy(src_key, dst_key, replace=True)
            except Exception:
                await self._client.sunionstore(dst_key, src_key)
            await self._client.expire(dst_key, SYNC_CHECKPOINT_TTL)
            count = await self._client.scard(dst_key)
            return count
        except Exception as e:
            logger.error(
                "Redis: failed to copy sync checkpoints",
                from_task_id=from_task_id,
                to_task_id=to_task_id,
                error=str(e),
            )
            return 0

    # -- Active jurisdictions tracking --

    async def add_active_jurisdiction(self, code: str):
        """Register a jurisdiction as actively tracked."""
        if not self._client:
            return
        try:
            await self._client.sadd(ACTIVE_JURISDICTIONS_KEY, code.upper())
        except Exception as e:
            logger.warning("Redis: failed to add active jurisdiction", code=code, error=str(e))

    async def get_active_jurisdictions(self) -> set[str]:
        """Get all actively tracked jurisdictions."""
        if not self._client:
            return set()
        try:
            return await self._client.smembers(ACTIVE_JURISDICTIONS_KEY)
        except Exception as e:
            logger.warning("Redis: failed to get active jurisdictions", error=str(e))
            return set()

    # -- Bill version tracking --

    async def set_bill_version(
        self, webflow_id: str, version_data: dict, *, persistent: bool = False, only_if_absent: bool = False
    ) -> bool:
        """Store last-ingested version info for a bill.

        Args:
            webflow_id: cache key suffix -- the Webflow item ID for the legacy path, the bare
                `ocd_bill_id` for the SYNC-83 knowledge-base path (same prefix, disjoint keys)
            version_data: Dict with version_date, version_note, text_url, media_type, last_checked
            persistent: no expiry (SYNC-95). The knowledge-base path sets it: its entries are the
                record of which bills are embedded, so they must not age out after 90 days (an
                aged-out entry would make an untouched, already-embedded bill look never embedded).
            only_if_absent: write only when no entry exists (one atomic SET NX), so a record another
                writer created in the meantime is never replaced (SYNC-95's "nothing to embed" marker).

        Returns True when the value was written; False when Redis is down, the write failed, or (with
        `only_if_absent`) an entry already existed (legacy callers ignore it; SYNC-83 needs to know).
        """
        if not self._client:
            return False
        try:
            written = await self._client.set(
                f"{BILL_VERSION_PREFIX}{webflow_id}",
                json.dumps(version_data),
                ex=None if persistent else BILL_VERSION_TTL,
                nx=only_if_absent,
            )
            return bool(written) if only_if_absent else True
        except Exception as e:
            logger.error("Redis: failed to set bill version", webflow_id=webflow_id, error=str(e))
            return False

    async def find_unrecorded_bill_versions(
        self, ids: list[str], *, persist_expiring: bool = True
    ) -> list[str] | None:
        """SYNC-95: of the bare `ocd_bill_id`s in `ids`, those with no `ddp:bill_version:<id>` entry,
        i.e. bills the knowledge-base embedder has no record of. Order is kept.

        Returns None (never an empty or full list) when Redis is down or a read failed, so a caller
        cannot mistake an outage for "nothing is embedded" and re-embed everything.

        Entries that exist but still carry the legacy 90-day expiry (written before the knowledge-base
        path made them persistent) are made persistent in the same pass: this cache is the record, and
        it must not decay into false "never embedded" answers. `persist_expiring=False` (a dry run) only
        reads."""
        if not self._client:
            return None
        missing: list[str] = []
        try:
            for start in range(0, len(ids), 1000):
                chunk = ids[start:start + 1000]
                async with self._client.pipeline(transaction=False) as pipe:
                    for bill_id in chunk:
                        pipe.ttl(f"{BILL_VERSION_PREFIX}{bill_id}")
                    ttls = await pipe.execute()
                expiring = []
                for bill_id, ttl in zip(chunk, ttls):
                    if ttl == -2:  # no such key
                        missing.append(bill_id)
                    elif ttl >= 0:  # has an expiry (-1 means it already has none)
                        expiring.append(bill_id)
                if expiring and persist_expiring:
                    # A key that expired since the TTL read just makes PERSIST a no-op; the next pass
                    # finds it missing, which is the right answer for it.
                    async with self._client.pipeline(transaction=False) as pipe:
                        for bill_id in expiring:
                            pipe.persist(f"{BILL_VERSION_PREFIX}{bill_id}")
                        await pipe.execute()
        except Exception as e:  # noqa: BLE001 -- unknown, not 'all missing': the caller skips the pass
            logger.error("Redis: failed to check bill version records", error=str(e))
            return None
        return missing

    async def get_bill_versions(self, ids: list[str]) -> dict[str, dict | None] | None:
        """SYNC-95: `get_bill_version` for many bare `ocd_bill_id`s in a pipelined read. A missing or
        unparsable entry is None for that id; the whole result is None (never a dict of Nones) when
        Redis is down or a read failed, so an outage cannot look like "nothing is recorded"."""
        if not self._client:
            return None
        found: dict[str, dict | None] = {}
        try:
            for start in range(0, len(ids), 1000):
                chunk = ids[start:start + 1000]
                async with self._client.pipeline(transaction=False) as pipe:
                    for bill_id in chunk:
                        pipe.get(f"{BILL_VERSION_PREFIX}{bill_id}")
                    raws = await pipe.execute()
                for bill_id, raw in zip(chunk, raws):
                    try:
                        value = json.loads(raw) if raw else None
                    except ValueError:
                        value = None
                    found[bill_id] = value if isinstance(value, dict) else None
        except Exception as e:  # noqa: BLE001
            logger.error("Redis: failed to read bill version records", error=str(e))
            return None
        return found

    async def get_bill_version(self, webflow_id: str) -> dict | None:
        """Retrieve last-ingested version info for a bill.

        Args:
            webflow_id: Webflow item ID for the bill

        Returns:
            Dict with version info or None if not cached/unavailable
        """
        if not self._client:
            return None
        try:
            data = await self._client.get(f"{BILL_VERSION_PREFIX}{webflow_id}")
            if data:
                return json.loads(data)
        except Exception as e:
            logger.error("Redis: failed to get bill version", webflow_id=webflow_id, error=str(e))
        return None

    # -- LegBot full sweep (SYNC-281) --

    async def get_legbot_full_sweep(self, jurisdiction: str, session: str) -> str | None:
        """ISO timestamp of the last finished full sweep of this session, or None (never, or Redis could not be read)."""
        if not self._client:
            return None
        try:
            value = await self._client.get(f"{LEGBOT_FULL_SWEEP_PREFIX}{jurisdiction.upper()}:{session.upper()}")
            return value.decode() if isinstance(value, bytes) else value
        except Exception as e:
            logger.error("Redis: failed to get legbot full sweep", jurisdiction=jurisdiction, session=session, error=str(e))
            return None

    async def set_legbot_full_sweep(self, jurisdiction: str, session: str, iso_timestamp: str) -> bool:
        if not self._client:
            return False
        try:
            await self._client.set(f"{LEGBOT_FULL_SWEEP_PREFIX}{jurisdiction.upper()}:{session.upper()}", iso_timestamp)
            return True
        except Exception as e:
            logger.error("Redis: failed to set legbot full sweep", jurisdiction=jurisdiction, session=session, error=str(e))
            return False

    # -- Periodic full walk (SYNC-294) --

    async def get_full_walk_done(self, jurisdiction: str) -> str | None:
        """ISO time of the last finished periodic full walk of this state, or None (never, or Redis could not be read)."""
        if not self._client:
            return None
        try:
            value = await self._client.get(f"{FULL_WALK_DONE_PREFIX}{jurisdiction.lower()}")
            return value.decode() if isinstance(value, bytes) else value
        except Exception as e:
            logger.error("Redis: failed to get full walk stamp", jurisdiction=jurisdiction, error=str(e))
            return None

    async def set_full_walk_done(self, jurisdiction: str, iso_timestamp: str) -> bool:
        if not self._client:
            return False
        try:
            await self._client.set(f"{FULL_WALK_DONE_PREFIX}{jurisdiction.lower()}", iso_timestamp)
            return True
        except Exception as e:
            logger.error("Redis: failed to set full walk stamp", jurisdiction=jurisdiction, error=str(e))
            return False

    async def claim_full_walk_slot(self, jurisdiction: str, spacing_s: int) -> bool:
        """Take the one walk-start slot for `spacing_s` seconds (SET NX EX). False when another walk started inside the window,
        and False when Redis cannot answer: a walk is optional, so it fails closed."""
        if not self._client:
            return False
        try:
            return bool(await self._client.set(FULL_WALK_SLOT_KEY, jurisdiction.lower(), nx=True, ex=max(int(spacing_s), 1)))
        except Exception as e:
            logger.error("Redis: failed to claim the full walk slot", jurisdiction=jurisdiction, error=str(e))
            return False

    # -- Knowledge-base embedding watermark (SYNC-83) --

    async def get_kb_embed_watermark(self, jurisdiction: str) -> str | None:
        """ISO timestamp of the last embedding run for `jurisdiction` that left nothing undone."""
        if not self._client:
            return None
        try:
            value = await self._client.get(f"{KB_EMBED_WATERMARK_PREFIX}{jurisdiction.lower()}")
            return value.decode() if isinstance(value, bytes) else value
        except Exception as e:
            logger.error("Redis: failed to get kb embed watermark", jurisdiction=jurisdiction, error=str(e))
            return None

    async def set_kb_embed_watermark(self, jurisdiction: str, iso_timestamp: str) -> bool:
        if not self._client:
            return False
        try:
            await self._client.set(
                f"{KB_EMBED_WATERMARK_PREFIX}{jurisdiction.lower()}",
                iso_timestamp,
                ex=KB_EMBED_WATERMARK_TTL,
            )
            return True
        except Exception as e:
            logger.error("Redis: failed to set kb embed watermark", jurisdiction=jurisdiction, error=str(e))
            return False

    # -- Knowledge-base backfill checkpoint (SYNC-90) --

    async def get_kb_backfill_checkpoint(self, jurisdiction: str, stage: str) -> dict | None:
        """The stored checkpoint for one jurisdiction and backfill stage, or None."""
        if not self._client:
            return None
        try:
            value = await self._client.get(f"{KB_BACKFILL_CHECKPOINT_PREFIX}{jurisdiction.lower()}:{stage}")
            if value is None:
                return None
            data = json.loads(value.decode() if isinstance(value, bytes) else value)
            return data if isinstance(data, dict) else None
        except Exception as e:
            logger.error("Redis: failed to get kb backfill checkpoint", jurisdiction=jurisdiction,
                         stage=stage, error=str(e))
            return None

    async def set_kb_backfill_checkpoint(self, jurisdiction: str, stage: str, data: dict) -> bool:
        if not self._client:
            return False
        try:
            await self._client.set(
                f"{KB_BACKFILL_CHECKPOINT_PREFIX}{jurisdiction.lower()}:{stage}",
                json.dumps(data),
                ex=KB_BACKFILL_CHECKPOINT_TTL,
            )
            return True
        except Exception as e:
            logger.error("Redis: failed to set kb backfill checkpoint", jurisdiction=jurisdiction,
                         stage=stage, error=str(e))
            return False

    async def delete_kb_backfill_checkpoint(self, jurisdiction: str, stage: str) -> bool:
        """Forget a stage's checkpoint, so the next run walks it from the start (`restart`)."""
        if not self._client:
            return False
        try:
            await self._client.delete(f"{KB_BACKFILL_CHECKPOINT_PREFIX}{jurisdiction.lower()}:{stage}")
            return True
        except Exception as e:
            logger.error("Redis: failed to delete kb backfill checkpoint", jurisdiction=jurisdiction,
                         stage=stage, error=str(e))
            return False

    # -- Bill status cache (Flow 1: OpenStates → Webflow CMS) --

    async def set_bill_status(self, webflow_id: str, status_data: dict):
        """Cache the last-synced Webflow status fields for a bill.

        Args:
            webflow_id: Webflow item ID
            status_data: Dict with status, status_date, status_chamber, gov_url, last_synced
        """
        if not self._client:
            return
        try:
            await self._client.set(
                f"{BILL_STATUS_PREFIX}{webflow_id}",
                json.dumps(status_data),
                ex=BILL_STATUS_TTL,
            )
        except Exception as e:
            logger.error("Redis: failed to set bill status", webflow_id=webflow_id, error=str(e))

    async def get_bill_status(self, webflow_id: str) -> dict | None:
        """Get cached Webflow status fields for a bill.

        Args:
            webflow_id: Webflow item ID

        Returns:
            Dict with cached status fields or None
        """
        if not self._client:
            return None
        try:
            data = await self._client.get(f"{BILL_STATUS_PREFIX}{webflow_id}")
            if data:
                return json.loads(data)
        except Exception as e:
            logger.error("Redis: failed to get bill status", webflow_id=webflow_id, error=str(e))
        return None

    # -- Flow run status tracking --

    async def set_flow_status(self, flow_name: str, status_data: dict):
        """Record a flow run's outcome.

        Args:
            flow_name: Flow identifier (e.g. 'daily_bill_sync', 'webflow_status')
            status_data: Dict with started_at, completed_at, status, results, etc.
        """
        if not self._client:
            return
        try:
            await self._client.set(
                f"{FLOW_STATUS_PREFIX}{flow_name}",
                json.dumps(status_data),
                ex=FLOW_STATUS_TTL,
            )
        except Exception as e:
            logger.error("Redis: failed to set flow status", flow_name=flow_name, error=str(e))

    async def get_flow_status(self, flow_name: str) -> dict | None:
        """Get last run status for a flow.

        Args:
            flow_name: Flow identifier

        Returns:
            Dict with flow run status or None
        """
        if not self._client:
            return None
        try:
            data = await self._client.get(f"{FLOW_STATUS_PREFIX}{flow_name}")
            if data:
                return json.loads(data)
        except Exception as e:
            logger.error("Redis: failed to get flow status", flow_name=flow_name, error=str(e))
        return None

    # -- Flow run history tracking (rolling window, OPEN-22 AC0) --
    #
    # set_flow_status/get_flow_status above is a plain SET/GET that every weekly run
    # overwrites -- there is no history to check a sustained pattern against. Deliberately
    # additive rather than changing that primitive in place: it has other callers
    # (scheduler.py's daily_bill_sync/webflow_status, openstates_archive.py, votebot_eval.py,
    # health.py's status-page read) this module has no way to verify the full blast radius
    # of, so a capped rolling-history list lives under its own key instead.

    RUN_HISTORY_PREFIX = "ddp:flow_history:"
    RUN_HISTORY_TTL = 86400 * 30  # 30 days -- comfortable margin over the weekly cadence this
    # exists for (a window of the last 3-4 runs), so a slow/delayed run doesn't age out early.

    # OPEN-140: the runtime scrape cadence per jurisdiction. Redis is the source of truth and the
    # YAML value is a floor, so an absent or unreadable key is not a failure -- it means "use the
    # configured cadence", which is what resolve_cadence() does with None. Deliberately NO TTL:
    # an expiry would silently demote a jurisdiction back to its floor, which is precisely the
    # unattended demotion OPEN-140 refuses to do on purpose.
    CADENCE_PREFIX = "ddp:scrape_cadence:"

    async def get_scrape_cadence(self, jurisdiction: str) -> str | None:
        """Runtime cadence override for a jurisdiction, or None if there isn't one.

        None on any failure, deliberately: the caller floors it at the configured cadence, so a
        Redis outage degrades to sync_schedule.yaml rather than to an unscheduled jurisdiction.
        """
        if not self._client:
            return None
        try:
            v = await self._client.get(f"{self.CADENCE_PREFIX}{jurisdiction}")
            return v.decode() if isinstance(v, bytes) else v
        except Exception as e:
            logger.error(
                "Redis: failed to read scrape cadence", jurisdiction=jurisdiction, error=str(e)
            )
            return None

    async def set_scrape_cadence(self, jurisdiction: str, cadence: str) -> bool:
        """Record a runtime cadence override. Returns whether it was actually stored.

        The boolean matters: a caller that has just decided to escalate needs to know the
        decision did not persist, or it will re-decide and re-log it every review.

        Rejects a value the reader would not recognise. resolve_cadence() would floor junk at the
        configured cadence anyway, so this is not a safety fix -- it is so that a successful write
        means something, and so a typo surfaces at the write rather than as a jurisdiction quietly
        sitting at its floor with an override that looks present.
        """
        if cadence not in ("nightly", "weekly"):
            logger.error(
                "Redis: refusing to store an unrecognised scrape cadence",
                jurisdiction=jurisdiction,
                cadence=cadence,
            )
            return False
        if not self._client:
            return False
        try:
            await self._client.set(f"{self.CADENCE_PREFIX}{jurisdiction}", cadence)
            return True
        except Exception as e:
            logger.error(
                "Redis: failed to write scrape cadence",
                jurisdiction=jurisdiction,
                cadence=cadence,
                error=str(e),
            )
            return False

    async def append_run_history(
        self, flow_name: str, jurisdiction: str, record: dict, max_len: int = 20
    ) -> None:
        """Append one run's outcome to a capped rolling history (Redis List: RPUSH + LTRIM).

        Args:
            flow_name: Flow identifier (e.g. 'openstates_scrape')
            jurisdiction: Jurisdiction code the record is for (e.g. 'mi')
            record: JSON-serializable outcome, e.g. {"timestamp": ..., "success": bool,
                "failure_reason": str | None}
            max_len: Cap on retained history length (oldest entries drop off first)
        """
        if not self._client:
            return
        try:
            key = f"{self.RUN_HISTORY_PREFIX}{flow_name}:{jurisdiction}"
            await self._client.rpush(key, json.dumps(record))
            await self._client.ltrim(key, -max_len, -1)
            await self._client.expire(key, self.RUN_HISTORY_TTL)
        except Exception as e:
            logger.error(
                "Redis: failed to append run history",
                flow_name=flow_name,
                jurisdiction=jurisdiction,
                error=str(e),
            )

    async def get_run_history(self, flow_name: str, jurisdiction: str) -> list[dict]:
        """Get the rolling history of past run outcomes for a jurisdiction, oldest first.

        Returns:
            List of previously-appended records (empty list if none/unavailable)
        """
        if not self._client:
            return []
        try:
            key = f"{self.RUN_HISTORY_PREFIX}{flow_name}:{jurisdiction}"
            raw = await self._client.lrange(key, 0, -1)
            return [json.loads(r) for r in raw]
        except Exception as e:
            logger.error(
                "Redis: failed to get run history",
                flow_name=flow_name,
                jurisdiction=jurisdiction,
                error=str(e),
            )
            return []


# Singleton
_redis_store: Optional[RedisStore] = None


def get_redis_store() -> RedisStore:
    """Get the singleton RedisStore instance."""
    global _redis_store
    if _redis_store is None:
        _redis_store = RedisStore()
    return _redis_store


# -- The per-state pipeline lock (SYNC-153) --
#
# One run per state at a time, whoever starts it: the scheduled `openstates_scrape_<state>` job, a manual scrape trigger,
# or a manual archive trigger. APScheduler's max_instances=1 only covers the scheduler; a manual trigger calls the
# pipeline directly, so the lock lives here. One key per state, spelled the archive way (`usa` -> `us`), so a US scrape and
# a manual US archive contend for the same lock. Taken with a random token (SET NX EX), released only by its owner (a
# compare-and-delete script), and every lock is cleared when ddp-sync starts (one scheduler instance runs, so nothing
# survives a restart), which is what makes the long TTL (the pipeline's worst case) safe.
#
# Redis down: the lock fails OPEN (logged), like every other Redis use in this service: a scrape or archive must not stop
# because the lock store is unavailable. The scheduler's max_instances=1 still stops it starting a state twice.

PIPELINE_LOCK_PREFIX = "ddp:pipeline_lock:"
# Returned by acquire_state_lock when Redis cannot answer: "go ahead, nothing to release". Falsy, so release skips it.
NO_LOCK = ""
_RELEASE_SCRIPT = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end"
_EXTEND_SCRIPT = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('expire', KEYS[1], ARGV[2]) else return 0 end"
# A manual trigger takes the lock with this short TTL before it answers; the run it starts extends the lock to the
# pipeline's full TTL as its first step. If that run never starts (the response or the background task failed while the
# process lives on), the lock frees itself within 15 minutes instead of blocking the state for days (pm-review round 2).
HANDOFF_TTL_S = 900


def state_lock_key(jurisdiction: str) -> str:
    from ddp_sync.pipelines.openstates_archive import _archive_jurisdiction_code

    return f"{PIPELINE_LOCK_PREFIX}{_archive_jurisdiction_code(str(jurisdiction).strip().lower())}"


async def acquire_state_lock(jurisdiction: str, ttl_s: int, owner: str | None = None) -> str | None:
    """Take the state's lock now. The token when taken, None when another run holds it, NO_LOCK ("") when Redis cannot
    answer (fail open, logged). The manual triggers call this BEFORE they answer, so a 202 always means the run owns it.
    `owner` (SYNC-207: a resumed run's name, so `ddp-sync status` shows whose lock it is) is the token; default a random one."""
    import uuid

    client = get_redis_store()._client
    if client is None:
        logger.warning("pipeline_lock_unavailable_proceeding", jurisdiction=jurisdiction, reason="redis not connected")
        return NO_LOCK
    token = owner or uuid.uuid4().hex
    try:
        ok = await client.set(state_lock_key(jurisdiction), token, nx=True, ex=max(int(ttl_s), 1))
    except Exception as e:  # noqa: BLE001 -- fail open: a lock-store outage must not stop a scrape or archive
        logger.warning("pipeline_lock_unavailable_proceeding", jurisdiction=jurisdiction, error=str(e))
        return NO_LOCK
    return token if ok else None


async def extend_state_lock(jurisdiction: str, token: str, ttl_s: int) -> bool | None:
    """Set the lock's TTL to `ttl_s` if `token` still owns it: True when it does, False when it does not (expired or
    taken by another run), None when Redis cannot answer (the caller fails open, as acquire does)."""
    client = get_redis_store()._client
    if client is None:
        return None
    try:
        return bool(await client.eval(_EXTEND_SCRIPT, 1, state_lock_key(jurisdiction), token, max(int(ttl_s), 1)))
    except Exception as e:  # noqa: BLE001
        logger.warning("pipeline_lock_extend_failed_proceeding", jurisdiction=jurisdiction, error=str(e))
        return None


async def release_state_lock(jurisdiction: str, token: str | None) -> None:
    """Release the lock if `token` still owns it. Never raises: a failed release is logged (the TTL and the startup
    clear free the key) and must not replace the run's real outcome."""
    if not token:
        return
    try:
        client = get_redis_store()._client
        if client is not None:
            await client.eval(_RELEASE_SCRIPT, 1, state_lock_key(jurisdiction), token)
    except Exception as e:  # noqa: BLE001
        logger.error("pipeline_lock_release_failed", jurisdiction=jurisdiction, error=str(e))


@asynccontextmanager
async def state_lock(jurisdiction: str, ttl_s: int, token: str | None = None):
    """Hold the state's lock for a block; yields whether this run may go ahead. With `token` the caller took it before
    (a manual trigger, with HANDOFF_TTL_S): this first confirms the token still owns it and extends it to `ttl_s`; a
    token that no longer owns it means another run may hold the state, so the block must not run. Without, it takes it."""
    if token is None:
        token = await acquire_state_lock(jurisdiction, ttl_s)
    elif token and await extend_state_lock(jurisdiction, token, ttl_s) is False:
        logger.error("pipeline_lock_handoff_lost", jurisdiction=jurisdiction)
        yield False
        return
    try:
        yield token is not None
    finally:
        await release_state_lock(jurisdiction, token)


async def clear_state_locks() -> int:
    """Delete every pipeline lock. Called once at ddp-sync startup, before the scheduler starts: a lock left by a run
    that died with the previous process would otherwise block its state until the TTL ran out. Never raises."""
    client = get_redis_store()._client
    if client is None:
        return 0
    try:
        keys = [k async for k in client.scan_iter(match=f"{PIPELINE_LOCK_PREFIX}*")]
        if keys:
            await client.delete(*keys)
        logger.info("pipeline_locks_cleared_at_startup", count=len(keys))
        return len(keys)
    except Exception as e:  # noqa: BLE001 -- startup must not fail on this
        logger.error("pipeline_locks_clear_failed", error=str(e))
        return 0


# SYNC-160: `connect()` used to run once, at startup. On 2026-11-13 the Mac rebooted and ddp-sync came
# up 49 s before its Redis container; it stayed without Redis for 1.5 days and refused every
# scraper-triggered LegBot run with 503 (redis_unavailable), and nothing alerted. While Redis is
# missing, retry every RECONNECT_INTERVAL_SECONDS; send one operator alert if it is still missing
# after RECONNECT_ALERT_AFTER_SECONDS (a container a minute late is not worth one). Once connected,
# clear the pipeline locks as startup would have (SYNC-153). A Redis that drops AFTER connecting is
# not this loop's concern: redis.asyncio reconnects an existing client on the next command.
RECONNECT_INTERVAL_SECONDS = 30
RECONNECT_ALERT_AFTER_SECONDS = 300


async def reconnect_until_available(
    *,
    interval: float = RECONNECT_INTERVAL_SECONDS,
    alert_after: float = RECONNECT_ALERT_AFTER_SECONDS,
    clock=time.monotonic,
) -> None:
    """Retry `connect()` until Redis answers; returns at once if it already did. Started as a
    background task from app.py's lifespan. Never raises, apart from cancellation at shutdown."""
    store = get_redis_store()
    started = clock()
    alerted = False
    while store._client is None:
        await asyncio.sleep(interval)
        await store.connect()
        if store._client is not None:
            from ddp_sync.services import run_pause  # SYNC-212: first, before any run can be accepted

            await run_pause.restore()
            await clear_state_locks()
            # SYNC-179: and what start-up would have done for the previous process's LegBot session runs
            from ddp_sync.pipelines.scraper_triggered_legbot import (
                stop_previous_process_session_runs,
            )

            await stop_previous_process_session_runs()
            logger.info("redis_reconnected", waited_seconds=round(clock() - started))
            return
        if not alerted and clock() - started >= alert_after:
            alerted = True
            from ddp_sync.slack_alerts import post_alert

            try:
                await asyncio.to_thread(
                    post_alert,
                    "ddp-sync has had no Redis since it started "
                    f"({round((clock() - started) / 60)} min). Until it connects, scraper-triggered "
                    "LegBot runs are refused, and the Slack citation pull and in-flight Fargate "
                    f"tracking do not run. Retrying every {int(interval)} s; restarting ddp-sync "
                    "is not needed once Redis is up.",
                    source="redis_store.unavailable",
                    dedupe_key="ddp-sync-redis-unavailable",
                )
            except Exception as e:  # noqa: BLE001 -- the alert must never stop the retries
                logger.error("redis_unavailable_alert_failed", error=str(e))
