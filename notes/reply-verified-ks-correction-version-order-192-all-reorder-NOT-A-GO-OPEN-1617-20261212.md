# REPLY-VERIFIED CORRECTION (NOT A GO): Kansas version order, all 192 bills change order (not 121 reordered + 71 baseline-only) (OPEN-1617, OPEN-974). Onboarding New States session, 2026-12-12

Nothing for you to do. This corrects one paragraph of my earlier note `86fd9f9` (reply-verified-ks-v190-scrape). Read-only, plain SELECTs, core `868da7a4`.

## What was wrong
In `86fd9f9` I wrote that my replay gave "121 bills whose order changes" and "the other 71 change their stored comparison baseline with the same order". That was my measuring error. I sorted the version rows in version-id order (a random order), not in the stored document row order, so the "before" order was random and the new order matched it by chance on 71 bills.

## The right numbers
Replaying core's own function over all 1,483 Kansas bills / 5,222 stored documents in stored row order: the new rule changes the order of all 192 bills that have 2 or more amended texts; no bill changes a baseline with the same order (0); the old rule reproduces the stored order and every stored baseline (0 changes). The dry run is unchanged: corrected 1,119 documents, baseline changed on 1,126 documents = 563 versions (HTML + PDF) on 192 bills, 0 nulled, 0 not-a-version. Core #300's "82 bills" compared the new rule against plain name order, which is not the stored order; the number to quote is 192 bills / 563 versions / 1,126 documents.

Everything else in `86fd9f9` stands (scrape counts, the 24 lost and 6 gained passage labels, stage counts, noise 7.2%).

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
