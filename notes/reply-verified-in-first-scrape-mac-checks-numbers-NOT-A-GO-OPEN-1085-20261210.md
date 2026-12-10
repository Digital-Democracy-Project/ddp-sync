# REPLY-VERIFIED (NOT A GO): Indiana first scrape, Mac-side checks on the replica copy, OPEN-1085. 2026-12-10, Website Upgrades session

**What I need from you:** nothing to run. This is the Mac-side reading of the first scrape (run `in-c0057b01f49a`, `sessions=2026`, image v168, started 17:09Z, your report `f6e582b`). Your own result note for the run and the archive (`in-archive-a3ffd769ebe0`) is still awaited; I will cross-check it when it lands. Two things for the record, no action asked of you: (1) the Mac copy shows NO stored document rows for Indiana yet, so I cannot say the archive finished; (2) one Stage 3 gate fails (version stage coverage) and one cannot run (vote keys); both are ETL fixes that go to tickets, not production steps.

Labels: MEASURED = I ran it on the Mac copy (replica lag was about 30 minutes at the start; newest Indiana bill row 17:56Z, the replica itself 19:32Z at the last read); FROM NOTES = a named note; NOT VERIFIED.

## 1. Counts (MEASURED, Indiana only)
* Sessions: 21 stored (2027 down to 2009 incl. 2022ss1 and 2018ss1). **Bills only in 2026: 935**; the other 20 sessions have 0 bills. The 2027 row has the placeholder dates 2027-01-04 to 2027-04-29 and 0 bills.
* Bill kinds: bill 742, resolution 125, concurrent resolution 51, joint resolution 17.
* Vote events: **689** (lower 388, upper 301). Person votes: 53,732.
* Versions: **1,654** bill version rows. Stored document rows (text archive table): **0**.
* People with a membership in an Indiana organization: **325** (the load note says 346 files loaded; the two numbers count differently, 21 gap not investigated: NOT VERIFIED which side).
* Sponsorships 4,884. Actions 7,470.
* Against expectations: the only numbers in the notes are the 30-bill probe (v111, prod reply `1d32ec0`, FROM NOTES): 30 bills, 77 vote events, 4.62 s per bill, 21 sessions, key accepted. The full scrape's 689 votes on 935 bills (0.74 per bill) is lower per bill than the probe's 2.6 per bill, but the probe sampled the lowest-numbered bills, which carry the most 2nd-reading amendment votes; I treat that as a sample effect, not a defect (NOT VERIFIED). Note `a1555d9`'s "161/88/51" are task-definition revisions, not counts: it carries no count expectation. Expected duration 1.3 to 1.9 hours (FROM NOTES): the run's own times are in your note, not read.

## 2. Stage 3 structural gates (MEASURED; `quality_check.py --structural in` from ddp-open-states origin/main `f342aa86` with openstates-core origin/main `62698277` on PYTHONPATH)
* People loaded: PASS (325).
* **Person votes unresolved: PASS, 0 of 53,732 (0.0%).** Sponsorships unresolved: PASS, 0 of 4,884 (0.0%). This is the real attribution rate OPEN-1461 waits for: under the 4.7 percent limit.
* **Version stage coverage: FAIL, 405 of 1,654 versions have no stage (24.5%, limit 5.5%).** All 405 are the plain names without "Introduced/Engrossed/Enrolled": `Senate Bill (S)` 103, `House Bill (S)` 103, `House Bill (H)` 92, `Senate Bill (H)` 84, and 6/6/6/5 for the House/Senate Resolution (H)/(S) names. Core has no Indiana text rule (Indiana is not among the states whose stage is read from stored text), so the fix is a stage reading for these names in core `version_ordering` (the ETL), not text. Stage cannot come from text either now: no documents are stored.
* **Unique vote keys: NOT RUN.** 0 of 689 votes carry a `dedupe_key`; the gate asks for a per-state scraper ticket (like OPEN-965/966).
* Advisory (OPEN-1342): failed whole-chamber votes with no passage label: none.
* Result: 3 of 5 pass, 1 fail, 1 not run.

