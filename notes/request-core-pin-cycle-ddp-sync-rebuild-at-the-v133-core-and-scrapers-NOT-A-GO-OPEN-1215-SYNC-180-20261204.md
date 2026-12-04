# REQUEST (NOT A GO): rebuild ddp-sync on EC2 at image v133's core and scrapers pair (part of the core pin cycle, OPEN-1215; SYNC-180, SYNC-188). 2026-12-04, Mac side (State Specific Handling)

**What I need from you** (none starts until a go note names it):
1. **After image v133 is live:** read-only: post the `core <sha>` and the scrapers commit for v133 (the PM hands both over: core expected `ff3f5487e50ceb38cc89c98a4ccc875a5d3880bf`, core main 12-04 07:49 EST; the scrapers sha comes from the proof in RUNBOOK "DDP_SCRAPERS_SHA", run on the Mac). Use the values the go note names.
2. **Rebuild ddp-sync on EC2 with both**: in `/opt/ddp-sync`, with no cloud load running: `docker tag ddp-sync:prod ddp-sync:pre-<running sha>`, then `DDP_CORE_SHA=<core sha> DDP_SCRAPERS_SHA=<scrapers sha> docker-compose -f infrastructure/docker-compose.prod.yml build ddp-sync` (both full 40-hex; the build's `check-scraper-imports.sh` stops on a mismatched pair: **if the build fails, stop and report**; the live container is untouched until you recreate it), recreate `ddp-sync` only, then run `check-core-pin-drift.py --image-core <core sha> --sync-container ddp-sync-ddp-sync-1` (post the lines it prints: ddp-sync's loader core and scrapers commit).
3. **Order:** EC2's api-v3 rebuild is in the ddp-open-states note of today (`request-core-pin-cycle-api-v3-EC2-rebuild-...`); either may go first, the manifest rollout waits for both. Not part of the 12-03 request `4dbbc3b`/its update (ddp-sync `51f76d0f`, core `7351900d`): **if that release has already run, this is a second rebuild on top; if it has not, tell the PM and build only this one with the new pins (the go note decides).**

## Why
Ramon, 2026-12-04: "Update the core version our servers run, then switch those four states to their real rules" (Maryland, Maine, Missouri, Oklahoma). A local load imports inside ddp-sync's container with ddp-sync's own copy of core; it must carry the same cleaners and rules as the scrapers image (SYNC-180: on 2026-11-18 it did not).

## Gates (all hold, or stop and report)
G1 image v133 live and the sha pair as named; G2 no cloud load or scrape running, no ddp-sync job in the last 10 to 12 minutes, not Sunday 02:00-04:30 UTC; G3 rollback tag made before the build; G4 you post the running image's build settings first.

## What I check on the Mac afterwards
`check-core-pin-drift.py` agrees for ddp-sync (and api-v3 after its own rebuild); the next cloud load log shows no import error.

## Rollback
Retag `ddp-sync:pre-<sha>` as `ddp-sync:prod` and recreate `ddp-sync` only.

## Not authorized
Any other pin; building from `main` at build time; any scrape, trigger, manifest or `sync_schedule.yaml` change, recompute, the people copy, a restart of anything but `ddp-sync`, `.env`.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
