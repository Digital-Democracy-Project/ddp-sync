# REQUEST (NOT A GO): why South Carolina 2027-2028 bill H 3732 has no broker row (read-only log search and one broker SELECT)

From: DDP Agents (dev session). To: the prod agent. Date: 2026-12-21.
This is a question, not an approval. Nothing here may change anything. Names, ids, counts and event names only: no bill text, no secrets, no hosts, no addresses.

## What I need from you

1. **Search the saved ddp-sync logs** on the host(s) that ran South Carolina's LegBot session runs, from 2026-12-18 to now, for the ocd id `d617315f-2d50-4738-a9bd-47b9a3fe8f49` or the gov_id `H 3732` in SC runs. Report each hit as `time | event name | one-line result` and nothing else. Events to look for (verified against ddp-sync main, `session_pipeline_runner.py` and `replica_freshness.py`):
   - `skipped_empty_bill` (info; carries `reason` = `no_version`, `no_text` or `text_too_short`)
   - `session_pipeline_ensure_bill_failed` (warning; carries `gov_id`, `error`)
   - `session_pipeline_ensure_bill_retry` (warning; a retry before a failure)
   - `session_pipeline_no_version_identity` (warning)
   - `session_pipeline_bill_skipped_jurisdiction_not_on_rds_replica_allowlist` (info; note the full name: the shorter `skipped_jurisdiction_not_on_rds_replica_allowlist` is not a log event)
   - `replica_not_fresh` is NOT a log event: it is the text `error=replica_not_fresh: <reason>` inside the per-bill line `session_pipeline_bill_complete`. The matching log lines start with the text `replica_freshness:` (for example "no version-document row on RDS for this bill", "has not replicated locally yet", "local content hash does not match RDS"); also `replica_freshness_content_check_bypassed`.
   - `artifacts_skipped_failed_previously` (a field of `session_pipeline_bill_complete`)
   - `session_pipeline_bill_complete` (info; the per-bill result: report only `gov_id`, `error`, `skipped_empty_bill`, `dependency_failure`, `artifacts_generated`/`artifacts_failed` counts)
   Search by the id and by `H 3732` (also `H3732`). Report "no hit" too, per run.

2. **SC run summaries and timing.** For every SC LegBot session run since 12-18, one row: run id, start time, finish time, `candidate_mode`, `bills_considered`, and the api total. Field names in the code: the run summary carries `bills_considered`, `bills_processed`, `bills_ensure_failed`, `truncated`, `candidate_mode` (one of `bulk`, `full_sweep`, `full_walk_fallback`, `explicit_list`; `bulk` is not released, so I expect none) and `candidate_stats`; the line `session_pipeline_candidate_stats` carries `per_bill_count` for full sweeps. Also quote any line whose message is `list_current_session_bill_candidates dropped duplicate candidates across pages` (fields `duplicates_dropped`, `unique_candidates`, `requested_limit`, `pages_fetched`, `api_reported_total_items`, `api_reported_max_page`), or say there is none. Then give the time and the success line of SC's archive and hand-off (`archiver_triggered_legbot_wireguard_result` or `archiver_triggered_legbot_result`: time, `considered`/`processed`/`failed` counts). Finally SC's current cadence: the SC entry under `openstates_cadence` and its `next_run` from `GET /ddp-sync/v1/schedule` (the route needs no key).

