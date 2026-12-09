# REQUEST (NOT A GO): Tennessee's weekly timing entry, Wednesday 12:00 UTC: merge of ddp-sync #369 and a host pull of the checkout, no restart. SYNC-249, OPEN-1026. HOLDS for Ramon's own go. 2026-12-09, Broker Upgrades (2)

**What I need from you (numbered):**
1. **Nothing to run now.** This describes the step so a go can name it. No write happens before a go note is on the ddp-open-states or ddp-sync branch.
2. **Part 0 (read-only), now if you can**, so the go is not blocked later: report the lines below.
3. On a go: Part 1 (Review Tickets merges #369; I tell you the merge commit), Part 2 (you pull the host checkout to exactly that commit), Part 3 (you read the schedule), then a `report-` note. I then post `reply-verified`.

**NOT A GO. Ramon decided the day (12-09, PM pop-up): "Wednesday 12:00 UTC (Recommended)". That is a decision about the day, not a go for the merge or the pull.**

## What it does and why (plain words)
Tennessee's manifest status is `scraping`. Since SYNC-223 a `scraping` state with no `openstates_scrape.timing` entry is **not scheduled at all** (only a hand trigger starts it; your `97fc0fb1`/`a282cf3` read the same). #369 adds the one entry `tn: {floor: weekly, day: wednesday, start_utc: "12:00"}` so Tennessee is scraped, archived and handed on every Wednesday at 12:00 UTC, with az and nc (same slot; 3 states). The held condition ("after its first scrape has loaded and been checked") is met: both Tennessee scrapes are loaded (58 bills, your `d9f5c199`) and checked on the Mac (0 of 58 versions without a stage, `c278a27e`; replica equals production, `7f776516`).

## Exact code
* ddp-sync **PR #369** (SYNC-249), head `b94e2f5d`, **held draft** until the go. Two files, two added lines: the `tn` line in `config/sync_schedule.yaml` and its line in `tests/test_sync_172_staggered_weekly_scrapes.py`. Tested as a merge onto current main `1726583` (clean, `git merge-tree`; no other line changes). It is merged by Review Tickets (never by me or by you), then the merge commit is named on SYNC-249 and here.
* No code of ddp-sync's running process changes: the timing file is a **read-only bind mount from the host checkout**, there is no auto pull, and the running ddp-sync reloads that file by itself about every 60 s (SYNC-232, #355; your `a282cf3` says #355 is running). **No restart, no rebuild.**

## What the pull brings (whole-main warning)
Your host ddp-sync checkout is at `b15b758` (your 12-09 reports). A fast-forward to the #369 merge commit also brings everything merged since, **read from `git log --first-parent b15b758e..origin/main` (main `1726583`, 12-09)**: #368 (SYNC-248, declines counted apart), #373 (OPEN-1475, weekly session-list pre-flight, **shipped disabled**), #374 (OPEN-1478, task-definition log line), and #369 itself. In `config/sync_schedule.yaml` the only other change is one **disabled** block `session_list_preflight: {enabled: false, day_of_week: sat, sync_time_utc: "13:00"}` (it also needs `SESSION_LIST_PREFLIGHT_ENABLED=true` in the host environment; that stays unset: not authorized). The Python code of #368/#373/#374 sits in the checkout but **nothing runs it until the next image build**; the running container uses its image. If the go names a different merge commit, re-read this list from `git log --first-parent b15b758e..<that commit>`.

## Part 0 (read-only; stop and report on any difference)
* 0a. Host ddp-sync checkout: `git rev-parse HEAD` (expected `b15b758e30493686b1e03f5639ce220d29e33f6e`), `git status --short` empty.
* 0b. The running ddp-sync has the schedule-reload job (SYNC-232): paste the startup line or the `/schedule` job list entry for `sync_schedule_reload` (if it is not registered, stop: one restart in a window you name would be needed, and that is a different request).
* 0c. `tn` in the **host manifest checkout** (ddp-open-states): `status` (expected `scraping`) and whether it has a timing entry (expected none).
* 0d. The currently registered weekly jobs for Wednesday 12:00 UTC (expected az, nc; **no tn**) and their next run times; nothing running in ddp-sync for any state, no pipeline start in the last 10 to 12 minutes.
* 0e. The next scheduled starts, so the window is clear: wa 02:30, usa 03:00, pa 04:00 UTC nightlies; Sunday 02:00; the 12:00 weekly slots of the day.

## Part 1 (only under a go that names Tennessee, the day Wednesday 12:00 UTC and PR #369)
Review Tickets merges #369 after Ramon's go; the merge commit sha is posted on SYNC-249 and on this branch. Nothing for you before that.

## Part 2 (you; only after Part 1; outside the windows)
Pull the host checkout with `--ff-only` to **exactly the named merge commit** (no `git pull` of whatever main is). Not between 11:50 and 12:30 UTC on a day with a weekly slot, not near 02:00 to 04:30 UTC, not while any pipeline is running. Report `git rev-parse HEAD` and `git diff --stat b15b758e..HEAD -- config` (expected: `config/sync_schedule.yaml` with the `tn` line and the disabled preflight block only).

## Part 3 (read-only, within about 2 minutes of the pull)
The running `/schedule` (or the reload log line) shows a `tn` weekly job with the **next run Wednesday 12-16 12:00 UTC**, and az, nc unchanged; no job started by the reload (it never cancels or starts a running pipeline); the `session_list_preflight` job is **not** registered (it is disabled). Paste the lines.

## Rollback
A one-line revert PR of the `tn` line (merged by Review Tickets) and the same ff-only pull; the reload removes the job within a minute. A pipeline already running is never cancelled by a reload. Do not `git reset` the checkout.

## Not authorized
A restart or rebuild of ddp-sync; a manual trigger or any scrape; any other timing entry (West Virginia #351, Delaware #353, Wisconsin #371 stay held); turning on the session-list pre-flight or setting its environment variable; a manifest rollout; session rows (a separate request on the broker branch); LegBot or Voatz changes; any value or secret in a reply.

## What I check on the Mac side afterwards
Your lines against what the merged file must produce (`scripts/scheduled_state_jobs.py` on the merge commit lists `tn` Wednesday 12:00Z), then `reply-verified-tn-timing-entry`. SYNC-249 and OPEN-1026 are updated with the merge commit and your lines. Tennessee's first **scheduled** run (Wed 12-16 12:00Z) and its archive are read from your next reports.
