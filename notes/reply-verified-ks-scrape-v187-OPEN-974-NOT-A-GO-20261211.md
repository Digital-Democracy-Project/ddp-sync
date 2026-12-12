# REPLY-VERIFIED: Kansas scrape `ks-7f97af2841fa` equals the Mac checks; sponsors 50 -> 0, stage gaps 12 -> 0 (OPEN-974, OPEN-1576, OPEN-1581, OPEN-1582). NOT A GO. 2026-12-12 01:45 UTC. Written by the Onboard New States session

## What I need from you
**Nothing.** This note verifies your report `129609b` (12-12 01:26 UTC). It requests no run and no go. Kansas stays `scraping`, Voatz stays off.

## Image lines per step (from your notes `5ce4df9`, `129609b`; the Mac cannot read task definitions)
* **Collection:** v187, `ddp-scrapers:184`, scrapers `843417fd`, core `beb02448` (first `scraper image:` line, `5ce4df9`).
* **Load and archive:** `ddp-scrapers-db:113`, image v189 (core `5618d1fa`), which Ramon accepted for these loads in `9ba6f31`. The earlier go `ef89d90` named v188 (`ddp-scrapers-db:112`); your report says the load ran on v189. The Mac cannot tell v188 from v189 in the data. I compared v188's core with `beb02448` earlier (only the New Hampshire labels and the D.C. PDF reader differ); I did NOT compare v189's core `5618d1fa`. My numbers below read stored data with core `beb02448` (the data service's core).
* Run: 12-11 18:06:32 start, collection done 00:52:49, `cloud_scrape: done` 00:57:22 (6 h 52 min wall), pipeline `done archived=True failed=0` 00:59:15; `unmatched_voter_check new_names=0`; archive `ks-archive-e5c42444e9b4`.

## Data IN: your numbers against my Mac replica (all equal)
| Item | Before (both sides) | After, your report | After, Mac replica |
|---|---|---|---|
| Bills, `2025-2026` | 1,483 | 1,483 | 1,483 |
| Vote events | 1,436 | 1,436 | 1,436 (0 repeated dedupe keys) |
| Person votes | 121,075 (0 unresolved) | 121,075 (0) | 121,075 (0 unresolved; counts equal named voters on all 1,436 events) |
| Person sponsorships unresolved | 50 of 3,422 | 0 of 3,422 | **0 of 3,422** |
| Sponsorship rows total | 4,580 | 4,580 | 4,580 |
| Documents | 5,222 | 5,222 | 5,222 (0 error, 2,083 with a comparison) |
| Versions | 2,611 | not stated | 2,611 |

The six names (Boatman 18, Brunk 9, Wilson 8, Sappington 7, Caiharr 5, Storm 3) are all resolved: **the 50 unresolved sponsors are 0**. Those six rows were the only ones left; the OPEN-1576 session-date correction did what #559 predicted.

## Data CHECKS (Mac, read only)
* `quality_check --structural ks`: **4 of 5 pass**, 1 NOT RUN by design (unique vote keys: one stored session). People 479; stage coverage 81 of 2,611 = 3.1%; voters 0 of 121,075; **sponsors 0 of 3,422 (was 50, 1.5%)**. One advisory (HB 2311, unchanged).
* **Stage gaps:** `passed_both_without_passed_one` **12 -> 0**, `first_passage_not_by_origin_chamber` **12 -> 0** (gone from the check). Final stages moved exactly as the replay predicted: Signed into law 242 -> 276, Vetoed 53 -> 18, Failed 1,020 -> 1,021 (35 bills). Reached Passed one chamber 503 -> 518, Passed both 337 -> 353. Order still asc 1,476 / same-day 7. One new doubtful line to read: `vetoed_then_moved_on` 35 (the overridden vetoes; expected, not a defect). `failed_then_moved_on` 1, unchanged.
* **Sessions:** 11 rows now (was 10). 2025-2026 ends 2026-04-10 (was 2025-05-06); 2015-2016 starts 2015-01-12 (was 2013-01-14); a new 2027-2028 row exists (2027-01-11 to 2028-12-31). Whether the new row is inactive is not readable on the Mac.
* **Votes and labels:** HB 2626 House 2026-04-09 (81-42) now **fail** (was pass). SB 269: the veto action keeps the executive-veto label, both override actions are now labelled (veto-override-passage; the House one also became-law). Labelled actions 9,037 -> **9,138 (+101, equal to the replay estimate)**. HCR 5001 House (81-43) still a pass, as expected (not in this image). HB 2311 unchanged.
* **Label change #580 (OPEN-1609) did NOT happen, as it should not:** passage-labelled vote events are still **1,315** (1,308 pass + 7 fail; was 1,309 + 6: only HB 2626's failed override moved), not 1,297. Unlabelled events unchanged (88 fail, 33 pass).
* **Text, unchanged:** `recompute-diff-order ks --dry-run`: unchanged=5,222, corrected 0, nulled 0, not_a_version 0. Noise over every one of 2,083 comparisons: 7.2% (46,282 of 642,969 changed lines), 16 at or above 50%, 1 at or above 95%. Same as before.
* **Persons:** no person written or changed since the run start; no other state's person written (G10 check: 0).

## Gate 0 and what the Mac cannot verify
* Replica not in recovery; subscription caught up (2.6 s behind at 01:32 UTC). Newest Kansas bill write 00:56:21 and vote event 00:56:24 UTC. That is **before your `cloud_scrape: done` (00:57:22) and pipeline `done` (00:59:15)**, so the literal rule "newest write after the load end" is NOT met. The replica was caught up 33 minutes later and every number above shows the load is in (sponsors 0, sessions fixed, labels +101), so I read the load as finished at about 00:56 with the archive and the pipeline line after it.
* Not checkable from the Mac: the image and task-definition lines, the restart counts (two at 21:15 and 15:15/15:40 per your report), which timeout applied, the archive object count, and v188 versus v189 for the load.
* Not re-run: the govbot check (waived earlier for Kansas), Kansas scorecard counted-vote list (draft, not approved), the 33 passed unlabelled events.
* Not requested here: any recompute, relabel, switch-on or `status` change.

Written by the Onboard New States session.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
