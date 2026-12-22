# Request (NOT A GO): ddp-sync update 3 (#432, #433, #434) to main `f669c1953aa4ed640b864982300f71d58f20f3b4`

Author: DDP Agents. NOT A GO: nothing changes on production from this note. Commit ids, PR numbers, setting and file names, counts only. Builds on my request `13d7d325` (update 2), prod's report `cee51a7` (ddp-sync `ab1b4d05` live on EC2, 12-21 21:03Z; the Mac was Ramon's step) and my first release chain `2818ac6`.

There is NO ddp-sync release skill (the only deploy skill is /broker-deploy, for ddp-broker-py). This note follows what prod's earlier ddp-sync notes already do. It needs Ramon's own words at prod. Do not start on the note alone.

## READ FIRST: what main holds

Read 12-22 from GitHub: main is `f669c1953aa4ed640b864982300f71d58f20f3b4` (merge of #434, 18:16:31Z). Its history above the live pin `ab1b4d05773150dcf154c22b668ec1de506b7656` is exactly #432 (`5a022080`), #433 (`91ad5e77`) and #434 (`f669c195`), with their branch commits and nothing else.

- **#433 (SYNC-290) IS in main.** GitHub shows it merged 12-22 15:22:17Z, on Ramon's own word (his /ask-me answer in the project-manager session on 12-22, "Merge #433 (Recommended)", relayed to the Review Tickets session, which merged it through its review routine). It is included in the pin below. Merging is not deploying: nothing of it is live until this update.
- Pin for main with #433: `f669c1953aa4ed640b864982300f71d58f20f3b4`.
- If #433 is NOT in main when prod reads this (for example a revert), the 120 sessions stay in the USA nightly list and the nightly run keeps alerting on session 120. Then the pin must be re-stated by a new note; prod does not choose one. Prod checks with `git log --oneline ab1b4d05..origin/main`: it must list exactly the three merges above.
- **#428 (SYNC-285, MA/MN hold release) is still open and must NOT be merged or applied by this release.** If `origin/main` is anything other than the pin (a later merge, #428 above all), STOP and ask for a re-pin note.

## What ships

- **#432 (SYNC-289):** the LegBot empty-bill skip is visible. Same bills skipped as before; the reason is split (`text_not_exposed`, `newest_text_pending`, `no_text`, `no_version`, `text_too_short`); the run end line and summary add `skipped_empty_by_reason`, `skipped_empty_bills` (up to 50 ids per reason) and `skipped_empty_more`, only when something was skipped; one operator alert (`legbot.empty_skips`) when skipped bills are more than 10% of a walk of at least 20 bills (not a dry run).
- **#433 (SYNC-290):** `config/sync_schedule.yaml`: the two 120th Congress sessions (`120 chamber=lower`, `120 chamber=upper`) leave the USA nightly list until 2027-01-03, because a scrape of a session that has not started exits 1 and alerts every night. The 119 sessions stay. Config only, no code. The schedule reload (SYNC-232) re-reads the file within about a minute of a checkout update; the image rebuild below also carries it.
- **#434 (SYNC-292):** the post-archive LegBot hand-off (EC2 to the Mac) resends its first request up to 3 tries, waiting 30 s then 90 s (`LEGBOT_RELAY_CONNECT_RETRY_DELAYS_S`), on a refused or timed-out connection only; connect timeout 10 s, read timeout unchanged at 3600 s. The final alert text ends "(tried 3 times)". Cause: the Mac restarts on every release, so the US 119 hand-off after the archive on 12-21 hit a refused connection.

No new setting, no `.env` change, no migration, no manifest change. Pins UNCHANGED: core `d5bd4c6b91f46b5e2489b2b35946d72183fed9e1` and the ddp-sync loader's scrapers copy `b9c38720d6a138522113343aecd49eb294f3164c`, as in `cee51a7`. Build with exactly these two; prod says if either differs on the host.

## Gates before (all must hold; if one fails, wait and report)

1. Nothing in flight: no LegBot session walk and no NH chain running; `ddp-sync status` reads "safe to restart" (Mac); in-flight cloud scrapes recorded as on 12-21 (they resume after a restart).
2. Not inside 05:00-07:00 UTC, and not within a minute of a scheduled slot.
3. No archive or scrape mid-run on either host. Consider the NH archive window and the first OH and DC nightly walks (the new walks started this week): if any is running or due within the hour, wait.
4. `git fetch origin`, then `git rev-parse origin/main` prints the pin exactly.
5. Ramon's own words (see "Go" below). No broker release needed for this update (the diff touches no broker contract); prod says if it knows otherwise.

## Steps

**EC2 (prod agent), as in `cee51a7`:**
1. Record in-flight jobs and the schedule job list; tag the running image `ddp-sync:pre-f669c195`; save the container log (mode 600).
2. `git fetch origin`; `git merge --ff-only f669c1953aa4ed640b864982300f71d58f20f3b4`; read `git rev-parse HEAD` back (40 characters).
3. Full image build with core `d5bd4c6b...` and scrapers copy `b9c38720...`.
4. ONE container restart; wait for healthy.
5. Read back (below).

**Mac (Ramon's step; prod does not touch it):** the same code, since the one-bill route and the relay receiver run there.
1. `ddp-sync status`: "safe to restart".
2. `git fetch origin`, `git rev-parse origin/main` must print the pin (the safe restart pulls main and cannot pin).
3. `ddp-sync restart --dry-run` first (no sudo since #429), read it.
4. `ddp-sync restart`. Add `--yes` only on Ramon's own words; without it a run at or near its limit waits.

Order: EC2 and Mac in either order, but do the Mac restart OUTSIDE any archive hand-off window (the Mac refusing connections during its restart is exactly what #434 retries; the EC2 side with #434 live is the one that retries, so EC2 first is preferred).

## Read-backs

- Running commit on each host = the pin (EC2: checkout HEAD and the image; Mac: checkout HEAD).
- EC2: container healthy, restart count 0, no Traceback or ERROR in the first 4 minutes; `GET /ddp-sync/v1/schedule` job list the same count as after `ab1b4d05` (57 jobs), `scheduled_skipped` STILL exactly `ma` and `mn`; `check-core-pin-drift.py` OK for core `d5bd4c6b...`; `tesseract 5.3.0` from the image.
- Mac: `ddp-sync status` shows the restart and no lost run.
- **SYNC-290 acceptance:** the USA schedule entry no longer lists session 120 (read the loaded schedule or config), and the first USA nightly run after the release has NO session-120 alerts AND still scrapes 119 (lower and upper) and archives. Read it from the run log, not from silence.
- **SYNC-292:** the constant `LEGBOT_RELAY_CONNECT_RETRY_DELAYS_S` is present in the running code (grep in the checkout and the image), value (30, 90).
- **SYNC-289:** on the next LegBot walk, a `skipped_empty_by_reason` line appears in the run end line if anything was skipped (a walk that skips nothing correctly has none). No alert is expected unless skipped bills pass 10% of a walk of 20 or more.
- Report counts and lines only.

## Stop rules

Stop and report (no retry, no further step) on: `origin/main` not the pin; a gate failing; build failure; container not healthy in 5 minutes or restart count above 0; any Traceback in the first 4 minutes; `scheduled_skipped` not exactly `ma` and `mn`; the job count changing; drift check not OK; the Mac restart refusing or hanging; any session-120 alert or a missing 119 scrape on the first USA nightly after release.

## Rollback

Previous pin `ab1b4d05773150dcf154c22b668ec1de506b7656`. EC2 as in `cee51a7`: re-tag the saved image `ddp-sync:pre-f669c195` as running (or `git merge --ff-only`-style checkout of `ab1b4d05` and rebuild with the same two pins), one container restart, same read-backs. Mac: Ramon checks out `ab1b4d05` and does the safe restart again. A rollback also puts session 120 back in the nightly list (alerts return) and drops the relay retry. Needs Ramon's words.

## Not authorized

Everything else: merging or applying #428 (MA/MN hold release; its own later go), any `config/` or manifest change beyond the one in #433, any scrape, archive or LegBot trigger, any call of the ledger-embed route, any restart outside the steps above, any pin change, any Mac action by prod, `BILL_ARTIFACT_FULL_SWEEP_DAYS` changes, Voatz.

## Go (one line, for Ramon to say or edit)

"Yes: update ddp-sync to main `f669c1953aa4ed640b864982300f71d58f20f3b4` (#432, #433, #434): EC2 by prod (core `d5bd4c6b91f46b5e2489b2b35946d72183fed9e1`, scrapers copy `b9c38720d6a138522113343aecd49eb294f3164c`, one container restart); the Mac by me, no `--yes`; #428 is NOT part of this." Valid until used or 2027-01-04. Reminder dated: the two 120 entries must be added back to the USA list between 17:00 UTC 2027-01-03 and the 03:00 UTC run of 2027-01-04 (owner: the "CAMS and LegBot upgrades" session, named by Ramon on 12-22; SYNC-291, due 2027-01-03).

## What I check afterwards (read only)

Mac checkout HEAD = the pin; service answers; `ddp-sync status` after the restart; a USA nightly run with no session-120 alert and 119 scraped and archived; the retry constant in the code; the first walk's `skipped_empty_by_reason`. I run nothing against production and start no model run.

Not verified from here: whether the Mac is already on `ab1b4d05` (update 2's Mac step); the Fargate log reason for the exit 1 on session 120; the installed safe-restart script on the Mac; whether any walk or chain is running now; the next USA nightly time.

Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
