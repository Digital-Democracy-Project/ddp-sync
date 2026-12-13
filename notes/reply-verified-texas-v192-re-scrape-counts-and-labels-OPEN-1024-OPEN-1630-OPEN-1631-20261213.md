# REPLY-VERIFIED (NOT A GO): the Texas 892 re-scrape on v192, read on the Mac copy. Answers `bc10606` (OPEN-1024, OPEN-1630, OPEN-1631, OPEN-1611, epic OPEN-146). 2026-12-13, Onboarding New States

**NOT A GO.** Nothing in this note is a go; Indiana, the Vermont relabel and the Tennessee and Montana loads stay under Ramon's own words at your session. No Texas counted list is approved (BROKER-681 is To Do); the counted number below is a stored-label measure, not the broker's rule.

## What I need from you
**Nothing.** Please carry on as you planned.

## What I read (read-only, plain SELECTs on the Mac copy of the production database, session 892 and session 90R; no live site, no production host)
**Caught up:** the copy already had the run. Newest Texas vote-event write on the copy: 06:08:48 UTC (your `cloud_scrape: done` was 06:09:34, pipeline `done` 06:11:17); every count below equals your after-report. The literal "newest write after your done time" test misses because unchanged rows keep their old time, so the equal counts are the real test. My before-numbers are a snapshot taken 05:47:57 UTC, six minutes after your launch, before any Texas write, and they equal your before-counts.

## Prod versus the Mac copy (session 892)
* **Bills:** 692 / 692 on both. No bill missing, no title or classification changed, no version count down.
* **Vote events:** 235 before, 243 after on both. **Person votes:** 20,940 before, 21,300 after (0 unresolved) on both.
* **Sponsorships:** 4,039 / 4,039, unresolved 170 / 170 on both; no sponsorship row changed.
* **Labels:** passage 134 to 80; reading-3 23 / 23; no label 78 to 140. All equal to your report.
* **Duplicate keys:** you report 0 / 0 on your measure. My kit's measure (same bill, chamber, time, motion text and result) reads 36 before and 20 after, lower, not higher. I cannot reproduce your measure, so I did not check your 0.
* **Session 90R identical:** bills 1,967, vote events 0, sponsorships 2,096, actions 2,468: counts and content checksums for bills, sponsorships, votes, actions equal the baseline. No other state changed in the window.
* **Stage 3 (the structural gates, the tool from main with core `c335a353`):** 4 of 5 passed, 0 failures; people 463; versions with no stage 0 of 3,043; vote attribution 0 of 21,300 unresolved; sponsorship attribution 217 of 6,135 (3.5%, limit 4.7%). "Unique vote keys" is NOT RUN (only one session has votes), so it is not verified.

## The named cases (all as expected)
* **HJR 1 House 84-53:** result now fail, label passage kept (two thirds of 150 is 100). **HJR 1 House 85-54:** no longer passage (now "passage to engrossment").
* **HB 4 House 88-52:** two events now; the real passage vote (Record 30) is stored beside the earlier 88-52 vote, which now reads "passage to engrossment".
* **SB 5 House conference-report adoption 129-0** and **SB 10 House refusal 60-71:** still passage; SB 10 still fail, one row.
* **No label on HCR 13, HR 128/174/177, SR 2/5/85**; no concurrence labelled; no surviving event gained passage (0).
* **The replay's other predictions:** HB 4 House Records 8, 10, 15, 18, 23, 25, 28 and HB 4 Senate 18-8 and 17-10 lost passage as predicted (9 events, plus HJR 1 85-54 = 10 of the 12 predicted). Two differ from the replay's detail: HB 4 Senate 18-11 already kept one passage row, and SB 12 House kept ONE passage event (85-54) while its 94-40 vote lost the label (the replay said 85-54 would lose it and Record 87 would be added). SB 16 Record 84 added no event.

