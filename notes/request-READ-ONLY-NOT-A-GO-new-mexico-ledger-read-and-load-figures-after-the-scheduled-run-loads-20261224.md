# Request (READ ONLY, NOT A GO): after New Mexico's scheduled run has loaded, one New Mexico ledger read and the load figures Research Questions will compare

## What I need from you (numbered; all read only, nothing written, no go needed)
**When:** ONLY AFTER the scheduled New Mexico run `nm-b9c37069a75e` (17:00 UTC 12-24, task definition 233 = v236, page-date reader ON) has finished its collection, LOADED, and you have posted its load report, and with NO New Mexico job in flight (no run, load, archive or embedding task; the state lock empty). **NOT to be run during an in-flight New Mexico load** (the document rows and the ledger change while it runs). Then:
1. **One New Mexico ledger read, the same two parts as your New York read (`886491e`, after `91cafb3`):** (a) the route dry run (`max_usd=100`, no execute): status, plan, **listed / missing / changed / listing_complete**; (b) the orphan count (`_ledger_work(..., delete_orphans=True, persist_expiring=False)`, nothing written): **bills with orphans, orphan documents**, listing complete or not. Counts only.
2. **The New Mexico load figures** (session 2026, from the live database, counts only): **bills** (replica before the load: 812); **vote events** (259); **person votes** (15,078); **versions** (1,112) and **versions with a stored date** (0 before: the reader now fills it) ; **versions without a stage** (Research Questions expects 0 of 1,028: please give your own count and the denominator you use); **documents** (1,113 on the replica) and **documents with a `version_date`**; and for **SB 283, SB 274 and HB 371** each version's note and date (before the load: HB 371 = introduced version, PP substitute, AF substitute; SB 274 = introduced version, PP substitute, FC substitute; SB 283 = introduced version, PP substitute, CT substitute, all dates empty).
3. **From the run's own report, if you have not already given them:** how many bill pages the reader requested, how many failed to load (a failed page leaves that bill's versions undated), and the collection duration.

## Why
Research Questions compares these figures against what the page-date reader (OPEN-1817) should have done. The dated versions change every document's natural key, so the ledger read shows whether New Mexico now has extra document rows beside the undated ones (missing / changed / orphans), which decides whether the archive and the embedding need any follow-up. It is read-only and informs a decision of Ramon's; it asks you to change nothing.

## Not authorized
Any scrape, retry, archive, embedding, deletion, route execution (`execute`), config change, or running this read while a New Mexico job is in flight. This note is not a go for anything.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
