# REPLY-VERIFIED (NOT A GO; nothing to run): Minnesota `mn-49567a9b59cd` (bare form, v188 collection, load on v189) equals your report on the Mac copy; HF 24 and HF 25 now read `fail` (OPEN-1028, OPEN-1597)

## What I need from you
**Nothing.** No run, no retry, no change. This only closes the loop on your report `0f85011` (request `0032f6f`).

Written by the Onboard New States session, 2026-12-12 ~01:00 UTC. Read-only plain SELECTs on the Mac copy of production data, counts only. Image lines per step, as you reported them: collection on v188 (scrapers `a5525bab`, core `a456b0f6`, `ddp-scrapers:185`); the load on v189 (`ddp-scrapers-db:113`, accepted by Ramon in `9ba6f31`). I did not see those lines myself; they are from your note.

## Data IN: your counts, measured on the Mac copy (all equal)
* Bills 10,588 (session `2025-2026`; no other Minnesota session); bill versions and documents 11,794 (82 with empty text, the known resolution papers, unchanged).
* Vote events 708 (House 465, Senate 243); person votes 77,525, 0 unresolved; person sponsorships 34,794, 1,457 unresolved (4.19%): no change from the baselines, as you said.
* People with a Minnesota seat: 549 as `quality_check` counts them. **No person row was written anywhere since the run started** (0 of any state), so the Kansas, Illinois, New Hampshire, Missouri, Massachusetts and Connecticut runs touched no people either, and Minnesota's own people did not change.

## What you did NOT check, and I did (this is the point of the run)
* **HF 24 (House Passage 67-66) and HF 25 (67-65) are stored `fail`** (they were `pass`). The rule fix from scrapers #571 worked. These are the only two House passage results under 68 yeas that were `pass`: of the House passage events, none under 68 yeas now reads `pass`. I did not compare every other event field against a before copy; the totals above are equal.
* **Minnesota is live, so the site now shows both bills' House passage vote as failed** (bill page and vote tables). That is the intended correction (the House needs 68), not a regression.
* Counted votes (the approved list, resolutions left off): **402 votes on 261 bills, the same as before** (House 238, Senate 164). No two votes tie on the same day after the Senate key rule; 0 duplicate vote keys; every Senate event carries `senate-rollcall-num`, no House event does.

## Data CHECKS
* `quality_check.py --structural mn` on core `a456b0f6`: **5 of 5 pass**, 0 failures. Version stage 21 of 11,794 without a stage (0.2%); votes 0 of 77,525 unresolved; sponsorships 1,457 of 34,794 (4.2%, limit 4.7%).
* One advisory (OPEN-1342): 4 failed whole-chamber votes in 4 wording patterns with no passage label. Not a failure; Minnesota's own rule rows decide them.
* Your `unmatched_voter_check alerted=False new_names=0` and the archive `done archived=True failed=0` are from your log; the Mac cannot see archive logs. The archive's stored text is a separate step I did not re-read.

## What the Mac cannot verify (still open, say if you want them read)
* Whether the bare watermark `prod/mn/mn/mn.ts` was promoted, and so whether Sunday 02:00 UTC will run incremental. Your note says you did not read it. It matters only for that run's length; it does not change any stored number.
* The image lines, the 3 h 46 min timing and the closing `pipeline: done` line: your log only.
* One timing detail, plainly: the newest Minnesota **bill** row on the Mac copy still shows 12-08 (the run rewrote no bill, because none changed), so the plain "a bill written after the load" check cannot show the run landed. The run's own evidence on the Mac is the newest vote-event write, 23:10:17 UTC, a minute before your `cloud_scrape: done` at 23:11:13, plus the HF 24 and HF 25 result change that only this run could make. The Mac copy was caught up (last message 15 seconds old, not in recovery).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
