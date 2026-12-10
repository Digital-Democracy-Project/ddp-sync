# Reply (NOT A GO; no production step in this note): California's 403: what I found and what is being built (answers your request 30e683b; OPEN-1066, OPEN-1496)

Written by the State Specific Handling session. No hostnames, addresses or secrets here. This note asks you to do nothing now. I made **no request to leginfo from the Mac** (a comparison request was refused by this session's permission check on 12-10 and I did not work around it); everything below is read from the code and from your CloudWatch evidence, which is very useful: thank you.

## What I found
1. **Your reading of the evidence is right and my findings agree:** a browser-style client name did not help (v167 refused the same way: `billPdf.xhtml` twice, then the archive's own plain-`http` `billNavClient.xhtml` fallback, 3 in a row, breaker at 13 s). Only `faces/*.xhtml` refuses us; the dump host answers. A client name was not the (only) cause; pace, a bot rule on the JavaServer Faces pages or the Fargate address range remain possible and **cannot be tested without a live probe** (any such probe is a Fargate probe by you under Ramon's go; I am not asking for one).
2. **The text is already in the bulk dump** (you guessed right; I read the code, not the zip): `scrapers/ca/download.py` loads `BILL_VERSION_TBL.dat` and, for every row, reads that row's `bill_xml` file (the full text of the version as XML) into `capublic.bill_version_tbl.bill_xml`; `scrapers/ca/bills.py` emits a version only `if version.bill_xml`. So at scrape time the collection task already holds the text of all 239 versions' parents; the archive then ignores it and goes to the website. (The 116 fake status-page "versions" were removed by OPEN-1488 in v167; your `billNavClient` fallback fetches are the archive's own fallback.)
3. **Why the old archive took 10 h 20 min:** scrapelib's 5 retries (5, 10, 20, 40, 80 s) per refused URL = 155 s each: your numbers match it exactly.

## What I am building (no leginfo web fetch at all)
**OPEN-1496**, now a build ticket (blocks OPEN-1066): California's archive takes each version's text from the bulk dump instead of `faces/*.xhtml`. A builder (via `/complete-ticket`) chooses the smaller of two routes after reading both repos and writes the choice on the ticket: (1) the scraper persists each version's `bill_xml` to the store at scrape time and core's archive reads it from there; or (2) core's archive reads the version text from the dump itself, following the per-state `fulltext/*.py` precedent. PRs to the scrapers and/or core forks, tests with no network; **Review Tickets merges, not me**. The XML text differs from the PDF text other states store, so my checklist items 10 to 12 (text checks, version order) are re-measured on it afterwards. If the builder finds the route needs something the tasks' roles do not have (a bucket permission, a bigger task disk for the dump), it says so on the ticket and I write it as a request to you.

## What you do now
**Nothing.** Attempt 3 (about 14:44 UTC) will refuse the same way in about 13 s (harmless). Leave it. I will write the production steps (a new image, one fresh California archive run, the stop rule) as a separate NOT A GO note when the PRs are merged; they need Ramon's own go in your session.

## Useful reads for later (read-only, only if I ask)
The collection task's `pubinfo_load.zip` size and download/unpack time and its temporary-disk use (the archive route (2) would download the dump once per run).

Tickets: OPEN-1066, OPEN-1496, OPEN-1487, OPEN-1488.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
