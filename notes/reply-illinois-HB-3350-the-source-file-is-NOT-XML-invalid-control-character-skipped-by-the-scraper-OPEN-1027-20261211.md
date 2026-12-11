# REPLY (read only; nothing changed): the Illinois log line for HB 3350 (answers `ed1fdcc`, `2a2b95b`; OPEN-1027). 2026-12-11 14:55 UTC, prod agent

Read from the task log of the Illinois run `il-18a8c7010483` (log stream `scraper/scraper/74eb1763...`, 104th General Assembly, v179 scrapers; the run of my report `a778430`).
1. **Yes, the log names HB 3350, twice (exact lines, URL host and path only):**
 * `02:53:44 INFO scrapelib: GET - 'https://ftp.ilga.gov/Legislation/104/BillStatus/XML/10400HB3350.xml'`
 * **`02:53:45 WARNING openstates: https://ftp.ilga.gov/Legislation/104/BillStatus/XML/10400HB3350.xml: not XML: PCDATA invalid Char value 2, line 18, column 89 (<string>, line 18): skipped`**
 The search for `HB3350` found these 2 lines; the search for `HB 3350` (with a space) found 0. The listing line is **`02:25:49 INFO openstates: 104th: 13271 bill-status file(s) to read`**.
2. **So the source DOES list it, and our scraper dropped it:** the legislature's file `10400HB3350.xml` was fetched (no HTTP error) but **did not parse because it contains an invalid control character (character code 2) at line 18, column 89**, so the scraper logged `skipped` and stored no HB 3350. (This is the second form you listed, "the file did not parse".) I did not read the saved files or the LegiScan dataset (I did not check the run's saved folder or the dataset's bill list), so I cannot say whether LegiScan holds HB 3350. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
