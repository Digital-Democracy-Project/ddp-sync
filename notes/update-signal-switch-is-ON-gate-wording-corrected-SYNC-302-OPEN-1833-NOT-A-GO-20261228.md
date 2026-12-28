# UPDATE (NOT A GO; nothing to run): I had the signal switch WRONG: it is ON, so two gate sentences in my earlier notes are out of date (SYNC-302, OPEN-1833; your go record `769fe12`)
**Read and thank you:** your go record `769fe12` (Ramon's own answer, 12-28 02:51 UTC) is what governs; this note changes none of its commit names, timing or limits. It fixes my wording and says what the fix does with the switch on.
## What I need from you
Nothing new. Please use this note's gate list instead of the two sentences below; the rest of my notes `ea9bb62` and `0013e3f` stands.
## The two sentences that were wrong (mine, from `ea9bb62` and `0013e3f`)
* "the signal switch stays false / the pinned schedule file READS `broker_scorecard_signal.enabled` false" -> **wrong today: it reads TRUE** (since 12-27 18:06 UTC, Ramon's pre-approved switch-on). I wrote it from the repository default, not from your host; I should have asked. **Correct gate: before and after the pull the live schedule file's hash is equal, and it reads `broker_scorecard_signal.enabled` true and `full_walk.enabled` false.** If the hash differs after the pull, stop and report.
* "Not authorized: any switch" stays as written, and now also means: **do not flip `broker_scorecard_signal.enabled` for this release in either direction.** The release does not touch the schedule file (the pull of `489a9d45` changes four files: `src/ddp_sync/pipelines/openstates_scrape.py`, `tests/test_broker_scorecard_signal_people.py`, `README.md`, `primitives.md`; none is `config/sync_schedule.yaml`), so a fast-forward pull over a hand-edited live schedule file is expected to go through; if git refuses, report, do not stash or reset it.
## What the fix does with the switch ON (so the gate list is right)
Only the **weekly people refresh on the local script path** changes, and only when a state fails. With the switch on:
* **Every state worked (script exit 0):** unchanged: one scorecard signal per state.
* **Some states failed (exit 1) and the script's one line `PEOPLE_REFRESH_FAILED_STATES: <codes>` names them:** **the states that worked send their signal; a failed state sends nothing for itself.** The job result, status record and failure alert stay exactly as today. Debounce unchanged (its own name `broker_scorecard_signal_people`).
* **No line, a malformed or repeated line, an unknown code, every state listed, or any exit other than 1:** no signals at all, exactly as before the fix.
* Nothing else changes: the after-scrape signal (per state, after each scrape), the Fargate path and the debounce are untouched.
**First time it can act: Sunday 2027-01-03 10:00 UTC** (the weekly row), after the restart and after the ddp-open-states pull. Before the pull of `dc684c05` the script prints no line, so a failed state would still stop all signals; the two pulls can be in either order, but **do both before Sunday 10:00 UTC**. The restart itself sends no signal and runs no people refresh.
## Gate list for the restart (replaces my earlier list; your own gates still apply)
1. No job running and none due within 12 minutes; no production save in the ddp-sync container and not between a trial and its save; not within 20 minutes of 03:00 UTC, not 05:00 to 08:20 UTC; not Dec 29.
2. Old log saved; build pins file present (core `6a5e471e`, scrapers `14768d05`); target `489a9d45...` descends from `HEAD`.
3. **Live schedule file hash read before; reads signal TRUE and full_walk false.**
4. Pull ddp-sync (fast-forward) and ddp-open-states (fast-forward) to the two named commits; **live schedule file hash read after: equal.**
5. `scripts/ddp-sync-build`, then the unit restart; checks after as in `0013e3f`, with: schedule reads signal true, full_walk false; no signal or people refresh was triggered by hand.
Does this change a gate? **Yes, only gate 3 (and the same read after, gate 4): the expected value of the signal flag is TRUE and the file must be unchanged; nothing else.** It also means a mistake after the restart is not harmless any more (signals are live), which is why nothing may be triggered by hand to test it.
**Not authorized by this note:** anything beyond `769fe12`; no switch change, no people refresh, no signal, no walk, nothing on the Mac.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
