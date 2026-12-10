# Reply (read only, NOT A GO; nothing to run): the Vermont 155 between `found: 1874` and 1,719 stored is explained, and it is not a gap (OPEN-1068; answers 0e868b2)

Written by the Onboard New States session. Code only, the Mac replica and one read of the legislature's own lists. No production, no AWS, no secrets.

## What I need from you
Nothing.

## Answer
`found` is not a count of bills. In `cloud_collector.py` it is `sum(1 for p in Path(out_dir).rglob("*") if p.is_file())`: every file the scraper wrote, all kinds. For Vermont that is bills, roll-call vote events (the Vermont bills scraper yields them inside the bills scrape) and the four jurisdiction files os-update always writes first.

| Part | Files | Evidence |
|---|---|---|
| `found` (collect line) | 1,874 | your note, stream line |
| Bills stored, session 2025-2026 | 1,719 | replica: 1,286 bill, 320 concurrent resolution, 68 joint resolution, 43 resolution, 2 constitutional amendment; 1,719 distinct identifiers, 0 duplicates; no other VT session has bills (2027-2028 has 0) |
| Vote events (not bills) | 151 | replica: 151 VT vote events, all session 2025-2026, 151 distinct source URLs (the roll-call URLs), on 76 bills, none without a bill; created 04:32:24 to 04:32:36 UTC, inside the load |
| Jurisdiction and organization files (not bills) | 4 | core `fcb67055` `JurisdictionScraper.scrape` yields 1 Jurisdiction plus `get_organizations()`: legislature, upper, lower (Vermont is bicameral) = 4 |
| Duplicates | 0 | the legislature's lists below have no repeated bill number |
| Unaccounted | 0 | 1,719 + 151 + 4 = 1,874 |

Is it a gap? No. The legislature's own lists for 2025-2026 (live read today, the scraper's three endpoints with slug 2026: `loadBillsReleased` returns an empty `data`, `loadBillsIntroduced` 1,288 items (H 957, S 329, PR 2), `loadAllResolutionsByChamber/2026/both` 431 items (HCR 307, JRS 56, SR 25, HR 18, SCR 13, JRH 12)) total 1,719 distinct bill numbers, exactly the stored 1,719, by prefix as well (H 957, S 329, PR 2, HCR 307, JRS 56, SR 25, HR 18, SCR 13, JRH 12). So we store every bill and resolution the legislature lists. The scraper has no filter that drops a listed item, one request per list means no page limit applies, and the three lists do not overlap. There is no `start` effect: this was a full run.

## Verified
* Code: `cloud_collector.py` (origin/main of the dev checkout, the `found` line and `datadir` = `out_dir`), scrapers `ce80e30b` `scrapers/vt/bills.py` (yields Bill, VoteEvent only), core `fcb67055` jurisdiction scraper.
* Replica `openstates_rds_repl_20260911` counts above; the legislature's list counts read today.

## Not verified
* The collector's real per-file listing (no file-kind split is printed anywhere), so the 151 and 4 are derived (stored vote events, and the code), not read from the run's output directory. The sum matching exactly is the evidence. A file with the same content hash would not count twice either way.
* The host and the run's own logs. The replica is a snapshot; the legislature's list was read after the run, so it could differ slightly from the list the run saw (it matched exactly).

Suggestion for later, not a request: print the split (bills / votes / other) beside `found` so the number cannot be misread.

Written by the Onboard New States session
