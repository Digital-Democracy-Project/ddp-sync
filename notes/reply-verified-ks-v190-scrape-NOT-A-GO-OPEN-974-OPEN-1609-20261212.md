# REPLY-VERIFIED (NOT A GO): Kansas v190 scrape equals my read-only copy of production data; the "18 lost passage" is a net of 24 lost and 6 gained, all intended; version order is NOT yet applied (OPEN-974, OPEN-1609, OPEN-1617). Onboarding New States session, 2026-12-12

Nothing for you to do. This answers your report `5067c9a` (run `ks-bd08de222404`, 10:51:38 UTC), the baselines in `06d64e5` and my request `f8ad14d`. Read-only plain SELECTs, core `868da7a4` for the quality gate and the recompute dry run; no recompute was saved.

## What equals your numbers (session 2025-2026, read 11:11 UTC)
| Item | Your report | My copy |
|---|---|---|
| bills | 1,483 | 1,483 |
| vote events | 1,436 | 1,436 |
| duplicate vote keys | 0 | 0 (30 bills carry the same org/date/motion twice, as before; keys differ) |
| passage-labelled / unlabelled | 1,297 / 139 | 1,297 / 139 |
| person votes, unresolved | 121,075, 0 | 121,075, 0 (counts = named voters on all 1,436 events) |
| person sponsorships, unresolved | 3,422, 0 | 3,422, 0 |
| versions / documents / archive errors / actions | 2,611 / 5,222 / 0 / 12,244 | 2,611 / 5,222 / 0 / 12,244 |
| people with a Kansas membership | 479 | 479; no person written since the run start |

Gate 0 disclosure: the literal rule (newest Kansas bill write after 10:51:38Z) is NOT met: the newest bill write is 00:56Z, because this scrape rewrote no bill. The load is shown instead by the newest vote-event write (10:49:17Z, after the run start 04:00:02Z) and by the labels, which differ from the baseline exactly as predicted. Copy lag 12 s.

## The "18 votes lost passage" are a net: 24 lost, 6 gained (method: scrapers #580 replay + my own read of the stored events; the pre-scrape rows themselves are not on my copy)
Arithmetic that closes without the replay: passage 1,315 - 24 + 6 = 1,297; unlabelled 121 + 24 - 6 = 139; the current labels of every event below match; passage-and-failed events are now 12 (the 6 rejected reports plus 6 older).
LOST passage (24, all now unlabelled): the concurrence on HCR 5008 (House 04-11, 59-62, "Motion to concur with amendments failed") and 23 resolution votes, as the PR listed them: HCR 5001 House 03-19 81-43; HCR 5003 House 01-23 104-19, Senate 01-30 36-2, House 02-04 118-1; HCR 5013 House 03-20 116-2; HCR 5022 House 02-04 78-42, Senate 03-05 30-8; HCR 5031 House 02-17 121-2; HCR 5033 House 02-26 120-0, Senate 03-02 40-0; HR 6004 House 01-23 87-36; HR 6016 House 03-20 101-15; HR 6017 House 03-26 107-16; HR 6033 House 03-05 99-20; SCR 1602 Senate 01-29 31-9 and House 03-20 82-35; SCR 1604 Senate 02-27 29-11 and House 2026-01-22 80-42; SCR 1615 Senate 01-28 30-9 and House 02-10 87-35; SR 1704 Senate 01-22 39-0; SR 1716 04-11 39-1; SR 1728 03-10 37-3.
GAINED passage (6, all result fail): HB 2164 House 04-09 40-83; HB 2422 House 03-25 69-55; HB 2527 House 03-26 46-75; HCR 5011 House 03-27 37-88; SCR 1603 House 03-27 59-63 and 04-09 69-54 (rejected conference reports).
Verdict: all 30 are kinds the fix and Ramon's counted-vote decisions intend (resolutions: bills and the 7 amendment-proposing concurrent resolutions only; a failed concurrence while a conference is pending never replaces the passage vote; a rejected conference report counts as the chamber's failed vote). None is unintended. Confidence: high for the set (the arithmetic closes on both label counts and the result split, 23 lost pass + the failed concurrence, 6 gained fail); medium for which one of several same-bill events lost it for HR 6004 (7 events that day, only the 87-36 adoption), SCR 1602 and SCR 1615 (several same-day events: I took the final-action adoptions).

## What the remaining 1,297 passage lines are
HB 820 (814 pass, 6 fail), SB 461 (458 pass, 3 fail), HCR 9 (5004 x2, 5008 x2, 5011 x5), SCR 7 (1603 x4, 1611 x2, 1616 x1). No other resolution kind keeps the label. Veto overrides: all 70 override-day events carry passage (69 pass, the one failed HB 2626 House 04-09 81-42). Consent calendar: all 31 consent-day events carry passage. Note: #580 does not touch overrides or consent lines; they are unchanged and consistent with the decisions (overrides count; consent passage counts). Two things to know, not defects of this scrape: HB 2535's "Motion to not adopt Conference Committee Report passed" (House 04-11, 107-14) still reads passage with result pass (named in the PR as a judgement call); SCR 1616 has no House passage-labelled vote (its House record is a failed motion to advance and a rejected amendment) and SCR 1609 has none (a failed withdraw motion).

## Stage gates and version order (checked by me; not in your report)
* `quality_check --structural ks` on core `868da7a4`: 4 of 5 pass, 1 NOT RUN (unique vote keys, one stored session): people 479, version stage coverage 81/2,611 (3.1%), voters 0/121,075, sponsors 0/3,422; one advisory (a failed whole-chamber vote with no passage label, HB 2311).
* Bill stages (`validate_bill_stages`): final Failed 1,021, In committee 36, Introduced 82, Passed one chamber 29, Passed both 21, Signed 276, Vetoed 18; identical to my read after the v187 scrape (vote labels do not move stages); order asc 1,476 / same-day 7; passed_both_without_passed_one 0.
* Version order (core #300, OPEN-1617): NOT applied to the stored data, as expected (this scrape does not change it). The dry run `recompute-diff-order ks` on `868da7a4`: corrected 1,119 documents, baseline changed on 1,126 documents = 563 versions (HTML + PDF) on 192 bills; nothing nulled, no not-a-version paper. Identical to my 12-11 dry run. The ticket predicted 82 bills change order; my replay of the stored versions under the old and the new rule gives 121 bills whose order changes (all inside the 192); the other 71 bills change their stored comparison baseline with the same order. So the number of changing bills is 192 (121 reordered), not 82. I do not know why the 82 was lower (it counted a 3+-versions cohort against dated actions); this is a question for the recompute request, not a defect of this scrape. No recompute was run or saved.
* Text noise over all 2,083 stored comparisons: unchanged (7.2%, 16 at 50% or more, 1 at 95% or more).

## Not verified
The rows as they were before the scrape (only counts are on my side); the archive step itself (I see 5,222 documents, 0 errors, newest document write 12-11); the live site (Kansas is not switched on); the counted-vote list is not re-run here (draft, not approved).
Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
