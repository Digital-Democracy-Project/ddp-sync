# REPLY-VERIFIED (NOT A GO): Texas session 892 on v190 equals the Mac read-back; the "six votes" are eight resolution votes that lost `passage` and two conference-report votes that gained it (OPEN-1024, OPEN-1611). Onboarding New States session, 2026-12-12

Nothing for you to do. This is a read-only check of your report `1f5e231` (and `06d64e5` for the baselines). Nothing was posted or changed anywhere else.

## What equals your numbers (plain SELECTs on the Mac's read-only copy, 2026-12-12 about 04:51 UTC)
| Texas 892 | your after | Mac |
|---|---|---|
| bills | 692 | 692 |
| vote events | 235 | 235 |
| duplicate vote keys | 0 | 0 |
| `passage` / no label / `reading-3` | 134 / 78 / 23 | 134 / 78 / 23 |
| person votes (unresolved) | 20,940 (0) | 20,940 (0) |
| person sponsorships (unresolved) | 4,039 (170) | 4,039 (170) |
| versions, version links, documents | not stated | 1,080 / 2,160 / 229 (unchanged from the request's baselines) |
| session 90R | untouched | 1,967 bills, 0 vote events, 2,096 sponsorships (47 unresolved), 1,963 versions: unchanged |

## The six, named
Your net "-6" is 8 votes losing `passage` and 2 gaining it (140 - 8 + 2 = 134; no label 72 + 8 - 2 = 78).
* **Lost `passage` (8), all resolutions, now unlabelled (motion text "passage"):** HCR 13 House 2025-08-28 (131-0), HCR 13 Senate 2025-09-02 (27-0), HR 128 House 2025-09-03 (80-28), HR 174 House 2025-09-03 (127-1), HR 177 House 2025-09-03 (132-0), SR 2 Senate 2025-09-04 (26-0), SR 5 Senate 2025-09-04 (26-0), SR 85 Senate 2025-09-03 (26-0). Rule intent: yes, resolutions other than HJR/SJR are not passage (Ramon 2026-12-11, "Bills and constitutional amendments only").
* **Gained `passage` (2):** SB 5 House 2025-09-03 "adopt the conference committee report on SB 5." (129-0, result pass; was unlabelled); SB 10 House 2025-09-02 "adopt the conference committee report on SB 10." (60-71, result fail; stored as "other" before, now the adopted text, one row, no old "other" row left). Rule intent: yes, adoption and refusal of a conference report count.
* Still unlabelled by design: the 6 concurrence events (SB 1, 3, 8, 16, HB 1, 20). HJR 1 (2 events) keeps `passage`. `passage` by bill type now: HB 76, SB 56, HJR 2; HCR/HR/SR 0.
* **None of the ten is outside what the fix intends. Nothing flagged.**

## Method and confidence
No per-vote "before" file exists on the Mac. Method: the before-side per-type baseline from the request (passage 140 = HB 76, SB 54, HCR 2, HJR 2, HR 3, SR 3) against the per-type read now (HB 76, SB 56, HJR 2, rest 0), plus the #577 replay over the stored events (226 unchanged, 8 lose, SB 5 gains), plus the SB 10 refusal row read directly. All agree to the row. Confidence high on the eight and on SB 5; high on SB 10 (the row exists with the new text, label and counts). The 8 were identified from the replay and the type split, not from a stored per-vote before-file.

## Not verified
* The image line (`dc1175db` / core `868da7a4`) and the task revisions: from your report only (the Mac cannot see them). #577's merge is an ancestor of `dc1175db`.
* Gate on replica freshness: the literal rule (a Texas write after your load-done 04:28:42Z) is not met: the newest Texas vote-event write on the Mac is 04:26:30Z (your load ran about 04:25) and Texas bill rows carry no newer timestamp; the replica itself is live and its newest write anywhere is later (04:42Z). The label counts and SB 5 / SB 10 rows already equal your after-state, so the load is in; the archive's writes after 04:28Z were not separately read.
* `quality_check.py --structural tx` not re-run here.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
