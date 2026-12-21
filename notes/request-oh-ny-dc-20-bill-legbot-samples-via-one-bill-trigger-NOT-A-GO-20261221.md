# REQUEST (NOT A GO): 20-bill LegBot samples for OH, NY and DC through the one-bill trigger in production; what a production run does

From the dev/onboarding session (AGENTS/OPEN, 2026-12-21). **NOT A GO.** The prod agent acts only on Ramon's own words at prod, through a `go-` note from the PM that names the scope. Nothing here is to be run on this note.

## What prod will see and must NOT work around (read first)
`POST /trigger/legbot-analyze-bill-full` goes through `_process_bill_inner`, which checks `jurisdiction in _legbot_allowed_codes` FIRST, **even for a dry run** (`session_pipeline_runner.py`, SYNC-142/186). That list is the manifest `enrollment.legbot_replica` at the answering ddp-sync's `OPENSTATES_ROOT`. The Mac manifest has **`legbot_replica: false` for OH, NY and DC** (status `live`; read 12-21). The `X-DDP-Environment` header only picks the broker; it does not bypass the gate. So on the LegBot host **every OH/NY/DC bill is expected to return `error: jurisdiction_not_on_rds_replica_allowlist: <ST>` with nothing generated**. The waiver ("LegBot off on purpose, no LegBot on 2026 bills") is implemented by exactly this flag. (Proven by reading the code and the manifest; not tried.)
* **Prod does NOT flip `legbot_replica`.** That is a manifest change and Ramon's decision; flipping it would also let session walks and archive hand-offs run LegBot for the whole state, the opposite of the waiver.
* **If the dry run of a state's first bill returns the allowlist error, prod STOPS, reports the exact line, and runs nothing else for that state.**
* Options for Ramon/the PM (not decided here): (a) the samples cannot run on production without lifting the waiver for that state; one-bill calls on a waived state are refused by design. (b) A DEV second ddp-sync (own port, throwaway Redis, a manifest copy with only that state true, scheduler off, secrets loader stubbed, dev broker) as in the older 30-bill kit: a dev-side run; it needs the key-file problem solved or a prod-agent-run dev instance; out of scope of this request. (c) Lifting `legbot_replica` for ONE state is a production manifest change with its own go; consequences: scheduled session walks and archive hand-offs start LegBot for every bill of that state.

## What I need from you (only after a `go-` note from the PM naming the scope; one state at a time, OH then NY then DC)
1. Check `cams status` and `ddp-sync status`: no other LegBot session run (a TX or US walk in flight = wait). One MLX user at a time. Never two states in parallel.
2. Per state, first call = the first bill of its table with `dry_run: true`. A dry run proves little (it once passed with a wrong id); the real judgement is the real run. If it answers the allowlist error: STOP (above).
3. Then ONE real bill, report its read-back, then the other 19, one call per bill, in table order.
4. Per bill report: run id, status, generated types, declined types, failed types, `duration_seconds`, and the broker row's gov_id and session.
5. Per state report a table of the 20 and the totals. Post nothing to Jira; I post each verdict on the state's go-live ticket after your read-back.