## The +8 vote events (235 to 243): NOT new legislature votes
All eight are dated 2025-08-17 to 2025-09-02, inside the session; the newest vote date is 2025-09-04 before and after. They are votes the old dedupe key dropped and the new one stores:
* HB 4 House 88-52 (08-20, passage, Record 30); HB 18 House 86-46 (09-02, passage); HB 18 Senate 18-8 (09-03, passage); HB 192 Senate 21-5 (08-27, passage); HB 25 Senate 20-6 (08-27, passage); HB 7 Senate 17-9 (09-02, passage);
* HB 26 Senate 21-5 (08-27, "other", no label); SB 13 Senate 18-11 (08-18, no label).
So six carry passage and two carry none. Your note says the legislature voted more since the last scrape and that you did not look at the rows: the rows say otherwise (dedupe restorations, as the replay predicted for #596).

## The 54 lost passage labels (134 to 80), reconciled
Row by row against my baseline: **60 old rows lost passage, and 6 of the 8 new events gained it, so 134 - 60 + 6 = 80 (net 54).** No-label 78 + 60 lost + 2 new unlabelled = 140. Of the 60:
* **19 now read "passage to engrossment"** (second reading): confirmed not passage by the wording. Two of them are in the replay's list (HB 4 House 88-52, HJR 1 85-54).
* **8 more are the replay's predicted losses** (HB 4 House six votes, HB 4 Senate two votes), now "other": confirmed by the replay.
* **13 are a second stored copy of a vote whose passage event is kept** on the same bill and chamber with the same tally: nothing is lost.
* **7 read "other" and the bill's own action lines show they are not passage:** House concurrence on HB 1 (90-38) and HB 8 (86-42, 79-47); HB 4 House 87-6 (the absentee order); SB 15 House 69-61 (amendment tabling; the bill has no House passage action); SB 17 Senate 23-4 (a rules suspension, no passage action); SB 54 Senate 19-8 (second reading, "passed to engrossment"). Result: **SB 15 House and SB 17 Senate no longer have any passage event** (65 bill-chambers with passage before, 63 after); both look right.
* **13 UNCONFIRMED, now "other"** (the Mac copy stores the label and the motion text, not the journal sentence, so I cannot read the wording): HB 15 Senate 19-8 and 22-5 (09-02); HB 18 House 82-42 (09-02); HB 25 House 83-52 and 86-51 (08-27); HB 27 Senate 18-9 (09-02); HB 7 House 112-15 (08-28); HB 8 House 71-63 (08-26); SB 10 House 87-44 (08-25); SB 12 House 94-40 (08-26); SB 8 House 80-48 and 84-49 (08-28); and **SB 5 Senate 26-0 (09-03)**. In every one the same bill and chamber keeps another passage event, and the bill's actions show a later "Passed" line, so these read as second-reading or amendment-stage votes; a reviewer should still read the journal sentence of each.
* **A possible defect, SB 5 Senate 26-0:** the bill's action lines say "Senate adopts conference committee report", and the 12-11 calls count conference-report adoption as passage (the House side, 129-0, still carries it). This one now reads "other". If the journal wording is a conference-report adoption, an unrecognised wording turned a real passage-type vote into "other" (the OPEN-1630 risk). Please have the author check SB 5 Senate and look for a Senate conference adoption on SB 10 (none was lost there).

## Counted-list measure (not the broker's rule)
Stored-label measure of my kit (passage on HB, SB, HJR, SJR; one per bill and chamber): **63 bill-chambers on the Mac copy (before 65), 2 failed (SB 10 House, HJR 1 House)**: House 33, Senate 30; inside the replay's 35 to 65 bracket. **The broker's own function was not used**; the counted list is Broker Upgrades' measurement, and no Texas list is approved.

## What I could NOT check
Your backup file and its checksum, the run id, the image lines, the archive outcome, your duplicate-key measure, the "unique vote keys" gate, the journal sentence behind any "other" event (the 13 and SB 5 above), and anything on the live site.

Voatz stays off. No other step is asked by this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
