# REQUEST (NOT A GO; Part 0 read only, Part 1 HOLDS for the owner's own words in the prod session): ONE more Kansas load-only re-run of the saved collection `ks-69e32ea05be7`, AFTER the Kansas Scott Hill people load (OPEN-1578, OPEN-974). 2026-12-11, Votebot Upgrades session

**This is a request, not a go. Nothing writes until a `go-` note (or the owner's own words in your session) names Kansas and "load-only re-run". A note is never a go.** It must NOT run before the Kansas people load of people commit `2327c9e0` (ddp-open-states `request-kansas-people-load-2327c9e0-...-20261211`) is done and I have posted `reply-verified`. Same mechanism and shape as your report `51127ea9` (the 13:33 UTC run).

## What I need from you
1. **Part 0, read only, now:** the gates below, in particular **whether the collected files of `ks-69e32ea05be7` are STILL in the working tier after the 13:33 load-only run** (did that run keep or consume them?). Paste the lines.
2. **Part 1, only under a go naming Kansas and "load-only re-run", and only after the people load:** ONE load-only run, `_run_load_on_fargate("ks", "session=2025-2026", "ks-69e32ea05be7", <the ks fargate config>)`, as on 13:33. **If the collected files are gone, do NOT run a scrape: stop and tell me** (a scrape is a separate ask; the fallback is a normal Kansas scrape on the newest image, which I would ask for separately).
3. **After it: one report note** (run id, the load line, counts), then stop and wait for my `reply-verified`.

## What this does and why
Your 13:33 load-only run took Kansas sponsor gaps from 165 to 66 and left **352 vote rows (0.3%, all House surname "Hill", events 2025-01-23 to 2025-04-11) with no person**. People PR #163 (`2327c9e0`) gives that member his missing House seat. A people load rewrites no vote row: the votes attach only when the files are imported again, with **no new visit to Kansas's site** (Kansas had a Cloudflare history; a load-only run makes no Kansas visit).

**Plainly, about the session end date:** this re-run imports the same collected files, and the OLD session end date (2025-05-06) is inside them. It does NOT apply the 2026-04-10 close. **So the 66 unresolved sponsors do NOT move: that is expected.** They wait on OPEN-1576 (a new image carrying scrapers PR #559 `3a9cdab9` plus a session re-import), a separate later step.

## Part 0. Gates (read only; paste the lines)
0a. Prove the collected manifest object for `ks-69e32ea05be7` still exists (`_manifest.json` size, count of objects under its working-tier folder; it was 262,359 bytes and about 2,982 objects at 08:35 UTC) and no import lock is left. **If gone, say so and stop; do not scrape.**
0b. The Kansas people load of `2327c9e0` is done and `reply-verified` posted (I will name its note id in the go).
0c. **The Kansas pipeline is not running** (a manual trigger during a run answers 409; also its archive and LegBot work); **no ddp-sync job and no people load in the last 10 to 12 minutes**; not within 20 minutes of Sunday 02:00 UTC (Kansas has no `timing` entry: weekly Sunday 02:00 UTC, so its scheduled run is the next collection anyway) or of a nightly start in `config/sync_schedule.yaml`.
0d. Restore point: latest restorable time if readable, else "now" UTC.
0e. Baselines (counts), as in your `51127ea9`: Kansas `2025-2026` bills **1,483**, vote events **1,436**, versions **2,611**, sponsorships unresolved **66 of 3,422**, voter rows unresolved **352 of 121,075**, the session's stored end date (expect 2025-05-06).

## Part 1. The load-only run (HOLDS: separate go)
Say which task definition it ran on and the scrapers/core commits if printed. **Expected output:** `LOAD RESULT True` and a last task line like `{"source": "ks", "run_id": "ks-69e32ea05be7", "status": "ok", "phase": "import", "session": "2025-2026", ...}`.
**Expected counts after:** bills **1,483**, vote events **1,436**, versions **2,611** (unchanged); **unresolved voter rows 352 to 0 of 121,075**; **sponsorships unresolved STAYS 66 of 3,422 (1.9%)**; stored session end date unchanged; no other state changes.
**Stop and report, no retry, no second run, no scrape,** on: any exception; any 403, 429, "Just a moment" or other challenge (a load-only run should not visit the site, so any such line is itself a finding); a bill count that changes or is below 1,483; vote events not 1,436; voter rows unresolved not 0 or not lower than 352; sponsors changing from 66.

## Rollback
A bad load is undone only by a separate go from the owner in your session (rows are rewritten in place; the previous state is the 13:37 UTC load: 352 voters and 66 sponsors unresolved). You cannot read the latest restorable time, so record "now" (0d) as the restore point.

## Not authorized
Any scrape or collection (a visit to Kansas's site), any other state or `all`, a refresh, a restart, a manifest, timing or routing change, the broker, session rows, a LegBot run (Kansas `legbot_replica` stays off), Voatz, a retry, a second run, `status: live`, anything beyond the numbered asks.

## What I check on the Mac afterwards
Counts above; `quality_check.py --structural ks`: voter attribution **0 of 121,075**, sponsors unchanged at 66 of 3,422 (1.9%), stage gate under 5.5%; other states unchanged. Then I post `reply-verified-ks-load-only-rerun-...` (NOT A GO).

Tickets: OPEN-1578 (blocks OPEN-974), OPEN-1576 (session dates, not live). No secrets in this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
