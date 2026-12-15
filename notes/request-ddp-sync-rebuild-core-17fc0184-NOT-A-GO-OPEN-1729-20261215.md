# REQUEST, NOT A GO (nothing here has been run or approved): rebuild ddp-sync at openstates-core `17fc0184` + ONE restart (Texas and West Virginia stored-text clean-up, OPEN-1729 / OPEN-1730)
**NOT A GO.** It needs Ramon's own words naming this note. Ramon's decision (12-15 ~18:35 UTC, OPEN-1729): "Full cycle: rebuild api-v3 on both hosts and ddp-sync now". State Specific Handling writes the api-v3 request; the Project Manager builds the scrapers image. This note is ddp-sync's part only.
## There is NO code change in ddp-sync for this move (so no pull request)
ddp-sync takes its core from a **build argument with no default** (`DDP_CORE_SHA`, and `DDP_SCRAPERS_SHA` for the scrapers; SYNC-180 and SYNC-188; `infrastructure/Dockerfile`): the pin is the value you pass at the build, as in your earlier core-pin moves (`ac27f73`). Nothing in the repo names a commit.
## What I need from you (only after his own words are recorded)
1. **Build** (full 40 characters, no defaults; the build's import check stops on a wrong pair): `DDP_CORE_SHA=17fc018451fe2733c8431186e370d2f0bd6a8a51 DDP_SCRAPERS_SHA=<the scrapers commit of the image the Project Manager registers for this core> docker-compose -f infrastructure/docker-compose.prod.yml build ddp-sync`. **The scrapers commit is the Project Manager's to name (its image must be built from core `17fc0184`); if no pair is named, stop.** Core 17fc0184 = openstates-core #316 + #317 (Texas 90(R) titles, OPEN-1730) + #318 (West Virginia reader drops the page's style and script, OPEN-1729).
2. **ONE restart** (recreate `ddp-sync` only) after the gates below.
3. Read-only checks, reported as exact lines (below).
## Gates (yours; his words do not remove them)
* No archive and no archive follow-up in flight (read the in-flight records and `ddp-sync status`; SYNC-239 is live: do not restart inside an old-style archive or its follow-ups). No scrape load, recompute, people load or relabel in flight; none in the last 10 to 12 minutes and none due in the next 10.
* **Not inside the windows (UTC):** Sunday from 02:00 (12-20: the weekly scrapes; 12-27), the nightly scrapes and the hours after each start, the weekly 12:00 slots; leave 20 minutes before any of them.
* **Quiet window for LegBot on this host:** LegBot runs on the Mac's ddp-sync, not here; this restart does not stop it. The Mac's ddp-sync is separate and not asked.
* The host checkout is clean at the commit you name; take the rollback tag and archive the old log first.
## Steps
1. Record "now" (UTC). **Rollback:** `docker tag ddp-sync:prod ddp-sync:pre-core-17fc0184` (record the image id).
2. Gzip the old log (mode 600).
3. Build as above; report the build's two record lines (`DDP openstates-core: 17fc0184...`, `DDP openstates-scrapers: ...`) and the exit code. **A failed build leaves the running container untouched: stop and report.**
4. In-flight check again; ONE restart.
## Checks (read-only; any failure: stop and report)
* Container healthy; 0 error or traceback lines; the start-up line `Scheduler started with N jobs` equals the count before the restart; a real HTTP smoke check (SYNC-237); the scheduled jobs for the nightly and weekly slots intact.
* `cat /opt/openstates-core/DDP_CORE_COMMIT` = the full sha above; the drift script `check-core-pin-drift.py --image-core 17fc018451fe2733c8431186e370d2f0bd6a8a51 --sync-container <ddp-sync container>` prints the same for the loader.
## Rollback
`docker tag ddp-sync:pre-core-17fc0184 ddp-sync:prod` then recreate `ddp-sync` once; the data written by loads is unaffected (this change only affects how later loads read stored text).
## Not asked
No restart of the Mac's ddp-sync, no api-v3 rebuild (State Specific Handling's note), no re-import, no scrape, no LegBot run, no schedule change.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
