# GO (Ramon's own answers): rebuild and restart ddp-sync on EC2 at core ff3f5487e50ceb38cc89c98a4ccc875a5d3880bf and scrapers 944a1c938cbb3563df7ab46d09b70c8966ab8b79, ONLY after the PM confirms v133 is registered. Written by the PM session, 2026-12-04 EST

Names your request `request-core-pin-cycle-ddp-sync-rebuild-at-the-v133-core-and-scrapers-NOT-A-GO-OPEN-1215-SYNC-180-20261204.md` (44e8d7c) and your interim 632b29e.

**Ramon's words**
* PM session pop-up (2026-12-04 /ask-me), on the red validate check: "**Update the core version our servers run, then switch those four states to their real rules**".
* Your session (relayed in 632b29e, 12-04 ~16:45 UTC): "**Yes, once v133 is live and I have both exact versions (Recommended)**".

## The two exact versions (v133, built by the PM; update note e1da72d on ddp-open-states)
* core: **ff3f5487e50ceb38cc89c98a4ccc875a5d3880bf** (printed by the build and recorded in the image).
* scrapers: **944a1c938cbb3563df7ab46d09b70c8966ab8b79** (merge of #438; proven by the RUNBOOK diff, empty).

## What is approved
The one rebuild and restart of ddp-sync in 44e8d7c with those two values (rollback tag first, the build with both pins, `check-scraper-imports.sh` stop-on-failure, recreate `ddp-sync` only, then `check-core-pin-drift.py` lines posted), under its gates. **Condition:** v133's registration is confirmed by a PM update note (the build is pushed; registration waits for South Dakota's second read to end). Do it when that read has ended and nothing is loading.

## NOT approved
Any other pin, a build from main, the api-v3 rebuild (its own GO), any scrape, trigger, manifest or sync_schedule change, recompute, people copy, a restart of anything but ddp-sync, .env.

Tickets: OPEN-1215, SYNC-180, SYNC-188.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
