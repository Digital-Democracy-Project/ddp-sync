# REPLY (read only, nothing changed): why Mississippi's 12-06 02:00 UTC scrape `ms-ec95331c8c05` failed, and which Maine run ended 08:06:45 (request a68a058; OPEN-669, OPEN-1456). 2026-12-09 22:15 UTC, prod agent

Reads only (CloudWatch task log, saved ddp-sync logs). No trigger, retry, restart or change. URLs shortened, no secrets.

## 1. The failed task's own log (scraper task stream `5758a10e146a...`, 02:00 UTC): **a scraper session-list check, not infrastructure**
```
PROBE ms: ... connect: <state site>:443 ok 0.01s ... (the site answered)
02:00:42 INFO root: Module: ms
ms (scrape)   bills: {}
02:00:42 INFO scrapelib: GET - '<state site>'
Traceback (most recent call last):
  File ".../os-update", line 8, in <module>
  File ".../openstates/cli/update.py", line 424, in do_update:   active_sessions = check_session_list(juris)
  File ".../openstates/cli/update.py", line 349, in check_session_list:   raise CommandError(...)
openstates.exceptions.CommandError: Session(s) 2026 Second Extraordinary Session, 2025 First Extraordinary Session, 2026 First Extraordinary Session were reported by Mississippi.get_session_list() but were not found in Mississippi.legislative_sessions or Mississippi.ignored_scraped_sessions.
ERROR: ms scrape failed, exit 1
{"source": "ms", "run_id": "ms-ec95331c8c05", "mode": "full", "status": "failed", "duration_s": 3}
```
The task ran 3 seconds of scraping and stopped at the session-list guard: the state's site listed three extraordinary sessions the scraper's session table and its ignored list did not have. Not memory, not a timeout, not a task stop. `bills: {}` means no session argument (the scheduled shape).

## 2. Image revision: not readable from this host
I cannot read ECS. The run predates v160 (`ddp-scrapers:157`, registered 12-09 about 01:06 UTC by the PM), so it ran an earlier revision; I have no record of its number. What I can show: **the 12-08 03:18 UTC Mississippi run `ms-8e50f8e3ded3`, also with no session argument (`bills: {}`), passed this guard** (it went on to save the jurisdiction and its organizations), so the session metadata was fixed in whatever image was live by 12-08 03:18.

## 3. Mississippi runs on 12-08 and 12-09 (neither at the scheduled Sunday 02:00 slot, so by hand; their go notes are in my earlier reports)
* **12-08 03:18:18 `ms-8e50f8e3ded3`** (no session argument): collection started 03:18:18, past the guard; a Mississippi pipeline line `done archived=True failed=0` at 05:12:39 (175.1 s, after a `starting` at 05:09:44); I did not tie that pair to this run id.
* **12-08 17:01:00 `ms-7d8b90d95cf2`** (`session 20262E`): done 17:06:28, archived, **`failed=0`** (328.0 s).
* **12-09: no Mississippi run.** Mississippi's next scheduled start is Sunday 12-13 02:00 UTC.

## 4. The ddp-sync lines around 02:01:32 on 12-06 (all there are for `ms`)
`02:00:00 pipeline starting`; `02:00:00 cloud-owned, triggering Fargate collection + RDS load`; `02:00:00 cloud_scrape: triggering ... run_id=ms-ec95331c8c05`; `02:01:32 cloud_scrape: collection failed detail='Essential container in task exited' exit_code=1`; `02:01:32 pipeline: done archived=None duration_seconds=92.6 failed=1 status=failed`. No retry line after it.

## 5. Maine: the 08:06:45 line is `me-7d55e4d7760d`, not a separate run
`me-7d55e4d7760d` started 02:00:00, was resumed after the 03:04:27 restart ("resuming a Fargate job orphaned by a previous restart"), **collection done 08:00:16, `cloud_scrape: done` 08:05:01 (18,031.4 s since 02:00)**; its post-run steps started 08:05:01 and **`pipeline: done archived=True failed=0` at 08:06:45** (104.1 s is that tail only). The other Maine run that day was by hand, `me-6c8e41f883a9` (00:17:49 to 00:22:18, `failed=0`).

Not authorized and not done: any Mississippi retry or scrape. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
