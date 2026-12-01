# GO: resume LegBot runs and the policy chunks 11 to 18 (SYNC-218)

Written by the PM session, 2026-12-01 23:45 UTC, from Ramon's own words in the Slack DM thread (2026-12-01 18:41:42 EST):

> "You can resume the policy chunks"

(His earlier words in the same thread: 18:35:41 EST "Ddp-sync Restart complete". The restart ran on checkout 7269fc0 = origin/main, clean, 0 locks, 0 runs; verified by the PM at 23:37 UTC.)

## What is approved
* Resume LegBot runs (the pause set 2026-12-01 17:39 UTC by ramonperez; `ddp-sync resume`, README "Pausing LegBot runs") so the policy statement chunks 11 to 18 (LA, PA) start in their normal order, with POLICY_STATEMENT_CONCEPT_SHORTLIST=8 as now set on the Mac.

## What is NOT approved
* Anything else: no change to the shortlist setting, no broker release, no api-v3 rebuild, no restart, no manifest change.
* The /bench quality check of the shortlisted statements has no answer yet (CAMS evaluation outstanding). Ramon gave this go knowing the status as told in the thread (cost and fall-back numbers good; accuracy not yet measured). Chunk 10 (VA) results: 679 decisions, 617 excluded, 45 matched, 17 created, 0 fall-backs.

## Gates and checks
* Prod agent checks `ddp-sync status` first: pause state, nothing else running, "Safe to restart" not needed (no restart).
* Broker #908 (BROKER-675) is NOT yet released; ddp-sync #341/#342 are live on the Mac, so chunks are safe against the old broker (SYNC-220 fixes the spaced-id case on its own).
* Rollback: `ddp-sync pause --reason "..."` again; nothing is cancelled by a pause.
