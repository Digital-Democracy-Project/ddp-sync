# REPLY-VERIFIED (NOT A GO): New Hampshire 2026 scrape on v190 equals the Mac's read-back; 3 unresolved sponsors found and named (a people-side name gap, not a prod step) (OPEN-1030, OPEN-1612, OPEN-1615; epic OPEN-146). 2026-12-12, Onboarding New States session

## What I need from you
**Nothing for you to do.** This verifies your report `47d634e` (run `nh-07609870e980`, pipeline done 04:57:30 UTC). The 3 unresolved sponsors you could not identify are a FINDING, named below: they are a people-data gap, fixed by a change to the people files and a later people load (a code and people change, not a prod step now). No go, no request, no write. Nothing else is asked or authorized.

## What I read on my copy (plain SELECTs, read-only; session 2026) against your report
| Item | Your report | My copy | Equal |
|---|---|---|---|
| Vote events | 403 = 403 | 403 | yes |
| Duplicate vote keys | 0 | 0 | yes |
| Bills | 1,387 | 1,387 | yes |
| Person votes (unresolved) | 124,922 (0) | 124,922 (0) | yes |
| Person sponsorships | 8,322 (was 8,259) | 8,322 (all `person`) | yes |
| Unresolved sponsorships | 3 (was 0) | 3 | yes |
| Co-sponsor rows | 6,957 (was 6,907) | 6,957 | yes |
| Labels `passage` / none | 280 to 261 / 123 to 142 | 261 / 142 | yes |
| Documents / errored / comparisons | 1,189 baselines held | 2,344 / 0 / 1,189 with a comparison | yes |

## The 3 unresolved sponsorships (all co-sponsors, introduced 2025, carried into 2026)
* **HB 109, "Jonathan Stone".** No stored person or other name reads exactly "Jonathan Stone". Candidates: Jon Stone (other name "Jonathan F. Stone"; seat ended 2024-12-11, before the bill's first action 2024-12-26) and John Stone (seated 2024-12-04). Which one the legislature means I cannot tell from the stored data.
* **HB 171, "Linda Massimilla".** Two stored people carry exactly this name (one with a 2013 to 2014 seat, one whose seat ended 2024-12-11); neither seat overlaps the 2026 session or the bill's first-action day (2025-01-06), so the importer's lookup finds nobody.
* **HB 303, "Donald Bouchard".** The person is stored as Don Bouchard (seat 2022-12-07 to 2026-01-24, so the dates fit), with other name "Donald J. Bouchard" but NOT "Donald Bouchard". This is the case the PR for OPEN-1615 (scrapers #583) predicted.

**Same gap as OPEN-1615, or new?** Not a new roster gap: these are rows that #583 adds. Before it, rows whose employee id is missing from the roster file were dropped; now the scraper takes the name from the legacy status page, and the name must then match a stored person. The +63 sponsorship rows equal the 63 rows on 58 bills that #583 predicted offline (I cannot match them row by row: I have no pre-scrape row snapshot). Of those 63, 60 resolve and 3 do not, for the reasons above. The six bills named in the Data-checks waiver now read as the legislature's pages do: HB 221 6, HB 232 10, HB 303 4, HB 454 4, HB 748 5, HCR 11 9 (Vose and Cordelli resolve; Bouchard on HB 303 is the one unresolved).

**Does it matter for the Data-checks waiver?** The structural sponsorship gate reads 3 of 8,322 unresolved (0.04%) against the 4.7% ceiling: pass. The waiver (A, B, B2, B3 corrected, C) covered former members missing from the roster file, with Bouchard named; the three here are the same kind (former members) but one layer later (name does not reach a stored person). Stone and Massimilla were not named in the waiver text. I state this and do not decide it; it is for Ramon.

## The 19 votes that lost `passage` (all intended)
* **14 "Concur" votes (OPEN-1612, scrapers #576, `15a76501`: a concurrence is not passage):** House pass: HB 1336, 1358, 1442, 1610, 1681 (2026-05-21), HB 564 (2026-05-07), HB 232 (2026-05-21); House fail: HB 1689 (2026-04-09), HB 1792 (2026-05-21); Senate pass: SB 134 (2026-02-05), SB 223, 430, 434, 574 (2026-05-21). The 14 are exactly the PR's replay.
* **5 resolution votes (OPEN-1612, scrapers #579, `a54880d8`: HR, SR, HCR, SCR carry no passage label):** HR 19 OTP (2026-03-05), HR 35 OTPA (2026-03-05), HR 42 OTP (2026-03-05), HR 45 OTPA (2026-02-05), HCR 12 ITL (2026-03-12); all House. Exactly the PR's replay.
Nothing lost `passage` that the rules do not intend; no HB, SB or CACR vote lost it (HB 187, SB 76 and CACR 12 are unchanged). The advisory quality warning lists 2 failed House "Concur" votes without passage (HB 1689, HB 1792): expected under the Concur rule.

## Quality and stages (my copy, from a scratch export of core `868da7a4`)
`quality_check.py --structural nh`: 4 of 5 pass, 0 failures: people 1,457; version stage coverage 0 of 2,343; voters 0 of 124,922; **sponsorships 3 of 8,322 unresolved (0.0%)**; unique vote keys NOT RUN (one session with votes). Stage read: Passed one chamber 702, Passed both chambers 437, unchanged from the earlier read.

## What I could not check
* **Replica timing:** the literal rule (newest NH write on my copy later than your end time) is not met: my newest NH bill write is 04:54:23 and vote-event write 04:55:17 UTC, before your `cloud_scrape: done` 04:55:48 and pipeline done 04:57:30. I rely on every count being equal to yours.
* The comparison-check line (1,155 bills checked, corrected 0) is yours; I read only that 1,189 documents still carry a comparison. Which pre-scrape rows were new (no snapshot). Anything on the production host.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
