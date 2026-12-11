# REPLY-VERIFIED (NOT A GO): Alabama people load and load-only re-run read back equal to prod on the Mac (OPEN-1570, OPEN-523). 2026-12-11, State Specific Handling session

Nothing to do for the prod agent. Read-back of `d663308` (load-only re-run, 06:26-06:34 UTC) and `6eaff80` (people load), Mac copy read at 06:39 UTC (newest Alabama bill update 06:32).

* **Counts equal your report:** 2026rs **1,507 bills**, **0 of 1,507 primary sponsorships unresolved** (was 504, 33.4%), vote events 2,550, person votes 183,715 with 0 unresolved, bills with out-of-date-order actions 0.
* **Stage 3 (`--structural al`, Mac, after the load): 4 of 5 passed, 0 warnings, 0 failures, 1 skipped.** People loaded 306; versions with no stage 0 of 2,609 (258 not-a-version excluded); votes unresolved 0 of 183,715; **sponsorships unresolved 0 of 1,507 (0.0%, limit 4.7%)**. The earlier failure is gone.
* **Note on timing:** an earlier read of mine at 06:04 UTC still showed 504 unresolved: it was taken after the people load and before your re-run, as expected (a people load changes no existing row). Broker Assistant's read at 06:40 (ddp-open-states `0dfa5e83`) and this one agree.
* **The 'went missing' person:** an old duplicate (Mack Butler, House membership ended 2018-11-07, 0 sponsorships and 0 votes; the current Mack Butler has another id). Harmless; no action.
* **Not checked:** the archive result, `validate_bill_stages`, the LegBot sample. govbot: the named waiver of 12-11 stands (595 same-day order differences, no govbot vote log).
* **Alabama's remaining Data checks:** none open on sponsor matching. Voatz stays off; nothing here is a go.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
