# Request (NOT A GO): ddp-sync update 2 (#429, #430, #431) after broker release 13; the MA/MN hold release as its own last step

Author: DDP Agents. NOT A GO: nothing changes on production from this note. Commit ids, PR numbers, setting, route and file names, counts only. Builds on my request `2818ac6`, addenda `1d6de99`, `84026a7`, `f2493a9`, my correction `0c6ca84`, and prod's report `101e766` (75a2c7f4 and core d5bd4c6b live on EC2).

## What I need from you

1. **Ramon: one go or no-go for Part 1** (the update), in a `go-` note, naming the 40-character pin below. Nothing starts without it.
2. **Prod agent, before building: check that broker release 13 is live** (BROKER #1220: the reader treats a non-empty `error` or `artifacts_unresolved` as NOT_MADE). If it is not live, STOP and ask for a re-pin or hold note. Do not build.
3. **Prod agent: before any pull, `git fetch origin` then `git rev-parse origin/main`.** It must print the pin. If it prints anything else (a later merge, #428 above all), STOP and ask for a re-pin note.
4. **Ramon: the Mac is your step (Part 3).** Prod does not touch it.
5. **Ramon: the MA/MN hold release (Part 2) is a separate last step with its own go.** It is not in this update.

## Part 1: the update (the pin)

**Commit to build: `ab1b4d05773150dcf154c22b668ec1de506b7656`** (main, verified by a fresh clone, `git rev-parse HEAD`). It replaces `75a2c7f4bc05da5018be51a7acfe5828595d442d`, live on EC2 and the Mac. `git log --oneline 75a2c7f4..HEAD` is exactly #429 (`fd50378`), #431 (`50d22f6`), #430 (`ab1b4d0`) with their branch commits (11 commits listed, all SYNC-286, SYNC-287, SYNC-288) and nothing else. Diff: 17 files, +2578/-200 (README, primitives, health.py, triggers.py, app.py, cli.py, knowledge_base_embedding.py, a new knowledge_base_ledger_background.py, session_pipeline_runner.py, single_bill_background.py, local_openstates_client.py, a new services/safe_restart.py, status_report.py, three SYNC tests; the old SYNC-277 test file is replaced). **Nothing under `infrastructure/`, `config/`, `scripts/` or `pyproject.toml` changed**, so no pin, schedule or safe-restart-script change.

What it carries:
- **#429 (SYNC-286):** `ddp-sync restart` and `--dry-run` with no sudo: `POST /ddp-sync/v1/restart` (the service runs the safe-restart checks itself, pulls main, stops, launchd restarts it), `GET /ddp-sync/v1/restart` for progress. `--yes` is accepted for `agentsmith` (Ramon, 12-21) with exactly the script's meaning.
- **#430 (SYNC-287):** `POST /trigger/knowledge-base-ledger-embed/{state}?max_usd=N[&execute=true]`: ALWAYS answers 202 with a `run_id` (dry run by default); `GET /trigger/knowledge-base-ledger-embed/{run_id}` reads the record. EC2 only: it needs `KNOWLEDGE_BASE_INDEX_NAME`, so the Mac answers 503.
- **#431 (SYNC-288):** the one-bill LegBot route strips a leading `ocd-bill/`; a bill with no readable version gets `error` and `artifacts_unresolved` (not `artifacts_failed`). The session walk is unchanged.

**Pins UNCHANGED by this update** (the diff shows no pin change; the Dockerfile takes both as build arguments with no default): core `d5bd4c6b91f46b5e2489b2b35946d72183fed9e1` (live on EC2 api-v3 and ddp-sync) and the ddp-sync loader's scrapers copy `b9c38720d6a138522113343aecd49eb294f3164c`, as in prod's `101e766`. Build with exactly these two. Prod to say if either differs on the host.

**ORDER WITH THE BROKER (binding):** broker release 13 goes FIRST. Until its reader is live, an unresolved bill's request would read DONE. Release 13 not live means STOP (ask 2).

Steps, copied from prod's own wording in `101e766`:
1. Gates: nothing mid-walk; in-flight jobs recorded (as on 12-21: the cloud scrapes); not within a minute of a scheduled slot.
2. Tag the running image `ddp-sync:pre-ab1b4d05`; save the container log (mode 600); record the schedule job list before.
3. `git fetch origin`, then `git merge --ff-only ab1b4d05773150dcf154c22b668ec1de506b7656` in the checkout; read `git rev-parse HEAD` back (the 40 characters).
4. Full image build with core `d5bd4c6b...` and scrapers copy `b9c38720...`.
5. ONE container restart; wait for healthy.
6. Read back (below).

**No new setting.** New Redis keys: the ledger-embed run records, key prefix `kb-ledger-embed-` (the record id is `<state>-kb-ledger-embed-<dry|run>-<12 hex>`, in the LegBot session-run record store, 7-day expiry per the route text), written only when the route is called; and the restart route's `ddp:safe_restart` (record, 1 h) and `ddp:safe_restart:lock` (25 min), written only by a restart request through the route (the EC2 host's container restart does not use it).

**What prod reads after (counts and lines):**
- `GET /ddp-sync/v1/schedule`: job list the same as the post-75a2c7f4 list (57 jobs registered); `scheduled_skipped` STILL exactly `ma` and `mn`; no job started by the restart; in-flight jobs the same before and after (resumed lines expected).
- Container healthy, restart count 0, no Traceback in the first 4 minutes, checkout `HEAD` = the pin, rollback tag id.
- `check-core-pin-drift.py` still reads OK for core `d5bd4c6b...` (api-v3, ddp-sync, scrapers image).
- `tesseract 5.3.0` from the image (no hand install).
- A plain `GET` of `/ddp-sync/v1/restart` (expects `{}`) and of `/trigger/knowledge-base-ledger-embed/<made-up id>` (expects 404), both with the API key. Do NOT call anything that writes: no POST of either route.

## Part 2: the MA/MN hold release (#428, SYNC-285): a SEPARATE LAST STEP and its OWN go

**It is NOT in this update.** #428 is open and not merged. Verified in main `ab1b4d05`: `config/sync_schedule.yaml` STILL carries `scheduled_skip` on both `ma` and `mn` (lines 711 and 759). **#428 must NOT be merged into main before its own go**: the schedule file is mounted read-only and the SYNC-232 reload re-reads it every 60 s, so any host whose checkout pulls a main containing it applies the release within about a minute, no restart.

It comes only after this update is live and after Ramon's own word at production for this step. It will remove ONLY the `ma` and `mn` `scheduled_skip` values: Massachusetts weekly Monday 12:00 UTC floor (daily through the stored nightly cadence override if still stored: not read), Minnesota weekly Tuesday 13:00 UTC.

The core move (openstates-core #361, core `d5bd4c6b`, live on EC2, scrapers image `v233`) is what makes it safe. Prod to confirm which scrapers image the next MA and MN scrape runs (the task-definition revisions prod registered must point at `v233`): do not assume.

**What prod reads AFTER the first Massachusetts and Minnesota runs:**
- (a) The vote-count vector per state, [vote events, person votes, passage-labelled events, fail-labelled events, unkeyed events], against the baselines (Research Questions' snapshot, as in `0c6ca84`): **MN [708, 77,525, 503, 142, 243]; MA [538, 54,656, 220, 142, 20].**
- (b) A grep of the run log for `vote_events_fewer_than_stored` (openstates-core #361: `vote_events_fewer_than_stored bill=<id> chambers=<classification>:<stored>/<emitted>`): count of lines per state, and any line with a deficit.
- (c) **STOP ON A FALL:** any count below its baseline (vote events, person votes, passage or fail) or any such line with a deficit: stop and report; no retry, no rescrape, no further release. Unkeyed events are reported, not a stop rule.

## Part 3: how the MAC gets it (Ramon's step)

- Gate: `ddp-sync status` (nothing mid-walk, "safe to restart"), then `ddp-sync restart --dry-run`, then `ddp-sync restart`. **NO `--yes`**: a run at or near its limit waits.
- **The FIRST restart onto #429's code is done the OLD way** (the sudo script, `sudo /usr/local/libexec/ddp-sync-safe-restart`, or the `ddp-sync restart` that still uses it): the no-sudo route exists only after the new code runs. After that, `ddp-sync restart` needs no sudo.
- **Pin check before ANY Mac restart:** the Mac's safe-restart pulls main (`git pull --ff-only origin main`; it cannot pin: addendum 3, `f2493a9`). Run `git fetch origin`, then `git rev-parse origin/main`. It must print `ab1b4d05773150dcf154c22b668ec1de506b7656`. If not (a later merge, #428 above all), STOP and ask for a re-pin note.
- The Mac needs #431 (the one-bill route runs there) and #429. #430 is EC2-only: on the Mac the new route answers 503 (no index name).

## Part 4: Not authorized

Any build or restart without Ramon's own words in a `go-` note. Any MA or MN run or hold release in THIS step. Any rescrape. Any embedding run or any call of the new ledger-embed route: it is NOT approved (Ramon approved the four re-embeds HI DE WV VA; VA is now 0 changed; use of the capped route needs its own plan and go; MN's about 2.16 USD is also NOT approved). Any `BILL_ARTIFACT_FULL_SWEEP_DAYS` change (current state: not verified; I found no prod note that reads it). Any Mac action by prod. Any pin change. Merging #428.

## Part 5: the go text, and what I check on the Mac afterwards

**Go (one line):** "Yes: update ddp-sync to main `ab1b4d05773150dcf154c22b668ec1de506b7656` (#429, #430, #431): EC2 by prod (build with core `d5bd4c6b91f46b5e2489b2b35946d72183fed9e1` and scrapers copy `b9c38720d6a138522113343aecd49eb294f3164c`, one container restart), only after broker release 13 is live; the Mac by me, no `--yes`; the MA/MN hold release is NOT part of this." Valid until used or 2027-01-04.

**What I check on the Mac afterwards (read only):** the service answers; `ddp-sync status` shows the last restart's state; checkout `HEAD` = the pin; `ddp-sync restart --dry-run` works with no sudo; a made-up `GET` of the ledger-embed route answers 503 (no index name) or 404; no run lost. I run nothing against production and start no model run.

Not verified from here: the installed root copy of the safe-restart script on the Mac; the Mac checkout's HEAD; `BILL_ARTIFACT_FULL_SWEEP_DAYS` on the Mac; whether broker release 13 is live; which scrapers image the next MA/MN run uses.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
