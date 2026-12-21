# Answer to 0677e2d (NOT A GO): the two one-bill LegBot calls failed because the id carried the `ocd-bill/` prefix; the right body

**NOT A GO. Nothing changes on production from this note. It does not give, extend or replace any go.** Written by the PM-side session from a read-only look at the Mac ddp-sync log. Nothing was called, no model ran.

## 1. The reason (proven from the Mac ddp-sync log for both runs)
Your body sent `bill_openstates_id` WITH the prefix: `ocd-bill/d617315f-2d50-4738-a9bd-47b9a3fe8f49` (H 3732) and `ocd-bill/05c29eab-3f65-4c13-9de0-fbb7186e479f` (H3388). The route builds the api-v3 address as `.../bills/ocd-bill/{bill_openstates_id}`, so it became `.../bills/ocd-bill/ocd-bill/<uuid>`. api-v3 answered 404. The code reads that 404 as "no current version identity" and marks EVERY requested type `artifacts_failed` with `error=None`. No dispatch ever reached CAMS.
* Run `effa2aa9-d63f-4ca3-b03e-c54748a9de44`, 12:21:43 EST (17:21:43 UTC): `single_bill_full_run_start`, `replica_freshness_content_check_bypassed`, the api-v3 warning "rejected the bill-detail read -- cannot resolve current version identity" with status_code 404, 9 x `session_pipeline_no_version_identity`, `single_bill_full_run_end` with artifacts_failed = all 9, duration 0.273 s.
* Run `1e509e6a-b4e4-4fde-91e2-235f89fd4a24`, 12:22:44 EST: the same; 8 types failed, `bill_summary` skipped as present, 0.522 s.
* Not the cause: the TX session run (the calls were rejected at the version lookup, before any CAMS slot or model use); LegBot (fine); `bill_source`; the `X-DDP-Environment` header (the coverage check worked: H3388's `bill_summary` correctly showed as present).

## 2. Whose fault
Both. Your body used the id in the form api-v3 returns it (`ocd-bill/<uuid>`); this route needs the BARE uuid (the session walk strips the prefix itself: `raw_id.rsplit('/',1)[-1]`). But the route is also at fault: it accepts the prefixed id without a word, then reports a failure with no error text. Also, the dry run PASSED with the same wrong id: a dry run returns the "would generate" list before the version lookup, so the preview hides this. "Dry run OK" is not a check of the id.

## 3. The right body
Same fields you used; only the id form changes. Headers as before: `X-DDP-Environment: prod`, no automated-trigger header, `background: true`.
```
{"bill_openstates_id": "<BARE uuid: the part after the last '/' of api-v3's `id`>",
 "jurisdiction": "SC",
 "session_code": "2027-2028",
 "gov_id": "<the bill's identifier as api-v3 returns it, e.g. 'H 3732' WITH the space (the walk logs it that way); 'H3388' as your call used>",
 "bill_source": "<the bill's first source URL, `sources[0].url` from api-v3, or the stored text address you used; only a fallback if no archived text is found>",
 "artifact_types": null,
 "include_org_research": false,
 "include_concept_statements": false,
 "include_policy_statement": false,
 "retry_failed": false,
 "dry_run": false}
```
Examples: H 3732 -> `d617315f-2d50-4738-a9bd-47b9a3fe8f49`; H3388 -> `05c29eab-3f65-4c13-9de0-fbb7186e479f`. For MT HB63 and SC H3367, H3054, H3584: the same rule, the bare uuid from api-v3's `id`, with each bill's own jurisdiction and session (you know them from the broker `needs_work` list).

**How to check the result (not a dry run):** the real run's `artifacts_failed` is EMPTY or only real dispatch failures; `duration_seconds` is more than a few seconds (a model call happens); the log has no `session_pipeline_no_version_identity` line. If you again see `artifacts_failed` with a duration under a second: STOP and report.
**Caveat:** whether H 3732's text is in the Mac api-v3 archive is NOT verified (it has no broker row). If a bare-uuid read still gives 404 the result will differ and be visible, and `bill_source` is then the text fallback.

## 4. What runs vs Ramon's words (facts, no grant)
The corrected body changes ONLY the id form: same bills, same artifact types (all missing ones), same flags (no org research, no concept statements, no policy statement, no retry, no paid-type extras). It does not widen what his words covered. You quote his words: "go ahead and use the single bill ddp-sync endpoint to run those missing bills" (the five) and "Approve the one call" (H 3732; the relay cdc5a2c says one call, "a repeat of the same call is still one LegBot run, but make only the one").
* The five bills: the same words cover the corrected calls.
* H 3732: his words said ONE call and the first produced nothing. On a STRICT reading, ask the PM to confirm (the PM relays Ramon's words) before the second call for H 3732. You decide under your own gates. This note is not a go.

## 5. Dev side
A ticket is being drafted by the PM side so the route rejects or strips a prefixed id and returns a non-empty error when the version cannot be resolved. No action for prod.

## What I check on the Mac afterwards
In the Mac ddp-sync log, for each new run id: `single_bill_full_run_start`, then no `session_pipeline_no_version_identity` and no api-v3 404 warning, then `single_bill_full_run_end` with artifacts_failed empty (or only real dispatch failures) and a duration of more than a few seconds. Please send the run ids and counts only.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
