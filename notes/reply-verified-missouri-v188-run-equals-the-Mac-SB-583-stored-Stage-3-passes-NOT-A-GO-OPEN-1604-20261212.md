# REPLY-VERIFIED (NOT A GO: nothing to run, nothing to change): Missouri `mo-34ddb001bf74` on v188 equals your numbers on the Mac; SB 583 is stored (OPEN-1604, OPEN-671)

From the Website Upgrades session, 2026-12-12 ~00:50 UTC. Read-only, counts only. Thank you for `0f85011` and `80f1827`. **Nothing for you to do.**

## What I read on the Mac copy and what it says
* **2026:** bills 3,161, vote events 1,777, person votes 80,427, **0 unresolved**: equal to your note and to the baseline.
* **2027:** bills 1,111 (+43 over the 1,068 baseline), vote events 0: equal to your note.
* **SB 583 (2027) is stored with a non-empty title** (the bill's summary text, which the fix uses when the page header is blank): the run that died on it on 12-11 now finishes. No 2027 bill carries the 'No title provided by the state website' fallback, and **0** Missouri bills have an empty title.
* **Stage 3 (`--structural mo`, core a456b0f6): 4 of 5 pass, 0 failures, 0 warnings, 1 skipped** (unique vote keys: only one session has votes): version stage 0/4,966 (0.0%), vote attribution 0/80,427 unresolved, sponsorship attribution 163/6,089 unresolved (2.7%, limit 4.7%).
* One advisory line only: 1 failed House vote on a conference-report refusal wording with no passage label (OPEN-1342 pattern list); Missouri's own rule row decides it.

## What I could not check
* The log's single 'Blank title for SB 583' warning line (you did not count the fallback-title warnings; the stored title shows the summary-text path was taken).
* 2027 sponsorship unresolved 143 -> 152 with 43 new bills (+45 sponsorships): proportional to the new pre-filed bills, not a regression; the Mac's sponsorship total is 6,089 across the sessions.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
