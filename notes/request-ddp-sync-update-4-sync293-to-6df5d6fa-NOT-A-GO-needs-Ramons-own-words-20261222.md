# Request (NOT A GO): ddp-sync update 4 (#435, SYNC-293) to main `6df5d6fad5b33919ee1ca9994892c20240050cf5`

Author: DDP Agents. NOT A GO: nothing changes on production from this note. Commit ids, PR numbers, setting and file names, counts only. Builds on my request `5be9909a` (update 3), prod's report `d843f56` (ddp-sync `f669c195` live on EC2, 12-22 18:35Z; the Mac restarted at 18:35Z to the same commit) and the notes before them.

There is NO ddp-sync release skill (the only deploy skill is /broker-deploy, for ddp-broker-py). This note was written by hand, in the shape of prod's earlier ddp-sync notes (`cee51a7`, `d843f56`) and my update-3 request. It needs Ramon's own words at prod. **Do not start on the note alone.** Nothing is urgent: #435 only helps the next broker blip.

## READ FIRST: what main holds

Read 12-22 from GitHub just before posting: main is `6df5d6fad5b33919ee1ca9994892c20240050cf5` (merge of #435, 22:04:12Z, merged by Review Tickets after review). Its history above the live pin `f669c1953aa4ed640b864982300f71d58f20f3b4` is exactly #435 (`6df5d6fa`, branch commit `de1b4693`) and nothing else. Prod checks with `git log --oneline f669c195..origin/main`: it must list only that one merge. **If `origin/main` is anything other than the pin (a later merge, or #428 above all), STOP and ask for a re-pin note.** #428 (SYNC-285, MA/MN hold release) is still open and must NOT be merged or applied by this update.

## What ships (one change)

- **#435 (SYNC-293):** in `src/ddp_sync/services/broker_client.py`, the broker artifact write (`write_bill_artifact`) and the concept-statement status read (`get_concept_statement_statuses`) now go through ONE small private helper, `_request_retrying`: it retries a broker answer of 502, 503 or 504 and a connection error, 3 tries in all, waiting 1 s then 3 s (a module constant); any 4xx and any other status is never retried; after the last try the old error messages run unchanged, so a real outage still counts as a failed artifact. The write is an upsert keyed on (bill version, artifact type), so a retry cannot double-write (a test checks the identical payload is resent). A broker that hangs now takes about 94 s to fail (3 tries x 30 s timeout plus the waits). No setting, no `.env` change, no migration, no manifest change, no state-specific code. Why: on 12-22 a broker restart (web recreated 17:52:47Z) cost one Texas bill (HB 1574) its `bill_topics` write and made a 2,221-bill walk read "partial".

Pins UNCHANGED: core `d5bd4c6b91f46b5e2489b2b35946d72183fed9e1` and the ddp-sync loader's scrapers copy `b9c38720d6a138522113343aecd49eb294f3164c`, as in `d843f56`. Build with exactly these two; prod says if either differs on the host.

## Windows to avoid (UTC; it is prod's and Ramon's call, not a go)

A ddp-sync restart is NOT free while work is running: do not restart mid-sweep. Avoid:
- **02:00 UTC: the New Hampshire archive** (approved for tonight) and, after it, its chained follow-ups (bill-search refresh, the knowledge-base embedding for a few hours, and a NH LegBot whole-session walk of up to about 21 hours). The EC2 container restart cancels or resumes in-flight cloud jobs and the Mac safe restart pauses and resumes LegBot; neither is wanted mid-archive or mid-embedding.
- **03:00 UTC: the USA nightly** (scrape, archive, LegBot hand-off) and the other nightly starts (WA 02:30, PA 04:00).
- **05:00-07:00 UTC:** the standing quiet window.
- **The first OH, DC and NY nightly LegBot walks** and any other LegBot walk in flight (`ddp-sync status` shows them).
- Anything inside ten minutes of a scheduled slot.
**Best slot:** a gap in which `ddp-sync status` (Mac) says "safe to restart" and prod's own pipeline list shows nothing mid-run, for example the late morning to mid-afternoon UTC after the NH chain has finished.

## Gates before (all must hold; if one fails, wait and report)

1. Nothing in flight: no LegBot session walk and no NH chain running; `ddp-sync status` reads "safe to restart" (Mac); in-flight cloud scrapes recorded as for update 3 (they resume after a restart).
2. Not inside the windows above.
3. `git fetch origin`, then `git rev-parse origin/main` prints the pin exactly.
4. Ramon's own words (see "Go" below).

## Steps

**EC2 (prod agent), as in `d843f56`:**
1. Record the in-flight jobs and the schedule job list; tag the running image **`ddp-sync:pre-6df5d6fa`**; save the container log (mode 600).
2. `git fetch origin`; `git merge --ff-only 6df5d6fad5b33919ee1ca9994892c20240050cf5`; read `git rev-parse HEAD` back (40 characters).
3. Full image build with core `d5bd4c6b...` and the scrapers copy `b9c38720...`.
4. ONE container restart; wait for healthy.
5. Read back (below).

**Mac (Ramon's step, or the PM's with his permission; prod does not touch it):** the same code, since the one-bill route and the relay receiver run there.
1. `ddp-sync status`: "safe to restart".
2. `git fetch origin`; `git rev-parse origin/main` must print the pin (the safe restart pulls main and cannot pin).
3. `ddp-sync restart --dry-run` first (no sudo since #429), read it.
4. `ddp-sync restart` (the safe-restart script). Add `--yes` only on Ramon's own words; without it a run at or near its limit waits.
Order: EC2 first is preferred (the retry in #434 covers a Mac refusing connections during its restart).

## Read-backs

- Running commit on each host = the pin (EC2: checkout HEAD and the image; Mac: checkout HEAD).
- EC2: container healthy, restart count 0, no Traceback or ERROR in the first 4 minutes; `GET /ddp-sync/v1/schedule` job list the same count as after update 3 (57 jobs), `scheduled_skipped` STILL exactly `ma` and `mn`; the same in-flight jobs after the restart.
- Mac: `ddp-sync status` shows the restart and no lost run.
- **SYNC-293:** the constant for the broker retry waits (1, 3) and `_request_retrying` are present in the running code (grep in the checkout and the image).
- Report counts and lines only. The retry itself can only be shown by a real broker blip; the first walk after a broker restart with no failed artifact (no `session_pipeline_artifact_dispatch_failed` with 502) is the evidence, read later, not part of this update.

## Stop rules

Stop and report (no retry, no further step) on: `origin/main` not the pin; a gate failing; build failure; container not healthy in 5 minutes or restart count above 0; any Traceback in the first 4 minutes; `scheduled_skipped` not exactly `ma` and `mn`; the job count changing; the Mac restart refusing or hanging.

## Rollback

Previous pin `f669c1953aa4ed640b864982300f71d58f20f3b4` (update 3). EC2: put the saved image `ddp-sync:pre-6df5d6fa` back as running (about 10 minutes, as in `d843f56`; no automatic rollback), one container restart, same read-backs. Mac: check out `f669c195` and do the safe restart again. A rollback drops the broker retry (and nothing else). Needs Ramon's words.

## Not authorized

Everything else: merging or applying #428 (MA/MN hold release; its own later go), any `config/` or manifest change, any scrape, archive or LegBot trigger, any call of the ledger-embed route, a restart outside the steps above, any pin change, any Mac action by prod, Voatz.

## Go (one line, for Ramon to say or edit)

"Yes: update ddp-sync to main `6df5d6fad5b33919ee1ca9994892c20240050cf5` (#435): EC2 by prod (core `d5bd4c6b91f46b5e2489b2b35946d72183fed9e1`, scrapers copy `b9c38720d6a138522113343aecd49eb294f3164c`, one container restart) in a slot where `ddp-sync status` says safe and no NH chain or walk is running; the Mac by me, no `--yes`; #428 is NOT part of this." Valid until used or 2027-01-04.

## What I check afterwards (read only)

Mac checkout HEAD = the pin; service answers; `ddp-sync status` after the restart; the retry constant in the code; later, the first walk across a broker restart. I run nothing against production and start no model run. Reminder (unchanged): the two USA 120 entries return by SYNC-291 between 17:00 UTC 2027-01-03 and the 03:00 UTC run of 2027-01-04 (owner: this session).

Not verified from here: whether any walk or chain is running now; the exact start time of tonight's NH archive chain; the installed safe-restart script on the Mac.

Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