**Method (copied from your 12-21 report `report-one-bill-legbot-calls-done-bare-id-20261221.md`, 9eda717):** the Mac ddp-sync's `POST /ddp-sync/v1/trigger/legbot-analyze-bill-full`, header `X-DDP-Environment: prod`, no automated-trigger header, `background: true`, all paid flags false, bare uuid, then `GET` the same path with the run id. Body per bill:
```
{"bill_openstates_id":"<bare uuid>","jurisdiction":"OH|NY|DC","session_code":"136|2025-2026|26",
 "gov_id":"<exactly as stored, with its space>","bill_source":"<the bill's stored text address from api-v3>",
 "artifact_types":null,"include_org_research":false,"include_concept_statements":false,
 "include_policy_statement":false,"retry_failed":false,"dry_run":true|false,"background":true,"run_id":"<your id>"}
```
**PASS per bill:** status `completed`; `artifacts_failed` EMPTY (declines = LegBot's own "insufficient information": fine, count them); `duration_seconds` more than a few seconds; no `skipped_empty_bill`; no `error` set (SYNC-288/#431, live in `ab1b4d05`: `error` and `artifacts_unresolved` now appear for an unresolved bill; the broker's reader for NOT_MADE, BROKER #1220, is live with broker release 13, per the PM).
**STOP at the first:** HTTP 5xx, connection error, 409 or 503; a sub-second all-failed result; any `error` field set. **A bill with no broker row: SKIP it, run nothing for it, create nothing, list which** (DC is known to lack some).

## What a production run does that a dev run did not (proven = read in code; inferred = not tried)
1. **Writes to the PRODUCTION broker.** All three states' sampled sessions run 2025-2026 (OH 136, NY 2025-2026, DC 26). Ramon's rule is "no LegBot on 2026 bills in production; samples OK". By each bill's own actions (replica): last action in 2026 for OH 9 of 20, NY 18 of 20, DC 11 of 20; first action in 2026 for OH 5, NY 4, DC 9. So most of these are 2026-active bills. The rule says samples are OK; whether a 20-bill sample per waived state is what he means is for him to say in the `go-`.
2. **Visible at once? Yes, if production has the review gate off (proven in code; the setting is not proven from here).** A row is public only when `status=complete` AND `review_status=approved` (`ddp-broker-py` `common/models/BillArtifact.py:28-31`, `public_eligible`, which every public read goes through, e.g. `ddpbroker/views/bill_artifacts_api.py:69`). A new write's starting review status is `approved` when `BILL_ARTIFACT_REQUIRE_REVIEW` is false and `pending_review` when true (`common/serializers.py:472-482`; code default is true, `ddpbroker/settings/base.py:213`). Production's value: `docs/staff-decisions-silent-overwrite-inventory.md:13` and `:88` say production runs `false` ("every LegBot write is approved on arrival"); `docs/runbook-prod-broker.md:1767` says the plans say it was turned off 2026-10-03 and tells you to read it with `printenv`. I did not read the host. **Please state the real value in the read-back.** If false: each complete artifact is LIVE on the public bill page on write (declines and failures are not shown), including a bill with 2026 activity.
3. **Cost: 0 USD expected (proven for the three paid flags; the model choice by code reading).** Org research, concept statements and policy statement are off in the body. LegBot's CHUNK_DECISION sends a bill to the local MLX model when it fits `LEGBOT_MLX_CONTEXT_TOKENS` minus the margin and to Claude otherwise (`ddp-agents src/legbot/handlers.py:456` threshold, `:469` backend "claude"); a changelog diff over 9,500 estimated tokens also goes to Claude. The 20-bill lists below exclude every bill with a version over 600,000 characters (about 170k tokens) and every stored change over 34,000 characters, so no sampled call should reach Claude. Report any non-local model row you see.
4. **How to remove them if the verdict is bad (REMOVAL NEEDS RAMON'S OWN WORDS; prod must not delete or unpublish, and I propose no one-off data change).** Mechanisms that exist: the broker admin's BillArtifact "Mark rejected" action (`common/admin.py:530`, sets `review_status=rejected`, stops it being public; reversible by "Mark approved"); the stock admin delete, superuser only (`common/admin.py:126`). A regeneration of a rejected row waits for review (`serializers.py:458-470`, BROKER-272) rather than overwriting the rejection. None of this is for prod to do on this note.

## What the verdict is read against
The stored text change of every bill (`diff_from_previous_version` on the replica): no invented section, no unreadable text, no text-noise finding (change bars, case-only changes, running headers). I post each state's verdict on its go-live ticket (OH OPEN-992, NY OPEN-1083, DC OPEN-1070) after your read-back.

## Not authorized
Any state other than OH, NY, DC in that order; any bill outside the 20 listed per state; repeating a bill without reporting it; any paid flag on; any `retry_failed`; any delete or unpublish; any change of the review setting; any change of `legbot_replica` or the manifest; any restart or pause.

## The 20 bills per state
Lists chosen read-only from the Mac replica. Rule: the state's active session; every version a real bill version with 25 or more characters and no error; excluded: any version over 600,000 characters and any stored change over 34,000 characters. Mix: longest, biggest and smallest change, 2 resolutions, one bill per version stage, single, two-version and multi-version bills. `bare uuid` is the part after `ocd-bill/`.


### Ohio (OH), session `136`: first call (dry run) and first real bill: `SR 2`; run the other 19 in table order

| # | gov_id | bare uuid | session | versions | stages | longest (chars) | last action | reason |
|---|---|---|---|---|---|---|---|---|
| 1 | SB 134 | 86caa13b-78b7-4d6a-a766-1bd8b666f758 | 136 | 1 | introduced | 531,215 | 2025-03-19 | longest |
| 2 | SB 120 | 2f96dc7d-13f5-4498-a689-39e63171cbde | 136 | 6 | introduced+other+passed+reported | 44,908 | 2026-12-16 | biggest-change |
| 3 | SR 222 | 78612e1f-cee4-48bb-b892-08df8e0bc29c | 136 | 2 | adopted+introduced | 484 | 2025-11-12 | smallest-change |
| 4 | SR 35 | 63e29860-a7cc-417d-8b45-92dc33176c12 | 136 | 2 | adopted+introduced | 2,299 | 2025-02-11 | resolution |
| 5 | SR 48 | c700808d-f896-4cca-8a07-e40f71f00013 | 136 | 2 | adopted+introduced | 2,362 | 2025-03-11 | resolution |
| 6 | HB 268 | 9ca02460-d41b-4747-9769-f7932ed574b1 | 136 | 6 | enrolled+introduced+passed+reported | 25,493 | 2026-09-23 | stage:enrolled |
| 7 | HR 153 | f7de19fc-7420-4719-ac2a-2b9ed8ae30ce | 136 | 2 | adopted+offered | 1,908 | 2025-06-18 | stage:offered |
| 8 | HB 201 | 3be9738e-2f2a-4df7-9e6c-919ecab7f737 | 136 | 1 | introduced | 19,500 | 2025-04-02 | single-version |
| 9 | HB 458 | 1358ac68-ffa6-4ae7-9fbe-7e34aa9b28c8 | 136 | 1 | introduced | 36,698 | 2025-10-01 | single-version |
| 10 | SB 361 | e54e8422-abb5-4640-9d3d-59b3fdd1624e | 136 | 1 | introduced | 4,162 | 2026-02-11 | single-version |
| 11 | HB 246 | ec866f27-595b-46a3-9cf9-6a0b62d12a0d | 136 | 6 | enrolled+introduced+passed+reported | 21,189 | 2026-03-20 | multi-version |
| 12 | HB 244 | 6f99f89c-3342-45d5-a271-724e8db573d8 | 136 | 3 | introduced+passed+reported | 985 | 2025-06-18 | multi-version |
| 13 | SR 2 | 62db1088-4d6f-451d-8b36-97e36412a2f3 | 136 | 2 | adopted+introduced | 1,281 | 2025-01-06 | two-version |
| 14 | HB 366 | 29f2bad0-b01c-4676-81a8-40b454a3ac97 | 136 | 2 | introduced+reported | 15,783 | 2026-06-10 | two-version |
| 15 | SR 275 | 9a7d3226-0737-4612-bab3-715aa20dfb14 | 136 | 2 | adopted+introduced | 2,213 | 2026-02-11 | two-version |
| 16 | SR 75 | 58789208-872c-4193-95ba-401a2962120f | 136 | 2 | adopted+introduced | 2,353 | 2025-03-25 | filler |
| 17 | SB 438 | 2d23eb85-b3e7-4e23-9881-0af17568157d | 136 | 1 | introduced | 237,963 | 2026-05-20 | filler |
| 18 | HB 982 | 4f7b7a37-15c7-4563-8581-8854b107f534 | 136 | 1 | introduced | 3,086 | 2026-11-10 | filler |
| 19 | HR 284 | 4c240c67-2583-4fb5-a82e-d9f00106f689 | 136 | 2 | adopted+offered | 1,962 | 2025-11-18 | filler |
| 20 | HB 940 | 2f61076f-1c0c-4e7b-b66e-f9d7b233c96f | 136 | 1 | introduced | 8,517 | 2026-05-20 | filler |

### New York (NY), session `2025-2026`: first call (dry run) and first real bill: `S 7759`; run the other 19 in table order

| # | gov_id | bare uuid | session | versions | stages | longest (chars) | last action | reason |
|---|---|---|---|---|---|---|---|---|
| 1 | S 5431 | 8b485700-483e-4c82-a74a-736da723d853 | 2025-2026 | 1 | introduced | 321,540 | 2026-01-07 | longest |
| 2 | A 8549 | da24bf55-4dfb-479f-831e-5af5b2e6baab | 2025-2026 | 4 | amended+introduced | 18,249 | 2026-05-18 | biggest-change |
| 3 | S 7759 | 8dc0ba19-ddaf-427c-b617-cbae9ff52d2e | 2025-2026 | 2 | amended+introduced | 896 | 2026-12-19 | smallest-change |
| 4 | J 1791 | b57fa753-83a1-44e4-bb9f-3933cff19b40 | 2025-2026 | 1 | introduced | 2,644 | 2026-03-24 | resolution |
| 5 | E 1 | 99b9c3cf-bd52-42a9-8715-1f4ca2e1b311 | 2025-2026 | 1 | introduced | 388 | 2025-01-08 | resolution |
| 6 | S 4167 | 5442f73e-e575-4067-98ec-f7401a3777cb | 2025-2026 | 1 | introduced | 1,682 | 2026-01-07 | single-version |
| 7 | A 4867 | de678c4e-291a-4c8e-a5f4-fe40a1f4e948 | 2025-2026 | 1 | introduced | 4,515 | 2026-01-07 | single-version |
| 8 | A 10606 | b83ffa3e-4482-4539-a5a5-7b07ca47063c | 2025-2026 | 1 | introduced | 8,711 | 2026-03-13 | single-version |
| 9 | A 8291 | c96c1997-a761-4e8e-8502-53006ee7f69f | 2025-2026 | 3 | amended+introduced | 1,799 | 2026-01-07 | multi-version |
| 10 | S 6600 | 26d20df8-d7c0-4dbe-972a-d83d776d6b15 | 2025-2026 | 3 | amended+introduced | 2,887 | 2026-03-17 | multi-version |
| 11 | A 6599 | 49be33f0-e15b-4347-aba7-39a0383d3ad9 | 2025-2026 | 3 | amended+introduced | 2,114 | 2026-02-25 | multi-version |
| 12 | S 7304 | a54213b6-4033-4ea4-afef-cf9ec63bfa0a | 2025-2026 | 2 | amended+introduced | 5,693 | 2026-01-07 | two-version |
| 13 | A 8064 | 2c5c0883-e700-44a8-9781-374f25f6ee76 | 2025-2026 | 2 | amended+introduced | 4,992 | 2026-01-07 | two-version |
| 14 | A 1193 | 9f7d1496-6263-4d1d-ba54-d86c9448015d | 2025-2026 | 2 | amended+introduced | 6,868 | 2026-02-25 | two-version |
| 15 | J 298 | 7bf06e35-d521-47f4-98d7-2e2a62707325 | 2025-2026 | 1 | introduced | 2,758 | 2025-02-04 | filler |
| 16 | A 10217 | cbe065df-9370-4749-99f8-6869f62c8283 | 2025-2026 | 1 | introduced | 928 | 2026-02-12 | filler |
| 17 | A 6305 | bdbe018a-87dc-4e7a-bde3-decd443f5477 | 2025-2026 | 1 | introduced | 11,645 | 2026-01-07 | filler |
| 18 | A 6933 | 251db622-cbca-4ad5-96f6-c01d9326a21e | 2025-2026 | 1 | introduced | 3,744 | 2026-01-07 | filler |
| 19 | A 1334 | d2085303-c869-46be-b95c-92f92c1fefb9 | 2025-2026 | 1 | introduced | 1,070 | 2026-01-07 | filler |
| 20 | K 1225 | e46f35ba-88de-4d6c-85b8-95a3ade422d0 | 2025-2026 | 1 | introduced | 4,496 | 2026-04-28 | filler |

### District of Columbia (DC), session `26`: first call (dry run) and first real bill: `PR 26-0781`; run the other 19 in table order

| # | gov_id | bare uuid | session | versions | stages | longest (chars) | last action | reason |
|---|---|---|---|---|---|---|---|---|
| 1 | B 26-0834 | ff0450a2-e887-4bd4-a8b7-228cae1b2d18 | 26 | 1 | introduced | 569,037 | 2026-12-15 | longest |
| 2 | B 26-0504 | 140229cc-7fcb-444b-9946-4d0fcf7d2941 | 26 | 3 | enrolled+introduced+signed | 31,692 | 2026-01-02 | biggest-change |
| 3 | B 26-0673 | 736496d7-eec5-4fe5-88dc-7646a374e511 | 26 | 4 | engrossed+enrolled+introduced+signed | 4,414 | 2026-08-28 | smallest-change |
| 4 | PR 26-0101 | 2cef4c80-821e-47ef-998b-bc0ecb7759c9 | 26 | 2 | enrolled+introduced | 2,048 | 2025-03-14 | resolution |
| 5 | PR 26-0583 | cfdd9124-093c-48de-8df2-bbfcdf04bbab | 26 | 2 | enrolled+introduced | 2,716 | 2026-04-17 | resolution |
| 6 | B 26-0776 | aac3653a-f653-4ff1-b2da-d80276768d10 | 26 | 1 | introduced | 16,856 | 2026-09-22 | single-version |
| 7 | B 26-0807 | 0beffccd-8731-4f7e-87ca-4b07c1fa445b | 26 | 1 | introduced | 1,542 | 2026-11-19 | single-version |
| 8 | B 26-0117 | bf36d5c8-2e50-4cf2-b067-8cb01509b077 | 26 | 1 | introduced | 1,719 | 2025-02-19 | single-version |
| 9 | B 26-0459 | fad4307f-40c9-44df-b26b-fe1024bfe8f3 | 26 | 3 | enrolled+introduced+signed | 15,291 | 2025-11-14 | multi-version |
| 10 | B 26-0786 | 1cf3f930-bd01-45c5-8af8-8efb66ddce79 | 26 | 4 | engrossed+enrolled+introduced+signed | 4,139 | 2026-11-20 | multi-version |
| 11 | B 26-0150 | e511c825-cf48-45b7-bc92-17fbc50718e2 | 26 | 4 | engrossed+enrolled+introduced+signed | 9,054 | 2025-06-27 | multi-version |
| 12 | B 26-0325 | c5b63a66-bf33-45c9-ba38-1101aa33ea2e | 26 | 2 | engrossed+introduced | 2,637 | 2026-12-15 | two-version |
| 13 | PR 26-0357 | 81d30fb5-cd22-42cf-a2a7-732bbb62dfe0 | 26 | 2 | enrolled+introduced | 4,681 | 2025-10-31 | filler |
| 14 | PR 26-0390 | d4e6a395-7712-4310-a7f4-ade902728194 | 26 | 2 | enrolled+introduced | 6,917 | 2025-12-26 | filler |
| 15 | PR 26-0600 | 051847d7-7469-48e5-a3c4-cb891cfec270 | 26 | 1 | introduced | 7,819 | 2026-05-20 | filler |
| 16 | PR 26-0212 | d0e0e4c3-d336-40b9-8e4c-6920bc9e5fe0 | 26 | 2 | enrolled+introduced | 2,285 | 2025-06-13 | filler |
| 17 | CER 26-0037 | 4c82e606-7fc8-4b50-86d3-b5f993a75548 | 26 | 2 | enrolled+introduced | 3,749 | 2025-05-23 | filler |
| 18 | PR 26-0781 | 0a5d2d92-c8ea-4b34-90c0-715971cb31b7 | 26 | 2 | enrolled+introduced | 2,150 | 2026-07-24 | filler |
| 19 | CER 26-0018 | 1e0ea82c-ccdf-4402-bfa1-b1aa3a3f5e4c | 26 | 2 | enrolled+introduced | 3,875 | 2025-03-28 | filler |
| 20 | PR 26-0818 | be7c9e41-6a58-44d9-aec0-f47d693bca72 | 26 | 2 | enrolled+introduced | 2,222 | 2026-10-23 | filler |
