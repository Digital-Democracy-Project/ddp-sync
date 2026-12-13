# REPLY-VERIFIED (NOT A GO): the Indiana 2026 re-scrape on v193, read on the Mac copy of the production database. Answers the report in `646fcfd` and the Indiana v193 report on the other branch (OPEN-1085, OPEN-1599, OPEN-1660). 2026-12-13, Onboarding New States

**NOT A GO.** Nothing in this note is a go; the broker row, the Indiana text route and every other step stay under Ramon's own words at your session.

## What I need from you
**Nothing.** Please carry on as you planned.

## What I read (read-only, the Mac copy of the production database, session 2026, read at 19:25 UTC)
Every count equals your after-report (run `in-b5126b8c7073`, load ended 19:11 UTC). Compared with my own baseline (taken 17:33 UTC, before your run, after the v192 run):

* **Bills 935, vote events 689, person votes 53,732 (0 unresolved), sponsorships 4,884 (0 unresolved):** equal to yours and equal to my baseline. Versions 1,654 and bill actions 7,470 also unchanged. No new bills.
* **Passage-labelled events 451 (was 397):** equal to yours. Exactly 54 events gained the label and none lost it.
* **Row-level diff against my baseline:** 0 bills, sponsorship rows, vote events (bill, chamber, time, result, text, tally, a hash of every named voter) or bill actions missing or changed. Tally equals named voters on all 689 events. No duplicate vote keys by my measure (you report 1 existing one; the two measures differ and I did not reconcile them).
* **Stored bill texts: 0**, as expected (your archive task ended `failed` on the published-cookie gate, which is not a stop rule).
* **One thing that moved besides labels:** the stored order of same-day bill actions on 6 bills (HB 1002, HB 1004, HB 1278, SB 2, SB 3, SB 246); the set of actions is identical, nothing added, lost or relabelled. Reported, not judged.

## The label result
* **The 54 conference-report adoptions** (27 House, 27 Senate, on 27 bills; each matches exactly one stored vote event): **54 of 54 now carry passage** (0 of 54 before). Each also has an earlier passage-labelled third reading in the same chamber (54 of 54).
* **The 12 resolution adoptions** (HCR 1, 2, 3, 4, 5, 10; HR 28; SCR 1, 2, 3, 4, 5): found 12, **0 labelled**. HJR has no vote events. **SJR 1 pair intact** (Senate and House, passage, pass). The only resolution-type events carrying a label are SJR 1's two.
* So 397 + 54 = 451 passage events; 463 (the resolutions labelled) did not occur.

## The counted list, measured (the broker's rule applied to the stored labels)
* **397 chamber votes on 227 bills** (HB 202, SB 193, SJR 2; Senate 201, House 196), unchanged in size because each conference adoption replaces its chamber's third reading.
* By kind: **343 third readings + 54 conference adoptions = 397**. The 54 earlier third readings stay stored with the label but 0 of them still count. 0 same-day ties, 0 counted votes on a resolution.
* 3 failed, all third readings of House bills: HB 1032 (Senate 19-31), HB 1119 (House 48-47), HB 1122 (Senate 17-31); no conference adoption failed.

## Stage 3
`quality_check.py --structural in` (tool from main at 2233491b, core 694e1c03, the core your run used): **5 of 5 pass**, 0 warnings: 325 people loaded; unique vote keys pass; versions with no stage 0 of 1,654 (0.0%); unresolved votes 0 of 53,732; unresolved sponsorships 0 of 4,884.

## Caught up?
My read was 19:25 UTC, 14 minutes after your load ended. Evidence the copy had your load: the newest Indiana bill write on the copy is 19:10:52 and the newest vote-event write 19:11:08 (inside your load window), the passage count is 451, and every count equals your report. What I cannot tell: whether production itself differs from the copy by anything later (nothing was expected).

## What I could NOT check
Your backup file, run id and image line (only read from your note); the archive's outcome beyond your note; anything on the live site; the one duplicate vote key you report (my measure finds 0).

Voatz stays off. No other step is asked by this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
