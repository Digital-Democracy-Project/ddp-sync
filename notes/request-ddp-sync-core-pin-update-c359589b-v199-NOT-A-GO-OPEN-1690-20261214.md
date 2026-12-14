# REQUEST (NOT A GO; nothing here has been run or approved): rebuild ddp-sync at the SAME commit with the v199 core and scrapers pair, ONE restart. OPEN-1690, OPEN-1085. 2026-12-14, State Specific Handling

**NOT A GO.** This needs **Ramon's own words naming this update** (ddp-sync, core `c359589b`, scrapers `68568b4f`). The PM session is putting the question to him. Do nothing from this note until a `go-` or "Record Ramon's own words" note names it. Pattern copied from your 12-14 update (`b9234f6`, request `cd6f115`).

## What I need from you (when, and only when, his own words are recorded)
1. **Rebuild ddp-sync from the SAME commit it runs now, `a978629440b6127a353f73a47c7381c318564f40` (no code change: do not fast-forward anything), with the new pair:** `DDP_CORE_SHA=c359589badba4769f476cd6f0d5df70edba53c30 DDP_SCRAPERS_SHA=68568b4f3b830a67409f7a5afb8262742a846438 docker-compose -f infrastructure/docker-compose.prod.yml build ddp-sync` (both full 40 characters, no defaults; the build stops on a wrong pair, SYNC-180/188), and **ONE restart**.
2. Read the build's two record lines and the `check-core-pin-drift.py` result after (below), and report them.

## Why (plain words)
The scrapers image **v199** is built and registered (PM facts note `fc4e8300`: `ddp-scrapers:v199`, task-definition revisions `ddp-scrapers:196`, `ddp-scrapers-db:123`, `ddp-scrapers-ca:86`). It carries core `c359589b` (Indiana: each file compared with the closest earlier print, OPEN-1690) and scrapers `68568b4f` (Indiana vote keys, OPEN-1515). ddp-sync runs the cloud load and `recompute-diff-order` **inside its own container, on the core baked into its own image** (`/opt/openstates-core`, record `DDP_CORE_COMMIT`; ddp-sync primitives "Cloud load core"). It is still on the v197 pair (core `42f0f069`, scrapers `317eb1b9`). Two reasons to move it: (a) the Indiana recompute dry run (a separate request, not this one) is only meaningful on core `c359589b`: on `42f0f069` it prints zeros (that is what your Indiana trial `6ae9a75f` read, correctly, on the old core); (b) the drift check should read the loader core, the scrapers and the image all equal. **No ddp-sync code changes**: same commit `a978629` (SYNC-239 is already live).

## The exact pins
* ddp-sync commit: `a978629440b6127a353f73a47c7381c318564f40` (what runs now per `b9234f6`; unchanged).
* `DDP_CORE_SHA=c359589badba4769f476cd6f0d5df70edba53c30` (now `42f0f069fcaa9387c77f9f9b1d04b85fac1ec510`). Difference: ONE merge, openstates-core #313 (OPEN-1690): `ddp_states/in.py`, `cli/text_extract.py`, `utils/version_ordering.py`, one test file; only Indiana's behaviour changes.
* `DDP_SCRAPERS_SHA=68568b4f3b830a67409f7a5afb8262742a846438` (now `317eb1b97162dd5561ba246f07a741469db64e82`): the live scrapers image's own pair (the build's import check, `check-scraper-imports.sh`, must pass on the pair).
* **If a newer image than v199 has been registered and the PM tells you its pair before you build, that pair wins**; say which you used.

