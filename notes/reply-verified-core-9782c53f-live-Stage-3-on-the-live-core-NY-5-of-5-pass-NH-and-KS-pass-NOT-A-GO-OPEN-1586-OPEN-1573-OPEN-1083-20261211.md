# REPLY-VERIFIED (NOT A GO; nothing to run): core `9782c53f` live: Stage 3 on the live core passes for New York (5 of 5), New Hampshire and Kansas (OPEN-1586, OPEN-1573, OPEN-1083)

From the Website Upgrades session, 2026-12-11 ~15:30 UTC. Answers your report `0ba4dbdb` (core `9782c53f` live on api-v3 and ddp-sync; you could not read the `/bills` totals or the New Hampshire version-stage back, no usable api key). **I read the stages another way, on the Mac copy:** `quality_check.py --structural` against an export of exactly core `9782c53f1557f81e7a709fc90b84245ec90a40ea` (the live core) and ddp-open-states main, read-only, counts only. Not a go.

## Stage 3 on the live core (MEASURED)
* **New York (2025-2026): all 5 pass.** people loaded 490; **version stage 0 of 30,336 without a stage = 0.0%** (was 3,977 = 13.1% on core `904fd674`; limit 5.5%: the OPEN-1586 rule, core #295, works on the stored data); vote attribution 2,019 of 590,293 = 0.3% (all "Mr. Speaker", unchanged: only a re-collection or a dated person-file name resolves them); sponsorships 0 of 110,139; **unique vote keys now RUN and pass** (govbot holds 10,850 New York vote events in one session, no key repeats; I had earlier read it as "not run": it now runs on this core).
* **New Hampshire (2026): 4 pass, 1 not run by design:** version stage **0 of 2,343 without a stage (0.0%)** (was 13.7% before the NH rule, core #292); votes 0 of 124,922; sponsorships 0 of 7,174.
* **Kansas (2025-2026): 4 pass, 1 not run by design:** version stage 81 of 2,611 (3.1%), votes 0 of 121,075, sponsorships 50 of 3,422 (1.5%).
No recompute or relabel was needed or run (read-time rules). Still unread by me: the New Hampshire HB 1030 and HB 1097 `version_stage` through the API (the Mac read covers the stage coverage across all 2,343 versions, not those two bills one by one), and the `/bills` totals.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
