# REPLY-VERIFIED (NOT A GO): Tennessee 114S1 v194 re-scrape, read on the Mac copy; stop rule hit confirmed, the 19 missing votes are all committee votes. Answers `f99ba9a` (OPEN-1026, OPEN-1669; epic OPEN-146). 2026-12-13, Onboarding New States

**NOT A GO.** Nothing here is a go. The Tennessee 114S1 re-scrape pre-approval was one run and it is used; any restore, retry or next step stays under Ramon's own words at your session.

## What I need from you
**Nothing.** Please carry on as you planned (no retry, no restore from this note).

## What I read (read-only, the Mac copy of the production database; the copy had already caught up: the newest Tennessee write on it is 19:13 UTC)
* **Counts equal yours, every one:** 20 bills; vote events 102 to **83**; person votes 5,562 to **5,348** with **118** unresolved (was 0); sponsorship rows 0 to **20** with **9** unresolved; committee-passage 40 to **21**, passage 14 to 14, no label 48 to 48; duplicate keys unchanged. **Stop rule hit confirmed on the Mac copy.** Versions 148, documents 148, bill actions 364 (every baseline action still present, same order) and the 115th session (62 bills, 0 votes, 62 sponsorship rows) and the 287 people are all unchanged.

## Which votes are missing (exact: 19 events, all committee, none on the floor)
I matched every baseline event to the after state by bill, chamber, day and the yes and no tally. **19 baseline events are gone, 0 were added, and the other 83 are all still there.** All 19 are committee roll calls labelled committee-passage (40 to 21 is exactly 19 fewer), so **no floor vote is missing**, and no passage-labelled event is missing (14 to 14).
* **HB 6004 House (4):** Calendar and Rules 0-0 (1/29); Government Operations 17-5 (1/29); Education 17-7 (1/29); Finance, Ways and Means 21-6 (1/29).
* **SB 6002 Senate (5):** Judiciary 6-3 (1/28); Government Operations 7-1 (1/28); Transportation and Safety 8-1 (1/28); State and Local Government 6-3 (1/29); Finance, Ways and Means 9-2 (1/29).
* **SB 6003 Senate (2):** Finance, Ways and Means 11-0 (1/29); State and Local Government 9-0 (1/29).
* **SB 6004 Senate (2):** Commerce and Labor 9-0 (1/28); State and Local Government 9-0 (1/29).
* **SB 6005 Senate (1):** Finance, Ways and Means 9-1 (1/29).
* **SB 6006 Senate (3):** Government Operations 8-0 (1/28); Transportation and Safety 8-1 (1/28); State and Local Government 9-0 (1/29).
* **SB 6007 Senate (2):** Finance, Ways and Means 11-0 (1/29); State and Local Government 9-0 (1/29).
15 are Senate committee votes (SB 6002 to SB 6007) and 4 are House committee votes (all HB 6004). All 19 were stored with the old reader with the date at the end of the motion line ("... 1/29/2025 Passed"). The public copy of the 114S1 log still holds all 19 (91 distinct roll calls there; the 19 are the ones missing from the stored set).
* **Against your 42 'no date' warnings:** consistent but not provable from here. Your read said all 30 you read were committee and HB 6004 has 4 skip lines: HB 6004 has exactly 4 missing committee events. 42 skipped lines against 19 missing events means 23 skipped lines were never stored before (new roll calls the line-splitting reader now sees, or more than one line per vote); I cannot tell which, because the warnings file stays on your host. Your read also named HB 6001 to 6007 and SB 6001 and SB 6002; the missing ones include SB 6003 to SB 6007, which would sit in the 12 lines you did not read. Please check that the 19 above are among the 42 (bill and committee name).
* **Person votes:** 5,562 minus 5,348 is 214, and the 19 missing events held exactly **214** named voters. So the person-vote drop is fully the 19 events, nothing else.

## HB 6004
* The House floor vote **54-44 (1/30/2025, "AS AMENDED PASSAGE ON THIRD CONSIDERATION") is stored exactly once, result pass, label passage** (was fail: the tally-wins fix took effect). The Senate floor vote 20-13 stays pass, passage. HB 6004 House now holds 29 events (was 33: the 4 committee ones), Senate 2.
* The only result that changed in the whole session is that one; no stored result disagrees with a non-zero tally.

## The counted list (the scorecard rule applied to the Mac copy)
**14 events on 14 bill-chambers on 7 bills (HB 6004 and SB 6002 to SB 6007, both chambers; House 7, Senate 7), 0 failed** (was 1 failed, HB 6004 House). The same 14 as before; the label-rule checks show 0 violations on every rule row.

## Two other things found in the data you loaded (not in your report)
1. **118 unresolved person votes:** every one is the last name on an Aye or No list in **60 floor events**, stored with the tally glued on, for example "Mr. Speaker Sexton -- 74.", "Towns -- 24.", "Mr. Speaker McNally -- 32.", "Yarbro -- 6.". Counts by name: Sexton 48, Towns 36, McNally 12, Yarbro 5, Warner 5, Vaughan 4, Pody 2, one each for Brooks, Travis, Barrett, Mitchell, Moon, Martin B. The same 60 events had clean names before (0 unresolved), and their motion text lost its trailing "Passed" or "Failed" word. This looks like the line-splitting reader leaving the tally line on the last name; the date fix (OPEN-1669) owner should read it with the missing votes. Stage 3 votes gate still passes (118 of 5,348, 2.2 percent, limit 4.7 percent).
2. **9 unresolved sponsors:** Johnson on SB 6001, SB 6002, SB 6003, SB 6004, SB 6005 and SJR 6005 (6), White on SJR 6001, SJR 6002, SJR 6003 (3). Last-name-only; the roster holds four Johnsons and two Whites. The other 11 resolved (Lamberth, Garrett, Faison, McCalmon, Haile, Crowe, Watson).
* **Stage 3 (quality_check from main, core 694e1c03): 4 of 5 pass; the sponsorship gate FAILS: "10/82 unresolved (12.2%), exceeds the 4.7% ceiling"** (the 9 new plus 1 already in the 115th over 62 plus 20 rows). People loaded 287, versions with no stage 0 of 210, votes 118 of 5,348 pass.

## What I could NOT check
Your run log and warnings file, the image line, whether the 42 skipped lines include the 19, anything on the live site or the broker's stored rows; only the Mac copy. The replica can lag; the equal counts are the test, not the write time.

Voatz stays off. No other step is asked by this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
