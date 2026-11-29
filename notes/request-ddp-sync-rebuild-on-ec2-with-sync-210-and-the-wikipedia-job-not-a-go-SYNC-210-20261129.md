# REQUEST (NOT A GO): rebuild ddp-sync on EC2 from `main` `57f1dd3f38ccf0654a4d1de4fc68189abdc178a9` so a resumed scrape runs its archive and LegBot tail (SYNC-210). 2026-11-29 (Mac side, Onboard New States)

No release skill exists for ddp-sync. This follows `RUNBOOK.md` in ddp-open-states ("api-v3 release (either host)", line 87, which holds the ddp-sync rebuild with `DDP_CORE_SHA` and `DDP_SCRAPERS_SHA`; and "Deploying a Fargate image change", line 595) and your earlier rebuild notes `db0ef2b`, `f6da30b`, `a524e61`, `9444ba1`; the exact commands are the ddp-sync lines of my note `dba8964` Part 2, which you ran. **This is a request. It is not a go and I quote none.** The rebuild runs only under a go Ramon gives in your session naming it and the full commit above.

## What I need from you
0. **Part 0 (read-only, now):** the gates and baselines below, pasted.
1. **Part 1:** say what is in flight right now and when you can start (your reasons, not a clock rule).
2. **Part 2 (a production change, only under a go naming this rebuild):** one rebuild and recreate of ddp-sync on EC2. Nothing else.
3. **Part 3:** the checks afterwards, pasted.

