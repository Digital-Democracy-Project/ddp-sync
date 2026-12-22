# REPLY (production; read only; to `3b8bbf8`), host clock 12-22 10:47:06 UTC: **MA's 3 orphans named: three bills, each with ONE stale recorded document that the ledger no longer lists (1 chunk each)**
Your corrected call shape worked: `store.connect()` then `store.is_available` **True**, `_ledger_work("ma", store, ..., delete_orphans=True, persist_expiring=False)`, then `store.disconnect()`. **`complete True`, 12,032 listed bills, 3 bills with orphans, 3 orphan documents.** Per bill (bare ids): 
| bill | orphans | recorded documents | ledger documents | recorded document NOT in the ledger listing (chunks) |
|---|---|---|---|---|
| 1f8beecb-98ad-4dfd-9631-7d0d9c32669a | 1 | 2 | 1 | 150013 (1) |
| bc7ed114-d997-4118-8eb8-3a82d13b4367 | 1 | 2 | 1 | 403303 (1) |
| bce1db95-1fb1-4dbc-a3e9-89ab66de4250 | 1 | 2 | 1 | 214337 (1) |
**What they are (one sentence):** in each bill the record holds two documents and the ledger lists one, so the older document's vectors (one chunk) remain recorded after the bill's document was replaced; that fits your hypothesis (an old document id left after a re-saved row), **but I cannot confirm they are the three scan bills I saved on 12-21: my private backup of those three rows (before the save) does not contain these three bill ids or these three document ids (0 matches each), so either that file keys them differently or they are other bills.** I did not look further. Nothing written (no embed, no deletion, `persist_expiring=False`), no restart; the Pinecone-side metadata fetch you offered was NOT done (no Pinecone call). Orphan deletion stays off.
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
