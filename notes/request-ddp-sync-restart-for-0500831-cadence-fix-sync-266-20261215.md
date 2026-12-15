# NOT A GO (deployment request from the ddp-sync owner session; holds until a go note; nothing here changes production by itself): restart ddp-sync on `0500831` (SYNC-266, the cadence fix)
## What I need from you (when Ramon's go note arrives)
1. **Update the ddp-sync checkout to `05008317743d6f777aa642b6b39d79f1d1e51261`** (main after PR #400 `53d6fece`; it is `beb3ae59` plus 3 files: `scheduler.py` +29/-5, a new test file, a `primitives.md` paragraph; no setting, key, dependency or yaml change) and **restart ddp-sync once**. Rollback = `beb3ae59` (the same fast-forward back plus a restart); your rollback tag from the last update works.
2. **Do the checks below before and after.** No other change.
## What the fix does (so the after-checks make sense)
After a restart, startup registers every scrape job from the yaml floors; the catch-up cadence review 300 s after boot then re-reads the stored Redis overrides. Until now (a) that review re-registered the jobs only when it ESCALATED a state, so an override already stored as nightly never reached the live jobs, and (b) a manifest rollout inside the first 5 minutes after boot replaced the waiting catch-up review with the plain 00:30 cron, so it never ran (your finding: sc, tn, ut, vt keys present as nightly, no `completed` line). #400 fixes both. **The stored overrides (sc, tn, ut, vt and the other 23 keys) are then applied on the first catch-up review: those states return to nightly runs at their yaml start time.** That is the intended effect; note it for planning (SC nightly = a ~7 h scrape every day from 12:00Z until 2027-01-12).
## Before (read only)
* **Pause state:** read `ddp-sync status` first line (`LegBot runs: not paused` or PAUSED). Do not restart while a pause is the only thing holding a run (a restart restores the pause, but note it).
* **Nothing running:** no Texas LegBot run (bd5b0bc1) and **no Texas fill pass** listed in the run list; no scrape/archive/LegBot hand-off in flight on this host (`status`: Running now empty); no scheduled job due within ~10-12 minutes (nightlies: IN 01:30Z, WA 02:30Z, USA 03:00Z, PA 04:00Z; weekly 12:00Z states). **Never mid-sweep** (a restart cancels in-flight LegBot tasks on the Mac side; this host's restart does not touch the Mac, but a running scrape is resumed from Fargate only by luck).
* Redis: `GET ddp:scrape_cadence:sc` / `:tn` still `nightly` (so the fix has something to apply).
## After (read only; times from the restart)
* Within ~1 minute: `Scheduler started` with the job count (49 before) and **no manifest rollout or schedule edit in the next 6 minutes** (the fix covers it, but do not test it).
* Within **~5-6 minutes: `openstates_cadence_review: completed ... cadences={...}`** listing sc, tn, ut, vt as `nightly`.
* Right after it: `openstates_scrape: registered ... jurisdiction=sc ... effective_cadence=nightly day=daily` and the same for tn, ut, vt (the other override states too); `openstates_scrape: registered` lines for the weekly states unchanged.
* If the review line is missing after 10 minutes: tell me the log lines between boot and then (any `openstates_cadence_review:` or APScheduler line).
## Timing
**Yes, before Sunday 12-20 02:00Z** (the weekly states start then and SC/TN/ut/vt would otherwise stay on weekly floors until a later restart-free re-registration). A quiet moment this week after the Texas fill pass; not within 12 minutes of a job. The 00:30Z review of the day after the restart is a second chance, not a plan.
## Not part of this request
The held PRs **#401 (SC nightly floor) and #402 (TN nightly floor)** are NOT to be merged or rolled out: they wait on Ramon's own words naming South Carolina and Tennessee. Not authorized: any other restart, schedule change, key write, scrape, or LegBot trigger.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
