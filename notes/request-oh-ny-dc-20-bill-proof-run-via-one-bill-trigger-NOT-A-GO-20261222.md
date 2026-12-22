# REQUEST (NOT A GO): REPLACEMENT 20-bill proof run for OH, NY and DC through the one-bill trigger, now that `legbot_replica` is true; the Mac manifest checkout must be pulled first. Plus an update of the watch-and-stop sheet

From the dev/onboarding session (AGENTS/OPEN, 2026-12-22). **NOT A GO.** Nothing changes on production from this note. The prod agent acts only on Ramon's own words at prod, through a `go-` note from the PM that names the scope. This note **replaces** `request-oh-ny-dc-20-bill-legbot-samples-via-one-bill-trigger-NOT-A-GO-20261221.md` (1953be1); the three tables are copied from it unchanged.

## What I need from you (only after a `go-` note from the PM naming the scope)
1. Do the prerequisite check of section 1 first, per state. If it answers the allowlist error: STOP and report.
2. Check `cams status` and `ddp-sync status` (section 4): one MLX user at a time; never two states in parallel.
3. Per state, in order OH then NY then DC: one `dry_run: true` call on the state's first bill, then ONE real bill and its read-back, then the other 19, one call per bill, in table order (section 2).
4. Per bill report: run id, status, generated types, declined types, failed types, `artifacts_skipped_present` if any, `duration_seconds`, the broker row's gov_id and session. Per state: a table of the 20 and the totals. Post nothing to Jira.
5. Change nothing else: no manifest change, no checkout pull, no restart (section 8).

