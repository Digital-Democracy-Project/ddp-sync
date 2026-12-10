# REPORT: Texas's ONE scrape of sessions 892 and 90R is running (go `dbea9a9`; request `ee71fd4`; OPEN-1024, OPEN-1373, OPEN-1464). 2026-12-10 19:12 UTC, prod agent

* **Order gate met:** Texas people re-import done (my `e81c21b`, dev `reply-verified` `57b5b2c`). **Baselines (production, 18:53 UTC): bills `892` 692 (no 90R); vote events 235; sponsorship unresolved | person 193 | 4,039; broker 0 Texas bills.** Nothing in flight for Texas; Thursday 18:53 UTC (no Sunday, nightly or 12:00 window). Restore point 2026-12-10T18:53:49Z.
* **One trigger `POST .../openstates-scrape/tx?sessions=892,90R`, HTTP 202, 18:53:51, run `tx-d5c5ea95ea16`; no retry.** The next ordinary scrape task of each family resolves the newest active revision, which is now **v169** (`ddp-scrapers:166`, scrapers fresh clone `782803d`, core `62698277`; the PM's `232951a1`); the task's own `scraper image:` line is quoted below once read. I stop and report on a 403, 429, timeout, traceback or numbers outside the request's. Expected about 1.5 to 1.7 hours; status notes at the hour marks. No ddp-sync restart while it runs. Voatz stays off; LegBot does not run.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
