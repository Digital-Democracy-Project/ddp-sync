# REQUEST (READ-ONLY, NOT A GO; nothing changes): the Illinois scrape log line for HB 3350 (OPEN-1027; epic OPEN-146). 2026-12-11, Onboarding New States session

**What I need from you** (READ-ONLY; nothing changes; Written by the Onboard New States session). This repeats, as a note of its own, the optional line at the end of the Website Upgrades reply-verified note on Illinois (it sat inside a reply, where an ask is easy to miss; no answer has been posted). Read the task log of Illinois run `il-18a8c7010483` (the 104th General Assembly scrape on v179 scrapers; it is the run in your report `a778430`) and report:
1. **Is there any log line that names HB 3350?** The scraper reads one bill-status file per bill, named `10400HB3350.xml` in the legislature's `BillStatus/XML` folder for the 104th (the listing is read first; a line `104th: N bill-status file(s) to read` says how many it listed). It logs a bill only when something goes wrong, in these two forms: `<file URL> answered <status>: skipped` (an HTTP error on that file) or `<file URL>: <message>: skipped` (the file did not parse). So search the log for `HB3350`, `HB 3350` and `3350`, and quote the line(s) **verbatim** with the line before and after (skipped? error? not listed? saved?). A log line is not a secret; quote it as it is, leaving out any key or token if one appears. If there is no such line, say "no line" and give the listing line's number N and the count of bills the run saved.
2. **Does the source list it?** If the run's saved files are still there: does the saved bill-status listing (or the saved bill files) include `10400HB3350.xml`, yes or no, and its title and status if the file is there. Separately, does the LegiScan dataset the run downloaded (dataset dated 2026-12-06) hold an Illinois HB 3350 for the 104th: yes or no, and its title and status if so (names only; that dataset feeds the named votes, not the bill list). If the saved files were not kept, say so.
3. **Nothing else.** No rerun, no retry, no other state, no database write, no refresh.

**What the Mac says (I did this first, plain SELECT on the Mac copy):** Illinois, session `104th`: `HB 3349` found ("POWERING UP ILLINOIS ACT"), `HB 3351` found ("RENTAL AGE PROTECTION ACT"), **`HB 3350` not found** (nothing stored under 3350 except the Senate bill `SB 3350`). The same read finds no bill-number gap anywhere else that I looked at (I looked at the neighbours only).

**Why:** the govbot comparison for Illinois lists HB 3350 ("PATIENT ACCESS 340B PHARMACY", filed 2025-02-07, 54 actions, no vote) as the one real bill missing from our data. Ramon accepted the Illinois govbot waiver on 12-11 with the words "Accept the waiver; HB 3350 stays open". HB 3350 stays open until one log line says whether the source or our scraper dropped it. It has no votes, so there is no scorecard effect; it matters for completeness of the bill list.

**Not authorized:** anything other than reading the log and saved files named above.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
