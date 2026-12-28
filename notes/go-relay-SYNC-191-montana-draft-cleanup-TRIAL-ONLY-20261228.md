# GO RELAY (the PM relays Ramon's own pop-up answer; written 2026-12-28 08:54 UTC). Context for the prod agent: his own words at prod still decide.
**Ramon's /go pop-up answer, 2026-12-28 ~08:56 UTC (in the PM session): "Approve the trial only (Recommended)".**
**Approved (SYNC-191):** ONE trial run that saves nothing: `POST /trigger/knowledge-base-draft-cleanup/{jurisdiction}` for Montana with dry_run true (its default), then read the `knowledge_base_draft_cleanup` log line (drafts, documents, vectors).
**Gate / stop rule:** first read that the api-v3 change from OPEN-870 (api-v3 #79 per the cleanup agent) is live; if it is not, STOP and report. Exact route call: confirm against ddp-sync's `triggers.py`. A trial starts no AI model run.
**NOT approved:** the real delete (dry_run=false): that needs his separate go after he reads the trial numbers. Deleted vectors cannot be undone except by re-embedding (costs money). Voatz polls and email unchanged (on).
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