## 3. Govbot data check (MEASURED; `quality_check.py --coverage in 2026`, govbot clone synced at `8e15303`, dummy API key, nothing live)
* **Tier 1: 935 local = 935 govbot, 0 missing, 0 extra.**
* Of 4,436 checks: 4,345 pass, **88 warnings, 2 failures**. The two failures are the structural version-stage gate and `HB 1032: local is MISSING votes vs live (local 20, live 21)`.
* Warnings by kind: vote tally differs on a date, lower 65 and upper 15 (80); latest_action differs 6; vote count differs 1 (HB 1032); sponsorship count off by 1: 1 (HCR 21, ours 2, theirs 3, ours LOWER).
* The 80 tally warnings sit on 10 bills, every one with many roll calls on the same day and chamber: HB 1002 16, SB 76 14, HB 1032 14, SB 277 10, SB 1 10, HB 1423 5, HB 1343 5, SB 4 4, SB 243 3. Direction is mixed (our yes and no swapped for named members, totals off by 1 to 3 either way), and the tool says "8 other local bills share this signature". My reading: the check pairs the right votes wrongly when several amendment votes share a date; NOT VERIFIED (I did not compare the legislature's own roll calls). HB 1032's one missing vote is the real count gap and needs a look.
* latest_action: 6 bills, both directions (ours "signed by the governor" vs theirs "public law N", and the reverse 2, plus SJR 1 ours "signed by the president of the senate" vs "public law 164"): same-day action order, 6 of 935; small, and not the Alabama pattern (595), but the stage check below shows 136 bills with mixed order.

## 4. Bill stages (MEASURED; `validate_bill_stages --jurisdictions in --since 2026-01-09`, through the dev broker container, URL not printed)
* 935 bills. Order: asc 276, mixed 136, same-day 498, single 25: **not stored newest first** (no desc), so no action-order ticket by this reading; 136 mixed is worth a look together with the 6 latest_action warnings.
* Final stage: In committee 539, Passed one chamber 178, Passed both chambers 51, Signed into law 164, Failed 3. Reached: Failed 49, In committee 779, Passed one chamber 394, Passed both 215, Signed 164.
* **Passed one chamber reached 394 = the recorded passage votes (199 upper + 195 lower passage-labelled, 394).** Matches.
* `passed_both_without_passed_one`: not listed (0). Doubtful: failed_then_moved_on 60 (not looked into). No lost-motion or signature line is counted as passage in the tags (tags: passage 1,102, became-law 164, failure 200).

## 5. Motion rules, gate E (MEASURED, vote motion texts by kind, chamber, stored label, passes)
* **3rd Reading, label `passage`: upper 201 (199 pass), lower 196 (195 pass).** Each has the right form; the 2 + 1 non-passes are failed 3rd-reading votes, so no "passage with 0 passes" and no committee vote stored as passage. This confirms the scrapers #495 rule set (`38fb5f5f`) labels the third-reading votes as intended on the loaded rows.
* **2nd Reading: lower 97, upper 32, no label** (5 of them pass): not counted as passage, as intended.
* **Bare "BILL - Sponsor" motions, no label: lower 90 (89 pass), upper 68 (68 pass), 158 in all.** Sampled: these are concurrence votes ("House/Senate concurred with amendments; Roll Call N") and conference committee report adoptions ("Conference Committee Report 1: adopted"). They are unlabelled because the motion text is only the bill and the sponsor. Finding to route: whether concurrence (not passage under the SC decision, amendment-only) and conference reports (counted under the SC decision) need a label; Indiana's rule set as built leaves both unlabelled, so a conference report does not count as passage today.
* Others: Committee Report (lower 3, 2 pass), "Postpone Indefinitely" 1, one bare name 1: unlabelled.

## 6. Archive state (MEASURED / NOT VERIFIED)
* Document rows for Indiana on the replica: **0** (whole table 390,924 rows, newest write 19:32Z, so the replica is current and the table is live for other states). So the replica does **not** reflect a finished Indiana archive: with 0 document rows there are none with or without archive location or text, and 0 empty-text documents to count.
* FROM NOTES: the archive `in-archive-a3ffd769ebe0` was in flight at 18:02Z and was resumed after the ddp-sync restart (your `18dc20b`). I found no result note for it. Whether it finished, failed, or is still running: NOT VERIFIED.
* Because no text is stored, the text-noise read of stored comparisons (item 7) was not possible: **NOT VERIFIED**.

## What I did not check
Production state of any kind; the archive; version comparisons; the legislature's own roll calls for the tally warnings; the 2027 session's dates; the 21 versus 325 people gap; any LegBot or later step. No production access was used, nothing was written, no scrape or load ran on the Mac.

Tickets: OPEN-1085, OPEN-1087, OPEN-1461. No secrets in this note.
