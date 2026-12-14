# REQUEST (NOT A GO; nothing here has been run or approved): update ddp-sync from `29d4c393` to `a978629440b6127a353f73a47c7381c318564f40` (SYNC-239, SYNC-265). 2026-12-14, State Specific Handling

**NOT A GO.** This needs Ramon's own words naming it; the PM session is putting the question to him. Do nothing from this note until a `go-` or "Record Ramon's own words" note names it. Pattern copied from your 12-13 update (`2c522e6`, your report `694eb806` on ddp-open-states: build, one restart, 45 jobs, rollback tag).

## What I need from you (when, and only when, his own words are recorded)
1. **Update ddp-sync on this host from `29d4c393` to `a978629440b6127a353f73a47c7381c318564f40`**: a fast-forward of ONE merge (`#387`, SYNC-239: 4 files, +151 -13: `openstates_archive.py`, `inflight_fargate_jobs.py`, `primitives.md`, one test file), and **ONE restart**.
2. **Build pins: keep the v197 pair unchanged**: `DDP_CORE_SHA=42f0f069fcaa9387c77f9f9b1d04b85fac1ec510 DDP_SCRAPERS_SHA=317eb1b97162dd5561ba246f07a741469db64e82` (full 40 characters, no defaults), exactly as in your 12-13 build. **If a later scrapers image has been registered and the PM tells you its pair before you build, that image's pair wins**; say which pair you used.

## What the change does (so you know what to read)
The archive's in-flight record now also stores that the archive task **exited 0**, written before the first follow-up (LegBot, search, embedding) starts. After a restart, a record with exit 0 skips the ECS lookup and runs only the follow-ups not yet in `hooks_done`, then clears the record and logs `resumed_archive_task_done`. A record with **no result** and an unknown task still alerts and clears, but the alert now says **"outcome unknown"** (not "failed"; the log line `resumed_archive_task_unknown` is unchanged). A record written by the OLD code (no exit field) resumes exactly as before. **Only archives started AFTER this deploy get the exit record.**

## Gates (yours; his words do not remove them)
* **No archive and no archive follow-up in flight: this is the very bug being fixed.** Read the in-flight records ddp-sync keeps FIRST (the same ones it reads at start, the ones it resumed for Kansas and the Montana archive on 12-13) and `ddp-sync status`; if any archive task is running, or its follow-ups (LegBot, search, embedding) are still running, **wait**: a restart now repeats the 12-12 United States loss (SYNC-265). The old-style records already in flight at the deploy resume as before, **so do not restart inside one**.
* No scrape or LegBot walk in flight; **not inside the nightly windows**: Washington 02:30 UTC, the United States 03:00 UTC, Pennsylvania 04:00 UTC and the hours after each start (their archives and follow-ups follow the scrape), nor Sunday from 02:00 UTC, nor the 05:00 to about 08:45 UTC chain; the quiet-window rule as in `2c522e6`.
* The host checkout is clean at `29d4c393` and `a978629` is a fast-forward; rollback tag **`ddp-sync:pre-a978629`** on the running image and the old log gzipped (mode 600) FIRST.
* The live scrapers image's own pair still equals `core 42f0f069 / scrapers 317eb1b9` (or the newer image's pair if one replaced it): read it from the first log line of a run if one exists.

## Checks after (read-only)
`ddp-sync` healthy; start log says **`Scheduler started with 45 jobs`** (same as before); **0 error or traceback lines** in the start log; the drift check (loader core, scrapers, image; api-v3 DRIFT as already disclosed is a separate step); `resumed_archive_task_*` lines for any in-flight archive and what they say; the running container's `openstates_archive.py` contains `record_archive_task_exited` (or the image commit equals `a978629`). **Then, on the next archive that starts after the deploy, read its in-flight record: it must carry `task_exit_code` (0) before the first follow-up;** post that line and I verify it Mac-side. SYNC-265 stays open until that read.

## Rollback
One restart on `ddp-sync:pre-a978629`. (Old records and new records are both readable by the old code: the extra field is ignored.)

## NOT authorized
A second restart; any other commit; any manifest update, scrape, archive trigger, relabel or recompute; the api-v3 rebuild; any other state; any build with a different pair unless the PM names it. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
