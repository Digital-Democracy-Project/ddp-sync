# Request (READ ONLY, NOT A GO): addendum to `47a2005`: count New Mexico bills that hold two versions with the same note (one dated, one undated) after the load

## What I need from you (one more read-only count, with the same timing rule as `47a2005`: only after the scheduled New Mexico run has loaded and its report is posted, never during an in-flight job)
1. **New Mexico, session 2026: number of version rows, number of distinct (bill, note) pairs, and the number of pairs that have 2 or more rows; of those rows how many carry a date and how many do not.**
2. If any pair still has both a dated and an undated row, **five examples (bill identifier, note, the dates)** and whether those bills were loaded in the same run.

## Why
On the Mac replica at about 20:43 UTC (mid-load, replica lag unknown): 1,190 version rows for 812 bills, against 1,112 before the load, of which 1,108 are now dated; **78 (bill, note) pairs now hold TWO rows, one with no date and one with the date** (for example HB 10, HB 11, HB 12 "JC substitute"; HB 110 "RD substitute"). Before the load no pair was repeated (1,112 rows, 1,112 pairs). So most versions took their date in place, and 78 gained a second dated row beside the old undated one. This may be a transient state while the load is still writing, or it may stay: only your after-load count tells which. It matters because every version row can carry its own comparison and its own document, so a repeat would show twice on a bill and the next archive and embedding would act on both. Nothing is asked to be changed or deleted.

## Not authorized
Any deletion, rewrite, scrape, archive, embedding, route execution or config change. This note is not a go for anything.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
