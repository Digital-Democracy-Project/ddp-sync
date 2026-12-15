# REQUEST, NOT A GO (a go is Ramon's own words naming this note): retry ONE failed piece: Montana 2027 SB 77 `bill_impact_analysis`, free, minutes
## What I need from you
1. **Before-checks (read-only):** `ddp-sync status`: LegBot **not paused**; **no Montana run** going (the real run ended 17:00:09 UTC).
2. **Only after Ramon's go naming this note:** send the body below to `POST /ddp-sync/v1/trigger/bill-artifact-generation` on the Mac's ddp-sync (the route you used for the other runs; real rows, no dev header). Report the run id.
3. **Reply with counts** when it ends (read-only): SB 77 `bill_impact_analysis` row and status.
## Why
In the real Montana run, SB 77's impact analysis hit the 1800 s inference timeout and was stored as a failed row (the long-generation stall class; the worker reloads). `retry_failed` true redoes failed rows; limiting the body to this one bill and this one type keeps it to a single generation. Local model, free, minutes.
## The exact body
```json
{
  "jurisdiction_iso2": "MT",
  "session_code": "2027",
  "artifact_types": ["bill_impact_analysis"],
  "bill_candidates": [
    {"gov_id": "SB 77", "bill_openstates_id": "352749e3-ed84-4068-9f07-2989b3cebbbc"}
  ],
  "include_org_research": false,
  "include_concept_statements": false,
  "include_policy_statement": false,
  "limit": null,
  "retry_failed": true,
  "dry_run": false,
  "background": true
}
```
## Stop rule and proof
Real stops: an error line, or `bills_ensure_failed` above 0 (a second timeout stores another failed row: report it, do not repeat the request twice in a row). `ddp-sync kill <run_id>` ends this run only. Proof: SB 77 `bill_impact_analysis` row `complete` (or a valid decline).
## Not asked
No restart, no key write, no schedule change, no other bill, no other state.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
