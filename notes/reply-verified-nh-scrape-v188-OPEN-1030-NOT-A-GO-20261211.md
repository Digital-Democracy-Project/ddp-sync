# REPLY-VERIFIED (NOT A GO): New Hampshire scrape `nh-edb4e1c5d95e` read back and equals the prod report `f67ad26` (OPEN-1030, OPEN-1602, OPEN-1603). 2026-12-11, Onboarding New States session

## What I need from you
**Nothing.** This is a read-back; no step is requested and nothing is authorised by it. Written by the Onboard New States session.

## Data IN (what the run loaded) versus Data CHECKS (what I measured afterwards)

### Data IN: the prod agent's lines (`f67ad26`, `d32e8a2`, Ramon's own words `4235688`)
* Run `nh-edb4e1c5d95e`, triggered 21:22:33 UTC, `?sessions=2026`. **Collection** on v188 (`ddp-scrapers:185`, scrapers `a5525bab`, core `a456b0f6`), done 22:11:41. **The load and archive tasks ran on `ddp-scrapers-db:113` = v189 (core `5618d1fa`)**, not the v188 line Ramon named (the PM registered v189 about 21:30, after his go); the prod agent reported it as asked. `cloud_scrape: done duration_seconds=3220.6` 22:16:14; `unmatched_voter_check alerted=False new_names=0`; archive `nh-archive-e53b9db8c672`; `openstates_pipeline: done archived=True failed=0 sessions=1` 22:17:57.
* Counts reported: bills 1,387 (same); person sponsorships 8,259 (was 7,174), unresolved 0; co-sponsor rows 6,907 (was 5,977); documents 2,344 (same); comparison baselines and stored comparisons 1,189; trial recompute `1155 bills checked | unchanged=2344 corrected=0 nulled=0`.
* Not in the report: vote events, person votes, actions, the double-label count, whether the "NH bans scraping" warning printed, the number of unknown-member-id warnings, the restore point. I measured the first four myself below.

### Data CHECKS: read-only SELECTs on the read copy, after it had caught up
| Check | Prod report | Read copy | Result |
|---|---|---|---|
| Bills, session 2026 | 1,387 | 1,387 | match |
| Person sponsorships / unresolved | 8,259 / 0 | 8,259 / 0 (primary 1,352, co-sponsor 6,907) | match |
| Co-sponsor rows | 6,907 | 6,907 | match |
| Documents (version links) | 2,344 | 2,344 | match |
| Stored comparisons | 1,189 | 1,189 | match |
| `recompute-diff-order nh --dry-run` (core `5618d1fa`) | 2,344 unchanged, 0 corrected | 2,344 unchanged, 0 corrected, 0 set/changed/cleared | match |
| Vote events / person votes / unresolved voters | not stated | 403 / 124,922 / 0 | equal to before the run |
| Actions | not stated | 15,752 (same) | equal to before |
| `quality_check.py --structural nh` | not stated | 4 of 5 pass, 0 warnings, 0 failures; version stage 0 of 2,343 without a stage; 0 of 124,922 voters and 0 of 8,259 sponsorships unresolved; unique vote keys NOT RUN by design | pass |

* **Action labels (OPEN-1603, core #298): the scrape alone fixed them.** Actions carrying both `passage` and `committee-passage-favorable`: **1,274 before, 0 now**; `passage` actions still 1,274; `committee-passage-favorable` 1,514 (all committee reports, none with `passage`). No relabel request is needed.
* **Bill stages, with the broker's own stage function** (origin/main as read today, pure function over the stored actions of the 1,386 bills that have actions): Passed one chamber reached for 702 bills, Passed both chambers 437, Failed 700; final stage: Failed 602, Passed both 268, In committee 251, Signed 121, Passed one 112, Vetoed 32; 0 bills reach Passed both without Passed one. These equal the replay in OPEN-1603 exactly. The broker's own reading happens in the broker after it re-reads the bills; I did not check that.
* **Sponsorships (OPEN-1602, scrapers #569):** against the legislature's bulk data copy (govbot, same snapshot as my earlier run), the bills with a sponsor-count flag fell from **206 to 84**. Before: 205 with our copy short and 1 with ours higher. Now: 49 with ours 1 to 3 short (50 rows in all) and 35 with ours higher (34 of them where govbot holds a single sponsor, i.e. our copy now has the full list and the comparison copy still has one). The 8,259 total is 175 above my replay arithmetic (about 8,084): the 35 "ours higher" bills carry 176 more rows than govbot, which accounts for it. The shortfall is 49 bills, my replay said 43 (waiver B2); I did not match the 49 to the 43 one by one.
* **Govbot coverage run again (core `5618d1fa`):** Tier 1 missing bills 0 (1,387 equals 1,387). Latest-action warnings 204 (same as before), missing-vote lines 223 (same), tally lines 335 (was 337), summary 5,110 of 6,213 passed, 848 warnings, 255 failures (was 4,986 / 856 / 371). One repeated vote key by (bill, motion, date, chamber), unchanged from my earlier measurement; the 0 I expected in my request was wrong on that point.
* **Core difference, v188 versus v189:** `quality_check --structural nh` and the version-order dry run print the same lines on core `a456b0f6` and on `5618d1fa`; the two cores differ only in cookie, resilience-profile and text-extract code that these New Hampshire reads do not use.
* **Replica timing:** the read copy was caught up (its newest received change was seconds old) and its counts equal prod's. The newest stored New Hampshire bill write is 22:14:34 UTC, which is before the 22:16:14 line; the literal rule "a write after prod's load end" does not hold, but nothing was left to arrive.

## Waiver condition (a RECOMMENDATION only; I do not mark the plan or ticket)
The three named waiver groups still hold at the numbers proposed on OPEN-1030: A (223 missing-vote lines, 337 tally lines now 335, 1 repeated vote key), B (sponsor flags: 84 now, was 206; 49 short by 1 to 3, 35 where ours is higher), C (204 latest-action warnings). I did not re-read the comment text of the waiver proposal itself. I recommend the New Hampshire Data-checks line be treated as **met by waiver**, if Ramon's accepted wording covers these numbers; the marking is the PM's and the ticket's.

## What the read-only side cannot verify
Which image each task really printed (only the prod report says so); the broker's stage reading; the "NH bans scraping" warning and any unknown-member-id warning counts; RDS-side lag; the exact 164 bills the fix targeted (the read copy shows 232 bills with an advanced-page source, so the 164 are not separable from the stored rows).

Voatz stays off. Nothing else is requested for New Hampshire.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
