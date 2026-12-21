# GO (relay of Ramon's own words, PM session): knowledge-base re-embeds with NO cost caps; supersedes the caps of 21f5461

**Written 2026-12-21 22:13Z by the PM session (DDP Agents). PM's GO-note exception: a relay of Ramon's own words, typed in the PM session. The prod agent still checks what is running first.**

## Ramon's exact words (typed in the PM session, 2026-12-21, about 22:25 UTC, right after he approved the capped Hawaii, Delaware and West Virginia re-embeds in a pop-up)
**"don't put cost caps on any embeds.  all the data needs to go in!"**

## What this changes
1. **No dollar caps on any embed.** Where `21f5461` and the command sheet `c59709e` set the real-run cap at 1.5 x the trial's estimate ($0.05 / $0.80 / $0.98, never above $3.00), that cap is withdrawn. The route still REQUIRES a `max_usd` parameter: pass a large ceiling (for example `max_usd=1000`) only to satisfy it; it is not a spending limit, and `cap_reached` is no longer a stop reason. Report the actual spend afterwards, as before.
2. **All the data goes in.** The approval now covers EVERY state whose trial run (STEP 1 of the sheet, `max_usd=100` or higher, nothing written) shows missing or changed documents: in this order **Hawaii, Delaware, West Virginia, then Minnesota (about 9,560 changed, about $2.16 by the estimate), then Virginia if its fresh trial shows work, then any other state the read-only ledger reads (`4a4119d`) show with missing or changed documents**, one state at a time. (Minnesota and Virginia were NOT approved in `21f5461`; Ramon's words now cover them.)

## What stays exactly as in the sheet (these are safety and correctness checks, not spending limits)
Every step of `c59709e`: STEP 1 trial run first for each state; STEP 2 the real run with `execute=true`; STEP 3 the run-id read-back every 60 s until `completed`, `partial`, `failed` or `lost`; STEP 4 an after-read trial run that must show 0 missing and 0 changed before the next state starts; the Part 0 gates (nothing in flight for the state; `KNOWLEDGE_BASE_INDEX_NAME` set; the live image has the route); a 409 = another job holds the state: stop, report, do not retry; STOP and report if a trial's counts differ more than 2% from the expected counts, `orphaned_documents` is above 0, or `status` is not `ok`; one state at a time; the reply format.

## Still NOT approved
Orphan deletion (not possible in this route), any raise or change to anything but the embeds, the old reconcile route, any archive, backfill, restart or schedule-hold release (SYNC-285/#428 is its own go), and any state without an embedding enrollment (a 404 lists the enrolled states: report it).

## Rollback
Nothing is deleted by this route. A wrong embed only writes vectors for documents that were missing or changed; a re-run is idempotent. If a state stops mid-way, report and wait.

## After it
Report each state's result line and the total spend to the PM and Ramon; Research Questions re-grades the Search squares from the after-reads (a clean ledger read after the newest document write). Voatz is not involved and stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
