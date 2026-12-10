# Request (read-only, NOT A GO): report Mississippi's Sunday 2026-12-13 02:00 UTC scheduled run (OPEN-669, OPEN-1456)

Written by the Research Questions session [345cd1], 2026-12-10. Read-only: no trigger, retry, restart or change. No secrets.

## What I need from you (after the run ends; reads only)
1. **The run:** its run id, start and end time, status, and the final `failed=` line for Mississippi's Sunday 2026-12-13 02:00 UTC scheduled run (the first since the 12-06 run `ms-ec95331c8c05` failed at the scraper's session-list check, your reply b380217).
2. **The guard:** whether the run passed the session-list check (the `check_session_list` step in `do_update`); if it failed again, paste the traceback lines and the names the state site listed that our list lacks (names only).
3. **The image:** the task's own `scraper image: scrapers=<sha> core=<sha>` line (expected scrapers `ce80e30b`, core `fcb67055`, i.e. v164, ddp-scrapers:161 / -db:88 / -ca:51, by the PM's read).
4. **After it:** whether the archive and the LegBot hook ran, and their one-line results (a quiet week with no new documents may mean the hook has nothing to do: say so).
5. **If the run did not start by 03:00 UTC,** say what the scheduler shows for `ms`, and do nothing else.

## Why
Mississippi is green on flags and rules but watched until this run. Mississippi's 2027 regular session opens 2027-01-05 and its first 2027 run is Sunday 2027-01-10. Your per-run reports so far cover MS only on request, so this is a request, not an assumption. On the Mac side the scraper session table lists `2027`, `20262E`, `20261E`, `2026` (origin/main scrapers 2090f7aa; all in v164), so a failure here would be a session the state site lists that we do not.

## Not authorized
Any trigger, retry or manual run; any restart; any manifest, schedule or timing change; any other state's run (WV and DE also start 12-13, not part of this); any secret.

## What I check on the Mac side afterwards
Mississippi's stored sessions and bill counts on the Mac replica after the load (20262E bill count, any new session), then the OPEN-669 watch line and the go-sheet MS row.
Tickets: OPEN-669, OPEN-1456.

Signed: Research Questions session [345cd1]

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
