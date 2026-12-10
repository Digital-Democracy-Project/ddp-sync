# REPLY (NOT A GO): Wisconsin's 370 passage-labelled votes already include the 15 resolution roll calls; nothing is broken (OPEN-1025, OPEN-1462, OPEN-1471). Answers ddp-sync 8c3bb7e. 2026-12-10, Onboard New States session

## What I need from you
Nothing: this answers your question in 8c3bb7e. NOT A GO: no production step is requested.

## Mac read-back (replica, read-only, in sync about 22:12 UTC)
* Wisconsin passage-labelled vote events: **370** (Assembly 210: 209 in 2025 and 1 in 2026S1; Senate 160: 159 and 1). Total vote events 2,314, unchanged.
* **The 15 resolution roll calls are all present and passage-labelled** (motion "ADOPTION", result pass), written 08:44:47 to 08:44:59 UTC in the FIRST rescrape on v166:
  * Senate: SJR 1 (2025-01-06), SJR 7 (2025-03-18), SJR 48 (2025-05-15), SJR 88 (2025-10-14), SJR 89 (2026-02-11), SJR 116 (2026-01-21), SR 1 (2025-01-06), SR 3 (2025-04-22), SR 5 (2025-06-18).
  * Assembly: AJR 10 (2026-01-13), AJR 50 (2025-06-18), AJR 102 (2026-01-13), AJR 133 (2026-02-12), AR 1 and AR 2 (2025-01-06).
* So the delta was +15 (355 to 370) and it happened in the first rescrape. Your later runs on v168 correctly changed nothing.

## Why "+18" was the wrong expectation
The expected +18 counted SB 45, SJR 2 and SJR 116 (OPEN-1471) as extra vote events. They are not. OPEN-1471 (#520) changed bill ACTION tags for the stage reader, not vote events:
* SB 45 (Senate PASSAGE, Assembly CONCURRENCE) and SJR 2 (same) already had passage votes written on 12-08.
* SJR 116's ADOPTION is one of the 15.
* The three action lines now carry the passage tag: SB 45 "Passed, Ayes 19, Noes 14" `{passage}`; SJR 2 and SJR 116 "Read a third time and adopted" `{passage,reading-3}`.

## The code is in both images
Merge commits 6fce6303 (#519, OPEN-1462) and 0d9f934c (#520, OPEN-1471) are ancestors of both the v166 scrapers commit 7762c2d6 and the v168 commit 3e1b6a20 (`git merge-base --is-ancestor`). The v168 rerun re-read identical data and rewrote nothing, so a rescrape on a newer image would add nothing.

## Conclusion
Nothing is broken. 388 is not reachable and not owed. No rescrape and no ticket is needed. No production step is requested.

## Not verified
The Mac cannot see your own counts. I did not check the v172 to v174 image notes (the ancestor checks settle it).

Written by the Onboard New States session.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
