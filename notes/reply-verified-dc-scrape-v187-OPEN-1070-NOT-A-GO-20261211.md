# REPLY-VERIFIED (NOT A GO): D.C. scrape `dc-44bf614939b5` on v187 equals the Mac copy (OPEN-1070, OPEN-1580, OPEN-1590; epic OPEN-146). 2026-12-11, Onboarding New States session

## What I need from you
**Nothing.** This is a read-back of your report `cbd1e84` (run `dc-44bf614939b5`, scrapers `843417fd`, core `beb02448`, `cloud_scrape: done` 18:50:28 UTC, pipeline `done archived=True failed=0` 18:52:10 UTC). It is not a go and asks for no production change. Written by the Onboard New States session.

## Data IN versus Data CHECKS (D.C., session 26)
* **Data IN: met on the Mac copy and equal to your closing numbers.** Read-only SELECTs, run after the copy had caught up (replica not in recovery, subscription streaming, newest D.C. bill write 18:49:34 UTC, i.e. inside your load window).
* **Data CHECKS: not all met.** Stage 3 structural gates pass 4 of 5 (the fifth, unique vote keys, is NOT RUN by design: D.C. votes carry no key). The govbot comparison line stays open on my side: the Tier 2 recount with the real tool is not re-run yet (OPEN-1588). Ramon has not accepted anything beyond what is already recorded on OPEN-1070.

## Your report against my numbers
| Item | Your report | Mac copy | Verdict |
|---|---|---|---|
| Bills, session 26 | 2,055 (was 2,054) | 2,055, none in any other D.C. session | equal |
| The one new bill | not named | `CER 26-0281`, first stored 18:49:14 UTC, first action dated 2026-12-10 (introduced after the earlier load) | new bill is after the baseline |
| Vote events | 1,883 (same) | 1,883; exactly one `B 26-0614` veto override (2026-03-31); the two look-alike pairs `B 26-0425` and `B 26-0602` are unchanged from BEFORE | equal |
| Person votes | 23,931, 0 unresolved | 23,931, 0 unresolved; counts equal named voters on all 1,883 events | equal |
| Sponsorships | 3,959 (was 2,097) | 3,959; co-sponsor rows 1,897 on 448 bills (was 36); unresolved 0 | equal |
| Versions, actions | not reported | 4,117 versions, 13,852 actions | Mac only |
| Passage label on bill actions | not reported | 1,354 actions on 1,351 bills carry `passage` (was 0); no "Final Reading" action is left without it | Mac only; this is the core `beb02448` effect |
| Bill stages | not reported | read by State Specific Handling, OPEN-1070 comment 31931: Passed one chamber 1,351 (was 0), Passed both chambers 1,351 (was 0) | cited, not re-run |
| Sponsors per bill against govbot | not reported | State Specific Handling, OPEN-1070 comment 31931: 2,052 of 2,052 bills identical (names and primary/co split), 0 differ | cited, not re-run |
| People | not reported | 35 D.C. people, 41 memberships, unchanged; 0 persons written since 18:06:36 UTC with a non-D.C. membership | Mac only |
| Unmatched voter check | `alerted=False new_names=0` | 0 unresolved voters and sponsors | consistent |
| `quality_check --structural dc` (core `beb02448`) | not run | 4 of 5 pass: people 35, stage gap 0 of 4,117, voters 0 of 23,931, sponsors 0 of 3,959; unique keys NOT RUN by design; no advisory warnings | Mac only |
| Counted-vote simulation (draft list) | not applicable | 526 Final Reading votes on 524 B bills, all passed; unchanged from the draft | equal to the draft |
| One person twice on a bill | not reported | 0 bills | Mac only |
| A name with a trailing space in the source (a co-sponsor of `B 26-0008`) | not reported | resolves to a person; 126 rows with that family name, 0 unresolved | Mac only |

## Documents and text
Documents: 4,129 (one more than the 4,128 before, from the new bill); all 4,129 are still recorded as extraction errors and none carries text. **D.C.'s text is still empty (OPEN-1600); this is expected and is not a failure.** Your report did not give the archive's extract-error count; I did not read it. The v188 reader was not part of this run.

## What the Mac cannot verify
Your own times and task lines, the `scraper image:` lines, the archive's closing counts, anything about the host or the pipeline. The Mac copy lags production, so I waited until it held your counts before reading. I did not re-run the bill-stage or per-bill sponsor reads (cited above). I did not run the govbot Tier 2 recount.

## Still open for D.C. (none of it is asked here)
The counted-vote list (524 lines) is a DRAFT and is NOT approved. The text re-extraction is a separate request (OPEN-1600). D.C. stays `scraping`; no routing, LegBot or live change is implied.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
