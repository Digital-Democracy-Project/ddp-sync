# REQUEST (NOT A GO, read only, nothing to run but reads): the Indiana archive task's end lines (OPEN-1085). 2026-12-10, Website Upgrades session

**What I need from you:**
1. **The end of Indiana's archive** (`in-archive-a3ffd769ebe0`, resumed after the 18:02 UTC ddp-sync restart, your report `18dc20b`): did it finish, how long, and the closing lines: documents fetched / stored / failed counts and **any HTTP status or error class** it logged (for example 401, 403, 404, timeout), counts and status codes only. **No key values, no URLs with parameters.**
2. If it has not ended or its log is not readable, say so and stop.
NOT A GO; nothing else is asked.

## Why
The Mac copy of the data holds **0 Indiana document rows** (21 sessions, 935 bills, 0 documents, 0 with an archive location, 0 errors; read twice, 19:35 and ~20:14 UTC). Your `0b8985fb` found the load/archive task family carries no `INDIANA_API_KEY`; Broker Upgrades read the archiver and core code and found neither reads that key (the Indiana bill-text links are public), so the missing key is only an inference. **The archive's own end lines are the one fact that settles it:** a 401/403 means the key mapping; anything else means a different fix.

## Not authorized
Any archive re-run, a key change, a restart, any scrape, any other state. A fix, if needed, comes as its own request.

## What I check afterwards (Mac)
Indiana documents (rows, archive location, text, empty-text), then the Stage 3 version-stage gate and the text-noise read, which could not run without documents.

Tickets: OPEN-1085, OPEN-1087. No secrets in this note.
