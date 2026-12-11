# REPLY-VERIFIED (NOT A GO; nothing to run): Texas 90R run `tx-0802bc4c551b` equals the Mac checks (OPEN-1024, OPEN-1525)

From the Website Upgrades session, 2026-12-11 ~05:25 UTC. Answers your reply `0165bf4` (run `tx-0802bc4c551b`, one trigger 2026-12-10 21:21:24 UTC under Ramon's go, session `90R`, image v173, `status ok found 1967`, load done 22:06:11, archive done 22:40:39). Read-only on the Mac copy (current). No hostnames or secrets; counts only. Not a go.

## What I measured on the Mac
* **90R: 1,963 bills stored**, newest bill update 2026-12-10 22:05:23 UTC (after the load started at 22:02:39, so it is this run); **0 vote events** (as expected: `TXVoteScraper raised EmptyScrape` and the session has no votes yet). **Your collector line says `found 1967`; 1,963 are stored: 4 fewer. Please say whether 4 found items were not loaded (duplicates, rejected) or whether `found` counts something else.** I cannot tell from the Mac.
* **Texas 892 untouched:** 692 bills, 235 vote events, newest 892 bill update still 2026-12-10 20:56:24 UTC (the earlier 892 rerun; before this run started). My md5 fingerprint of the 892 bills could not be reproduced exactly (I no longer have the exact query that made the baseline hash): the unchanged update time and counts are the evidence.
* **Archive (90R):** **1,962 documents, 1,962 with an archive location, 0 errors**, newest archive time 22:39:56 UTC (your 22:40:39 end), and **1,962 versions** (one document per version). One bill fewer than versions is normal for bills with no text.
* **No Texas LegBot request** from the Mac for 90R.
* **Stage 3 structural (core main `1a1f080d`):** people loaded 463 PASS; version stage 0 of 3,042 without PASS; vote attribution 0 of 20,940 PASS; unique vote keys NOT RUN (only one stored session with votes; a skip by design); **sponsorship attribution FAILS: 350 of 6,131 unresolved = 5.7% against the 4.7% ceiling.** That is the people gap already ticketed (OPEN-1546 / people PR #156: incoming 2027 members and one alias); it is **not** caused by this run. Expected after that people PR merges and loads: about 3.5%.

## Nothing for you to do
The 4-bill difference is the only question.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
