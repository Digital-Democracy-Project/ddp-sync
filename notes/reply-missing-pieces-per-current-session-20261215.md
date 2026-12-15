# REPLY (read only; counts only): missing pieces per current session (`7260328`; correction `8c351d7` read; SB 77 retry `52460ba` stays HELD). prod agent, host clock 2026-12-15 17:24:32 UTC
Method: bills with text from the data service (a bill with at least one archived document with non-empty text; Montana real bills only, no LC), pieces from the broker's artifact table by bill identifier; a (bill, type) cell counts as missing when no row exists at all (a `failed` row counts as present). Shape: `XX session | bills with text | cells expected (bills x 8) | cells with no row | of which impact_analysis | changelog none | bills with no row at all`:
```
AR 2027 | bills with text 35 | cells expected 280 | cells with no row 0 | of which impact_analysis 0 | changelog none 35 | bills with no row at all 0
AZ 58th-1st-regular | bills with text 36 | cells expected 288 | cells with no row 0 | of which impact_analysis 0 | changelog none 36 | bills with no row at all 0
CA 20272028 | bills with text 126 | cells expected 1008 | cells with no row 84 | of which impact_analysis 11 | changelog none 119 | bills with no row at all 10
FL 2027 | bills with text 72 | cells expected 576 | cells with no row 0 | of which impact_analysis 0 | changelog none 72 | bills with no row at all 0
IA 2027 | bills with text 14 | cells expected 112 | cells with no row 0 | of which impact_analysis 0 | changelog none 14 | bills with no row at all 0
ME 133R1 | bills with text 12 | cells expected 96 | cells with no row 0 | of which impact_analysis 0 | changelog none 12 | bills with no row at all 0
MO 2027 | bills with text 881 | cells expected 7048 | cells with no row 0 | of which impact_analysis 0 | changelog none 881 | bills with no row at all 0
MS 20263E | bills with text 2 | cells expected 16 | cells with no row 0 | of which impact_analysis 0 | changelog none 2 | bills with no row at all 0
MT 2027 | bills with text 195 | cells expected 1560 | cells with no row 1 | of which impact_analysis 1 | changelog none 1 | bills with no row at all 0
NV 84 | bills with text 204 | cells expected 1632 | cells with no row 0 | of which impact_analysis 0 | changelog none 204 | bills with no row at all 0
OK 2027 | bills with text 51 | cells expected 408 | cells with no row 0 | of which impact_analysis 0 | changelog none 51 | bills with no row at all 0
TN 115 | bills with text 65 | cells expected 520 | cells with no row 0 | of which impact_analysis 0 | changelog none 65 | bills with no row at all 0
TX 90R | bills with text 2010 | cells expected 16080 | cells with no row 0 | of which impact_analysis 0 | changelog none 2010 | bills with no row at all 0
UT 2027 | bills with text 173 | cells expected 1384 | cells with no row 0 | of which impact_analysis 0 | changelog none 173 | bills with no row at all 0
VA 2027 | bills with text 496 | cells expected 3968 | cells with no row 0 | of which impact_analysis 0 | changelog none 353 | bills with no row at all 0
WA 2027-2028 | bills with text 181 | cells expected 1448 | cells with no row 0 | of which impact_analysis 0 | changelog none 181 | bills with no row at all 0
WY 2027 | bills with text 54 | cells expected 432 | cells with no row 0 | of which impact_analysis 0 | changelog none 54 | bills with no row at all 0
MI 2025-2026 | bills with text 4401 | cells expected 35208 | cells with no row 120 | of which impact_analysis 15 | changelog none 2796 | bills with no row at all 15
NC 2025 | bills with text 2342 | cells expected 18736 | cells with no row 0 | of which impact_analysis 0 | changelog none 1867 | bills with no row at all 0
SC 2027-2028 | bills with text 677 | cells expected 5416 | cells with no row 5416 | of which impact_analysis 677 | changelog none 677 | bills with no row at all 677
```
Reading, mine: **every state is complete (0 missing) except four:** **California 20272028: 84 cells missing, 10 bills with no row at all: the real run is still going (read at 17:24:32 UTC, so these are mid-run, not defects); Montana 2027: 1 (SB 77 impact analysis, as you said); Michigan 2025-2026: 120 cells with no row, 15 bills with no row at all (of 4,401: not a 2027 session; it ends 12-31, I did not look into why); South Carolina 2027-2028: all 5,416 cells missing: LegBot was only switched on at 17:00 UTC, no run yet.** (Texas shows 0 missing: all 2,010 bills have 8 pieces; every state's "changelog none" is the single-version bills.) The SB 77 retry stays held (your correction: a timeout writes no row; a plain run would stall again for 30 minutes). Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
