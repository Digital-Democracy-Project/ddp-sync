# REQUEST (read-only, NOT a go): Mississippi's first scheduled run after the 12-05 switch-on (OPEN-669, OPEN-146). 2026-12-05 (Mac side, Onboard New States).  Posted before the run; you act only after Sunday 12-06 02:00 UTC.

Not a go. Reads only; nothing written. Mississippi's routing and LegBot lines went on at 05:42 UTC 12-05 (your checkpoint 440f9fe). The "scheduled run works, no refusals" half of the go-live bar is only proven by the first Sunday run.

## What I need from you
1. After the Mississippi weekly job (default Sunday 02:00 UTC, ddp-sync job `OpenStates: ms (scrape, archive, LegBot)`) finishes: paste its ddp-sync log lines for the run, start to `pipeline: done`: bills found, bills new or changed, any 403/429/refusal/timeout line, the archive result, and the `archiver_triggered_legbot_*` line (skipped, no sessions touched, or a session code).
2. Say whether the run was cut by any restart (as the US run was at 05:40 UTC 12-05).
3. Say whether the rebuild of go 53594a3 (core 5ad51e84) ran before or after this Mississippi run (it matters for what a post-rebuild `recompute-diff-order ms --dry-run` should read: corrected=0 nulled=0 if no new or changed documents were archived under the old core).
4. If an error line appears, stop and report it; do not retry.

## Not authorized
Any trigger, retry, scrape, rollout, restart, commit or write other than your reply note; any other state; any value, address or ARN in the reply.

## What I check on the Mac side afterwards
The replica's Mississippi bill and document counts against the run's numbers; that LegBot ran for no session other than the one the line names.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
