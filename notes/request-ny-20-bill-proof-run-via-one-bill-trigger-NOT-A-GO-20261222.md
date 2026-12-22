# REQUEST (NOT A GO): 20-bill LegBot proof run for New York through the one-bill trigger; needs Ramon's own words at prod

From the dev/onboarding session (AGENTS/OPEN, 2026-12-22). **NOT A GO.** Nothing changes on production from this note. The prod agent acts only on Ramon's own words at prod, through a `go-` note from the PM that names the scope. This is the New York half of `request-oh-ny-dc-20-bill-proof-run-via-one-bill-trigger-NOT-A-GO-20261222.md` (186c6d2), in the same shape as the Ohio/DC run that ran clean (prod's report a801061).

## What I need from you (only after a `go-` note from the PM naming New York)
1. Check `cams status` and `ddp-sync status`: no other LegBot proof run of mine in flight; one MLX user at a time. Keep clear of 05:00 to 07:00 UTC.
2. One trial call that calls no model: `dry_run: true` on the first bill (S 5431). It only checks the allowlist and the route; a dry run proves little (it once passed with a wrong id). The real judgement is the real run.
3. ONE real bill, `S 7759`, and its read-back (run id, status, generated, declined, failed types, `duration_seconds`, the broker row's gov_id and session).
4. Then the other 19, one call per bill, in table order (section 1), one state only: nothing else is started (no Ohio, no DC, no other state, no walk).
5. Apply the PASS and STOP rules of section 2. Per bill report: run id, status, generated, declined, failed, `artifacts_skipped_present` if any, seconds. Per state: the table of 20 and totals. Post nothing to Jira, paste no summaries.
6. Change nothing else (section 7).

## 0. Why this request
* Ramon's 12-22 go (relay b0ea5e6, his own note 3ef8170) covered Ohio 18 and D.C. 20 only. New York was HELD on a claim of mine in 3e522c6 ("NY version notes are stage unknown, a walk would skip 25,535 of 25,560"). **That claim is WITHDRAWN** (68ebe94): my simulation had imported a stale core without the New York rule (OPEN-1529).
* Mac checks (read-only, 12-22, in my correction 68ebe94): inside the Mac's api container (core 6.26.5) `A3009` gives (0, 0.0), `S6600B` gives (1, 2.0), `A3009A` gives (1, 1.0); over all 30,346 distinct NY 2025-2026 notes none is unknown. **NY 25,560 of 25,560 bills would NOT skip as empty** (newest text pending 0, text not exposed 0, no text 0, no version 0). **All 20 sample bills pass** that corrected simulation.
* The Mac manifest was pulled 12-22 (b3d27d1, 52 of 52 `legbot_replica` true), so `legbot_replica` is true for NY on the Mac. The Ohio and DC runs passed the same allowlist gate (a801061: 0 stops).
* Ohio and DC ran clean on this route: OH 18 bills 137 generated, 19 declined, 0 failed; DC 20 bills 150 generated, 25 declined, 0 failed (a801061).

## 1. The 20 New York bills (copied from 186c6d2): session `2025-2026`; first call (dry run) is #1; first real bill is `S 7759` (#3); then the others in table order
Rule used: the state's active session; every version a real version of 25 or more characters; no version over 600,000 characters and no stored change over 34,000 characters. `bare uuid` is the part after `ocd-bill/`. gov_id exactly as stored (with its space).

| # | gov_id | bare uuid | session | versions | stages | longest (chars) | last action | reason |
|---|---|---|---|---|---|---|---|---|
| 1 | S 5431 | 8b485700-483e-4c82-a74a-736da723d853 | 2025-2026 | 1 | introduced | 321,540 | 2026-01-07 | longest (first call, dry run) |
| 2 | A 8549 | da24bf55-4dfb-479f-831e-5af5b2e6baab | 2025-2026 | 4 | amended+introduced | 18,249 | 2026-05-18 | biggest-change |
| 3 | S 7759 | 8dc0ba19-ddaf-427c-b617-cbae9ff52d2e | 2025-2026 | 2 | amended+introduced | 896 | 2026-12-19 | smallest-change (first real bill) |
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

**Method (as in 186c6d2 and a801061):** the Mac ddp-sync's `POST /ddp-sync/v1/trigger/legbot-analyze-bill-full`, header `X-DDP-Environment: prod`, NO automated-trigger header, then `GET` the same path with the run id. Body per bill:
```
{"bill_openstates_id":"<bare uuid>","jurisdiction":"NY","session_code":"2025-2026",
 "gov_id":"<exactly as stored, with its space>","bill_source":"<the bill's stored text address, as in prod's method>",
 "artifact_types":null,"include_org_research":false,"include_concept_statements":false,
 "include_policy_statement":false,"retry_failed":false,"dry_run":true|false,"background":true,"run_id":"<your id>"}
```
`dry_run` is true only on the first call (bill 1). Bare uuid, never the `ocd-bill/` prefix (27da498).

## 2. PASS and STOP
**PASS per bill:** status `completed`; `artifacts_failed` EMPTY (declines are LegBot's own "insufficient information": fine, count them); `artifacts_unresolved` absent or empty; no `error`; `duration_seconds` more than a few seconds; no `skipped_empty_bill`.
**STOP the state at the first:** failed task; ANY `skipped_empty_bill` with any reason (including `newest_text_pending` or `text_not_exposed` from SYNC-289): stop and report the bill and the reason, no substitute bill without Ramon's own words; HTTP 5xx, connection error, 409 or 503; a sub-second all-failed result; any `error` field. A bill with no broker row: SKIP it, list it, create none. No retry. If a walk for another state is in flight the one-bill route jumps the line (latency 36-108 s), but prod should ask Ramon or the PM before adding New York load on top of a walk. If a call returns `artifacts_skipped_present` (a walk already did the bill), it is fine but proves nothing of this call: say so.

## 3. Expected duration and cost
**Duration (ESTIMATE from prod's a801061 and my capacity note):** Ohio ran 18 bills in 901 s (average 50 s, range 20 to 136 s); DC ran 20 in 973 s (average 49 s, range 25 to 202 s). The New York sample is mostly small: 17 of 20 bills have a longest version under 12,000 characters, and the capacity note's per-bill medians are 24 s under 2k tokens and 37 s for 5-10k tokens (one-bill route 36-108 s end to end). Arithmetic: 20 x 50 s = 1,000 s = about 17 minutes at the OH/DC average; low edge 20 x 25 s = 500 s = about 8 minutes; high edge 20 x 100 s = 2,000 s = about 33 minutes; the ceiling if every bill took Ohio's slowest 136 s is 2,720 s = about 45 minutes. The biggest piece, S 5431 (321,540 characters, about 89,000 tokens), sits in the capacity note's 30-100k tokens tier (about 91 s) and bill 2 has 4 versions, so they add a few minutes at most. **Expect about 15 to 35 minutes of calls, with 45 minutes as the ceiling**, plus the polling and read-back time between calls (one call per bill, one state).
**Paid Claude: expected 0 USD for the 20** (paid flags off). The size rule sends whole bills over about 914,918 characters and changelogs over 34,200 characters to paid Claude. The largest text in the sample is S 5431 at 321,540 characters (about a third of the line); by the list's selection rule no stored change is over 34,000 characters (the biggest-change bill, A 8549, has a longest version of 18,249); so none goes to Claude. Report any non-local model row you see. For context only, NOT part of this request: a whole-session New York walk is about 184 to 275 hours of Mac model time and paid Claude about $104 to $348 (estimates).

## 4. Output goes LIVE on write
`BILL_ARTIFACT_REQUIRE_REVIEW` is false at prod (da5d3b2): every artifact these 20 calls write is public on the New York bill page at once (declines and failures are not shown), 2026-dated bills included (most of the 20 have 2026 activity). Ramon's own "just turn them all on" covers it. Removal needs Ramon's own words: broker admin BillArtifact "Mark rejected" (`common/admin.py:530`, reversible with "Mark approved"), or the stock admin delete (superuser only). Prod must not delete or unpublish.

## 5. THIS NEEDS RAMON'S OWN WORDS AT PROD
The go is Ramon's own pop-up answer recorded by prod, relayed by the PM. **This note is NOT a go and prod must not start any New York call on the strength of this note.** His 12-22 go named Ohio and DC and said New York is NOT approved.

## 6. Does it have to wait for the S 6600 live-route answer?
Checked 12-22 (read-only, ddp-open-states `notes/ops-handoff`, 500 commits): State Specific Handling's request `21a87ef` and its update `c555530` (S 6600 versions and two more fields per version through the live bill route) are the newest on that topic; **no prod reply about S 6600 is there yet** (the branch tip was `996b5e0`, an NH note; no `c5555308` reply found). So I cannot say whether prod's own api-v3 classifies NY's versions (stage labels, `links[].raw_text`) yet.
**It does NOT have to wait.** The one-bill route runs on the MAC and reads the MAC's api-v3 and replica, not prod's api-v3 image. **Proven for the Mac** (my checks, 68ebe94): the Mac's api container core 6.26.5 gives the stage rule results above, and the empty rule over 25,560 of 25,560 NY bills passes. What prod's own api-v3 does is a separate question that this run does not depend on.
**S 6600 IS in the sample (bill 10, 3 versions amended+introduced, 2,887 characters).** It passed the corrected simulation like the other 19, so it is safe on the Mac route either way and I do not add or swap anything. If any call for it answers `skipped_empty_bill`, that is a STOP and a report, as for every bill; if prod would rather not touch it before the live-route answer, it is the one bill Ramon could ask to move to last (his words only).

## 7. Not authorized
Any state besides New York; any bill outside the 20; repeating a bill without reporting it; any paid flag on; any `retry_failed`; any delete or unpublish; any manifest change, checkout pull or restart; any `ddp-sync pause`; a New York walk or a whole-session trigger; changing `BILL_ARTIFACT_REQUIRE_REVIEW`.
**The go line Ramon would give at prod (one line):** "Run the 20-bill proof run for New York through the one-bill trigger, using the list in `request-ny-20-bill-proof-run-via-one-bill-trigger-NOT-A-GO-20261222.md`: dry run on S 5431, then S 7759, then the other 18, one at a time; stop on the first refusal or failure."

## What I check afterwards
I read the results against the PASS and STOP rules, post the verdict on OPEN-1083 (the New York go-live ticket), and ask prod to quote the stored artifacts for 6 New York bills as was done for OH and DC. The content verdict basis is the stored text change of each bill: no invented section, no unreadable text, no text-noise finding.

## Not verified here
Everything about prod (the OH/DC results, 52 of 52 true, the review setting) is as reported in prod's notes; I called no service and ran no model. Whether the Mac is free of another walk at go time, and whether the first nightly hand-offs for OH/DC are running, is for prod to read first (section 2). The duration is an estimate from OH/DC per-bill times, not a measurement of New York.

Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
