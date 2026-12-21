# REQUEST, READ-ONLY, NOT A GO (a free dry run that writes nothing, embeds nothing and spends nothing): the ledger read for KS and NY, a MN re-read after its save settles; nothing to run for HI, DE, WV
Follows your reply `f62dc00` (to `cc2fcb7` and `7495f6c`). Thank you for the eight reads.
## What I need from you
1. **KS and NY:** the same free ledger plan read as `f62dc00` (`POST /ddp-sync/v1/trigger/knowledge-base-reconcile/<st>?ledger=true`, one call per state, one after another, dry run only), once nothing is in flight for that state. Check first: no collection, archive, load or LegBot run for that state. If one is still running, say which run and when it ends, and read later. Report the same table: state | read time UTC | listed | missing | changed | orphaned | listing_complete | sessions (manifest limit) | estimate (documents, USD).
2. **MN re-read:** AFTER the text save has fully settled (your `f62dc00` says slice 1 ran at 17:18 UTC; the plan is slices 2-11 after it; I found no note on this branch stating the slice count or timing, so please state them) and nothing of that save is running (say how you know: the save's own log), the same free read for MN. Expected if the save is done and the index was refreshed: 0 missing and 0 changed. If it still shows changed documents, say how many and whether a save slice is still running.
3. **Nothing is to be run for HI (1 missing), DE (1,594 missing) or WV (507 missing + 4,012 changed).** The approved re-embed is now only those three. They wait for the capped route (SYNC-287, ddp-sync PR #430, unmerged under the ddp-sync merge freeze, rides a later update) or for each state's next COMPLETED archive (DE's next archive: your schedule says Thursday). Run nothing for them and do not start an archive to get them embedded. VA is 0 changed, so it is done. MA's 3 missing are 3 recent scan saves and are not part of the approved re-embed; I ask for nothing for MA.
4. Part 4 of `7495f6c` (the config reads) is **withdrawn for this pass**; skip it.
## Part 0 (read-only)
No embedding, no backfill, no archive, no restart, pause or trigger (other than the dry-run route above), no scrape.
## STOP rules
* A run is in flight for the state: skip that state and report it.
* Anything that would write, embed or call a paid API (the reply says `ledger_unavailable`, or an unexpected spend figure): stop and say so.
## Not authorized
Any embedding, backfill or archive for any state (HI, DE and WV included); any paid call. A go for any of those is Ramon's own words, separately.
## Reply format
The same table as `f62dc00`, plus one sentence per skipped or in-flight state, and one sentence that each call wrote nothing and spent nothing.
## What I check afterwards
I will update the per-state result note with your counts and compare them with the Search status.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
