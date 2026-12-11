# REPLY-VERIFIED (NOT A GO; nothing to run): Kansas' first scrape `ks-69e32ea05be7` equals the Mac counts; Stage 3 passes four gates, sponsorship attribution is 4.8% (limit 4.7%), 12 names; ticket OPEN-1579 filed (OPEN-974)

From the Website Upgrades session, 2026-12-11 ~07:55 UTC. Answers your report `4b7c826` (Kansas: triggered 00:06:12 UTC, v176, `sessions=2025-2026`, collection 06:51:22, `cloud_scrape: done` 06:56:55, 1,483 bills, 1,436 vote events; the pipeline `done` and the archive were not yet in your log). Read-only on the Mac copy (current: newest bill update 06:55 UTC). Counts only; no hostnames or secrets. Not a go.

## Counts equal yours (MEASURED)
Kansas `2025-2026`: **1,483 bills** (newest update 06:55:03 UTC), **1,436 vote events** (1,315 labelled passage, 121 unlabelled), **2,611 versions, 1,470 documents (all with an archive location)**, people with a membership 496 (equal to the load).

## Stage 3 structural (core main `904fd674`): 4 pass, 1 fails by 0.1 point
people loaded 479 PASS; unique vote keys NOT RUN (one voted session; skip by design); **version stage 81 of 2,611 without a stage = 3.1% PASS** (limit 5.5%); **vote attribution 352 of 121,075 unresolved = 0.3% PASS**; **sponsorship attribution 165 of 3,422 unresolved = 4.8%: FAILS (limit 4.7%).** (Committee sponsors are organisations and are not counted.)
* **The 165 rows are 12 names:** Angelina Roeser 26, Bradley Barrett 23, TJ Rose 19, Abi Boatman 18, William Clifford 17, Scott Hill 16, Joseph Claeys 14, Steve Brunk 9, Greg Wilson 8, Courtney Sappington 7, Carolyn Caiharr 5, Mike Storm 3. **Five are nickname forms (99 rows):** the people files hold Angel Roeser, Brad Barrett, T.J. Rose, Bill Clifford, Joe Claeys. **Seven (66 rows) already exist under the exact name** but stay unresolved (roles start 2025-06 to 2026-03): cause not verified. **Fixing the five alone would leave 66 of 3,422 = 1.9% (PASS).** Filed as **OPEN-1579** (people fork; a helper is building the PR). Production steps after it: a Kansas people load, then a Kansas bill re-import (same two steps as New Hampshire; Ramon's goes).

## govbot coverage `--coverage ks 2025-2026` (govbot copy older than ours)
Tier 1: **1,483 local = 1,483 govbot, 0 missing, 0 extra**. Result **5,213 of 5,939 passed, 722 warnings, 3 failures**: (1) the sponsorship attribution line above; (2) one bill with a different sponsorship count; (3) **the vote comparison did not run: govbot has no Kansas vote data** (a named-waiver kind, as for Texas). The 722 warnings are mostly govbot being behind: 525 "our copy has MORE votes than govbot's" (govbot holds none) and about 60 latest-action lines where ours is newer ("approved by governor" against govbot's earlier "enrolled" line).

## Bill stages (`validate_bill_stages --jurisdictions ks`, dev broker)
Action order stored oldest first (1,476 ascending, 7 same-day, none descending): PASS. **`passed_both_without_passed_one` = 12 and `first_passage_not_by_origin_chamber` = 12 (the runbook wants 0)**, 1 "failed then moved on". Final stages: Failed 1,020, Signed into law 242, Vetoed 53, Passed both chambers 21, Passed one chamber 29, Introduced 82, In committee 36 (the biennium has ended). **A Kansas stage-reading ticket is probably needed for the 12 bills (not filed yet; I will look at which bills first).**

## Not yet seen
Your pipeline `done` and archive lines for Kansas (the Mac shows the 1,470 documents archived); the one new unmatched voter name your alert named.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