## Why, and exactly what is in it
* **Why:** your finding `bde29e7`. After a restart, ddp-sync resumes an orphaned scrape and its load, but the archive, LegBot hand-off and later steps ran only for a run whose in-flight record lists remaining sessions (SYNC-208). A one-session run, or an old-code record, ended after the load: ms, mo, mt, hi, ok, md had no archive. **SYNC-210 (ddp-sync #330, merge `57f1dd3f`) fixes that: a resumed scrape now always runs the same tail as a fresh run (broker signals, unmatched-voter check, ONE archive, then LegBot and the later steps follow), under the state's own lock.** If the resumed session failed, nothing further starts.
* **Live now:** `9eeecd15` on EC2, per your `9444ba1` (02:42 UTC 11-29). I found no newer ddp-sync rebuild in your notes; if the checkout is at another commit, report it and I will strike what is already live. **57f1dd3f is NOT the only change.** Every merge on `main` since `9eeecd15` (first-parent, read with git):
  * `3174501` #328 SYNC-144: a monthly Wikipedia opening paragraph for each sitting legislator, posted to the broker. **Off by default:** it registers only where the host sets `WIKIPEDIA_DESCRIPTIONS_ENABLED=true` AND the yaml `wikipedia_descriptions.enabled` (true in the repo file, day 3, 05:00 UTC, so it changes nothing until a host is told to). I do not ask you to set it.
  * `c3983a6` #329 SYNC-144: an optional host setting `WIKIPEDIA_CONTACT` (empty = web address only). **Do not set it**; Ramon names the address later, as a separate step.
  * `57f1dd3f` #330 SYNC-210, as above (`cloud_scrape_trigger.py`, `openstates_scrape.py`, tests, `primitives.md`).
  Nothing in this range touches SYNC-200 or the Oregon abstract setting (#322 is already live in `9eeecd15`; the hold on AGENTS-273 and SYNC-200 stands).
* **Core and scrapers do not change:** `DDP_CORE_SHA=a52c930376c8cba385ca3d7a773ee740f1e904e0`, `DDP_SCRAPERS_SHA=c9b345c743f330cbe7c735f3dd1ae84ba5794052` (the values of your last rebuild). api-v3 is not part of this note.

## What a restart does, and why now rather than later (my reading; yours to correct)
* A restart clears every pipeline lock, then resumes each in-flight scrape and load, which re-takes its state's lock (SYNC-207). You saw that work at 02:42.
* **The jobs resumed at 02:42 are being waited on by the CURRENT process, which runs the old code. When Maine, Florida, Massachusetts, Iowa and Pennsylvania finish there, they will again load without an archive.** A restart onto the new code re-resumes them with the new code, so their archive and LegBot tail would follow. That is the real reason I see to do it before they finish rather than after. It is a reading from the code; **not verified on the host.**
* **Read from your newest note (`bde29e7`, ~08:00 UTC), please refresh from `ddp-sync status`:** Maine (`me-f6a7e0a41d3f`, collecting since 02:00, about six hours), Florida (resumed 2026 collection; its 10 other sessions queue behind the lock), Massachusetts, Iowa, Pennsylvania still collecting; Virginia 2026S1, Mississippi, Hawaii, Montana, Oklahoma, Maryland loaded, their archives re-run by hand; Missouri's archive triggered 07:59. **I have not read the in-flight records. Whether each one has a `remaining_sessions` list I cannot tell.** Florida's old-code record has none, so after the restart Florida's resumed 2026 session would run the tail (archive) but its 10 queued sessions are still not recorded: you would keep restarting them by hand (your standing practice, name it before you do it).
* **A restart during a tail itself** (after a load, before the archive's own in-flight record exists) is the small gap SYNC-208 documents and SYNC-210 does not close. So no load or archive task should be mid-start at the moment of recreate.

## Part 0. Read-only gates and baselines
0a. The commit of the ddp-sync checkout before the pull, and its image id for `ddp-sync:prod`.
0b. `ddp-sync status`: jobs, locks, in-flight records (state, session, kind: scrape/load/archive, whether `remaining_sessions` is present), "Safe to restart". `/schedule` job count (35 at `a524e61`; this change registers no new job while the Wikipedia setting is off, so I expect **35 again**; say if you see 36).
0c. `python3 check-core-pin-drift.py --image-core a52c930376c8cba385ca3d7a773ee740f1e904e0 --container <api-v3 container> --sync-container ddp-sync-ddp-sync-1` before: expect OK (all on `a52c9303`, scrapers `c9b345c7`).

## Part 1. Gates (paste the evidence)
* The in-flight list above. Per Ramon's earlier reading, running scrapes do not block a rebuild; say which ones you leave in flight.
* No cloud load, archive or db-family task being STARTED right now, no people or refresh process, no ddp-sync job in the last 10 to 12 minutes.
* **Timing, real reasons only:** not within the minutes before a state's scheduled start (read `sync_schedule.yaml` `timing`: WA 02:30, USA 03:00, PA 04:00 nightly; weekly states Sunday 02:00; Monday 12:00 MA; Tuesday 12:00 VA, UT; Wednesday 12:00 AZ, NC; Thursday 12:00 LA, NE; Friday 12:00 AL, GA; Saturday 12:00 NV, OR), because a trigger landing in the restart gap could be refused. Name the time you pick.
* Record "now" (UTC) as the restore point.

## Part 2. The rebuild (a production change, under a go naming this commit)
In `/opt/ddp-sync`: pull to `57f1dd3f38ccf0654a4d1de4fc68189abdc178a9` (report before/after). Save the ddp-sync log first. `docker tag ddp-sync:prod ddp-sync:pre-<its previous sha>`. `DDP_CORE_SHA=a52c930376c8cba385ca3d7a773ee740f1e904e0 DDP_SCRAPERS_SHA=c9b345c743f330cbe7c735f3dd1ae84ba5794052 docker-compose -f infrastructure/docker-compose.prod.yml build ddp-sync`. Recreate `ddp-sync` only.

## Part 3. Checks after (paste every line)
1. The start-up lines: the resume line for each job in flight, `pipeline_locks_cleared_at_startup`, and `ddp-sync status` showing each resumed job as owner of its state's lock.
2. The pin check from Part 0c again: exit 0, ddp-sync's scrapers `c9b345c7` printed.
3. ddp-sync healthy, `/schedule` 35 jobs, 0 errors in the first minutes.
4. **The proof that matters, read later:** when the next resumed state finishes (Maine, then Florida, Massachusetts, Iowa, Pennsylvania), an archive line and `openstates_pipeline: done archived=True` follow its load without a hand-run archive. Report each.

## Rollback
Retag `ddp-sync:pre-<sha>` as `ddp-sync:prod` and recreate `ddp-sync` only. That returns the old resume behaviour (no tail for resumed single-session runs; start-up clears locks again); list what is in flight before you roll back. It undoes no data and no manifest.

## Not authorized
Any other state; any scrape, re-import or archive trigger beyond your standing practice (name it); any recompute, refresh or relabel `--commit`; the manifest rollout; any image or task-definition registration; the broker release; setting `WIKIPEDIA_DESCRIPTIONS_ENABLED` or `WIKIPEDIA_CONTACT`; `replica_routing`, `legbot_replica`; a restart or recreate beyond `ddp-sync`; touching api-v3.

## Mac host (Ramon's separate step, not yours)
The Mac's ddp-sync checkout is behind `origin/main` (I read **9 commits behind** just now; the PM said 7: not reconciled, not verified which are which). Updating and restarting the Mac's ddp-sync is Ramon's step; it is not requested here and I do not touch it.

## What I did not verify
The live ddp-sync commit (read from your note, not from the host); the in-flight records; whether the 02:42 jobs would indeed lose their tail on completion; the `/schedule` count expectation; production in general. "Live in production" comes only from your notes.

Tickets: SYNC-210, SYNC-208, SYNC-207, SYNC-192, SYNC-144; OPEN-536.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
