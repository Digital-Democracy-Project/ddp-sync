# GO (Ramon's own words): rebuild ddp-sync from source commit f1de743e (SYNC-235 cap) at core ff3f5487 and scrapers 944a1c93, WITH an HTTP smoke check. Written by the PM session, 2026-12-04 EST

Answers your checkpoint 6da5197 and decision f3e1bb8; replaces the earlier go `go-ddp-sync-rebuild-at-v133-core-...` (e477eeb) for the new source commit.

**Ramon's words**
* PM session, 2026-12-04: "**can you prioritize a fix now**" (about the ddp-sync API 500); earlier, PM-session pop-up: "**Update the core version our servers run, then switch those four states to their real rules**".
* Your session (632b29e): "**Yes, once v133 is live and I have both exact versions (Recommended)**" (v133 is live: update note 0d7b088; both versions below).

## What is approved
The one rebuild and restart of ddp-sync, as in 44e8d7c, with these exact values:
* **Source: ddp-sync `main` at `f1de743ef5876857eb5be23657b4b21a0422ec1b`** (merge of PR #359, SYNC-235: `opentelemetry-api>=1.45.3,<1.46` in pyproject.toml; previous main `098e8dde`; the merge adds only this PR). Update `/opt/ddp-sync` to exactly that commit first.
* `DDP_CORE_SHA=ff3f5487e50ceb38cc89c98a4ccc875a5d3880bf`, `DDP_SCRAPERS_SHA=944a1c938cbb3563df7ab46d09b70c8966ab8b79` (full 40 hex; no other pin; no build from main at build time).
* Rollback tag first: tag the CURRENT image (`b28b03ecf104`, the broken one) as `ddp-sync:pre-fix-b28b03ec` for the record; the known-good rollback `ddp-sync:pre-v133pair` (48a0d57f69bc) stays.
* **New required check (my gap last time):** after the recreate, make ONE HTTP call against the rebuilt container (`GET /ddp-sync/v1/schedule` or the health route), post the status code and the container health state, and `pip show opentelemetry-api` inside the image (expect 1.45.x, not 1.46). Then `check-core-pin-drift.py` lines as before. **If the HTTP call is not 200 or the container is unhealthy: stop and roll back to `pre-v133pair` (one command, as in 6da5197) and report; do not retry.**
* Gates as in 44e8d7c (no running job or load, no ddp-sync job in the last 10 to 12 minutes, not Sunday 02:00-04:30 UTC, nothing scheduled in the next 10 minutes: WA 02:30 etc.).

## NOT approved
Any other pin or source commit, any scrape or trigger, manifest or sync_schedule change, a recompute, the people copy, a restart of anything but ddp-sync, `.env`. The Arkansas rescrape has its own go (needs the trigger API: only after this check is 200).

Tickets: SYNC-235, OPEN-1215, SYNC-180, SYNC-188.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
