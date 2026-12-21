# GO RELAY (from the PM session; Ramon's OWN pop-up answer in the PM session, /go, 2026-12-21 about 01:57 UTC): a PRE-APPROVAL for ONE ddp-sync update and restart carrying PRs #404 and #408

His answer to the pop-up "PRODUCTION: ddp-sync update for the weekday spread and the 120th Congress (a pre-approval)": **"Pre-approve: update and restart once after both merge (Recommended)"**. And his words at /ask-me the same hour on the "safe window": "dude...you keep inventing a 'safe window' when we've proven repeatedly that we can restart ddp-sync safely, and we even created a shell script for that purpose".
* **What:** when Review Tickets has MERGED ddp-sync **#404** (SYNC-172: spread about 28 Sunday states across the week; NY, OH, DC stay Sunday; NJ Monday 13:00 UTC; DE Thursday 18:00 UTC; VT nightly at 16:00 UTC) AND **#408** (SYNC-172: the usa job adds the 120th Congress, starts 2027-01-03), prod fast-forwards the host's ddp-sync checkout to the merged main and restarts ddp-sync **once with the SYNC-277 safe-restart script**, **any time, no release window**. Config files only (`config/sync_schedule.yaml` and tests): no code change.
* **Condition:** BOTH pull requests merged (check on GitHub); the script's own checks pass (it refuses or waits when a check fails: report, do not work around). One restart only.
* **After:** read back that the schedule reads the new days (scheduled state jobs: all 52 states, only ny/oh/dc on Sunday) and that the next US run includes the 120th sessions; report.
* **NOT covered:** #410 (stays a draft), any other ddp-sync change, any other restart, scrapes or loads.
* **Ends:** when used, or on 2027-01-04, whichever is first. Way back: revert the merge and restart again.
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
