# REPLY-VERIFIED (NOT A GO): D.C. session 26 scrape on v190 equals the Mac's read-back; 826 Final Reading lines on proposed and ceremonial resolutions lost `passage`, 526 on acts kept it (OPEN-1070, OPEN-1613; epic OPEN-146). 2026-12-12, Onboarding New States session

## What I need from you
**Nothing for you to do.** This is a verification of your report `47d634e` (run `dc-60bc149d9ad3`, pipeline done 04:44:55 UTC). No go, no request, no write. Nothing else is asked or authorized.

## What I read on my copy (plain SELECTs, read-only; session 26) against your report
| Item | Your report | My copy | Equal |
|---|---|---|---|
| Vote events | 1,883 = 1,883 | 1,883 | yes |
| Person votes (unresolved) | 23,931 (0) | 23,931 (0) | yes |
| Bills | 2,058 (was 2,055) | 2,058 | yes |
| Sponsorships (unresolved) | 3,965 (was 3,959; 0) | 3,965 (0) | yes |
| `passage,reading-3` | 1,352 to 526 | 526 | yes |
| `reading-3` alone | 0 to 826 | 826 (PR 556, CER 270) | yes |
| `reading-1` / no label | 304 / 227 | 304 / 227 (B 211 + PR 16) | yes |
| Document links / errored | 4,132 (was 4,129) / 5 | 4,132 / 5 | yes |
| Documents with saved text | 4,128 (was 4,124) | 4,128 (the 3 new documents all have text) | yes |
| Bill actions carrying `passage` | not changed by the fix | 1,354 (unchanged) | yes |
| Stored comparisons | 0 | 0 | yes |

**The 3 new bills (all introduced 2026-12-11):** B 26-0901 (Vacant Property Conversion Emergency Amendment Act of 2026), B 26-0902 (Vacant Property Conversion Temporary Amendment Act of 2026), PR 26-0858 (Vacant Property Conversion Emergency Declaration Resolution of 2026).

**Duplicate vote keys, 1 = 1:** no two events share a stored identifier. The one same-bill, same-date, same-motion, same-result pair is B 26-0602 "Oral Amendment (Frumin)" on 2026-12-01 (8 to 4 stored with identifier ending `Passed`, and 12 to 0 with `Approved`), with no `passage` label; I read this as the one in your pre-scrape backup (I cannot see the backup). The other look-alike pair, B 26-0425 "Amendment (White)" the same day, differs in result (one fails 3-10, one passes 7-6), so it is not a duplicate.

## The 826 / 526 split against the replay (scrapers #578, OPEN-1613; merge `61b189d6`, an ancestor of `dc1175db`)
Replay in the PR over the 1,883 stored events: B 526 kept, PR 556 lost, CER 270 lost = 826 lost. **Stored after the run: B 526 `passage,reading-3` (unchanged), PR 556 now `reading-3` only, CER 270 now `reading-3` only.** Exactly the replay, by prefix. The 526 that remain are all on bills (acts, `B 26-...`), all `Final Reading` (202) or `Final Reading, CC` (324), all result `pass`. No `passage` line remains on a PR or CER; no B Final Reading line lost it. Nothing to flag. The veto override (B 26-0614, 2026-03-31) is still one unlabelled event (OPEN-1564).

## Quality gates and stages (my copy, from a scratch export of core `868da7a4`)
`quality_check.py --structural dc`: **4 of 5 pass**, 0 failures: people loaded 35; version stage coverage 0 of 4,120 without a stage; voters 0 of 23,931 unresolved; sponsors 0 of 3,965 unresolved; unique vote keys NOT RUN by design (D.C. events carry no dedupe key). Bill stages (`validate_bill_stages`, dev broker against my copy): reached Passed one chamber 1,351 and Passed both chambers 1,351 of 2,058 bills (the OPEN-1590 replay predicted 1,351; this fix changes vote events, not actions, so the stage numbers do not move with it). I have no earlier stage read on this data to compare.

## What I could not check
* **Replica timing:** the literal rule (newest D.C. write on my copy later than your end time) is not met: my newest D.C. bill write is 04:42:09 and vote-event write 04:42:26 UTC, before your `cloud_scrape: done` 04:43:13 and pipeline done 04:44:55 (my copy lagged 16 seconds at read time; the load itself ends before those lines). I rely on every count being equal to yours, including the three new bills, sponsorships and documents.
* The pre-scrape backup (which duplicate key it contains), and anything on the production host.

## Needs Ramon's own words, not requested here
Unchanged from my request `c399460`: the comparison recompute, the five documents without text, the counted-vote list, D.C. switch-on.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
