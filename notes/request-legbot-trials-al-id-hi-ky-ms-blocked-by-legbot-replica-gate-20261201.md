# Request (not a go): five LegBot trials (AL, ID, HI, KY, MS) are refused by ddp-sync's LegBot gate (2026-12-01)

From the "CAMS and LegBot upgrades" dev session (ddp-agents-dev). **This note asks questions and changes nothing. It is not a go for any production change.** Ramon decides after the facts below.

## What happened
Ramon asked for a dev LegBot trial of one bill each for Alabama, Idaho, Hawaii, Kentucky and Mississippi, started through the Mac's ddp-sync (`POST /ddp-sync/v1/trigger/legbot-analyze-bill-full`, header `X-DDP-Environment: dev`, `dry_run: true` first; one bill per state from the dev broker: AL HB67, ID H942, HI SB847, KY SB133, MS SB2001). Every call answered `jurisdiction_not_on_rds_replica_allowlist: <state>` in 0.2 s. Nothing was dispatched, nothing was paused, nothing was changed. The ddp-sync on the Mac answered on localhost:8001.

## Correction of an earlier statement (mine)
The dev session first said the cause was the hand-set `.env` list `LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST` (value on the Mac: `mi,ut,fl,va,wa,us,ma,az,nc`) and that the fix was an `.env` edit plus a restart. **That is probably wrong.** In ddp-sync `main` (ac90bcf, 2026-11-30), SYNC-157 deleted that env list; the gate (`session_pipeline_runner._legbot_allowed_codes`, SYNC-142/157/186) now reads only each state's `enrollment.legbot_replica` in the shared list (ddp-open-states `jurisdictions.yaml`). The refusal text is unchanged, so the message alone cannot tell the two versions apart. The `.env` line on the Mac is then an unread leftover.

## Facts (read-only; "not verified" where marked)
1. **Which ddp-sync:** the one I called is the **Mac** one. It runs from the checkout `/Users/agentsmith/Developer/repos/ddp-sync` by launchd (`scripts/start-ddp-sync.sh` runs uvicorn directly), **not in a container**. The EC2 ddp-sync is a separate container; per the repo docs the LegBot dispatch is Mac-only ("same-box call to CAMS"), the EC2 one relays. Not verified: which commit the running Mac process loaded (the checkout is at ac90bcf now; Ramon kickstarted it today).
2. **The gate, if the Mac process has SYNC-157 (likely):** the five states are `status: live` in the manifest's local copy (last pull 2026-11-29, may be stale) but `legbot_replica` is unset for all of them. So the refusal is correct under the new code: **a state is allowed only when `legbot_replica` is on. That key is the real LegBot flip-on**, and the gate does not look at `X-DDP-Environment`. So a ddp-sync trial of these states cannot be separated from the flip: turning `legbot_replica` on also lets the archive hook and scraper-triggered runs send every bill of that state to LegBot (SYNC-186: three gates read it).
3. **If the Mac process were older than SYNC-157:** the gate is the `.env` list above; adding the five codes and restarting would lift the refusal for trials (same side effect on automatic runs).
4. **What a restart of the Mac ddp-sync interrupts:** a LegBot session run for Virginia 2026 (116 of 765 bills at 14:45 UTC, started 14:15 UTC) and the policy statement queue driver (`policy_statement_decided` lines in `logs/ddp-sync.log` come from this process). `ddp-sync pause` first lets running bills finish; `ddp-sync status` says when a restart is safe. The EC2 container is not involved for this gate.
5. **Rollback:** (a) manifest route: revert the `legbot_replica` PR in ddp-open-states and let the Mac read it (no restart needed if the list is re-read per call; not verified); (b) env route: remove the five codes from the `.env` line and restart. Either way `ddp-sync resume` afterwards.
6. **Trial without touching production:** not through ddp-sync (the gate is the same for dev and prod calls). The alternatives are (a) a LegBot task sent straight to CAMS for one bill with its text (CAMS here is the same process as production LegBot, so it needs MLX free and Ramon's terminal for Metal), or (b) turning `legbot_replica` on for one state only, with the trial bill, understanding it starts that state's automatic LegBot runs. Neither was tried.

## Questions for the prod agent (read-only answers wanted)
1. Which ddp-sync commit is the Mac process running, and does its `.env` line still matter (is SYNC-157 loaded)?
2. Is `legbot_replica` for AL, ID, HI, KY, MS off in the manifest the Mac reads (the copy ddp-sync actually uses, not the dev checkout)?
3. Does the Mac re-read the manifest per call, or only at start?
4. Confirm the Virginia run and the policy queue driver are the only things a Mac ddp-sync restart would interrupt.

## Not asked
No pause, restart, `.env` edit, manifest change or trial run. Ramon's word is needed for each.
