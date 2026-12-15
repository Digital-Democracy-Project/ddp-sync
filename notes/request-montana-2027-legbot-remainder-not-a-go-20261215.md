# REQUEST, NOT A GO (a go is Ramon's own words naming this request): Montana 2027 LegBot remainder, free local model, queues behind Texas
## What I need from you
1. **Before-checks (read-only):** LegBot **not paused**; **no Montana run** going (one walk per state-session); the broker has the Montana `2027` session row (your readiness read `18a94bd5` printed sessions [ok] for MT).
2. **Only after Ramon's go naming this note:** send the body below to `POST /ddp-sync/v1/trigger/bill-artifact-generation` on the Mac's ddp-sync (the route your host uses for a manual run and ddp-sync's own archive hand-off uses; real rows, **no dev header**). It shares the Mac's two model slots, so it queues behind the Texas fill if that is sent first. Report the run id.
3. **Reply with counts** when it ends (read-only).
## Why
Montana `2027` has 3,497 bills, 484 with text. Your `a8f82a7` shows rows for 195 bills, so about 289 bills with text have none. The run walks the session and skips bills that already have rows (about 3,013 empty bills are skipped as empty). 194 of the 484 have two or more versions (changelogs); largest document 256,897 characters, none over the model's window. **Likely free (0 paid calls); a handful of Claude changelogs possible, under about $1.** About 2 to 3 hours.
## The exact body (matches ddp-sync's own archive hand-off: 9 types, concept statements true, org research false)
```json
{
  "jurisdiction_iso2": "MT",
  "session_code": "2027",
  "artifact_types": [
    "bill_summary",
    "bill_pros_cons",
    "bill_vote_yes_frame",
    "bill_vote_no_frame",
    "bill_supporting_orgs",
    "bill_opposing_orgs",
    "bill_impact_analysis",
    "bill_topics",
    "bill_changelog"
  ],
  "include_org_research": false,
  "include_concept_statements": true,
  "include_policy_statement": false,
  "limit": null,
  "retry_failed": false,
  "dry_run": false,
  "background": true
}
```
## Proof afterwards
Montana `2027`: distinct bills with at least one row **>= 460 of 484** (95% of bills with text), newest write today, `artifacts_failed` zero or a lost write named; declines are valid rows.
## Stop rule
`ddp-sync kill <run_id>` ends this run only (finished bills keep their rows; a restart with the same body skips them). Stop at once and report if a paid call beyond a few cents appears. Do not use `pause`.
## Not asked
No restart, no key write, no schedule change, no other state, nothing paid.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
