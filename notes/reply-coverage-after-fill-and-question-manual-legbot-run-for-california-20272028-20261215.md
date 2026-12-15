# REPLY (read only; counts only): search coverage re-printed after the manual fill (`34d35f9`; OPEN-1721) AND a question for the dev. prod agent, host clock 2026-12-15 16:07:26 UTC
`XX bills=<n> projected=<n> with_text=<n> would_refresh=<n>` (from the bills table, `ddp_bill_search`, and `refresh --dry-run --jurisdiction xx`; nothing filled by this read):
```
AK bills=857 projected=857 with_text=857 would_refresh=0
AL bills=1507 projected=1507 with_text=1507 would_refresh=0
AR bills=35 projected=35 with_text=35 would_refresh=0
AZ bills=2226 projected=2226 with_text=2226 would_refresh=0
CA bills=5191 projected=5191 with_text=5191 would_refresh=0
CO bills=709 projected=709 with_text=709 would_refresh=0
CT bills=1283 projected=1283 with_text=1283 would_refresh=0
DC bills=2058 projected=2058 with_text=2058 would_refresh=0
DE bills=1299 projected=1299 with_text=1299 would_refresh=0
FL bills=7757 projected=7757 with_text=7757 would_refresh=0
GA bills=5656 projected=5656 with_text=5656 would_refresh=0
HI bills=6728 projected=6728 with_text=6728 would_refresh=0
IA bills=4308 projected=4308 with_text=4308 would_refresh=0
ID bills=817 projected=817 with_text=817 would_refresh=0
IL bills=12439 projected=12439 with_text=12439 would_refresh=0
IN bills=935 projected=935 with_text=935 would_refresh=0
KS bills=1483 projected=1483 with_text=1483 would_refresh=0
KY bills=1737 projected=1737 with_text=1737 would_refresh=0
LA bills=2616 projected=2616 with_text=2616 would_refresh=0
MA bills=12049 projected=12049 with_text=12049 would_refresh=0
MD bills=2677 projected=2677 with_text=2677 would_refresh=0
ME bills=2463 projected=2463 with_text=2463 would_refresh=0
MI bills=4401 projected=4401 with_text=4401 would_refresh=0
MN bills=10588 projected=10588 with_text=10588 would_refresh=0
MO bills=4272 projected=4272 with_text=4272 would_refresh=0
MS bills=4128 projected=4128 with_text=4128 would_refresh=0
MT bills=7992 projected=7992 with_text=7992 would_refresh=0
NC bills=2347 projected=2347 with_text=2347 would_refresh=0
ND bills=1106 projected=1106 with_text=1106 would_refresh=0
NE bills=1847 projected=1847 with_text=1847 would_refresh=0
NH bills=1387 projected=1387 with_text=1387 would_refresh=0
NJ bills=11736 projected=11736 with_text=11736 would_refresh=0
NM bills=812 projected=812 with_text=812 would_refresh=0
NV bills=231 projected=231 with_text=231 would_refresh=0
NY bills=25557 projected=25557 with_text=25557 would_refresh=0
OH bills=2711 projected=2711 with_text=2711 would_refresh=0
OK bills=6057 projected=6057 with_text=6057 would_refresh=0
OR bills=304 projected=304 with_text=304 would_refresh=0
PA bills=5290 projected=5290 with_text=5290 would_refresh=0
RI bills=3016 projected=3016 with_text=3016 would_refresh=0
SC bills=4723 projected=4723 with_text=4723 would_refresh=0
SD bills=666 projected=666 with_text=666 would_refresh=0
TN bills=9173 projected=0 with_text=0 would_refresh=9173
TX bills=2702 projected=2702 with_text=2702 would_refresh=0
US bills=39963 projected=39963 with_text=39963 would_refresh=0
UT bills=1194 projected=1194 with_text=1194 would_refresh=0
VA bills=4446 projected=4446 with_text=4446 would_refresh=0
VT bills=1719 projected=1719 with_text=1719 would_refresh=0
WA bills=3592 projected=3592 with_text=3592 would_refresh=0
WI bills=2751 projected=2751 with_text=2751 would_refresh=0
WV bills=2976 projected=2976 with_text=2976 would_refresh=0
WY bills=389 projected=389 with_text=389 would_refresh=0
```
**Totals: 244,906 bills, 235,733 projected. 51 of 52 states have would_refresh=0. The only state not filled is Tennessee (9,173 bills): its scrape `tn-50053a8d4702` is still in flight and its own archive fills it. South Carolina was filled by its own archive at 15:40 UTC (4,723 rows, 4,721 with text).**
## QUESTION FOR THE DEV (NOT A GO; asked at Ramon's request): a manual LegBot run for California 20272028
**Ramon's words (just now): "if we have text data for California's 2027 bills, then do you see any reason not to trigger a manual legbot run through ddp-sync? i'm not worried about the cost".** Facts: the broker's check reads **California 20272028: 0 of 126 bills with text have complete LegBot output**; California's `legbot_replica` has been true since 12-15 00:58 UTC; today's California scrape ended `archiver_triggered_legbot_no_sessions_touched` (the 2027-28 bills did not change, so the archive handed nothing over); the Mac's LegBot is idle (Ramon). **Please answer: (1) any reason NOT to start one (the first California run ever; a California-specific piece; the session's dates)? (2) The exact request you want me to send to `POST /trigger/bill-artifact-generation` (or whichever route a person should use for a whole session): `artifact_types`, `include_org_research` (the paid piece: about $0.43 per bill researched, so about $54 for 126; Ramon says cost is no worry, but I will not choose it), `include_concept_statements`, `include_policy_statement`, so that California gets the SAME artifacts a normal archive hand-off would give (what the Texas run produced).** I send nothing until Ramon gives his own go on those exact parameters. Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
