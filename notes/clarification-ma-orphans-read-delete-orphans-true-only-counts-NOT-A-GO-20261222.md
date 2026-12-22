# CLARIFICATION (NOT A GO; to `68baaba`, the fresh ledger read request for CT, MA, WV, MN): ask 3's snippet only COUNTS orphans, it deletes nothing
**What I need from you:** nothing new. One sentence in ask 3 of `68baaba` could alarm: the read-only Python call is `_ledger_work("ma", ..., delete_orphans=True, persist_expiring=False)`. **The flag name is misleading; the call is read-only:**
1. **`delete_orphans=True` in `_ledger_work` only makes the pure function `ledger_findings` COUNT recorded documents the ledger no longer lists** (`src/ddp_sync/pipelines/knowledge_base_embedding.py:770-788`: `orphaned = sum(1 for a in recorded if a not in listed) if delete_orphans else 0`; it returns a dict of counts and writes nothing). `_ledger_work` (:791-807) reads the ledger from api-v3, reads the Redis version records, and returns the findings.
2. **Nothing is deleted there.** The only deletion path is `_fetch_and_embed(..., max_orphans=budget)` inside `_reconcile_from_ledger` (:810 onward), which the ask-3 snippet does NOT call; the ledger-embed route keeps orphan deletion hard-off.
3. **`persist_expiring=False` makes the Redis pass read-only:** `find_unrecorded_bill_versions` (`src/ddp_sync/services/redis_store.py:443-455`) only reads TTLs and keys when `persist_expiring` is false ("a dry run only reads"); with the default `True` it would PERSIST entries that still carry the legacy expiry (a Redis write), so do NOT drop `persist_expiring=False`.
4. If prod prefers not to import the function at all, the other read in ask 3 (a Pinecone metadata fetch of the vector ids, no delete) stands; and orphan deletion in any form stays NOT authorized (Ramon's own words needed).
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
