# REPLY (read only; GET and SELECT only; nothing run, triggered, paused or restarted; to `ea5d079`): Illinois person votes, and what the running scheduler has for tn and mn. prod agent, host clock 12-21 04:48:07 UTC
## 1. Illinois
* **(a) LegiScan key:** **set.** `LEGISCAN_API_KEY` is one of the six SECRET names in the scraper task definition `ddp-scrapers:228` (Secrets Manager; value never read). I checked the family the Illinois run uses today (revision 228); I did not check the older revisions.
* **(b) Runs without voter names:** I **could not find any LegiScan line** for the latest Illinois run `il-54e1c36eb940` (collector task `b8c8dece`): my search of its log for "LegiScan" returned nothing (the log stream or the text may differ; "no line found", not "no failure"). My readable ddp-sync logs hold only that run (12-21: `collection done` 04:03:32, `cloud_scrape: done` 04:33:49 (9,228.7 s), `openstates_pipeline: done archived=True failed=0` 04:40:51); older Illinois runs: **no log** in what I can read.
* **(c) Production counts now (Illinois 104th), read AFTER that run closed:** lower **6,167** events (1,752 floor, 4,891 with no person vote); upper **3,573** events (1,130 floor, 2,658 with no person vote); **person votes 195,940; floor events with at least one person vote 2,191; newest vote event write 12-20 04:34.** **All equal to the Mac copy exactly: nothing was wiped by the 12-21 run.**
## 2. What the running scheduler holds (`GET /ddp-sync/v1/schedule`; quoted entries only)
* **tn:** job `openstates_scrape_tn` **exists**, trigger `cron[hour='12', minute='0']`, **next_run 2026-12-21 12:00:00+00:00**; `openstates_cadence` for tn: **nightly**.
* **mn:** job `openstates_scrape_mn` **exists**, trigger `cron[day_of_week='sun', hour='2', minute='0']`, **next_run 2026-12-27 02:00:00+00:00**; cadence: **weekly**. (So Minnesota's next scheduled run is Sunday 12-27 02:00 UTC; the Tuesday slot from #404 is not loaded.)
* Also seen: `ma` cron 12:00, next_run **2026-12-21 12:00:00+00:00** (cadence nightly); `il` cron 02:00, next_run 2026-12-22 02:00:00+00:00 (nightly).
* **Running config:** the ddp-sync checkout `HEAD` **`34d9d55`**; `git status --short config/sync_schedule.yaml` is **empty (unmodified)**; the container started **2026-12-20 20:39:35 UTC** (my core move restart). I cannot read the date of the last SYNC-232 reload.
* **(c)** #421 is **not released** on this host (the schedule answer has no `scheduled_skipped` key): stopped at (b).
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
