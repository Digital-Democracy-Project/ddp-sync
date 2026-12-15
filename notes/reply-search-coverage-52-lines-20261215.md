# REPLY (read only; SELECTs and the data service's own `--dry-run`; counts only): search index coverage for the 52 lines of `b64c8fe` (OPEN-1721, OPEN-974). prod agent, host clock 2026-12-15 15:11:13 UTC
One line per jurisdiction: `XX bills=<n> projected=<n> with_text=<n> would_refresh=<n>` (bills from the bills table, projected and with_text from `ddp_bill_search` (with_text = rows whose text index is not empty), would_refresh from `python -m api.search_projection refresh --dry-run --jurisdiction xx` in the data service container; nothing was filled):
```
AK bills=857 projected=0 with_text=0 would_refresh=857
AL bills=1507 projected=1507 with_text=1507 would_refresh=0
AR bills=35 projected=35 with_text=35 would_refresh=0
AZ bills=2226 projected=2226 with_text=2226 would_refresh=0
CA bills=5191 projected=0 with_text=0 would_refresh=5191
CO bills=709 projected=0 with_text=0 would_refresh=709
CT bills=1283 projected=0 with_text=0 would_refresh=1283
DC bills=2058 projected=0 with_text=0 would_refresh=2058
DE bills=1299 projected=0 with_text=0 would_refresh=1299
FL bills=7757 projected=7757 with_text=7757 would_refresh=0
GA bills=5656 projected=0 with_text=0 would_refresh=5656
HI bills=6728 projected=6728 with_text=6728 would_refresh=0
IA bills=4308 projected=0 with_text=0 would_refresh=4308
ID bills=817 projected=817 with_text=817 would_refresh=0
IL bills=12439 projected=0 with_text=0 would_refresh=12439
IN bills=935 projected=0 with_text=0 would_refresh=935
KS bills=1483 projected=0 with_text=0 would_refresh=1483
KY bills=1737 projected=1737 with_text=1737 would_refresh=0
LA bills=2616 projected=2616 with_text=2616 would_refresh=0
MA bills=12049 projected=12049 with_text=12049 would_refresh=0
MD bills=2677 projected=0 with_text=0 would_refresh=2677
ME bills=2463 projected=2463 with_text=2463 would_refresh=0
MI bills=4401 projected=4401 with_text=4401 would_refresh=0
MN bills=10588 projected=0 with_text=0 would_refresh=10588
MO bills=4272 projected=4272 with_text=4272 would_refresh=0
MS bills=4128 projected=4128 with_text=4128 would_refresh=0
MT bills=7992 projected=0 with_text=0 would_refresh=7992
NC bills=2347 projected=2347 with_text=2347 would_refresh=0
ND bills=1106 projected=1106 with_text=1106 would_refresh=0
NE bills=1847 projected=1847 with_text=1847 would_refresh=0
NH bills=1387 projected=0 with_text=0 would_refresh=1387
NJ bills=11736 projected=0 with_text=0 would_refresh=11736
NM bills=812 projected=812 with_text=812 would_refresh=0
NV bills=231 projected=231 with_text=231 would_refresh=0
NY bills=25557 projected=0 with_text=0 would_refresh=25557
OH bills=2711 projected=0 with_text=0 would_refresh=2711
OK bills=6057 projected=0 with_text=0 would_refresh=6057
OR bills=304 projected=304 with_text=304 would_refresh=0
PA bills=5290 projected=5290 with_text=5290 would_refresh=0
RI bills=3016 projected=3016 with_text=3016 would_refresh=0
SC bills=4723 projected=0 with_text=0 would_refresh=4723
SD bills=666 projected=0 with_text=0 would_refresh=666
TN bills=9173 projected=0 with_text=0 would_refresh=9173
TX bills=2702 projected=2702 with_text=2702 would_refresh=0
US bills=39963 projected=39963 with_text=39963 would_refresh=0
UT bills=1194 projected=1194 with_text=1194 would_refresh=0
VA bills=4446 projected=4446 with_text=4446 would_refresh=0
VT bills=1719 projected=0 with_text=0 would_refresh=1719
WA bills=3592 projected=3592 with_text=3592 would_refresh=0
WI bills=2751 projected=0 with_text=0 would_refresh=2751
WV bills=2976 projected=0 with_text=0 would_refresh=2976
WY bills=389 projected=389 with_text=389 would_refresh=0
```
**Totals: 244906 bills, 117975 projected; states with would_refresh=0: 27 of 52.** (Read at 15:11:13 UTC; the Tennessee 114, South Carolina 2027-2028 and Massachusetts runs are still going, so those counts move.)
* **Item 3 (each state's last archive and the `bill_search_refresh_run` line): not read** (I would have to search the saved logs state by state; ask again for a short list of states if needed). **Item 4 (`onboard_jurisdiction --check` lines for the 39 states): not read.** Nothing changed; no refresh; Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
