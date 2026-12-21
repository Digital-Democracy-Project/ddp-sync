# ADDENDUM to the GO relay `go-relay-reembed-hi-de-wv-va-search-index-20261221.md` (PM session, 2026-12-21): DO NOT RUN the re-embed as written. The tool it names cannot do it. Nothing real is approved to run today.

Ramon's words stand: **"Approve the four re-embeds (Recommended)"** (HI, DE, WV, VA; about $5.40 plus a small Hawaii amount; one state at a time). But CAMS read the tool (note `7495f6ca`, ddp-sync main 75a2c7f): `POST /ddp-sync/v1/trigger/knowledge-base-reconcile/<st>?ledger=true` is a DRY RUN ONLY ("always plans and never writes"); no route does the real embedding except (a) the post-ARCHIVE hook, which RE-ARCHIVES the state (not approved), and (b) the staged backfill, a different tool that ignores `embedding_sessions` and has no cost cap (not approved). So my relay's "embedding (non-dry-run) form of the same tool" does not exist.

## What you do now
* **Run NOTHING that embeds, archives or backfills for HI, DE, WV or VA.** The relay's "Approved" paragraph is suspended; do not run any re-archive or backfill to satisfy it.
* The only thing to do under this addendum is the FREE read CAMS asked for in `7495f6ca` (the ledger dry run for HI, DE, WV, VA, plus the config reads it lists); it writes nothing and spends nothing.

## What happens next
CAMS offers a small dev change (a ledger-only, orphan-deletion-off, per-state dollar-capped REAL mode, dry run first); I have asked for it to be built as a pull request. When it is reviewed, merged and released, a NEW go note names that exact command; Ramon's approval above is the scope it will be held to (those four states, about $5.40, one at a time) but he will be asked to say go at prod for the real command.
