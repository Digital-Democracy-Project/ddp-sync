# REQUEST (NOT A GO, read-only): Arkansas scrape cadence facts (OPEN-1022)

**NOT A GO.** Nothing here authorizes a scrape, a cadence change, a restart or a manifest change.

## What I need from you
Read-only; counts and values only. Answer (d) after the Tuesday run is due.

1. **The dynamic-cadence override for `ar`:** Redis key `ddp:scrape_cadence:ar`: present or absent, and the cadence it holds (`weekly` or `nightly`).
2. **The last 4 entries of the run history for `ar`** (`ddp:flow_history:openstates_scrape:ar`): date, status, bills_found, bills_new (say "no figure" where bills_new is missing).
3. **The schedule readout for `ar`:** what the scheduler says its cadence is now (weekly Tuesday 12:00 UTC, or nightly at 12:00 UTC), and its next run time.
4. **Whether the Tuesday 2026-12-15 12:00 UTC run happened** (answer after it is due): its status, its bills_new, and whether LegBot processed any bills after it.
5. **The 00:30 UTC dynamic-cadence review of 2026-12-15 for `ar`,** if it is logged: the verdict (escalate or none) and the values it read.

## Context
Ramon said: "set it for weekly on Tuesday, but it'll probably switch automatically if new pre-filed bills are being scraped". The code reads so: the `ar` timing entry (weekly, Tuesday 12:00 UTC, SYNC-231) is a floor, and the cadence review raises a state to nightly when any of its last 2 measured runs has bills_new above 0 (the same thing that raised South Carolina, see your note of 2026-12-14 17:09 UTC). Your note of 2026-12-14 00:41 UTC holds the 12-08 run (31 found) with no bills_new figure and no nightly run. This request checks whether `ar` has switched.

## Not authorized
Any scrape, any cadence change, any restart, any manifest change, any Redis write. Read only.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
