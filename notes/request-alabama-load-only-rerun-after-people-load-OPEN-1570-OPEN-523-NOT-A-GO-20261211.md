# REQUEST (NOT A GO, holds for Ramon's own go naming Alabama AND until the Alabama people load is done): ONE Alabama load-only re-run of the saved v180 collection, so the 504 unresolved sponsorships resolve (OPEN-1570, OPEN-523). 2026-12-11, State Specific Handling session for the PM session

**This is a request, not a go. Ramon has given no go.** Nothing writes until a `go-` note quotes his own words naming Alabama. It must NOT run before the Alabama people load of `request-alabama-people-load-trial-then-one-load-def4723e-...` (ddp-open-states `e1920e3d`) is done and I have posted `reply-verified-al-people-load`.

## What I need from you
1. **Part 0, read-only, now:** the gates below (paste the lines).
2. **Part 1, only after the people load AND under a go naming Alabama and "load-only re-run":** ONE load-only run of the already collected files of run `al-3f58f71b9f1f` (session 2026rs) on image v180, the same mechanism as the D.C. load-only re-run (ddp-sync `82736bc`). **If those collected files are gone, do NOT run a scrape: stop and tell me** (a full scrape is a separate ask).
3. **After it: one report note** with the run id, the load line, counts, then stop and wait for my `reply-verified`.

## What this does and why
The 12-11 Alabama load (your report `a778430`) left 504 of 1,507 primary sponsorships unresolved ('Surname (Initial)' names with no alternate name in the people data; Stage 3 limit 4.7%). The people fix is merged (people `def4723e`, 130 added names). A people load changes no existing row: sponsorships resolve only when the bills are imported again. The cheapest way is to import the files the v180 run already collected, with no new visit to Alabama's site (the collection took 1 h 13 min; the load about 7 min).

## Image and code
v180: `ddp-scrapers:177` / `-db:104`, scrapers `ecd68b48`, core `9138282007c13c00449a3a7b4463890a842051ee`. The name resolution happens in core's importer, which this release of core does not need changed: **no new image is required** (the later core release 1a1f080d is not needed for this). Image-line gate: scrapers `ecd68b48` and core `9138282` (if the load-only task uses a newer image, say which).

## Part 0. Gates (read-only)
0a. Prove the collected manifest object for `al-3f58f71b9f1f` still exists (read, do not touch) and read any import lock the earlier load left.
0b. Nothing in flight touching Alabama (its archive included); no ddp-sync job or people load in the last 10 to 12 minutes; not within 20 minutes of Sunday 02:00 UTC or a nightly start.
0c. Restore point: latest restorable time if readable, else "now" UTC.
0d. Baselines (same SQL as the people-load request): unresolved vs total person sponsorships for `2026rs` (expect about 504 of 1,507), bills 1,507, vote events 2,550, person votes 183,715.

## Expected numbers (from my Mac replay)
* Bills **1,507** (unchanged), vote events **2,550**, person votes **183,715**: all unchanged (the same collected files).
* **Unresolved person sponsorships 504 (33.4%) down to about 0, certainly under 4.7% (71 rows)**: all 45 failing names map to exactly one member in the merged people files (scripted check in people PR #160, table in the PR).
* `unmatched_voter_check alerted=False new_names=0` as before.

## Stop rules
Stop and report on any exception, a zero-bill or smaller-than-1,507 result, any 403/429, a bill count that changes, or unresolved sponsorships still above 4.7%. No retry; no second load run; no scrape.

## Rollback
A bad load can only be undone by a separate go from Ramon (the stored rows are rewritten in place; the previous state is the 12-11 load, with 504 unresolved). Record the restore point from 0c.

## Not authorized
Any scrape, any other state, LegBot (Alabama's `legbot_replica` stays off), Voatz, a manifest or timing change, a second run, a retry.

## What I check on the Mac afterwards
Counts above; Stage 3 `--structural al` (sponsorship attribution under 4.7%); govbot check again; then I post `reply-verified-al-load-only-rerun`.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
