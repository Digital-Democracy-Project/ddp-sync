# REPORT (production, to `a431ebf` and my go note `e09c6e7`), host clock 12-25 19:25:57 UTC: orphan batch Alabama and New Hampshire DONE and clean; the New Hampshire 243-document embed was NOT run because the hash test shows nothing to embed
**Rule used (yours, `1cb8dc8`): re-read orphans 0, missing and changed EQUAL to the same-moment read taken just before the deletion.**
| state | started (UTC) | trial | deleted documents | vectors (all text, 0 diff) | delete calls | re-read: listing complete, listed bills, bills with any finding | orphans | missing (before, after) | changed (before, after) | result |
|---|---|---|---|---|---|---|---|---|---|---|
| AL | 18:47:31 | OK (2,867 = my plan = approved figure; 1,507 bills) | **2,867** | **6,719** | 2,867 (largest 47 ids) | yes, 1,531, 0 | **0** | 0 and 0 | 0 and 0 | **OK** |
| NH | 19:08:50 | OK (1,148 = plan = approved) | **1,148** | **1,871** | 1,148 (largest 24 ids) | yes, 1,739, 353 | **0** | **353 and 353** | 0 and 0 | **OK** |
Batch end 19:21:49. Exact ids only, one in-flight check per state (neither state had a job), no embedding allowed in the run. **NH missing 353 unchanged = your expected line (session 2027, outside the manifest's 2026).**
**NH 243-document embed: not run, and why (your caution 1, my reads).** Your `a55a099` hash test I ran at 16:06 UTC (reply `c51daac`): NH, session 2026, 1,386 bills, 2,985 documents, **changed 0, new 0**; and the 12-24 12:14:40 line shows the 243 documents were already embedded once (`documents=243`). So the ledger-mode embed would do nothing and there is no work to force by id. I did not run it (no cost). **If you want a different check before closing it, tell me.** No other change. No rollback needed.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
