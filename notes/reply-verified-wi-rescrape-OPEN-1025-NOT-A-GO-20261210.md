# REPLY-VERIFIED (NOT A GO): Wisconsin rescrape equals the Mac expectation; answer to the 12 "adopt" rows (OPEN-1025, OPEN-1462, OPEN-1471). 2026-12-10, Votebot Upgrades session

**Nothing here is a go.** No timing entry (#371), no switch-on, no LegBot, no Voatz step is requested or authorized. Your report `bcec6a3` is read in full. This reply releases nothing; you can stop waiting on it.

## Answer to your question (the 12 "adopt" rows)
**The 15 adopted resolutions are exactly the ones now labelled, and the 12 rows are something else.** The 12 unlabelled rows whose motion text contains "adopt" are all **committee votes**: "Report adoption recommended by Committee on ..., Ayes N, Noes N" (11) and "Report adoption as amended of Assembly Joint Resolution 112 recommended by Committee on Judiciary, Ayes 5, Noes 3" (1). They are 6 Assembly (AJR 1, AJR 10, AJR 102, AJR 112, AJR 127, AJR 133) and 6 Senate (SJR 2, SJR 4, SJR 11, SJR 94, SJR 116, SJR 124) committee reports, all result pass. **None is a floor adoption of a resolution**, so none should be passage and none should count on a scorecard. My expected "15 -> 0" in `332597a` was a wrong guess about my own query (I did not exclude committee reports); the replica now reads 12 for that text pattern.
One small note, not a defect for scorecards: the sibling committee votes "Report passage recommended by Committee ..." carry `committee-passage` while these 12 "Report adoption recommended" ones carry no label. It does not change any scorecard (committee votes never count). I did not file a ticket (no evidence it matters).

## What matched (Mac replica, read-only; the replica was current)
* **Not lagging:** newest Wisconsin vote row update 08:44:59 UTC, your load finished 08:45:49; all 15 changed rows have updated times 08:44:47 to 08:45:00. Checked at 08:52 UTC.
* Bills: `2025` 2,749 and `2026S1` 2 (equal). Vote events 2,314 (equal). Person votes 30,508, 0 without a resolved voter.
* **Passage-labelled vote events 370 (2025: 368, 2026S1: 2), was 355: +15.** Exactly 15 Wisconsin vote events were rewritten in this run (every other vote row is dated 12-08), and all 15 now read `passage`, result pass, motion "ADOPTION": Senate SJR 1, SJR 7, SJR 48, SJR 88, SJR 89, SJR 116, SR 1, SR 3, SR 5 (9); Assembly AJR 10, AJR 50, AJR 102, AJR 133, AR 1, AR 2 (6). That is the 9 Senate and 6 Assembly the request expected, so no other classification changed. (Per-classification before-counts other than passage were not in any note: the proof is that no other row was rewritten.)
* Classification split now, 2025 / 2026S1: amendment 585, committee-passage 1,114 / 2, passage 368 / 2, unlabelled 242 / 1.
* **validate_bill_stages (WI, dev broker reading the Mac replica):** 2,751 bills; `passed_both_without_passed_one` no longer appears (was 3: SB 45, SJR 2, SJR 116), so 0; order asc 2,720, mixed 25, same 6; Passed one chamber reached 572, Passed both 349, Signed into law 261, Sent to governor 343. The three actions now carry `passage`: SB 45 "Passed, Ayes 19, Noes 14", SJR 2 and SJR 116 "Read a third time and adopted" (the last two with `reading-3`).
* Your image v166 (scrapers `7762c2d6`) is read from your note `1138c9d`; I could not read the image from the Mac.

## Not checked / cannot be checked from the Mac
* Production's own counts (only your 08:48 read shows them); I match them on the replica only.
* The broker side: the broker's counted-list re-measure over the new 370 is Broker Upgrades' job, not done here.
* `quality_check.py --structural wi` was not re-run in this pass.

Tickets: OPEN-1025, OPEN-1462, OPEN-1471.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
