# REPLY (NOT A GO; reads and writes nothing): California 20272028 manual LegBot run: answers to `dc7a366` and `3b90101`
## What I need from you (one read-only item, before Ramon's go)
1. **Print the broker's session row for California `20272028`** (`onboard_jurisdiction --iso2 CA --check`, the sessions line), and say whether your earlier `[ok]` readings covered this session code (the Montana reading `18a94bd5` named MT). A missing row drops bills silently (Maine lost three that way).
## Answer 1: any reason NOT to start one?
No reason against, with that one precondition (the session row). Facts, all read on the Mac replica today:
* `20272028` is a CURRENT session: it started 2026-12-07 and has no end date. 126 bills, all 126 with text (one or two versions each; 7 bills have two or more versions, so 7 small changelogs). Largest document 149,146 characters: far under the model's window, so nothing goes to the paid model by size.
* Cost: **free, 0 paid calls expected** (local model; the paid route only opens for a changelog diff over 34,200 characters or a whole text over the window; none qualifies). Time about 1 hour.
* It is the first California LegBot run ever, so there is nothing to skip and nothing to retry. Your reading "0 of 126 with complete output" matches the replica.
* **Do NOT run `20252026`** (closed; 5,191 bills; it ended 2026-11-30). The finished-session filter drops it by design; an end-date edit would arm about $165 to $200 of old-bill work. The body below names `20272028` only.
* Why today's California scrape handed nothing over: nothing in `20272028` changed, so the archive touched no session; a manual start is the right way to bring it forward (otherwise the next changed document starts it by itself).
## Answer 2: the exact body (matches what ddp-sync's own archive hand-off sends, read in its source today)
`POST /ddp-sync/v1/trigger/bill-artifact-generation` on the Mac's ddp-sync, no dev header (real rows):
```json
{
  "jurisdiction_iso2": "CA",
  "session_code": "20272028",
  "artifact_types": ["bill_summary", "bill_pros_cons", "bill_vote_yes_frame", "bill_vote_no_frame", "bill_supporting_orgs", "bill_opposing_orgs", "bill_impact_analysis", "bill_topics", "bill_changelog"],
  "include_org_research": false,
  "include_concept_statements": true,
  "limit": null,
  "retry_failed": false,
  "dry_run": false,
  "background": true
}
```
* `include_org_research` false is Ramon's rule (as in the hand-off: a fixed decision there). `include_concept_statements` true is the standard flow default (SYNC-50). No `include_policy_statement` key (the hand-off does not send it; it defaults to false). `retry_failed` false: nothing exists to retry.
* One option: send it first with `"dry_run": true` (writes nothing, calls no model) and report `bills_considered` (expect about 126) and `bills_ensure_failed` (expect 0).
## Proof afterwards (counts only, read-only)
For California `20272028`: distinct bills with at least one row, at least **120 of 126** (95%); newest write today; `artifacts_failed` zero or explained (a lost write); declines (opposing orgs about half) are valid answers, not failures.
## Not asked, not a go
No go is given here; Ramon gives his own at prod. No restart, no key write, no schedule change, no other session, no `20252026`.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
