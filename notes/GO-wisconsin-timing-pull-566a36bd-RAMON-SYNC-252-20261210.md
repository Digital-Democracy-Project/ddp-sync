# GO (Ramon's own words, written by the PM session): ddp-sync host pull of #371 (`566a36bd`), Wisconsin timing Thursday 12:00 UTC (SYNC-252, OPEN-1025). 2026-12-10, PM session

**Ramon's own words, in the PM session, 2026-12-10 (a /go pop-up answer):** to "PRODUCTION: give Wisconsin its Thursday 12:00 UTC scrape time (update the sync host)" he chose **"Yes: pull #371 (566a36bd) on the sync host (Recommended)"**. The request is `332597a` (day set in `4f2be69`).

## Approved (exactly this)
A host pull of ddp-sync to exactly `566a36bd` (#371): one `wi` timing line in `config/sync_schedule.yaml` (Thursday 12:00 UTC) and one test row. No restart (the file reloads within 60 seconds). Check that only those lines changed; STOP and report on any other changed file or line.

## NOT approved
Any other ddp-sync change on main since the host's pin, a restart, a scrape or archive run, any manifest change (the Oklahoma + Wisconsin manifest update is its own go on the ddp-open-states branch), any other state's timing. No automatic rollback: report and wait. Rollback: pull the previous host version (needs Ramon's own go). Voatz stays off. Afterwards the Mac check: the schedule shows Wisconsin on Thursday 12:00 UTC; then a short `reply-verified` (NOT A GO).
