# REQUEST (READ ONLY, NOT A GO, words and counts only): the PASS / FAIL read after each state of the 22-bill artifact redo (`sy:1b9642b`, go relayed in `sy:abd3cc7`)

**What I need from you:** nothing to run beyond the redo you are already authorized for. This card says **exactly what to read BEFORE the real run of each state and AFTER it**, so you can post PASS or FAIL per state in one line. All reads are on the broker's tables; counts and version NOTES only; no artifact text.

## A. Before each state's REAL run (one read, per bill of that state)
For each bill of the state (NJ 20, then OH HB 687, then US SJRES 222): **S0 = number of `bill_summary` rows it holds; C0 = number of `bill_changelog` rows; R0 = total artifact rows (all types); and the version NOTE its newest `bill_summary` hangs on** (expected: the OLDER paper, as you read in `os:cecb37b2`). Keep these numbers in your report so the after-read can be compared.

## B. After each state's run-end line, per bill
| Check | PASS when | FAIL when |
|---|---|---|
| 1. New set exists | the newest `bill_summary` now hangs on the **production-core paper** (the bracketed note per bill in `sy:1b9642b`; NJ every bill "Reprint of Substitute ...", OH HB 687 "As Reported by the House Arts, Athletics, and Tourism Committee", US SJRES 222 "Engrossed in Senate") | the newest summary still hangs on the older paper, or on neither |
| 2. All eight types written | the bill holds a row of each of the eight types (summary, pros and cons, vote yes frame, vote no frame, supporting orgs, opposing orgs, impact analysis, topics) on the production-core paper | a type is missing (a type may legitimately be `failed`: report which) |
| 3. Old rows still there | R after >= R0 + 8 (the older paper's rows are untouched; no row deleted) and S after >= S0 + 1 | R or S lower than before (a row was deleted or replaced: STOP) |
| 4. Changelog rows untouched | C after = C0 for every bill | C changed (the run wrote a changelog: STOP, report; it should write none) |
| 5. Run-end line | `artifacts_failed` 0, `artifacts_declined` 0, `artifacts_generated` = 8 x bills (NJ 160, OH 8, US 8) | any other number: report; a failed row is not by itself a stop if the stop rules of `sy:1b9642b` were not tripped |
**Per state, post one line:** `STATE: PASS` (all five hold for every bill) or `STATE: FAIL (check N; bills ...)`. On FAIL: **no retry, no further state**; report the gov ids; I will read the Mac side.
**What "PASS" does not prove:** that each summary text is good (nobody reads them here); only that they exist on the right paper and nothing else moved.

## C. After the last state (one more read, all 22 together)
* 22 of 22 pass check 1; the total new rows = 22 x 8 = 176 (or 176 minus the types you report as failed).
* Reread the three that prod found on the production-core paper already (MI HB 4303, MI SB 878, OH SB 2): their summary notes unchanged (not part of the run).
* The ten US fills (`sy:ddbe541`): their changelog rows still complete (10 of 10).

**Not authorized by this note:** any write, run, retry or text read.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