## 0. What changed since 1953be1, and why this replaces it
1953be1 said every OH/NY/DC bill would be refused (`legbot_replica: false`). Since then (as reported by the PM and prod, not re-checked by me):
* Prod rolled the manifest out on ITS host on 12-22 at 00:00:05Z, on Ramon's own words (`c6128d33`; ddp-open-states `da5d3b2f`, relay `fe0413b7`): manifest revision `77a43fd5` -> `2ab7622e` at 23:59:32Z; `legbot_replica` is now TRUE for OH, NY and DC (all 52 states read true); nothing restarted; prod started no run.
* `BILL_ARTIFACT_REQUIRE_REVIEW` is FALSE at prod (broker `.env` and the running web container; unset on ddp-sync): LegBot output goes LIVE as written.
* The first hand-off for each state comes after its next nightly archive. First walks are whole-session: OH 2,738 bills, NY 25,560, DC 2,080.
* SYNC-288 is live (a prefixed id is stripped; an unresolved bill now carries `error` and `artifacts_unresolved`), and the broker reader (BROKER #1220, release 13) is live, per the PM.

## 1. PREREQUISITE: the MAC's ddp-open-states checkout has not been pulled (my own finding, read-only, 12-22)
**Prod's rollout updated the EC2 host's checkout (its report shows `--host ec2 --ddp-sync-root /opt/ddp-sync`). The Mac ddp-sync reads its allowlist from a different checkout, which I found still on the old manifest:**
* The Mac ddp-sync reads the allowlist from `default_root()` = `OPENSTATES_ROOT`, or else the Mac's own ddp-open-states checkout (`src/ddp_sync/services/jurisdiction_enrollment.py:218-222`). `_legbot_allowed_codes` (`session_pipeline_runner.py:105-114`) calls `enrolled('legbot_replica', None, default_root())` at call time.
* The Mac ddp-sync's `.env` has no `OPENSTATES_ROOT` line and the plist and start script set none.
* The Mac's ddp-open-states checkout is at `306476b7` (a merge of 12-18 20:02 EST, branch main) and its manifest still has `legbot_replica: false` for OH, NY and DC (49 of 52 true).
* **So until THAT checkout is pulled to a commit holding `2ab7622e`, the Mac's one-bill route and the Mac's session walks STILL answer `jurisdiction_not_on_rds_replica_allowlist: <ST>` for these three states.** The EC2 archive hook's own gate (`openstates_archive.py:917`) reads EC2's manifest, so the nightly hand-off would be RELAYED to the Mac and then refused there.
* The Mac checkout is a production checkout: **pulling it is a production step that needs Ramon's own words** (check `ps aux | grep run-scrape` first, per the onboard-state rules). It is NOT the prod agent's to do from this note and NOT this session's. This note asks prod only to READ the Mac's manifest state through the one-bill dry run.

**The check:** the FIRST call of each state is a `dry_run: true` one-bill call. If it returns `jurisdiction_not_on_rds_replica_allowlist: <ST>`, the Mac has not pulled the manifest: prod STOPS, reports the exact line, and runs nothing else for any state. Prod does not pull, flip or edit anything to get past it.

## 2. The proof run (copied from 1953be1, adapted)
**Method (from prod's 12-21 report, 9eda717):** the Mac ddp-sync's `POST /ddp-sync/v1/trigger/legbot-analyze-bill-full`, header `X-DDP-Environment: prod`, no automated-trigger header, `background: true`, all paid flags false, bare uuid, then `GET` the same path with the run id. One state at a time, OH then NY then DC. Body per bill:
```
{"bill_openstates_id":"<bare uuid>","jurisdiction":"OH|NY|DC","session_code":"136|2025-2026|26",
 "gov_id":"<exactly as stored, with its space>","bill_source":"<the bill's stored text address from api-v3>",
 "artifact_types":null,"include_org_research":false,"include_concept_statements":false,
 "include_policy_statement":false,"retry_failed":false,"dry_run":true|false,"background":true,"run_id":"<your id>"}
```
First call = the first bill of the state's table with `dry_run: true` (a dry run proves little; it once passed with a wrong id; its use here is the section 1 check). Then ONE real bill (first real bills: OH `SR 2`, NY `S 7759`, DC `PR 26-0781`), its read-back, then the other 19 in table order.

**PASS per bill:** status `completed`; `artifacts_failed` EMPTY (declines = LegBot's own "insufficient information": fine, count them); `artifacts_unresolved` absent or empty; no `error` set; `duration_seconds` more than a few seconds; no `skipped_empty_bill`.
**STOP at the first:** HTTP 5xx, connection error, 409 or 503; a sub-second all-failed result; any `error` field set. **A bill with no broker row: SKIP it, run nothing for it, create nothing, list which** (DC is known to lack some).

## 3. Visibility (proven by prod's read-back)
`BILL_ARTIFACT_REQUIRE_REVIEW` is FALSE at prod, so **every artifact these calls write is LIVE on the public bill page as written** (declines and failures are not shown), 2026-dated bills included (most of the 60 have 2026 activity). Ramon's own flip ("just turn them all on", "dude, just do what i'm asking please") covers it. A new row starts `approved`; it is public when `status=complete` and `review_status=approved` (`common/models/BillArtifact.py:28-31`).

## 4. Timing and load
* The nightly hand-offs will walk the three states whole-session (OH 2,738, NY 25,560, DC 2,080) once the Mac allows them. The proof run should go BEFORE the first nightly hand-off if the Mac checkout is pulled by then; otherwise it overlaps the walks.
* If a walk already generated a sampled bill, the call returns `artifacts_skipped_present` for those types. That is fine but it is NOT a proof of this call: read the stored text and the earlier walk's row instead, and say so in the report.
* One MLX user at a time: read `cams status` and `ddp-sync status` first. A walk in flight for another state is acceptable: the one-bill route jumps the line (latency 36-108 s) so it can run during a walk. Two of these one-bill runs never at once.

## 5. Cost
Expected 0 USD for the sampled bills (org research, concept statements and policy statement are off). Per the capacity note, whole bills over about 914,918 characters and changelogs over 34,200 characters go to paid Claude; the lists below exclude them by the size rule (no version over 600,000 characters, no stored change over 34,000), unchanged. Report any non-local model row you see.

## 6. Removal (if the verdict is bad)
Needs Ramon's own words. Prod must not delete or unpublish. Mechanisms: the broker admin BillArtifact "Mark rejected" (`common/admin.py:530`, reversible with "Mark approved"), or the stock admin delete, superuser only (`common/admin.py:126`). A regeneration of a rejected row waits for review (BROKER-272).

## 7. WATCH-AND-STOP SHEET UPDATE (f95b5db)
1. `BILL_ARTIFACT_REQUIRE_REVIEW=false` at prod: LegBot output is live as written (the sheet's cost and stop rules stand; a bad walk is already public, so pause early).
2. The Mac manifest checkout prerequisite (section 1): until pulled, the walks cannot start on the Mac, and the relayed hand-offs are refused there.
3. The Mac ddp-sync is on main `ab1b4d05` and `logs/ddp-sync-app.log` is now written (the Mac restart onto it happened 12-21 about 20:48Z, per the PM): read the run lines (`session_pipeline_run_end`, `session_pipeline_bill_complete`) in `logs/ddp-sync-app.log`, not `logs/ddp-sync.log`.
4. The capacity numbers are unchanged (about 226 h of exclusive Mac model time for all three; paid Claude about $165 likely, $545 worst; worst-case per state DC $62, OH $134, NY $348).
5. `ddp-sync restart` now runs as agentsmith without sudo (route `/ddp-sync/v1/restart`; `--yes` accepted per Ramon), but NEVER restart mid-walk.

## 8. Not authorized
Any state other than OH, NY, DC in that order; any bill outside the 20 listed per state; repeating a bill without reporting it; any paid flag on; any `retry_failed`; any delete or unpublish; any change of the review setting; any manifest change or checkout pull (the Mac's included); any restart or pause.

## 9. The go text, and what I check afterwards
The exact line Ramon would give at prod: "Run the 20-bill proof run for OH, NY and DC through the one-bill trigger, one state at a time, using the lists in `request-oh-ny-dc-20-bill-proof-run-via-one-bill-trigger-NOT-A-GO-20261222.md`; stop if the Mac refuses with the allowlist error."
Afterwards: I post each verdict on the state's go-live ticket (OH OPEN-992, NY OPEN-1083, DC OPEN-1070) after prod's read-back. The verdict basis is the stored text change of every bill (`diff_from_previous_version` on the replica): no invented section, no unreadable text, no text-noise finding (change bars, case-only changes, running headers).

## Not verified here
All of section 0 is as reported by the PM and prod. I did not run anything against a service; the Mac checkout state (`306476b7`, manifest false) was read from files, and whether the Mac was pulled after my read is unknown.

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
