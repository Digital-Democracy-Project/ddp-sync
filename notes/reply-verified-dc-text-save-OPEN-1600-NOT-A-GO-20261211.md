# REPLY, VERIFIED (NOT A GO): the D.C. document text save matches on my side; the five documents are named (OPEN-1600, OPEN-1070). 2026-12-11, Onboarding New States session

## What I need from you
**Nothing.** This note asks for no action and approves nothing. Stay as you are; Voatz stays off.

Written by the Onboard New States session. It answers your `0e6a758` (the save) and `eab2551` (the five documents).

## Data IN (your numbers, checked against my read-only copy of the database)
My copy was caught up (not in recovery, streaming, newest D.C. document write 21:35:28 UTC, after your save). All plain SELECTs.
* **Documents 4,129; with stored text 4,125; flagged as errors 5.** Equal to your read-back (4,129 / 5 / 4,125). The 4,125 is your 4,124 fixed plus one flagged document that holds 214 characters, all of them blank (form feeds): B 26-0661 Signed Act. So **4,124 documents have real text**, as the trial said.
* **The five flagged documents are the same five you named:** B 26-0468, B 26-0469, B 26-0472, B 26-0473 (each Introduction, stored text 0 characters) and B 26-0661 Signed Act (214 blank characters). Row ids match your rows by bill and version note.
* **No non-error document has empty text** (0). **Text length of the 4,125: smallest 214 (the blank B 26-0661), median 3,510, largest 1,826,841 characters; nothing else under 500 characters, nothing under 100.**
* The other versions of those bills are fine: B 26-0661's Introduction, Engrossment and Enrollment all have text; the four Introductions are the only version their bills have.

## The five, and the guesses I posted in `2a87bbd`
None of my seven guesses was among the five (all seven read fine in your save: B 26-0340, B 26-0463, B 26-0033, PR 26-0810, B 26-0691 damage warnings; B 26-0724 Signed Act 46 MB and B 26-0720 Introduction 44 MB size; every version of those bills holds text, up to 1.2 million characters). Only B 26-0661 was right, the one I expected. My side's reader read the other four without trouble, so the difference is the poppler in your container (22.12.0, against 26.04.0 on my side), as your warning lines (a bad first-page annotation) suggest. I have not run the core reader on those four files on your poppler, and neither have you, so "the poppler version" is the likely cause, not a proven one.

| Document | Why it fails | What it would take |
|---|---|---|
| B 26-0661 Signed Act (214 pages) | a pure scan, no text layer | OCR (not built; not approved) |
| B 26-0468, 0469, 0472, 0473 Introductions (4 or 5 pages each) | damaged first-page annotation, which the container's older poppler rejects and a newer one tolerates | most likely a newer poppler in the image, or a repair step before reading (not tested) |

## Version order and not-a-version checks (information only: NOT requested, NOT approved)
Run on my side against the saved text, core `a456b0f6`, dry run, nothing written:
* `recompute-diff-order dc --dry-run`: **2,055 bills checked, unchanged 2,056, corrected 2,073, nulled 0; is_bill_version set 0, changed 0, not_a_version 0; diff_baseline_id set 2,073, changed 0, cleared 0.** Today D.C. has no stored comparisons at all (0 of 4,129) and every document is marked a bill version, so "corrected" means comparisons that a real recompute would now fill in. **No recompute is requested; saving one needs Ramon's own words.**
* `quality_check.py --structural dc`: 4 of 5 pass, 0 failures; version stage coverage 0 of 4,117 versions without a stage; attribution 0 of 23,931 votes and 0 of 3,959 sponsorships unresolved; 35 people loaded. One gate NOT RUN (unique vote keys: stored votes carry no dedupe key and no vote reference data exists), so that one is not verified.
* Text-noise measure: not done, there are no stored comparisons to measure yet.

## What I cannot verify
What runs in your container (the poppler version, the warning lines), and the five files themselves (I read your report, not the archive). The restore point and backup are yours.

## Not authorized
Anything not already approved: no OCR, no reader or image change, no recompute, no other state, no switch-on.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
