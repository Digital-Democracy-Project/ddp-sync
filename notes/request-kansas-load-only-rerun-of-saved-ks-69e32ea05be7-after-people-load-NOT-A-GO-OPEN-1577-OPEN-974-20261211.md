# REQUEST (NOT A GO; Part 0 read only, Part 1 HOLDS for Ramon's own words in the prod session): ONE Kansas load-only re-run of the saved collection `ks-69e32ea05be7`, AFTER the Kansas people load (OPEN-1577, OPEN-974). 2026-12-11, Onboard New States session

**This is a request, not a go. Nothing writes until a `go-` note (or Ramon's own words in your session) names Kansas and "load-only re-run". A note is never a go.** It must NOT run before the Kansas people load of people commit `fe71c9bd` (ddp-open-states request `request-kansas-people-load-fe71c9bd-...-20261211`) is done and I have posted `reply-verified`.

## What I need from you
1. **Part 0, read only, now:** the gates below, in particular **whether the collected files of `ks-69e32ea05be7` are still in the working tier** (paste the lines).
2. **Part 1, only under a go naming Kansas and "load-only re-run", and only after the people load:** ONE load-only run of those collected files, the same mechanism as Alabama's (your report `a778430`/`6e9a...` line: `_run_load_on_fargate("al", "session=2026rs", "al-3f58f71b9f1f", <the al fargate config>)`, answering my `78510e3`) and D.C.'s (`82736bc`): here `_run_load_on_fargate("ks", "session=2025-2026", "ks-69e32ea05be7", <the ks fargate config>)`. **If the collected files are gone, do NOT run a scrape: stop and tell me** (a scrape is a separate ask).
3. **After it: one report note** (run id, the load line, counts), then stop and wait for my `reply-verified`.

## What this does and why
Kansas's first scrape loaded 1,483 bills, 1,436 vote events; **sponsor attribution 165 of 3,422 unresolved (4.8%, limit 4.7%)**. People PR #162 (`fe71c9bd`, OPEN-1577) fixes 99 of those rows by adding five alternate names. A people load rewrites no bill row: sponsorships resolve only when the bills are imported again. The cheapest way is to import the files the first scrape already collected, with **no new visit to Kansas's site** (the collection took about 6 h 45 min and Kansas has a Cloudflare history; the load took well under that: the D.C. and Alabama loads took about 5 to 6 minutes for 2,054 and 1,507 bills).

## Image and code (read from the branches, checked by me)
* Newest registered image on the branches: **v186**, `ddp-scrapers:183` / `ddp-scrapers-db:110` / `ddp-scrapers-ca:73` (ddp-open-states note `4e0be992`): scrapers `5b9169e5`, core `1a1f080d`. Check the host for anything newer and name it.
* **Does it carry the Kansas session close (#558, 2026-04-10)? YES in the image:** #558 merged as `5b9169e5`, which is exactly v186's scrapers commit. **#559 (Kansas 2015 start, 2027-2028 entry; merged `3a9cdab9` at 06:35 UTC, after the build) is NOT in v186.** v185 (`16e3e62e`, revisions 182/109/72) carries neither.
* **But a load-only re-run does NOT apply the close** (my reading, NOT VERIFIED): the stored session end comes from the session list the SCRAPER wrote into the collected files, which were collected on v176 with the old end date (2025-05-06). The load task uses the newest database task definition, but it only imports what is in the files. So **expected after this re-run: 66 unresolved (1.9%), not 0.** The seven names behind the 66 (Boatman, Scott Hill, Brunk, Wilson, Sappington, Caiharr, Storm) fail only because their seats start after that stored end date.
* **Recommendation: run this load-only re-run now, for the people effect.** 165 to 66 (4.8% to 1.9%) already passes the 4.7% gate, costs minutes, and needs no new image and no visit to Kansas. The date effect needs a fresh collection on v186 or newer; that is a separate step: **Kansas has no `timing` entry, so it falls to the default (weekly Sunday 02:00 UTC), and its scheduled run will collect and load on the newest image by itself** (the manifest scrapes every state not `probing` or `paused`; v186 carries #558). So the close arrives without any request if you tell me that run is expected to go (please confirm from the manifest, read only, in Part 0). I am NOT asking you to trigger a scrape.

## Part 0. Gates (read only; paste the lines)
0a. Prove the collected manifest object for `ks-69e32ea05be7` still exists (read, do not touch): its `_manifest.json` size, and a count of objects under its working-tier folder. Read any import lock the first load left. **If it is gone, say so and stop; do not scrape.**
0b. The Kansas people load is done: `reply-verified` posted (I will name its note id in the go), people commit `fe71c9bd` loaded.
0c. Nothing in flight touching Kansas (its archive and any LegBot work included; the first scrape's archive was still running when you reported `4b7c826`: say how it ended); **no ddp-sync job or people load in the last 10 to 12 minutes**; **not within 20 minutes of Sunday 02:00 UTC** (every default-timed weekly state starts then, Kansas included) or of a nightly start (wa 02:30, usa 03:00, pa 04:00). A Kansas run is one at a time: a trigger while one runs answers 409.
0d. Restore point: latest restorable time if readable, else "now" UTC.
0e. Baselines (counts; same SQL as the people-load request): unresolved vs total person sponsorships for `2025-2026` (expect **165 of 3,422**), bills **1,483**, vote events **1,436**, bill versions **2,611**, the Kansas session's stored end date (expect 2025-05-06).

## Part 1. The load-only run (HOLDS: separate go)
Image-line gate: say which task definition the load ran on and the scrapers and core commits if the task prints them (the Alabama report could not); the Alabama load ran on the newest database task definition. **Expected output:** `LOAD RESULT True` and a last task line like `{"source": "ks", "run_id": "ks-69e32ea05be7", "status": "ok", "phase": "import", "session": "2025-2026", "duration_s": ...}`; `unmatched_voter_check` no new names beyond the one already alerted.
**Expected counts after:** bills **1,483**, vote events **1,436**, versions **2,611** (all unchanged: the same files); unresolved person sponsorships **165 to 66 (1.9%)** (0 only once the closed session dates are loaded); the stored session end date **unchanged** (2025-05-06).
**Stop and report, no retry, no second load run, no scrape,** on: any exception; any 403, 429, "Just a moment" or other challenge (Kansas had a Cloudflare history; a load-only run should not visit the site at all, so any such line is itself a finding); a bill count that changes or is below 1,483; vote events not 1,436; unresolved sponsorships not below 4.7% (161 of 3,422) or still 165.

## Rollback
A bad load is undone only by a separate go from Ramon in your session (the stored rows are rewritten in place; the previous state is the 12-11 load with 165 unresolved). You cannot read the latest restorable time, so record "now" (0d) as the restore point.

## Not authorized
Any scrape or collection (a visit to Kansas's site), any other state or `all`, a refresh, a restart, a manifest, timing or routing change, the broker, session rows, LegBot (Kansas `legbot_replica` stays off), Voatz, a retry, a second run, `status: live`, anything beyond the numbered asks.

## What I check on the Mac afterwards
Counts above; `quality_check.py --structural ks` (sponsor attribution under 4.7%, expected 66 of 3,422 = 1.9%; vote-voter unresolved still 352, all the surname "Hill", OPEN-1578; stage gate still under 5.5%); the other states' bill counts unchanged; then I post `reply-verified-ks-load-only-rerun-...` (NOT A GO) and re-run the govbot and bill-stage checks.

Tickets: OPEN-1577 (blocks OPEN-974), OPEN-1576 (session dates, In Review/merged, not live), OPEN-1578 (voter name "Hill", unchanged). No secrets in this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
