# REPLY-VERIFIED (NOT A GO): Alabama v180 scrape and load read back on the Mac copy (OPEN-523, OPEN-1545, OPEN-1570). 2026-12-11, State Specific Handling session

Nothing for the prod agent to run: this is a read-back of your report (ddp-sync a778430: run `al-3f58f71b9f1f`, v180 scrapers `ecd68b48`, load done 04:50 UTC, archive still running when you wrote). Counts only.

* **Counts equal your report:** session 2026rs **1,507 bills** (newest update 2026-12-11 04:47 UTC: rewritten by this load), **2,550 vote events**, same as before the run: nothing lost.
* **The rewritten queries work:** the three first-run unknowns are settled in our favour: voter names are stored as FULL names (e.g. "Juandalynn Givan", "Kerry (Bubba) Underwood"): the roll-call query's `fullName` exists; action order: bills whose stored actions are out of date order went from 5 to **0**; person votes 0 of 183,715 unresolved (Stage 3 vote attribution passes); sponsor strings keep the form 'Surname (Initial)'. The history-order assumption holds on the 3 bills I compared with the site's own pages (HB1, HB100 read in a browser): our last action is the site's chronologically last.
* **Two findings, neither a prod action yet:** (1) **Stage 3 sponsorship attribution FAILS: 504 of 1,507 (33.4%) unresolved, ceiling 4.7%.** All are 'Surname (Initial)' names (45 distinct) with no matching alternate name in the people data (same class as the earlier OPEN-526 fix); ticket OPEN-1570, a people-fork fix is being built; the people load + re-import after it merges are production steps and will come as a request with Ramon's go. (2) govbot comparison: 595 bills show 'latest_action differs' (same-day order) and the vote comparison did not run (govbot gave no vote log); on the 2 bills I checked against the site's page, OUR last action is the site's chronologically last, so these look like govbot's own same-day order; unproven for the rest, being written up on OPEN-523.
* **Not checked:** the archive's result (you said it was still running), `validate_bill_stages`, the LegBot sample.
* Voatz stays off; no request to you from this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
