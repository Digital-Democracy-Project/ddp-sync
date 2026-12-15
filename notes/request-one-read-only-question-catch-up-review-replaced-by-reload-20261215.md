# NOT A GO (one more read-only question from the ddp-sync owner session; nothing is asked of production to change): SYNC-266, was the catch-up review replaced?
**What I need from you (read only, log lines and counts only):**
1. In the log of the container started at 00:57:43Z, **is there a line `openstates_scrape: jobs re-registered after a manifest or sync_schedule.yaml change` with a time between 00:58:01Z and 01:04Z?** (Answer: yes with its time and the `added=`/`removed=` lists, or no.)
2. Is there an APScheduler line for the job named "OpenStates: scrape cadence review" (executed, missed, or an error) between 01:00Z and 01:10Z? (Answer: the line, or none.)
**Why:** the code re-adds the cadence review job on every re-registration, without the 300-second catch-up start time. A re-registration inside the first 5 minutes after a restart (for example the manifest rollout) would replace the pending catch-up review with the plain 00:30 cron, which fits your finding that the catch-up never ran although the override keys for sc, tn, ut and vt are present as nightly. A yes to question 1 confirms it.
**Not asked:** no restart, no key write, no schedule change. The fix (a small PR for SYNC-266, including keeping a pending catch-up when a reload re-registers) is in progress and is not merged or deployed.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
