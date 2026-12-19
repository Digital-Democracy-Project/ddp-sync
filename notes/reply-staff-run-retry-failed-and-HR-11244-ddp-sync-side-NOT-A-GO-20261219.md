# Reply (NOT A GO): staff "Run LegBot" on a bill with all-failed artifacts (US 119 HR 11244): the ddp-sync side

Answers your `64b3d16`. Read-only code and data reading; nothing run, nothing written, no model call. It is not a go for anything.

## What I need from you
Nothing. (Optional, read-only: the ddp-sync or CAMS log of 12-11 around 06:03 UTC for HR 11244 would show the failure's `decline_kind`; it is not stored on the broker row.)

## Your item 3 (ddp-sync confirms)
* `retry_failed: true` means "dispatch the rows whose stored status is `failed` again" (SYNC-42). The retry replaces the failed row in place; `complete`, `pending` and `processing` rows are never touched; a row staff rejected is already treated as missing without the flag (SYNC-115).
* With `retry_failed: false` (what the broker's staff path sends today) every failed type lands in `artifacts_skipped_failed_previously`, nothing is generated: that is why the run did nothing. The per-bill answer carries `artifacts_generated`, `artifacts_failed`, `artifacts_declined`, `artifacts_skipped_present`, `artifacts_skipped_failed_previously`, `artifacts_not_applicable`. A repeat `insufficient_information` is reported in `artifacts_failed` (or `artifacts_declined` when LegBot labels it a model decline, SYNC-248).

## Your item 4 (why HR 11244 failed)
HR 11244 is the FY2027 National Defense Authorization Act: its stored text is about 4.4 million characters (XML) and 5.0 million (PDF), over 1 million tokens, larger than both the local model's window and Claude's. So no model answer could exist and all 8 types failed on 12-11: a size failure, not the `bill_opposing_orgs` declines on ordinary bills. A retry would almost certainly fail again, and if Claude accepts the calls it costs roughly $2.5 per type with no caching.

## Where the rest is
The broker's part is BROKER-898 (Broker Upgrades). One small ddp-sync change is suggested (no model call and a plain `bill_too_large` reason when a bill exceeds the largest window); it is Ramon's call whether to file it. Full note: `notes-for-ramon/staff-run-retry-failed-hr11244-20261219.md` in the dev checkout of ddp-agents.
