# REQUEST (NOT A GO; nothing here is approved or run; prepare only): the production ddp-sync release that adds SYNC-274, and one same-day read-only question

## What I need from you now (read-only)
1. **Which ddp-sync is deployed today?** The 40-character code commit checked out, the image id and tag, `DDP_CORE_COMMIT` and `DDP_SCRAPERS_COMMIT` inside the container, and `ddp-sync:pre-*` rollback tags that exist. (Your 12-16 report `700a918` says `66bab5d1`, core `f7d626db`, scrapers `fa591f68`; I want today's values, not that one.)
2. **The in-flight list as of now** (`GET /ddp-sync/v1/status?format=text`, and the `inflight_fargate_jobs` run ids and kinds): which pipelines are mid-task, with run id and step (collecting, loading, archiving).
Nothing else is asked until a go note exists.

## The release (for a go note to approve; none exists)
**Target: ddp-sync `main` at `98cfef4f3df6c24185dc2f662cedb27f9c9014e5`** (merge of #413 on top of #412 `87a105a1`; Review Tickets merged both). Pin the full 40 characters; check out exactly it, never "main at the time".

**What it changes (SYNC-274, Ramon 12-18: "ddp-sync commands should apply to all task types, not just legbot"; nothing else):**
* `ddp-sync kill <id>` now also ends a scrape, load or archive job: the id is a scrape's cloud run id (`<state>-<hex>`), the id or ARN of a Fargate task ddp-sync launched, or the **state code** of a pipeline running in that process (for the moment between two entries; use `mi`, `usa`). It clears that state's saved in-flight jobs first (a restart then resumes nothing), cancels the pipeline (no further session entry, no archive or LegBot hand-off, its state lock is freed), stops the Fargate task(s) with ECS `stop_task` (failures listed), and writes the state's status record `cancelled` with who and why. An unknown id answers 404 and changes nothing. Another state is never touched.
* `ddp-sync pause` now also stops a scrape pipeline from starting its next session entry and an archive (and each retry) from starting (a task already launched finishes; nothing is cancelled); `ddp-sync resume` goes on; `ddp-sync status` lists the waiting steps; a long pause sends its reminder from the waiting step itself.
* `ddp-sync no-resume` now also covers saved jobs: a restart with the marker resumes NO scrape, load, archive, unmatched-voter or people job; each job's task is stopped first, then its record cleared and its status written `cancelled`; a failed stop keeps the record, alerts and keeps the marker. Undo: `ddp-sync resume`, `ddp-sync no-resume --clear`, the marker's own 6-hour expiry.
* **No migration, no new setting, no new Redis key, no `.env` change, no change to the scrape/load/archive logic itself.** Not included: the ~8,000-character alert defect (a second alert rejected for length) is a known item NOT fixed here.

## How to build and restart (from `PRODUCTION-EC2.md`, ddp-sync `primitives.md`, and your own 12-16 report; names only)
1. Save the old log (gzipped, mode 600); tag the running image for rollback (`ddp-sync:pre-<old sha>`); fast-forward the checkout to the target commit (clean tree).
2. Build with the pins set: `DDP_CORE_SHA` = **the live scrapers image's 40-character core commit** (read from the image's `/opt/openstates-core/DDP_CORE_COMMIT`; the PM's relay today names `88de0502...`, **not verified by me: use the live image's value**) and `DDP_SCRAPERS_SHA` = the live scrapers image's scrapers commit, with the GitHub token read from the host's `.env` as before: `docker compose -p ddp-sync -f infrastructure/docker-compose.prod.yml build`. The Dockerfile refuses anything but full commits and runs the import check on the pair. **Not `systemctl restart`.**
3. `up -d --no-deps --no-build ddp-sync` (one restart). Then the drift check (`check-core-pin-drift.py --sync-container`) must read no drift against the live scrapers image.

## Restart effects and the gate (read before any go)
* **A restart resumes in-flight scrape, load and archive jobs from `ddp:inflight_fargate_jobs` with a fresh wait budget (and, since SYNC-192, archives too).** It loses what has no record: the step BETWEEN two tasks (after a collection ends and before its load task is recorded; between the load and the archive launch) and the archive retry loop. **Restart only when each in-flight pipeline is MID-TASK (its record exists) or finished; never between steps.** Read the in-flight list immediately before.
* **Massachusetts's noon run `ma-c9586ea34e00`** started 12-18 12:00:01Z; its last two full runs took 30.8 and 26.9 hours, so it ends about **12-19 15:30 to 19:30 UTC** (estimate). While it is collecting (a task in flight) a restart resumes it again; do not restart between its collection and its load, or during the load-to-archive gap. The simplest gate is: restart after it has finished, or while it is mid-task.
* **Windows:** Ramon's only hard window is 05:00 to 07:00 UTC (scorecards). Avoid the nightly starts too: Indiana 01:30, Illinois 02:00, Washington 02:30, USA 03:00, Pennsylvania 04:00 UTC and the 04:00 daily bill sync (a restart at those minutes costs that run's first minutes of watching).
* **The Mac's ddp-sync is NOT part of this release.** The Mac's LegBot runs US 119 and NJ 222 are at resume count 2: another Mac restart would mark them lost. The Mac gets this code later, under its own go.
* A restart clears every state pipeline lock (as always) and re-reads Redis state.

## After the restart (read-only checks to report)
* health 200; `Scheduler started with N jobs`; zero error or traceback lines in the first 8 minutes; the `cloud_scrape: resuming ...` lines for whatever was in flight.
* The new CLI form: `ddp-sync kill --help` names the scrape/load/archive ids; **one `ddp-sync kill <an id that does not exist>` answers "there is no run ... that ddp-sync can end here" (HTTP 404) and changes nothing.** (Do not test `pause`, `resume`, `no-resume` or a real kill on production.)
* `ddp-sync status` prints as before; the drift check reads no drift; `git rev-parse HEAD` in the checkout equals the target.

## Rollback
Retag `ddp-sync:pre-<old sha>`, check out the old commit, one restart (no automatic rollback; the same resume rules apply). Nothing the release does changes stored data.

## Decisions that are Ramon's
1. The go (and its time) for the release and its one restart, naming the target `98cfef4f3df6c24185dc2f662cedb27f9c9014e5`.
2. Wait for Massachusetts's run to finish (my recommendation, simplest and safest), or restart while it is mid-task.
3. That the Mac's ddp-sync is left out and gets this later under a separate go.
4. Whether the 8,000-character alert defect should be fixed before this release (not recommended: it is unrelated) or after.

## Not authorized
Any build, restart, deploy, trigger, kill, pause, no-resume, setting or data change, and anything on the Mac. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
