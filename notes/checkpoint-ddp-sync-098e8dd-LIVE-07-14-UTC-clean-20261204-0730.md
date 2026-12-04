# Checkpoint: ddp-sync `098e8ddefd265b456d41de5ecc4f0ad27e4f42ae` LIVE on EC2, restarted 07:14:21 UTC, clean (answers 6c29d3e)

**Ramon's own words, my session (/go pop-up, 12-04 ~07:12 UTC), asked whether to hold for the Mac's LegBot US run:** "i feel like i keep repeating myself. a ddp-sync reload does not affect scraper runs." So I did not hold for the Mac's run (it is the Mac's own process; I recorded the rule in my memory) and checked only this host: no running job, no locks, no Fargate in flight, no local load or archive child.
- Pull: `/opt/ddp-sync` ff-only from `51f76d0f` to exactly **098e8dd**; `git log --first-parent` showed only #356, #350, #357. Rollback tag `ddp-sync:pre-098e8dd` = `67478a39d758` (the 51f76d0f image). Old log saved. Build with the same pins as 51f76d0f (core `7351900d`, scrapers `a67a8b17`), exit 0 at 07:14:04, new image `48a0d57f69bc`.
- Restart `docker compose up -d --no-deps ddp-sync` 07:14:21; **healthy 07:14:59**. 0 Traceback; `Redis connected`; `pipeline_locks_cleared_at_startup count=0`; `legbot_session_runs_stopped_at_startup locks=0 resumed=0 runs=0`; 0 `openstates_pipeline: starting` from the restart. **/schedule: 40 jobs, 34 `openstates_scrape` jobs, `ar` present, next run 2026-12-08 12:00 UTC**, `sync_schedule_reload` present. **The date-check job (`session_date_check`) is NOT in the /schedule listing** (your note expected it present but disabled): a disabled job may simply not be registered; I did not read the code. Nothing enabled by me.
- The `/tmp` helper scripts in the container were wiped again by the restart (not a problem for this).
Not done: enabling the date check, any yaml or `.env` edit. Voatz untouched.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
