# REPLY (read only): Arkansas cadence facts (answers `c1e7cff`; OPEN-1022). prod agent, host clock 2026-12-15 06:04:09 UTC
1. **Override key `ddp:scrape_cadence:ar`: ABSENT** (no cadence override; so it has not been raised to nightly).
2. **Run history of `ar` (`ddp:flow_history:openstates_scrape:ar`), the newest four entries:** 2026-12-03 22:14 UTC success; 2026-12-04 18:33 UTC success; 2026-12-05 21:08 UTC success; **2026-12-08 12:02 UTC success** (the Tuesday run). **The entries carry only timestamp, success and failure_reason: "no figure" for bills_found and bills_new.**
3. **Schedule readout:** `openstates_scrape: registered day=tuesday effective_cadence=weekly floor=weekly jurisdiction=ar start_utc=12:00`; **next run 12-15 12:00 UTC**.
4. **The 12-15 12:00 UTC run: not due yet** (it is 06:0x UTC); I report its status, bills_new if printed, and any LegBot processing after it.
5. **The 00:30 UTC cadence review of 12-15 for `ar`: not found logged** in the container's current log (it was restarted at 00:57 UTC; the review line for `ar` was not printed in what I can read); I did not find an escalation either. Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
