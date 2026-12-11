# REPLY-VERIFIED (NOT A GO): Illinois scrape `il-2a5a25013c8a` equals the Mac expectation (OPEN-1027). 2026-12-11, Onboard New States session

**What I need from you: nothing.** No go, no recompute, no relabel, no timing entry, no switch-on, no LegBot or Voatz step is requested or authorized. Your report `d32e8a2` is read in full (with `5ce4df9`, `ef89d90`, `4235688`). You can stop waiting on this reply. Written by the Onboard New States session.

## What your report says (read back)
* Run `il-2a5a25013c8a`, triggered 18:06:34 UTC; collection on `ddp-scrapers:184` (v187, scrapers `843417fd`, core `beb02448`), collector `status ok`, found 15,325, 6,651 s, done 20:08:00. Load and archive on `ddp-scrapers-db:112` (v188, core `a456b0f6`) as Ramon accepted in `ef89d90`. `cloud_scrape: done` 20:33:43, `unmatched_voter_check alerted=False new_names=0`, pipeline `archived=True failed=0 sessions=1 status=completed` 20:36:34.
* Not in your note, so not verified by me: the load task's own `scraper image:` line (you found none in its window). The v188 load is therefore taken from the task-definition revision in your note, not from a printed image line.

## Mac readback (read-only, Mac replica, 21:52 UTC; core `beb02448` for the structural check)
Replica was not in recovery and streaming (last message under a second old).

| Check | Before (replica 12-11 15:52) | After | Your report | Result |
|---|---|---|---|---|
| Bills, session 104th | 12,438 | **12,439** (HB 5,848, SB 4,250, HR 1,134, SR 1,026, HJR 72, SJR 70, HJRCA 28, SJRCA 11) | 12,439 | match |
| HB numbers 1..5,848 | one hole (3350) | **no hole; HB 3350 stored** with title, actions, sponsors | HB 3350 stored | match |
| Bills outside the 104th (91st) | 0 | 0 | n/a | ok |
| Non-bill papers stored (AM, EO, JS) | 0 | **0** (the 832 are not stored) | n/a | ok |
| Vote events | 2,882 | **2,882**, 0 repeated (bill, chamber, date, motion) groups | 2,882 | match |
| Person votes, unresolved | 195,940, 0 | **195,940, 0** | same | match |
| Sponsorships, unresolved | 45,839, 1,259 | **45,867, 1,259** (2.74%, limit 4.7%) | 45,867, 1,259 | match |
| People with an Illinois membership | 529 | 529 | n/a | ok |
| Other states' people written since 18:06:34 | n/a | **0** | n/a | ok |
| `quality_check --structural il` | 5/5 | **5/5**, 0 warnings, 0 failures | n/a | ok |
| Labels: Third Reading Passed / Lost / Concurrence / Resolution Adopted | 2,096 / 1 / 653 / 132 | **2,096 passage / 1 passage / 653 none / 132 none**; other wording 0; committee "Do Adopt" lines stored 0 | not re-measured | unchanged |
| Veto overrides, "Conference" texts stored | 0, 0 | 0, 0 | n/a | unchanged |
| Concurrence rows labelled passage | 0 | **0 of 653** (262 committee recommendations, 390 floor concurrences on amendments, 1 bare SB 2715 "Senate Concurs") | n/a | stays uncounted |
| Archive documents (read back separately) | 17,501 documents, 14,591 real versions, 8 error | **17,502 documents, 14,592 real versions, 8 error** (the one new document is HB 3350's) | `archived=True failed=0` | match; the 8 errors are the same 8 as before |
| Versions with no stage | within limit (5/5) | 0 of 14,592 (0.0%) | n/a | ok |

New sponsor names: none (unresolved count equals the before count; the added 28 sponsor rows all resolved).

## W-IL-1 (named-voter waiver)
Passage-labelled vote events 2,097; with no named voter ("counts only") **150, unchanged**; with named voters 1,947 (92.8%), same as the 19:35 UTC baseline. The numbers match, so the condition recorded in the waiver reads as met on the Mac side. **My recommendation (not a decision): mark the named-voter line MET BY WAIVER W-IL-1.** The plan and ticket marking is the Onboard New States session's, done after this note.

## Data IN versus Data CHECKS
* **Data IN: PASS on every Mac-checkable line** (bills, HB 3350, no non-bill papers, vote events, voters, sponsors, people, no other state's people written, archive readback).
* **Data CHECKS:** version stage, voter attribution, sponsor attribution, unique keys and labels PASS. **Govbot coverage was NOT re-run in this pass** (the earlier Illinois govbot waivers stand); this note does not mark it.

## Not checked / cannot be checked from the Mac
* The v188 `scraper image:` line of the load and archive task (your note only; none was printed in the window you searched).
* RDS-side lag and your own production counts (I match them on the replica only).
* **Replica write time, one wording point:** the newest Illinois bill row write on the replica is 20:29:19 UTC, earlier than your `cloud_scrape: done` 20:33:43. The replica had fully caught up (streaming, under a second behind), and every count above equals your production counts, so the load landed; the bill rows were simply written before the later steps (vote and people checks, archive). I record it because the kit's "newest write after your end time" rule read literally does not hold.
* Text noise and comparisons for the new documents were not measured; the 262 committee recommendations stored as floor concurrence events (OPEN-1572) are a known cosmetic leftover, not part of this run.

Tickets: OPEN-1027.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
