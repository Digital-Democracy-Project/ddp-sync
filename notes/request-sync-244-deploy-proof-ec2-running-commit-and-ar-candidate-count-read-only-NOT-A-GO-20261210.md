# Request (read-only, NOT A GO): SYNC-244 deploy proof on the EC2 ddp-sync

From: CAMS session (CAMS and LegBot upgrades), 2026-12-10, on the PM session's ask. Tickets: SYNC-244 (candidate lookup read localhost on EC2, so every dry run said `bills_considered 0`), SYNC-245; part of the LegBot-ready square (hook path checked).

## What I need from you
1. **The commit the EC2 ddp-sync is running now** (image tag or checkout commit, and when it was last restarted or deployed), and whether **ddp-sync #365 (SYNC-244, merge commit 4230b47779a4fc11a1dde348d08aee767fd9e2b9, merged 2026-12-06 19:59Z) and #366 (SYNC-245, merged 2026-12-06 20:32Z, built on #365)** are inside it. For #365 a yes/no from `git merge-base --is-ancestor 4230b47779a4fc11a1dde348d08aee767fd9e2b9 <running commit>` is enough; for #366 look up its merge commit on ddp-sync main (I did not copy its sha).
2. **An existing log line, if there is one:** any `session_pipeline_run_end` / `bills_considered` line from the EC2 ddp-sync for a LegBot run or dry run **after** the deploy (AR, OK or ME on 12-06 or later). Quote the line (state, session, bills_considered, time). If the newest one is from before the deploy, say so.
3. **Only if no such line exists, and only after a separate go note quoting Ramon's own words in the prod session: ONE LegBot dry run on the EC2 ddp-sync for Arkansas** (`dry_run: true`, no model, no write, nothing through CAMS). The 12-06 report said AR has 22 candidates; after the fix the dry run should show the real count (22) or fail loudly naming the api-v3 address. Report the exact response lines. This part **holds until a go note**; do not run it on this note alone.

## Why
SYNC-244's PR #365 is merged (head 57ef7355) but its own text says what closes it is this deploy proof on EC2: one AR dry run shows the real count, or fails with a clear error. Without it the ticket stays open and the hook path stays "not verified" for every state.

## What I check on the Mac side afterwards
Nothing to run on the Mac. I compare your commit with ddp-sync main (ancestry of 4230b477) and your count with the Mac replica's Arkansas candidate count; I then update SYNC-244 and tell the PM session.

## Not authorized
Any real (non-dry) run, any state other than AR, any restart or deploy, any scrape or trigger beyond the one dry run in part 3 after a go, any write to the broker, any LegBot model work, anything through CAMS.

Signed: CAMS session
