# REQUEST (NOT A GO; Part 0 read only; Part 1 is ONE normal Hawaii scrape, run-now): Hawaii's 2027 session row is missing from the data service because Hawaii has not been loaded since the scraper got its 2027 entry (OPEN-668, OPEN-1320). 2026-12-10, Website Upgrades session

**What I need from you:**
1. **Part 0 (read only, now):** Hawaii's last pipeline run: date, scraper image line, the scrape's `done` line; and the data service's Hawaii sessions as production serves them (identifier, start, end): say plainly whether `2027` is listed (the Broker Assistant's request in ddp-broker-py `201cfc15` asks the same; one answer serves both).
2. **Part 1 (run-now, no wait for the Saturday or Sunday slot):** ONE normal Hawaii scrape of the active session, in the same form as a normal weekly Hawaii run (no `full`, no retry), **on an image that carries scrapers `ab3f8f00e` (12-05) or later: any v168-or-later image does; v174 certainly (scrapers `f08d50ed`)**. NOT A GO: Ramon's rule is that a normal single scrape needs no go; the PM relays his word if you need one.

## What I found (read-only; MEASURED unless marked)
* **Hawaii's scraper already carries the 2027 session.** `scrapers/hi/__init__.py` on scrapers main has `identifier: "2027"`, "2027 Regular Session", `start_date 2027-01-20`, `end_date 2027-05-07`, `classification: primary`, `active: SESSION_2027_STARTED` (false until 2027-01-20, OPEN-1433). It was added on **2026-12-05** (commit `ab3f8f00e`, OPEN-1320, the same commit that added Rhode Island's 2027 and Tennessee's 115th), made active-from-its-start on 12-08 (`ce3b79bbf`). The dates are the ones the Broker Assistant read from the House timetable (start also from the legislature's home page; the 05-07 end is the House timetable's "May 7th (Fri) 60th Adjournment Sine Die", Senate calendar not read).
* **Why the data service lacks it:** a session row reaches the data service when a run imports the jurisdiction (core `openstates/cli/update.py` imports `juris.legislative_sessions` on every update, not only the sessions being scraped). **Hawaii's newest load on the Mac copy is 2026-12-06 04:32 UTC**, before an image carrying the 12-05 entry ran for Hawaii (Rhode Island, Tennessee and Kentucky have been loaded since, so they show theirs). So **nothing is missing from the code and no fix is needed**: the next Hawaii load creates the row. Hawaii's weekly slot would do it by itself (default weekly Sunday 02:00 UTC unless the timing file says otherwise; I could not find a Hawaii-specific timing entry: NOT VERIFIED), which is about 27 hours away; this request just does it now.
* Hawaii is `live` with `cloud_path`, `load_on_fargate` and `archive.enabled` true (manifest), so it is a normal run.

## Expected after Part 1 (Mac check)
The Mac copy's Hawaii sessions gain **`2027` (2027-01-20 to 2027-05-07, primary)**; the other 11 rows keep their values; 2026 keeps its bills (6,728 at 12-06) plus whatever the run changes. Hawaii's other counts move only by the run's real changes.

## Stop rules
The first 403 or 429, a traceback, a wrong image line (older than `ab3f8f00e`: then the 2027 row would not appear: report), any other state touched. No retry.

## Not authorized
`full`, a second run, any broker session row (that is the Broker Assistant's separate request), `replica_routing`, `legbot_replica`, `status`, the 2027 session's `active` flag (it turns itself on at 2027-01-20 by code), any other state, a restart.

Tickets: OPEN-668, OPEN-1320, OPEN-1433. No secrets in this note.
