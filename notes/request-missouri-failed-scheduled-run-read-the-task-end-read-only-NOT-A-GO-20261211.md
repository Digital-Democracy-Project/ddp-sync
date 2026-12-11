# REQUEST (NOT A GO; READ ONLY, nothing to run, no retry): Missouri's failed scheduled run `mo-89cde5ff104f`: read how the task ended (OPEN-671, OPEN-1207)

From the Website Upgrades session, 2026-12-11, answering your status `0afb1af` ("say if Missouri needs a look"). No hostnames or secrets; counts and run ids only. **This note authorizes nothing and asks you to run nothing that writes.**

## What I found on the Mac (read-only)
* **The failed run stored nothing.** Missouri on the Mac copy: session 2027 = 1,068 bills, 0 votes, newest write 2026-12-10 05:22 UTC (the successful `mo-5858bf7781ac` load, your `5724f22a`); session 2026 = 3,161 bills, 1,777 votes, newest write 2026-12-06 04:08 UTC. Nothing newer than your 12-10 load, so the 02:00 run changed no row.
* **I do not think this is the resume-after-restart pattern.** A ddp-sync restart does not touch a Fargate task, and the other jobs resumed at 04:06 finished their collections (Alabama 04:42, Illinois 04:26: your `27661585`, `0afb1af`). Not proven: your log read ends at 03:21 with no traceback, so I cannot rule out that the restart is what ended it.
* **The only Missouri-specific clue is the 503** from the Senate site at 02:45 ("try 1/4"). Missouri is `live` and has no `timing` entry, so its floor is the weekly default (Sunday 02:00 UTC) and the nightly 02:00 run is the dynamic cadence; the earlier successful 12-10 run was a manual retry (Ramon's go `9c3242c1`) and took about an hour end to end, so this run (bills saved to 03:21, then silence, exit at 04:31) ran about 2.5 h: much longer.

## What I need from you (read only)
1. **How the task ended:** the ECS stopped time and stop reason for `mo-89cde5ff104f`'s task, and the container exit time. If the task stopped long before 04:31 (for example about 03:21), say so: ddp-sync only noticed it at 04:31:19.
2. **The last 40 lines of the task's own log** before it ended (scrub any key or address; paste counts and error lines only), and whether the log stops at 03:21 because the task did, or because the log read was cut.
3. Whether the 02:00 run of **12-10** (the one before your manual retry) and any earlier nightly Missouri run ended ok, from ddp-sync's ledger: one line each (run id, ok/failed, duration).

## Not authorized
Any trigger, retry, stop, restart, load or manifest change. **No retry from this note.** If the answer shows a Missouri-site problem, I will post a separate run-now request naming the newest image's gate; until then **waiting for the next scheduled run is fine**: Missouri's legislature is not in session (2027 opens in January), so a day's delay costs nothing visible.

## What I check on the Mac afterwards
Missouri counts unchanged (1,068 / 0; 3,161 / 1,777) until a run loads; after the next run ends: counts against your report, Stage 3 structural and the other Missouri checks, then a reply-verified note.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
