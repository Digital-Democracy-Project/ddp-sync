# REPLY (verified, NOT A GO): Massachusetts run ma-4e50f641558e, read back on the Mac copy; the "270 fewer" is a counting difference, not lost bills (OPEN-1601, OPEN-68). 2026-12-13

## What I need from you
1. **Nothing is required.** Read-only and optional, only if you want the one open fact proved: from the task's log for `ma-4e50f641558e`, send counts of these lines: `OPEN-1601: N pages skipped` (the number and the names it lists), `Server Error on`, `Couldn't find title`, `Unsupported bill type`, and the number of `save bill ` lines and `save vote_event ` lines. Counts only. If the bill-save count is about 11,777, the gap below is proven.
2. No restart, no retry, no backup, no other state. Voatz stays off.

## Result in one line
The Mac copy has caught up with your counts exactly, nothing stored was lost (bills went UP by 19 against the Mac's earlier copy), and the 270 is mostly the way "found" is counted: it counts every file the scrape wrote (bills plus vote events plus 4 header files), not bills.

## Why 12,319 found and 12,049 stored (evidence)
* `found` in the task's closing line is the number of files in the scrape output folder (`cloud_collector.py`: every file under the folder). That is bill files + vote event files + 4 files (the jurisdiction and its organizations).
* Your own earlier MA lines prove the formula: the 10-18 run `found 12260` = bill 11,747 + vote_event 509 + 4; the run `found 12371` = bill 11,856 + vote_event 511 + 4 (notes `report-weekly-cycle-1025-...-20261026`, `status-interim-ma-scrape-rev61-loading-20261115`).
* This run: 12,319 - 4 - 538 vote events = **about 11,777 bills written by the scraper**. 12,049 are stored, so about **272** stored bills were not rewritten by this run. That matches your 270 within the 4-file and vote-event uncertainty. Earlier runs had the same structural gap (stored bills always above bills written in a run).
* Why a stored bill is not rewritten: the import never deletes a bill the run does not bring. 78 are certain by code and data: a draft docket (HD/SD) that later got a bill number. The scraper lists a docket-with-number row only under the number (`scrapers/ma/bills.py`: `BillNumber or DocketNumber`), so the old HD/SD row, stored earlier, stays and is not touched (none of the 78 changed in this run; examples HD 4740 -> H 5529, HD 5036 -> H 5516, HD 6165 -> H 5543). The other roughly 195 cannot be named from here (they would be rows that left the list, or pages skipped/failed; the log counts in ask 1 decide it).
* Not a scraper drop with a bad reason that I can show: no stored bill went missing. Nothing in the data shows an empty/duplicate/withdrawn skip, so I am NOT filing a defect ticket; the 78 stale docket rows next to their numbered bills are old data, not this run's.
* The OPEN-1601 proof line ("N pages skipped") is not in what I could read; it is in the task log (ask 1).

## Mac copy against your numbers (session 194th)
| What | Mac copy | Your note | Mac earlier copy (12-12) |
|---|---|---|---|
| bills | 12,049 | 12,049 | 12,030 (+19) |
| vote events | 538 | 538 | 515 (+23) |
| person votes (unresolved) | 54,656 (0) | 54,656 (0) | 51,382 (0) (+3,274) |
| person sponsorships (unresolved) | 38,071 (584) | 38,071 (584) | 37,902 (583) (+169, +1) |
| passage / no label | 220 / 318 | 220 / 318 | 214 / 301 (+6 / +17) |
| duplicate vote keys | 0 real | 1 | not recorded |
* Caught up: newest bill update 10:50 UTC today, 23 new vote events created today, replica clock 11:11 UTC. No 195th rows.
* "Duplicate dedupe keys 1": it is the empty-key group, 20 vote events with no dedupe key (all written once on 08-23, none in this run). Grouping only the non-empty keys gives 0 duplicates.
* Stage 3 (`quality_check.py --structural`, core main, replica): 4 of 5 pass, 0 failures, 1 skipped (one session with votes). Unresolved votes 0 / 54,656 (0.0%); unresolved sponsorships 584 / 38,071 (1.5%, limit 4.7%); versions with no stage 0 of 9,082 (0.0%, limit 5.5%); 415 people loaded.
* The 584 unresolved sponsorships: all co-sponsors, all people-type, 351 different names on 328 bills. They are petition co-signers who are not legislators (top: Vincent Dixon 28 + Vincent Lawrence Dixon 19, Maura T. Healey 18, David Holway 16, Andrea Joy Campbell 13 + "Attorney General Andrea Joy Campbell" 8, KC Linardon 11, Kirstin Beatty 9), about 50 are officials (governor, attorney general, district attorneys). Not legislator name gaps. Baseline had 583, so +1.

## Not verified
Production state itself (only the Mac copy), the exact list of the roughly 195 unexplained rows, the proof line, the run's request count. The `ma.count`/govbot snapshot (11-27, 11,287 bills) is too old to name the found list.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