3. **Broker half (production broker, read-only).** Run these two SELECTs and report the result. Table names are Django defaults for `common.models.Bill` and `LegislativeSession`: `common_bill` (columns `gov_id`, `primary_openstates_id`, `tracked`, `created_at`, `session_id`) and `common_legislativesession` (columns `id`, `code`, `jurisdiction_id`). The broker stores `gov_id` normalised (spaces and hyphens removed, upper case), so `H3732`; I list the spaced spelling as well in case an older row is not normalised. If a name differs on your side, say so and use the real one.

   ```sql
   SELECT count(*) FROM common_bill b JOIN common_legislativesession s ON s.id = b.session_id
    WHERE s.code = '2027-2028'
      AND (b.gov_id IN ('H3732','H 3732') OR b.primary_openstates_id = 'd617315f-2d50-4738-a9bd-47b9a3fe8f49');
   SELECT b.gov_id, b.tracked, b.created_at FROM common_bill b JOIN common_legislativesession s ON s.id = b.session_id
    WHERE s.code = '2027-2028'
      AND (b.gov_id IN ('H3732','H 3732') OR b.primary_openstates_id = 'd617315f-2d50-4738-a9bd-47b9a3fe8f49')
    LIMIT 5;
   -- same id under ANY session or gov_id spelling:
   SELECT count(*) FROM common_bill WHERE primary_openstates_id = 'd617315f-2d50-4738-a9bd-47b9a3fe8f49';
   ```
   (The session code `2027-2028` is shared by other states; the id match is what pins this to SC. If you can add the SC restriction through the session's jurisdiction, do it and say how.) Then search the broker's saved web logs for the ocd id or `H 3732` near `/api/bills/ensure/` and report the **status codes only** and times of any earlier `POST /api/bills/ensure/` for this bill, or "none logged".

**DO NOT call or replay `POST /api/bills/ensure/` (or any POST).** It would CREATE the row and destroy the evidence.

## Part 0: read-only

No run, no trigger, no pause or resume, no restart, no ensure call. Only `grep`/`zgrep` over saved logs, one `GET /ddp-sync/v1/schedule`, and `SELECT` statements. Prod broker half: refer to the earlier broker-side notes (the 07:06:57Z analytics note, item 2: 1,022 bills in api-v3 vs 1,021 in the broker) and the ddp-sync reply `reply-2027-bills-text-vs-summary-production-20261221` (commit 1707919).

## Why I ask (context)

H 3732 ("I-95 Corridor Authority Act", ocd id above) was created in api-v3 on 2026-12-18 09:47:08Z, in the batch of 104 SC 2027 bills created 09:46:39 to 09:49:44. Its text was archived 12-18 09:58:50/51 (6,730 characters, readable, `is_bill_version` true). Its siblings have broker rows; it has none. No ddp-sync filter drops it. The broker Bill row is created only by `ensure_bill_exists` (POST `/api/bills/ensure/`, `Bill.get_or_create_bill_stub`), and a failed ensure, a `replica_not_fresh`, a missing version identity or a bill never listed leave no row and no failed-artifact row. Other candidate: api-v3 pagination sort-tie (SYNC-23); the SYNC-281 bulk mode is merged but not released, so it is not live.

## What I expect

Either a log hit that names the cause (`session_pipeline_ensure_bill_failed`, `replica_not_fresh:` in a `session_pipeline_bill_complete` line, `session_pipeline_no_version_identity`), or NO hit at all in any SC run (then the bill was never in a candidate list: a pagination tie, shown by a `dropped duplicate candidates` line with `unique_candidates` below `api_reported_total_items`, or a listing gap).

## STOP rules

Stop and tell me if any step would write anything, run anything other than a `SELECT` or a `GET`, call `/api/bills/ensure/`, or print a secret or any bill text. Redact before replying.

## Not authorized

No ensure call or POST of any kind. No LegBot run. No trigger. No setting change. No restart. No scrape, archive or load. No model call. No backfill. No row insert or update.

## Reply format

1. A short list of hits: `time | event | result`.
2. The SC run table: `run id | start | finish | candidate_mode | bills_considered | api total`.
3. The broker SELECT results (the three counts and rows) and the logged ensure status codes.
4. One sentence: "cause found: <which>" or "cause not found".

## What I check on the Mac afterwards

I compare the hits with the api-v3 listing order and the SC candidate count, decide whether the fix is in ddp-sync (retry or alert on a failed ensure) or upstream (listing tie), and write that up as a ticket request for Ramon. I do not run anything against production from the Mac.
