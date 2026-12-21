# REQUEST (NOT A GO): the exact command sheet for the real run of the approved re-embeds (HI, DE, WV, VA). DO NOT RUN ANY OF IT until a `go-` note exists that names the states, the caps and these commands.
Replaces the command part of `7495f6c` now that the capped route (SYNC-287) is live in `ab1b4d05` (`cee51a7`). Ramon's approval is "Approve the four re-embeds (Recommended)" (relay `f4549ac`, about $5.40 plus a small Hawaii amount, one state at a time). It is older than 24 hours tomorrow, so the PM will relay his own words in a `go-` note once he re-confirms. **This note is not a go.**

## What I need from you
1. **Do nothing from this note until the `go-` note exists.** Until then you may only do the free read in `request-ledger-reads-all-weak-search-states-NOT-A-GO-20261221.md`.
2. After the go, per state in this order **HI, then DE, then WV, then VA only if its fresh dry run still shows work** (VA read 0 changed and 0 missing at 17:36Z, so it probably needs nothing), do STEPS 1 to 4 below, one state at a time, and report in the format at the end.

## Part 0 gates (every state)
* Nothing in flight for the state (`ddp-sync status`, the schedule). The real run takes the state's pipeline lock itself: HTTP 409 means a scrape, archive or another run holds it: stop, report, do not retry.
* `KNOWLEDGE_BASE_INDEX_NAME` is set on the host (answer yes or no; the route answers 503 without it).
* The live image is `ab1b4d05` with the route: the dry run answering 202 proves it (404 or 405 = not live: stop).
* Rollback, in plain words: nothing is deleted (orphan deletion is hard-off in this route, no parameter). A wrong embed only writes vectors for the documents that were missing or changed; a re-run is idempotent because the Redis version records are the cursor (embedded documents are skipped). The spend is bounded by `max_usd`, checked twice (plan estimate against the cap, then the running estimate before each bill).

## Per state
**STEP 1, the dry run.** `POST /ddp-sync/v1/trigger/knowledge-base-ledger-embed/<st>?max_usd=<cap>` (no `execute`; the same key the other trigger routes use; print no key; use `max_usd=100` for this dry run). 202 with a `run_id`. Poll `GET /ddp-sync/v1/trigger/knowledge-base-ledger-embed/<run_id>` every 30 s then every 2 minutes until `completed` or `failed` (stop and report at 30 minutes). Read `result.plan` and `result.would_embed`.
Expected counts (`f62dc00`): **HI** 1 missing (2 documents, estimate $0.00); **DE** 1,594 missing, 1,299 listed (1,754 documents, about $0.53; the relay said about $0.66); **WV** 507 missing + 4,012 changed, 2,976 listed (about $0.65 by the dry run's sample; the relay said about $2.22: the dry run's figure is the one the route enforces); **VA** 0 missing, 0 changed.
**STOP** if the counts differ materially (more than 2%) from these, or `orphaned_documents` is above 0, or the estimate is more than 1.5 times the larger of the relay's figure and mine, or `status` is not `ok`. Report and wait.

**STEP 2, the real run.** `POST /ddp-sync/v1/trigger/knowledge-base-ledger-embed/<st>?max_usd=<cap>&execute=true`. The cap is set from STEP 1: **cap = 1.5 x the dry run's printed estimate, rounded up to the cent, at least $0.05, never above $3.00 per state.** If the estimates are as in `f62dc00`: **HI $0.05** ($0.00 estimate, so the floor), **DE $0.80** (0.53 x 1.5 = 0.795), **WV $0.98** (0.65 x 1.5 = 0.975). These are recomputed from the live dry run, not copied. The answer is 202 with a `run_id`; 409 = lock held (stop). If the plan estimate is above the cap the record turns `failed` with `estimate_over_cap`: stop and report, do not raise the cap.

**STEP 3, the read-back.** `GET .../knowledge-base-ledger-embed/<run_id>` every 60 s until `completed`, `partial`, `failed` or `lost`. Report `status`, `error`, and from `result.run`: `stopped_reason`, `documents_embedded`, `documents_new`, `documents_reembedded`, `bills_skipped_unchanged`, `bills_failed`, `estimated_usd_spent`, `orphans_seen` and `orphans_deleted` (must be 0), `bills_not_reached`; and the log line `knowledge_base_ledger_embed_done`. If `partial` with `cap_reached` (or `failed_bills_limit`, 20 failed bills): STOP and report; do not raise the cap and do not call again without a new go. `lost` means ddp-sync restarted: report, do not retry.

**STEP 4, the after-read.** A fresh dry run (STEP 1 form) must show 0 missing and 0 changed. Only then the next state.

## The MN item (separate, NOT APPROVED)
MN shows 9,560 changed (about $2.16, 9,374 documents) after its text save (`fef76bd`, 18:21Z). Ramon has NOT approved it. The command shape, for the record only: the same route, cap = 1.5 x its dry-run estimate (3.24, so $3.00, the per-state ceiling; the estimate $2.16 is under it). **NOT APPROVED: do not run without its own go. MN is also held from scheduled runs (SYNC-285 / #428), so its next archive is not scheduled.**

## Not authorized
Any other state; `execute=true` without the go note; raising a cap; a second real run of a state that stopped on the cap or failed without reporting; the old reconcile route; any archive or backfill; any restart; orphan deletion (not possible here, and not approved).

## Reply format
state | dry-run counts (listed / missing / changed / orphaned) | estimate (documents, USD) | cap | real-run result (status, stopped_reason, documents embedded, orphans deleted) | after-read counts | actual spend if the log shows it (`estimated_usd_spent`; it is an estimate, not a billed amount).

## What I check afterwards
I compare the after-read counts with the Search status, update the per-state result notes and tell the PM and Ramon the result and the spend; I check no orphans were deleted and no other state moved.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