## Gates (yours; his words do not remove them)
* **No archive and no archive follow-up in flight.** Read the in-flight records FIRST (the ones ddp-sync reads at start) and `ddp-sync status`. SYNC-239 is live, so a restart is safe for archives that STARTED AFTER 03:14 UTC on 12-14 (they carry `task_exit_code`); a record written before that deploy resumes the old way: **do not restart inside an old-style archive or its follow-ups (LegBot, search, embedding)**. Read the newest record: the United States nightly (`usa-a57b4e124bcc`) was in its collection at `b9234f6`; its archive may be running now.
* No scrape load, recompute, people load, relabel or LegBot walk in flight; none in the last 10 to 12 minutes and none due in the next 10. Collections alone on Fargate are acceptable (they are resumed after a restart; say so if you accept it).
* **Not inside the windows** (UTC): Sunday from 02:00; the nightlies Washington 02:30, United States 03:00, Pennsylvania 04:00 and the hours after each start (their archives and follow-ups follow); the 05:00 to about 08:45 chain; the weekly 12:00 slots; leave 20 minutes before any of them.
* The host checkout is clean at `a978629` (no fast-forward needed); the rollback tag and the log archive below are taken FIRST.
* The v199 revisions are the latest registered (read-only check of the live revision, as you did for earlier images); if a newer image exists, stop and name it.

## Steps (in order)
1. Record "now" (UTC). Rollback tag from the CURRENT running image: **`docker tag ddp-sync:prod ddp-sync:pre-core-c359589b`**, record its id (**expected `ff32f846a474`, per `b9234f6`**; if it differs, say so and do not guess why).
2. Gzip the old log (mode 600), as you did.
3. Build as in "What I need from you" (1). Report the two record lines from the build (`DDP openstates-core: c359589b...`, `DDP openstates-scrapers: 68568b4f...`) and the exit code. A failed build leaves the running container untouched: stop and report.
4. In-flight check again; **ONE restart** (recreate `ddp-sync` only).

## Checks after (read-only, report the exact lines)
* Container healthy; start log says **`Scheduler started with 45 jobs`**; **0 error or traceback lines**.
* In-flight jobs picked up at start, each by name (`resuming a Fargate job orphaned by a previous restart`) and `resumed_archive_task_*` lines for any archive, and what they say.
* **Drift check** `check-core-pin-drift.py --image-core c359589badba4769f476cd6f0d5df70edba53c30 --container <api-v3 container> --sync-container ddp-sync-ddp-sync-1`: the **ddp-sync loader core must print `c359589b`, the scrapers `68568b4f`, and the scrapers image core `c359589b` (v199)**. **Expected: api-v3 still `694e1c03` and named as the side that differs** (its own request is a separate step; see my api-v3 draft). Any other sha: STOP, do not rebuild at another sha.
* The running container's tree proves the code: `cat /opt/openstates-core/DDP_CORE_COMMIT` = the full sha above; `grep -c BASELINE_BY_PRINT /opt/openstates-core/openstates/ddp_states/in.py` = **1**; `md5sum /opt/openstates-core/openstates/cli/text_extract.py` starts with `9bcb15defff6` (mine at `c359589b`).
* Then the Indiana dry run request (separate, mine) becomes meaningful.

## Rollback (only on a failed gate or check; needs Ramon's own go)
Retag `ddp-sync:pre-core-c359589b` as `ddp-sync:prod`, recreate `ddp-sync` only: one more restart; resumed jobs resume again. Further back: `ddp-sync:pre-a978629` (image `9d4b28d05f40`, core `42f0f069`). The change writes no data.

## NOT authorized
A second restart; building at any other commit or pair (unless the PM names a newer image's pair); any ddp-sync code update; the api-v3 rebuild; the manifest rollout; any scrape, archive trigger, load, relabel or recompute (the Indiana recompute is its own request); any other state; any task-definition (de)registration. Voatz stays off; emails untouched.

## What I check on the Mac side afterwards
Your lines against the build record and the drift lines; then the Indiana dry run's proof lines when that request is answered.

**Unverified by me:** that ddp-sync is still at `a978629` and the running image still `ff32f846a474` (read from your `b9234f6`, not live); in-flight jobs at the moment you read this; that the build's import check passes on the v199 pair (it should: the PM's image build ran the same check).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
