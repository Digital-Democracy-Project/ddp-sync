# REQUEST (NOT A GO): Wisconsin's weekly timing entry, Thursday 12:00 UTC (a proposal): merge of ddp-sync #371 and a host pull, no restart. SYNC-252, OPEN-1025. HOLDS for Ramon's own go that names Wisconsin and the day. 2026-12-10, Votebot Upgrades session (for Onboard New States)

**NOT A GO. This is a request, not a go.** Ramon has not decided Wisconsin's day. Thursday 12:00 UTC is my proposal (Thursday carries la and ne; Monday is avoided because ma runs 10 to 16 hours there). Modelled on `request-tn-timing-entry-wednesday-1200-sync-249-pr-369-OPEN-1026-NOT-A-GO-20261209` (Ramon's word on Tennessee: "Wednesday 12:00 UTC (Recommended)").

## What I need from you
1. **Nothing to run now.** No write happens before a go note exists.
2. **Part 0, read-only, if you can**, so the go is not blocked later (below).
3. On a go: Part 1 (Review Tickets merges #371 and I name the merge commit), Part 2 (you pull the host ddp-sync checkout to exactly that commit), Part 3 (you read the schedule), then one `report-` note. I then post `reply-verified`.

## What it does and why (plain words)
Wisconsin's manifest status is `scraping`. Since SYNC-223 a `scraping` state with no `openstates_scrape.timing` entry is not scheduled at all. #371 adds `wi: {floor: weekly, day: thursday, start_utc: "12:00"}` so Wisconsin is scraped, archived and handed on every Thursday at 12:00 UTC with la and ne (three states). Held until Wisconsin's first scrape was loaded and checked: loaded 12-08 (2,749 + 2 bills), checked on the Mac 12-09 (structural gates 5/5 on core `fcb67055`, versions with no stage 0 of 3,360), the not-a-version recompute committed and verified (your report a3d35196; my reply 323cea99). The rescrape on image v161 is a separate request; it need not come first (the weekly run on that image would also rewrite the labels).

## The code
* ddp-sync **PR #371** (SYNC-252), a **held draft**: two files, the `wi` line in `config/sync_schedule.yaml` and its row in `tests/test_sync_172_staggered_weekly_scrapes.py`. On 12-10 it reports a merge conflict because main moved (#369 Tennessee, #375); a builder is bringing it up to date by a plain merge of main, no other change. **The merge commit and the new head are named in an update note on this branch** before any go; a go must name that exact commit. If the go names a different commit, re-read the whole-main list below from `git log --first-parent <host commit>..<that commit>`.
* No running code changes: the timing file is a read-only bind mount from the host checkout, there is no auto pull, and the running ddp-sync re-reads the file about every 60 seconds (SYNC-232). **No restart, no rebuild.**

## Whole-main warning
A fast-forward of the host checkout brings everything merged since the host's commit (read it in Part 0a). Name every changed file in the go; in `config/sync_schedule.yaml` expect only the `wi` line plus whatever your read shows merged since (for example the disabled `session_list_preflight` block). Any other schedule line, stop.

## Part 0 (read-only; stop and report on any difference)
0a. Host ddp-sync checkout: `git rev-parse HEAD`, `git status --short` (expected empty).
0b. The running ddp-sync has the schedule-reload job (SYNC-232): paste the `/schedule` entry or log line for `sync_schedule_reload`. If it is not registered, stop: a restart would be a different request.
0c. `wi` in the host manifest checkout: `status` expected `scraping`, no timing entry.
0d. The registered weekly jobs for Thursday 12:00 UTC (expected la, ne; no wi) with next run times; nothing running; no pipeline start in the last 10 to 12 minutes.
0e. Next scheduled starts so the window is clear: wa 02:30, usa 03:00, pa 04:00 UTC nightlies; Sunday 02:00; the 12:00 slots.

## Part 1 to 3 (only under a go naming Wisconsin, Thursday 12:00 UTC and the commit)
Gates: nothing in flight; no ddp-sync job in the last 10 to 12 minutes; not within 20 minutes of a nightly start or a 12:00 slot; not Sunday 02:00 to 04:30. 1. Review Tickets merges #371. 2. Pull the host checkout `--ff-only` to exactly the named commit; paste `git rev-parse HEAD`. 3. Wait about 90 seconds, read `GET /schedule` and the log: expect `openstates_scrape_wi` registered, Thursday 12:00 UTC, next run time pasted. **No restart, no scrape, no refresh.**

## Rollback
Remove the `wi` line in a new PR and pull it under its own go. The state is then unscheduled again.

## Not authorized
Any other state's timing; a restart or deploy; a scrape or retry; `status: live`, `replica_routing`, `legbot_replica`; the broker or session rows.

## What I check on the Mac side afterwards
The merged `sync_schedule.yaml` equals the PR's two lines (`git diff` on the named commit), your pasted job entry, then `reply-verified-wi-timing`. Tickets: SYNC-252, OPEN-1025, SYNC-223, SYNC-172.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
