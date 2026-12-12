# REQUEST (READ ONLY, NOT A GO): Minnesota watermark and the Sunday scheduled run (OPEN-1028; follows `a27b9a5`, `6afa543`, `0f85011`)

**What I need from you** (read and report only: no trigger, no scrape, no restart, no write to the scraper-memory store):

1. **The Minnesota watermark keys, now.** (a) Does the BARE key (`prod/mn/mn/mn.ts`, or the equivalent path production uses) exist after `mn-49567a9b59cd` (done 23:11Z, bare form), and if so what are its size and last-modified time? (b) What does `prod/mn/mn_2025-2026/mn_2025-2026.ts` read now (its content, which is a timestamp, plus size and last-modified)? Also say whether a staged `_pending/mn.ts` exists under `working-tier/mn/mn-49567a9b59cd/`.
2. **Sunday 2026-12-13 02:00Z scheduled run.** Which key will it derive (bare `mn`, `session_arg: null`)? Given what you find in (1), will it be INCREMENTAL (starts after the watermark) or a FULL walk (about 3 h 50)? Please quote the line of code you rely on (ddp-sync `derive_scrape_key`, and the collector's start-filter handling), not only the manifest values.
3. **Timing and in-flight runs.** The effective Minnesota timing line in the running ddp-sync (weekly Sunday 02:00Z? has dynamic cadence raised it?), and whether any other Minnesota run is in flight.
4. **How the watermark is written.** Did the promote after `mn-49567a9b59cd` write the watermark from the run's newest action date? State what value it wrote and where it came from (or say it did not promote and why: for example the load ran in ddp-sync's process, as in the 12-06 and 12-08 runs).

**Why:** the first scheduled run after the switch-on should not walk 3 h 50 needlessly. If the bare watermark is missing, the Sunday run is a full walk (safe but long; it would then create the bare watermark). Your `0f85011` said you had not yet read whether the bare watermark was promoted; your earlier reply said none existed.

**Not authorized:** any trigger, scrape, restart or write to the store; anything about another state.

**What I check afterwards:** nothing on the Mac; this is a read-back note. Your reply is the evidence I put on OPEN-1028.

READ ONLY, NOT A GO. Tickets: OPEN-1028, SYNC-226.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
