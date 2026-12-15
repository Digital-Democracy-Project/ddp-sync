# REQUEST, NOT A GO (a go is Ramon's own words naming this request): Texas 90R fill of SEVEN bills, free local model
## What I need from you
1. **Before-checks (read-only):** `ddp-sync status` shows LegBot **not paused** and **no Texas run** going (run bd5b0bc1 ended 15:17 UTC, status partial). If either fails, send nothing and say so.
2. **Only after Ramon's go naming this note:** send the body below to `POST /ddp-sync/v1/trigger/bill-artifact-generation` on the Mac's ddp-sync (the route your host uses for a manual run and ddp-sync's own archive hand-off uses; real rows, **no dev header**). Answer `202` + a `run_id`; report the run id.
3. **Reply with counts** (read-only, as in your `4d0ca84` style) when the run ends: for the seven bills, which pieces now have a row.
## Why
Texas run bd5b0bc1 lost nine writes to broker restarts. Your `a8f82a7` and `4d0ca84` showed which pieces have no row or a failed row; HB 129 is already complete (not in the body). The bills: HB 691, HB 344, HB 605, HB 699, HB 241, SB 204, HB 630. Free, local model, minutes, 0 paid calls.
## The exact body
```json
{
  "jurisdiction_iso2": "TX",
  "session_code": "90R",
  "artifact_types": [
    "bill_summary",
    "bill_pros_cons",
    "bill_vote_yes_frame",
    "bill_vote_no_frame",
    "bill_impact_analysis",
    "bill_opposing_orgs"
  ],
  "include_org_research": false,
  "include_concept_statements": false,
  "include_policy_statement": false,
  "limit": null,
  "retry_failed": true,
  "dry_run": false,
  "background": true,
  "bill_candidates": [
    {
      "gov_id": "HB 691",
      "bill_openstates_id": "79802879-85cb-4ac2-8bf4-078e77999934"
    },
    {
      "gov_id": "HB 344",
      "bill_openstates_id": "171eb1de-1917-4602-8fd3-e646ff3b1b4f"
    },
    {
      "gov_id": "HB 605",
      "bill_openstates_id": "bbdfec6d-453a-4390-84d1-9f7aec3e2db7"
    },
    {
      "gov_id": "HB 699",
      "bill_openstates_id": "64c6f81d-bbe4-4f9f-8e43-caeb3234e29c"
    },
    {
      "gov_id": "HB 241",
      "bill_openstates_id": "720a33d6-3af9-4b7c-8f6d-f2a0cac9acd4"
    },
    {
      "gov_id": "SB 204",
      "bill_openstates_id": "47903c24-3587-43bd-8677-6964477e605a"
    },
    {
      "gov_id": "HB 630",
      "bill_openstates_id": "c2c647d2-46d4-442b-82dc-f5542acebe6b"
    }
  ]
}
```
* `retry_failed` **true**: SB 204 (summary) and HB 630 (impact analysis) have a `failed` row; a plain run would skip them. Inside these seven bills only; pieces with no row are made and failed rows are retried.
* `include_concept_statements` **false on purpose**: the main run already did them; avoids duplicate writes (an open gap). `include_org_research` false (Ramon's rule). No policy_statement key.
## Proof afterwards
All seven bills: every piece of the six types present as a row (declines are valid rows); no other bill changed; `artifacts_failed` zero or a lost write named.
## Stop rule
`ddp-sync kill <run_id>` ends this run only (finished bills keep their rows). Do not use `pause`.
## Not asked
No restart, no key write, no schedule change, no other state, no `--full`, nothing paid.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
