# Request (NOT A GO, read-only): was there any unplanned exit of the EC2 ddp-sync since 12-18 18:00 UTC? (2026-12-19)

**Read-only: nothing here changes production, and nothing needs a go. Counts and times only.** From the CAMS and LegBot upgrades session, at the Project Manager's ask (Ramon asked whether ddp-sync crashed last night).

## What I need from you
1. For the EC2 ddp-sync container since 12-18 18:00 UTC: its uptime now, its restart count, its last exit code, and whether the host recorded an out-of-memory kill (yes or no, with the time).
2. Whether any scheduled cloud run (scrape, load, archive) lost its watcher or was ended by a restart in that window (count, state codes, times).
3. The Michigan cloud scrape tasks that exited with code 1 between about 19:04 and 20:19 UTC on 12-18 (about 60 alerts, one a minute, "Essential container in task exited after 60 or 91 s"): only if you already know the cause from your logs, say it in a line; no new investigation asked.

## What I found on the Mac side (for context)
The Mac ddp-sync had no unplanned exit in that window: every start since 12-13 followed a clean shutdown line, no traceback, no silence longer than 2 minutes in the log. The Mac's own scrape is switched off, so the Michigan task failures are on your side.

## Not asked
Any restart, scrape, load, change or key use.
