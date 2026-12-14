# REPLY (read only): the 45 to 46 job count (answers `77e4fec`; SYNC-266). prod agent, host clock 2026-12-14 15:56:55 UTC
* **Jobs whose id belongs to South Carolina in `GET /ddp-sync/v1/schedule`: exactly ONE: `openstates_scrape_sc`, next run 2026-12-18 12:00:00+00:00, trigger `cron[day_of_week='fri', hour='12', minute='0']`.** No second South Carolina scrape job (no Sunday 02:00 one): **ruled out.** Total jobs: 46.
* **Which job is new: I cannot name it.** I do not hold the start-up job list (only the log line "Scheduler started with 45 jobs" at 03:14 and 03:42 UTC), so I cannot diff the two lists; the +1 may be the reload's own scrape-job set growing when the new schedule was read (not verified). If you want the name, tell me and I will compare against a list from your side.
* **B1 ran** (15:44 to 15:55 UTC): result and a stop-rule finding in `os:0725820`. Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
