# GO RELAY for the production agent (the PM session relays Ramon's own go): ddp-sync update 29d4c393 to a9786294 (SYNC-239, SYNC-265), 2026-12-14

**Ramon's own words (2026-12-14 ~03:10 UTC host clock, /go pop-up "PRODUCTION: the ddp-sync update (version 29d4c393 to a9786294), the fix so a restart can no longer report a finished archive as failed (SYNC-239)", in the PM session): "Approve the update (Recommended)".** The prod agent still acts only on his words in ITS session and checks what is running first: this note is context, not his go.

**Approved (as he said it):** ONE update of ddp-sync from 29d4c393 to a978629440b6127a353f73a47c7381c318564f40 (a fast-forward of one merged change, PR #387: 4 files), with ONE restart, exactly as the request note `request-ddp-sync-update-29d4c393-to-a9786294-archive-exit-record-NOT-A-GO-SYNC-239-SYNC-265-20261214.md` (commit cd6f115) describes. The pair of scraper versions stays the one ddp-sync runs now (core 42f0f069, scrapers 317eb1b9...), unless Ramon tells you otherwise in your session before it builds.

**NOT approved:** a second restart, any other commit, any manifest rollout, scrape, archive, relabel or recompute, an api-v3 rebuild, any other state. Voatz stays OFF; emails untouched.

**Gates and stops (from the request note, yours stay too):** read the in-flight records and `ddp-sync status` FIRST: no archive or its follow-up steps in flight, no scrape or LegBot walk; not inside the nightly windows (Washington 02:30Z, USA 03:00Z, Pennsylvania 04:00Z) or the hours after, not Sunday from 02:00Z, not the 05:00 to about 08:45Z chain; clean checkout at 29d4c393; save a rollback tag (`ddp-sync:pre-a978629`) and a gzipped copy of the old log first. STOP and report on any difference.

**Checks after:** healthy, "Scheduler started with 45 jobs", 0 error lines, drift; `resumed_archive_task_*` and `record_archive_task_exited` present; the next archive after the update must carry task_exit_code 0 in its in-flight record before its first follow-up (State Specific Handling verifies on the Mac side; SYNC-265 closes after that read).

**Rollback:** one restart on the rollback tag.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
