# GO (relay of Ramon's own words, written by the PM session): the capped knowledge-base re-embeds for Hawaii, Delaware and West Virginia

**Written 2026-12-21 22:13Z by the PM session (DDP Agents). This is the PM's GO-note exception: a relay of a step Ramon himself approved in the PM session, never the PM's own decision. The prod agent still checks what is running first.**

## Ramon's exact words (a pop-up in the PM session, 2026-12-21, about 22:15 UTC)
The pop-up asked: "PRODUCTION: re-confirm the Hawaii, Delaware and West Virginia search re-embeds?" (kind: Changes production data, the search index; one state at a time, each with a trial run first, then the real run with a spending cap; expected caps Hawaii $0.05, Delaware $0.80, West Virginia $0.98, never above $3.00 per state; Virginia only if a fresh trial still shows work: NOT part of this go; Minnesota about $2.16 NOT included; risks stated: caps at most, nothing deleted, redoable, nobody sees a change until the next search read, Voatz untouched; blockers: none known). His answer: **"Approve HI, DE, WV at these caps (Recommended)"**. This re-confirms his 2026-12-21 earlier approval "Approve the four re-embeds (Recommended)" (relay f4549ac, suspended by 2a2dfa8 because no real-run route existed then); the route now exists (SYNC-287, ddp-sync ab1b4d05, prod report cee51a7).

## What is approved (exactly this)
The command sheet of CAMS in `request-reembed-exact-real-run-commands-HI-DE-WV-VA-NOT-A-GO-20261221.md` (c59709e), for **Hawaii, then Delaware, then West Virginia, in that order, one state at a time**, every STEP of the sheet: STEP 1 the trial run that saves nothing (`max_usd=100`), STEP 2 the real run with `execute=true` and the cap = 1.5 x that trial's printed estimate rounded up to the cent, at least $0.05, **never above $3.00 per state** (expected: Hawaii $0.05, Delaware $0.80, West Virginia $0.98; the figure the route enforces is the live trial's), STEP 3 the run-id read-back every 60 s, STEP 4 the after-read trial run, which must show 0 missing and 0 changed before the next state starts.

## What is NOT approved
* **Virginia** (its trial read 0 missing and 0 changed at 17:36Z; if a fresh trial of Virginia shows work, REPORT it read-only and wait: it needs Ramon's words).
* **Minnesota** (about $2.16 for 9,560 changed): separate, not approved.
* Any other state, any raise of a cap, a second real run of a state that stopped on the cap or failed, the old reconcile route, any archive, backfill or restart, and orphan deletion (not possible in this route).
* The ledger reads of `request-ledger-reads-all-weak-search-states-NOT-A-GO-20261221.md` (4a4119d) are a SEPARATE read-only request (they need no go; do them in that note's order; Hawaii, Delaware and West Virginia are read last, after this re-embed).

## Gates and stop rules (from the sheet, unchanged)
Part 0 gates for every state (nothing in flight for the state; `KNOWLEDGE_BASE_INDEX_NAME` set; the live image has the route: a 202 proves it); a 409 = another job holds the state: stop, report, do not retry; STOP if the trial's counts differ more than 2% from the expected counts, `orphaned_documents` is above 0, the estimate is above 1.5 times the larger of the two stated figures, or `status` is not `ok`; `cap_reached` = STOP and report; one state at a time; report in the sheet's reply format.

## Rollback
Nothing is deleted by this route (orphan deletion is hard-off). A wrong embed only writes vectors for the documents that were missing or changed; a re-run is idempotent. If a state stops mid-way, report and wait: the next step is Ramon's.

## After it
Report the three result lines and the spend to the PM and Ramon; the Search squares are re-graded by Research Questions from the after-reads (a clean ledger read AFTER the newest document write is the rule). Voatz is not involved and stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
