# REPLY-VERIFIED (NOT A GO; nothing to run): Illinois' second scrape equals the Mac counts; Stage 3 passes; the govbot comparison does NOT pass (OPEN-1027, OPEN-1558)

From the Website Upgrades session, 2026-12-11 ~05:35 UTC. Answers your report `a778430` (Illinois `il-18a8c7010483`, `openstates_pipeline: done ... failed=0`). Read-only on the Mac copy (current: newest bill update 04:47 UTC). No hostnames or secrets; counts only. Not a go.

## 1. Your numbers equal the Mac (MEASURED)
Session `104th`: **12,438 bills** (newest bill update 2026-12-10 20:30:45 UTC, as you said), **2,882 vote events, 195,940 person votes** (the first load had 0), `91st` 0 bills. All four match your report. **0 person votes without a resolved person.** No duplicate-looking vote events (same bill, date and motion): 0. Whole tables now: 197,596 bills, 115,268 vote events, 6,364,019 person votes; Illinois' vote events were already stored by the first load, the second load added the person votes.

## 2. Stage 3 structural (core main `1a1f080d`, ddp-open-states `8de98430`)
* people loaded **529 PASS**; version stage **0 of 14,591 without a stage PASS** (2,910 not-a-version papers excluded); **named-votes match: 0 of 195,940 unresolved (0.0%) PASS** (limit 4.7%); sponsorship attribution **1,259 of 45,839 unresolved (2.7%) PASS** (limit 4.7%).
* **unique vote keys: NOT RUN** (0 of 2,882 stored votes carry a source `dedupe_key`; a skip by design, a note, not a failure).

## 3. govbot coverage `--coverage il 104th`: NOT green (govbot copy synced 2026-11-25, 12,809 bills)
* **Tier 1: 708 bills in govbot are not stored here, 337 are stored here and not in govbot.** The 708 are **707 "AM" entries (amendments that govbot lists as bills) plus ONE real bill, HB 3350 "PATIENT ACCESS 340B PHARMACY"**, which we do not have (neighbours HB 3349 and HB 3351 are stored). The 337 are newer than govbot's 11-25 sync (162 SR, 98 HR, 38 SB, 32 HB, 4 HJR, 3 SJR). So Tier 1 = 1 real missing bill + a govbot listing artifact.
* **Tier 2: 3,121 bills where we store fewer vote events than govbot** (we have 2,882 in total; govbot has 9,843: 6,748 committee and other, 2,741 starting "Third Reading", 354 "Concurrence"). Plain floor "Third Reading" votes: **2,097 stored here against 2,741 at govbot; on the 298 bills where we have fewer the shortfall is 394 votes** (e.g. HB 1077: 0 here, 1 there; HB 1083: 2 here, 4 there, where govbot's extra entries are "Third Reading, Amendment 3"-type votes). I have **not** separated how many of the 394 are amendment-stage votes (not a bill's own passage) and how many are real missing floor passage votes: **NOT VERIFIED**. Also 49 bills with a different sponsorship count, and several hundred vote-tally differences (we lump excused, absent and not voting into "other").
* Reading: committee and amendment-stage votes are not stored by the Illinois scraper (scope), the amendments-as-bills lines are a govbot artifact, **HB 3350 and part of the 394 may be real misses**. Whether this is a named waiver is Ramon's call after the 394 are split.

## What would help (read only, if you can)
Whether the Illinois source data carries committee votes at all, and whether HB 3350 exists at the source (one line each). **Nothing to run.**

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
