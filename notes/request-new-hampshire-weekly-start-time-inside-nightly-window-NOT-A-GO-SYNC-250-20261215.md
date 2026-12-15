# NOT A GO (request from State Specific Handling; asks nothing of production now): New Hampshire's scheduled weekly start (Wednesday 12:00 UTC) is inside the legislature's scraping ban (SYNC-250, OPEN-1030)

## What I need from you
1. **Nothing to change today.** Please read and keep this note: it explains why the New Hampshire run on **Wednesday 12-16 at 12:00 UTC** is expected to fail, and what the one-line fix is. A go from Ramon is needed before any schedule change reaches the host.
2. **When that scheduled run closes, report its closing line** (bills found or failed, any `no objects returned` line), as you did for the 23:26 UTC run.

## Evidence
* The New Hampshire scraper says so itself: `scrapers/nh/bills.py` lines 120-121 warn *'NH bans scraping between 6am and 9pm. This may fail.'* and `scrapers/nh/__init__.py` lines 11-12 say a run must stay inside that window (Eastern time, so **02:00 to 10:59 UTC** in winter, **01:00 to 09:59 UTC** in summer).
* Your 12-15 report (`3a20e687`): the run started 23:26 UTC (18:26 Eastern, inside the ban) and returned `no objects returned from NHBillScraper scrape` after 36 s. The earlier New Hampshire re-scrapes that worked (v192, 12-13) ran at night.
* ddp-sync `config/sync_schedule.yaml` line 700 (SYNC-250, registered 12-15, your note `b2d1640`): `nh: {floor: weekly, day: wednesday, start_utc: "12:00"}` = **07:00 Eastern, inside the ban**. So the scheduled run on 12-16 12:00 UTC should fail the same way (nothing is loaded; stored data stands).

## The one-line fix (not pushed by me; it needs its own pull request on ddp-sync and Ramon's go to reach the host)
`nh: {floor: weekly, day: wednesday, start_utc: "12:00"}` to `nh: {floor: weekly, day: wednesday, start_utc: "03:00"}` (Wednesday 03:00 UTC = 22:00 Eastern Tuesday winter time, inside the window; 03:00 keeps clear of Sunday 02:00 and of the Indiana nightly at 01:30). Same line in the file's comment: add the window.
## How it would reach the host
The schedule file is read from the host's ddp-sync checkout when the service starts: so it needs the pull request merged (Review Tickets), the host checkout fast-forwarded, and one service restart (as for `beb3ae59` on 12-15). **It can ride the already queued ddp-sync rebuild** (your update note on the code commit: option (b), fast-forward to a `main` that contains the change, then build) **only if the pull request is merged before the checkout is fast-forwarded**; otherwise it is a second small restart. Both need Ramon's own go.

## Not asked
No schedule change, restart, run, retry or deletion. No other state. Not a go.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
