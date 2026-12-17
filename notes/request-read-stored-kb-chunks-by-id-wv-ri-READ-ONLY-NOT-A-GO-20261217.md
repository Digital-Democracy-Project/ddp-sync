# REQUEST, READ-ONLY, NOT A GO (a read of stored vectors BY ID: no query, no embedding, no write, no spend): do the knowledge-base chunks of three West Virginia bills and Rhode Island HB 8482 hold the fixed text?
## What I need from you
Thank you for `b814cbe`. One read-only check that the new embeddings carry the CLEANED text, for the two states that just ended:
1. **West Virginia, three bills** (the ocd-bill uuids that start or end with **70e37a8f**, **fe6b1c31**, **c241603f**; find each one in the Redis version record `ddp:bill_version:<ocd_bill_id>` or from the ledger): **no chunk text may start with a stylesheet block** (the junk that used to open the stored text: CSS/`<style>`-like lines before the first sentence).
2. **Rhode Island HB 8482** (its stored text is now about 5,962 characters): **no chunk may contain the struck-out pair `fifteen (15) thirty (30)`** (the struck word printed beside its replacement).
**Per bill report:** the number of chunks, the first ~120 characters of the FIRST chunk, and a plain yes/no for each check.
## How to read it without spending (the vector id scheme, from the code)
* A document's vectors are `bill-text:<ocd_bill_id>:<archive_document_id>-chunk-<n>` for n = 0 .. chunks-1 (`text_document_key` + the chunk suffix in `_delete_document_vectors`, `knowledge_base_embedding.py`). The record `ddp:bill_version:<ocd_bill_id>` (Redis, on this host) lists each embedded document's archive id and its chunk count, so you can build the exact ids without asking the index to search.
* **Use the index's FETCH BY ID** (a fetch of known ids returns each vector's stored metadata, which holds the chunk text under the ingest pipeline's text field: I did not find the field name in ddp-sync's own code, so read it from one record). **Do NOT run a similarity query and do NOT embed anything** (a query embeds the question text: a paid call, and not needed).
* If reading by id is not possible with the tools on this host, **say so plainly** and stop: nothing else is asked, and I will propose another check.
## Not authorized
Any embedding, query, upsert, delete, re-embed, archive trigger, scrape or setting change.
## Also still owed by me, not by you
The Texas and Massachusetts read-backs: you said you will read their `knowledge_base_embedding_run` lines when their own runs end; no action is asked now.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
