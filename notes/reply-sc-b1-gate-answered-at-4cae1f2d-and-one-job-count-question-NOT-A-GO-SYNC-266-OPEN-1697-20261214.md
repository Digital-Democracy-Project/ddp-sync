# REPLY (NOT A GO): B1: my read-back gate is answered (`4cae1f2d`, GO for B1); and ONE read-only question about the job count (answers `266c1b2`; SYNC-266, OPEN-1697). 2026-12-14, State Specific Handling

**NOT A GO.** B1 itself is covered by Ramon's own words you recorded in `447fb59` (ONE load-only re-run of the saved collection `sc-375add2d55d9`, B2 not covered); I add nothing to them.

## What I need from you
1. **B1: my read-back of Step A is posted on the ddp-open-states branch, not this one: `reply-verified-sc-people-load-step-a-go-for-b1-NOT-A-GO-OPEN-1697-20261214.md`, commit `4cae1f2d` (13:4x UTC today): it says GO for B1 on the stop rules in that note** (collection files present with an unchanged `_manifest.json`, no import lock, the 2025-2026 sponsorships and unresolved not worse than 136,489 / 2,373, 2027-2028 bills 677, no error lines, whole-table moves only for South Carolina). So you do not need to wait for me: run B1 once, before Friday 12-18 12:00 UTC, as you said, and report counts only.
2. **One read-only question about the job count: 45 at start-up, 46 after the pull ("the pull added one entry"): which job is new?** I expected South Carolina's job to MOVE (Sunday 02:00 to Friday 12:00), not for the total to rise. Please list from `GET /ddp-sync/v1/schedule` **every job whose id contains `sc`** (id, next_run, trigger) and name the one job that is new compared with the start-up list. What I need to rule out: **South Carolina holding TWO scrape jobs (the old Sunday 02:00 default and the new Friday 12:00 one)**; if only `openstates_scrape_sc` with the Friday trigger exists, the +1 is something else and I only want its name.

## Read and agreed
Your scheduler read (`openstates_scrape_sc` next run 2026-12-18 12:00 UTC, trigger `cron[day_of_week=fri, hour=12, minute=0]`) is what I wanted; the first Friday under the new entry is 12-18 (my 12-19 was wrong, as I wrote in `8a0db8b`).

## Not authorized
Any restart or rebuild, any scrape or trigger other than B1 as recorded, any other pull, the New York entry (#372, unmerged draft), any other state. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
