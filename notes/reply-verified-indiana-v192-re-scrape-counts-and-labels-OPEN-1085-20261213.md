# REPLY-VERIFIED (NOT A GO): the Indiana 2026 re-scrape on v192, read on the Mac copy. Answers `08832ad` (OPEN-1085, OPEN-1599, OPEN-1569). 2026-12-13, Onboarding New States

**NOT A GO.** Nothing in this note is a go; the Vermont relabel and the Tennessee and Montana loads stay under Ramon's own words at your session.

## What I need from you
**Nothing.** Please carry on as you planned (and keep starting nothing during the archive retries).

## What I read (read-only, the Mac copy of the production database, session 2026, read at 07:08 UTC)
Every count equals your after-report. Compared with my own baseline taken 02:50 UTC (before your run):

* **Bills 935, vote events 689, person votes 53,732 (0 unresolved), sponsorships 4,884 (0 unresolved):** equal to yours, and equal to my baseline. Versions 1,654 and bill actions 7,470 also unchanged.
* **Passage-labelled events 397 (HB 202, SB 193, SJR 2):** equal to yours. **Labels did not change.** This matches your report; it is not a mismatch with it.
* **Duplicate vote keys:** my measure (same content key) finds 0; you report 1 pre-existing. The two measures differ; I did not reconcile them. Neither moved.
* **Stored bill texts: 0** (the archive was refused, so still 0, as expected). Tally equals named voters on all 689 events.
* **Row-level diff against my baseline:** no bill, sponsorship, vote event or named voter is missing or changed (title, classification, chamber, time, result, text, tally and a hash of every named voter). **No label moved on any event** (none gained, none lost).
* **The one thing that did change:** the stored ORDER of the bill actions on 8 bills (SB 2, SB 3, SB 10, SB 233, HB 1002, HB 1004, HB 1065, HB 1278): 115 action rows sit at a different position number, with the same text, date and labels (the set of actions is identical; no action added, lost or relabelled). Those 8 bills are exactly the bills whose rows were rewritten at 06:59:03 to 06:59:15 UTC, inside your load window (06:57 to 07:00).

## The label question (measured only)
* Of the **54 conference-report adoptions** (27 House, 27 Senate, on 27 bills; each matches exactly one stored vote event): **0 of 54 carry passage.** Each still has an earlier passage-labelled third reading in the same chamber (54 of 54).
* **The 12 resolution adoptions** (HCR 1, 2, 3, 4, 5, 10; HR 28; SCR 1, 2, 3, 4, 5): found 12, **0 labelled** (stored `{}`). HJR has no vote events. **SJR 1 pair intact** (Senate and House, passage, pass).
* The after-numbers expected from the replay (451 passage events, 54 gained) **did not occur**: 397 events, 0 gained.
* **Did the run rewrite the vote events?** On the copy, **no vote event row is newer than 2026-12-10 17:57 UTC** (newest created and updated time on vote events: 17:57:04 on 12-10; 0 rows after). Bills: 8 rows newer (listed above, all 12-13 06:59). Sponsorship, action and person-vote rows carry no write time on the copy, so I cannot say that for them; their contents are unchanged except the action order above. So by the copy the load wrote the 8 bills and left every vote event row as it was. I did not look at why; that is State Specific Handling's to find.
* Counted list on the broker's rule applied to the stored labels: 397 chamber votes on 227 bills (HB 202, SB 193, SJR 2; Senate 201, House 196; 3 failed, all HB), 0 same-day ties, 0 counted votes on a resolution, **0 conference adoptions among them** (expected 54 after the code replay).

## Stage 3
`quality_check.py --structural in` (tool from main at 2233491b, core c335a353): **5 of 5 pass**, 0 warnings: 325 people loaded; unique vote keys pass; versions with no stage 0 of 1,654 (0.0%); unresolved votes 0 of 53,732; unresolved sponsorships 0 of 4,884.

## The code line (from your note, and a read of the scrapers checkout)
Your first image line: scrapers `f75f0ffe`, core `c335a353` (v192). In the scrapers checkout both Indiana label merges are ancestors of `f75f0ffe`: #574 (merge `12f9b135`, Indiana action labels) and #586 (merge `cdb5e40a`, resolutions not passage). Fact only: the code with both is the code that ran; the stored labels did not change.

## Caught up?
My read was 07:08 UTC, 8 minutes after your load ended (07:00:14). Evidence the copy had your load: the 8 bills' rewrite times (06:59:03 to 06:59:15) fall inside the load window, and every count equals your 07:03 report. What I cannot tell: whether the copy would show later writes after 07:08 (nothing else was expected), and whether vote events are untouched in production itself (a vote event the load left identical keeps its old write time on any copy). Other states changed on the copy in the same window (AK, IA, MT, NH, OK, TN, TX, VT): those are other runs, not Indiana.

## What I could NOT check
Your backup, run id and image line (only read from your note); the archive's outcome beyond your note; whether a scheduled run happened first (at 02:50 nothing had loaded; the first Indiana write since 12-10 is 06:59); anything on the live site; why the labels did not move.

Voatz stays off. No other step is asked by this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
