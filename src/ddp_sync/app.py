"""DDP-Sync FastAPI application."""

import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from logging.handlers import TimedRotatingFileHandler

import structlog
from fastapi import FastAPI

from ddp_sync.config import get_settings

logger = logging.getLogger(__name__)

API_PREFIX = "/ddp-sync/v1"


def _configure_logging(level_name: str, log_file: str = "", backup_days: int = 14) -> None:
    """Root logging, plus SYNC-68: keep httpx's and httpcore's own request logging off.

    httpx logs `HTTP Request: GET <full url> "HTTP/1.1 200 OK"` at INFO for every call, and a url that
    carries a credential in its query string (`apikey=`) writes that credential into every log sink,
    including the host's Docker logs and anything an operator tails. Found live 2026-09-16 and again
    2026-10-06. This is the immediate stop for that logger only; moving the key out of every url into a header
    is the root-cause fix (SYNC-68's second PR), because a url can reach a log by other routes too.

    SYNC-283: with `log_file` set, every line goes to that file, rotated at midnight with `backup_days` old files kept (a
    count of days, not of bytes, so "14 days on disk" holds however busy a day is). The pipelines log through structlog, whose
    default prints straight to stdout and never reaches the root logger, so structlog is pointed at the standard library
    here too, or the file would hold none of the run lines. Empty `log_file` changes nothing."""
    handlers = None
    if log_file:
        os.makedirs(os.path.dirname(os.path.abspath(log_file)), exist_ok=True)
        handlers = [TimedRotatingFileHandler(log_file, when="midnight", backupCount=max(1, backup_days), encoding="utf-8")]
    logging.basicConfig(
        level=getattr(logging, level_name.upper(), logging.INFO),
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
        handlers=handlers,
        force=bool(log_file),  # basicConfig does nothing when the root logger already has a handler; the file must be installed
    )
    if log_file:
        structlog.configure(
            processors=[structlog.contextvars.merge_contextvars, structlog.processors.StackInfoRenderer(),
                        structlog.dev.set_exc_info, structlog.dev.ConsoleRenderer(colors=False)],
            logger_factory=structlog.stdlib.LoggerFactory(),
        )
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: connect Redis, start scheduler. Shutdown: stop scheduler, disconnect."""
    settings = get_settings()

    _configure_logging(settings.log_level, settings.log_file, settings.log_backup_days)

    # Connect Redis
    from ddp_sync.services.redis_store import get_redis_store
    redis_store = get_redis_store()
    await redis_store.connect()
    # SYNC-212: a pause the previous process left on stays on, restored before any run can start.
    from ddp_sync.services import run_pause
    await run_pause.restore()
    # SYNC-153: no run survives a restart, so no per-state pipeline lock may either.
    from ddp_sync.services.redis_store import clear_state_locks, reconnect_until_available
    await clear_state_locks()
    # SYNC-178: whatever the previous process was running when it stopped shows in `ddp-sync status` as
    # "stopped by a restart" (before the scheduler starts, so nothing of this process's own is swept).
    from ddp_sync.services import activity
    await activity.sweep_restart_leftovers()
    # SYNC-179: the previous process's background LegBot session runs ended with it: their records stop saying "running"
    # and their per-session locks are released, so a resend for the same state is accepted at once.
    from ddp_sync.pipelines.scraper_triggered_legbot import (
        stop_previous_process_session_runs,
    )

    await stop_previous_process_session_runs()
    # SYNC-160: if Redis was not up yet, keep retrying (and alert once) instead of running without
    # it until the next restart. Returns at once when the connect above succeeded.
    redis_reconnect_task = asyncio.create_task(reconnect_until_available())

    # Start scheduler (unconditionally — single worker, no leader election)
    from ddp_sync.scheduler import UpdateScheduler, UpdateSchedulerFactory
    scheduler = UpdateSchedulerFactory.get_instance(settings)
    scheduler.start()
    logger.info(
        "Scheduler started with %d jobs",
        len(scheduler.scheduler.get_jobs()),
    )

    # Pre-warm the congress-legislators YAML cache so the first
    # /trigger/legislator-bio-sync request doesn't pay a cold-start parse
    # penalty (~55s for the 8.6 MB historical file). Fire-and-forget; the
    # bio-sync orchestrator awaits warm_cache() defensively, which is
    # idempotent and will be done by the time the first trigger fires.
    # See PLAN-legislator-bio-sync.md round-6 fixes.
    from ddp_sync.services.congress_legislators import (
        CongressLegislatorsSource,
    )
    bio_sync_source = CongressLegislatorsSource()
    app.state.congress_legislators = bio_sync_source
    bio_warm_task = asyncio.create_task(
        _prewarm_congress_legislators(bio_sync_source)
    )

    # Start zombie watchdog (simplified — no leader gating)
    watchdog_task = asyncio.create_task(_zombie_sync_watchdog(redis_store))

    # SYNC-224: a stalled event loop (the whole process, scheduler included, stood still for 6 h 15 min on 2026-12-02) is
    # noticed from a thread outside it: every thread's stack goes to the log and one operator alert names where it is stuck.
    from ddp_sync.services.loop_guard import LoopMonitor
    loop_monitor = LoopMonitor()
    await loop_monitor.start()

    # OPEN-251: resume any Fargate scrape+load jobs a previous ddp-sync process left
    # in-flight when it was restarted or crashed mid-wait/mid-load. A normal run always
    # clears its own record when it finishes (success or failure) — see
    # cloud_scrape_trigger.py's inflight_fargate_jobs usage — so anything still present
    # here was orphaned, not a job still being watched by anyone else. Fire-and-forget:
    # each resumed job runs on its own background thread and this never blocks startup.
    from ddp_sync.pipelines.cloud_scrape_trigger import reconcile_inflight_fargate_jobs
    from ddp_sync.pipelines.scraper_triggered_legbot import no_resume_seen
    reconciled = reconcile_inflight_fargate_jobs()
    if reconciled and no_resume_seen():
        # SYNC-274: a restart meant to STOP what ran: its cleanup (stopping the old tasks) is finished before start-up goes on, so
        # nothing new can start beside a task still being stopped; bounded, a hung AWS call must not hold start-up for ever.
        await asyncio.wait(reconciled, timeout=120)

    # SYNC-286: if `ddp-sync restart` stopped the previous process, take its pause off and check that no run turned lost.
    from ddp_sync.services import safe_restart
    await safe_restart.finish_after_start()

    yield

    # Shutdown
    await loop_monitor.stop()
    watchdog_task.cancel()
    bio_warm_task.cancel()
    redis_reconnect_task.cancel()
    for t in (watchdog_task, bio_warm_task, redis_reconnect_task):
        try:
            await t
        except asyncio.CancelledError:
            pass
    scheduler.stop()
    await redis_store.disconnect()
    logger.info("DDP-Sync shutdown complete")


async def _prewarm_congress_legislators(source) -> None:
    """Background task to warm the congress-legislators YAML cache at startup.

    Errors are logged but never raised — startup must succeed even if the
    unitedstates.github.io endpoint is transiently down. The bio-sync
    orchestrator will retry the warm on its next call.
    """
    try:
        await source.warm_cache()
        logger.info("Congress-legislators cache pre-warm complete")
    except Exception as e:  # noqa: BLE001
        logger.warning(
            "Congress-legislators pre-warm failed; bio-sync will retry on demand",
            extra={"error": str(e)},
        )


async def _zombie_sync_watchdog(redis_store):
    """Poll for stale sync tasks every 30 minutes.

    SYNC-61: also sweeps ddp:legbot:task:* on the same cadence, reusing this
    loop rather than standing up a second watchdog for it -- see
    recover_stale_legbot_dispatches' own docstring for what that sweep does.
    That function never raises (per-task failures are logged and left for
    the next sweep), but it's still wrapped in the same try/except as the
    sync-task check below so one misbehaving sweep can never kill this loop.
    """
    from ddp_sync.pipelines.bill_artifact_generation import (
        recover_stale_legbot_dispatches,
    )

    while True:
        try:
            await asyncio.sleep(1800)
            await _check_and_resume_stale_syncs(redis_store)
            legbot_counts = await recover_stale_legbot_dispatches()
            if legbot_counts["checked"]:
                logger.info(f"LegBot dispatch recovery sweep: {legbot_counts}")
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Watchdog error: {e}")


async def _check_and_resume_stale_syncs(
    redis_store, stale_threshold=300, max_retries=3
):
    """Detect zombie tasks and auto-resume.

    Checks all running tasks. If a task's last_heartbeat is older than
    stale_threshold seconds, it's considered stale (likely killed by OOM
    or crash). Auto-resumes with checkpoint copy up to max_retries times.
    """
    from ddp_sync.api.routes.sync_unified import (
        _background_tasks,
        _run_batch_sync_background,
    )
    from ddp_sync.sync import ContentType, SyncOptions

    try:
        # Scan for running tasks
        if not redis_store._client:
            return

        task_keys = await redis_store._client.keys("ddp:sync:task:*")

        for key in task_keys:
            task_id_str = key.decode().split(":")[-1]
            task_data = await redis_store.get_sync_task(task_id_str)
            if not task_data or task_data.get("status") != "running":
                continue

            # Check heartbeat freshness
            last_heartbeat = task_data.get("last_heartbeat")
            if not last_heartbeat:
                continue

            heartbeat_time = datetime.fromisoformat(last_heartbeat)
            age = (datetime.now(timezone.utc) - heartbeat_time).total_seconds()

            if age < stale_threshold:
                continue  # Still alive

            task_id = task_data["task_id"]
            retry_count = task_data.get("retry_count", 0)

            if retry_count >= max_retries:
                logger.warning(
                    f"Task {task_id} exceeded max retries ({max_retries}), "
                    "marking permanently_failed"
                )
                await redis_store.set_sync_task(
                    task_id,
                    {
                        **task_data,
                        "status": "permanently_failed",
                        "error": f"Exceeded max retries after {retry_count} attempts",
                    },
                )
                continue

            # Auto-resume
            logger.warning(
                f"Stale task detected: {task_id} "
                f"(heartbeat {age:.0f}s ago, retry {retry_count + 1})"
            )

            # Mark old task as failed
            await redis_store.set_sync_task(
                task_id,
                {
                    **task_data,
                    "status": "failed",
                    "error": f"Stale heartbeat ({age:.0f}s), auto-resuming",
                },
            )

            # Create new task with checkpoint copy
            new_task_id = str(uuid.uuid4())
            saved_options = task_data.get("options", {})

            # Copy checkpoints from old task
            await redis_store.copy_sync_checkpoints(task_id, new_task_id)

            # Reconstruct content type
            content_type = ContentType(
                saved_options.get("content_type", "bill")
            )

            options = SyncOptions(
                task_id=new_task_id,
                resume_task_id=task_id,
            )

            # Register and start new background task
            new_task_data = {
                "task_id": new_task_id,
                "status": "running",
                "content_type": content_type.value,
                "retry_count": retry_count + 1,
                "resumed_from": task_id,
                "options": saved_options,
            }
            await redis_store.set_sync_task(new_task_id, new_task_data)

            task = asyncio.create_task(
                _run_batch_sync_background(new_task_id, content_type, options)
            )
            _background_tasks[new_task_id] = task

            logger.info(f"Auto-resumed stale task {task_id} -> {new_task_id}")

    except Exception as e:
        logger.error(f"Error checking stale syncs: {e}")


def create_app() -> FastAPI:
    app = FastAPI(
        title="DDP-Sync",
        description="Unified data pipeline service",
        version="0.1.0",
        lifespan=lifespan,
    )

    from ddp_sync.api.routes.health import router as health_router
    from ddp_sync.api.routes.sync_unified import router as sync_router
    from ddp_sync.api.routes.triggers import router as trigger_router

    app.include_router(health_router, prefix=API_PREFIX)
    app.include_router(sync_router, prefix=API_PREFIX)
    app.include_router(trigger_router, prefix=API_PREFIX)

    return app


app = create_app()
