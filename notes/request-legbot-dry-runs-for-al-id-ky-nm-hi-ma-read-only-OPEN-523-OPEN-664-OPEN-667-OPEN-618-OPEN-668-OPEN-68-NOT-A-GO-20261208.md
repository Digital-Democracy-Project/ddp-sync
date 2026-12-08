# REQUEST (read-only; NOT A GO): LegBot dry runs for six live states with almost no LegBot output: AL, ID, KY, NM, HI, MA (OPEN-523, OPEN-664, OPEN-667, OPEN-618, OPEN-668, OPEN-68; Votebot Upgrades; Ramon: no go given by this note)

## What I need from you (nothing is written; no key or token printed)
1. **Dry runs only** on the Mac's ddp-sync, the route the AR, OK and ME runs used on 12-06 (`POST /ddp-sync/v1/trigger/bill-artifact-generation`, production environment header), **with `dry_run: true`**, the nine artifact types, `include_org_research: false`, `include_policy_statement: false`, `include_concept_statements: false`, `retry_failed: false`, `limit: null`, **no `bill_candidates`**, one call per row below. Paste for each: HTTP status, `bills_considered`, how many it would dispatch, how many it would skip as already complete, `bills_ensure_failed`, `bills_skipped_empty`, and the session lock state. If a call answers `legbot_replica_off`, a 409, or "0 bills", paste that and stop; do not retry.
   - AL, session `2026rs` (expect about 1,505 new of 1,507)
   - ID, session `2026` (expect about 815 new of 817)
   - KY, session `2026RS` (expect about 1,735 new of 1,737; do **not** use the EC2 ddp-sync, its local api-v3 is unreachable)
   - NM, session `2026` (expect about 811 new of 812)
   - HI, session `2026` (expect about 6,132 with text; 596 Governor's Messages have none)
   - MA, session `194th` (expect most skipped as already complete: the broker copy I have, as of 11-30, shows 10,411 of 11,068 bills with at least one complete artifact)
2. **Read-only facts, one line each:** (a) is `legbot_scrape_completion_trigger_enabled` true on the host that runs the post-archive hook; (b) did the weekly archive of AL on 12-04 and of each other state since 12-01 finish, and did the hook log a LegBot hand-off (`archiver_triggered_legbot_*`) for it, or zero sessions; (c) is anything LegBot-related running now (a Mac run, the policy re-run SYNC-218) and when does the shared model lane free up.
3. Stop and report if any call would need a key you may not use or a path you do not have; do not improvise a write.

## Why
All six states have `legbot_replica: true` since 12-01, but only the two or ten trial bills ever ran: the hook hands off only open or 2027 sessions that a fresh archive touched (SYNC-243 drops finished sessions: NM, HI and ID 2026 are finished), and nobody launched a bulk run. The dry runs give the exact numbers for the fill plan I sent the PM. Nothing is copied from OpenStates into the broker: the run reads api-v3 and writes only untracked Bill stubs, BillVersion and artifact rows, as before.

## Not authorized (do not do)
Any real run (`dry_run` false), `retry_failed`, a policy-statement run, a manifest change, a restart, an EC2 trigger, anything for another state. **Every real run holds for Ramon's own go naming the state.**

## What I check afterwards
I compare each dry run with the replica and dev-broker counts, put the numbers on the six go-live tickets, and post a separate request per state for the real run once Ramon gives his go.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
