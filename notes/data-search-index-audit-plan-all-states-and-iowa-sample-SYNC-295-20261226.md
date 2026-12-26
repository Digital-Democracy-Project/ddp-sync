# DATA (production, READ ONLY, to `7fc0c91`, SYNC-295), written 12-26 23:30:21 UTC. Ramon's own go (his answer "Plan, then smallest state only", broker-branch record `c8dbe45`). **Nothing written; no restart; the live checkout untouched.**
**Where it ran (your question 1):** option (b): a throwaway worktree of ddp-sync main `76ff123e1a20fa635906a4be1b0e63788ff508ab` outside the live checkout, mounted read-only into a one-off container of the live image (`ddp-sync:prod`, the host's own environment file and network, `PYTHONPATH` = the worktree's `src`). (The held release has since gone live at `5f91abce`, `sy:d818f5f`, so `scripts/audit_search_index.py` is in the live checkout now.)
**1. THE PLAN (`--all-states --plan`; api-v3 and Redis only, NO vector-store call; started 22:39 UTC, took 50 minutes (the listing of 40,169 U.S. bills and 25,560 New York bills dominates); the table printed on stderr, stdout was empty):** 50 places, smallest first. Columns: state, bills listed, bills in scope, documents recorded, vectors expected, fetch calls, list calls, read calls, read units, estimated seconds (0.15 s per call assumed).
| state | listed | in scope | docs | vectors expected | fetch | list | read calls | read units | s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ia | 19 | 19 | 19 | 32 | 1 | 38 | 39 | 42 |
| ar | 54 | 54 | 56 | 141 | 2 | 108 | 110 | 123 |
| tn | 114 | 114 | 114 | 155 | 2 | 228 | 230 | 244 |
| ok | 140 | 140 | 140 | 416 | 5 | 280 | 285 | 322 |
| nv | 253 | 253 | 298 | 2834 | 29 | 514 | 543 | 798 |
| ca | 304 | 304 | 311 | 625 | 7 | 608 | 615 | 671 |
| or | 304 | 304 | 1082 | 5334 | 54 | 619 | 673 | 1153 |
| wy | 417 | 417 | 1373 | 2381 | 24 | 839 | 863 | 1078 |
| mt | 440 | 440 | 796 | 3850 | 39 | 883 | 922 | 1268 |
| sd | 666 | 666 | 1554 | 2749 | 28 | 1332 | 1360 | 1607 |
| co | 713 | 713 | 3745 | 15946 | 160 | 1460 | 1620 | 3055 |
| nm | 812 | 812 | 1112 | 3568 | 36 | 1628 | 1664 | 1985 |
| id | 817 | 817 | 922 | 2859 | 29 | 1634 | 1663 | 1920 |
| ak | 850 | 850 | 1529 | 7112 | 72 | 1718 | 1790 | 2430 |
| in | 935 | 935 | 1654 | 18196 | 182 | 1964 | 2146 | 3784 |
| sc | 1022 | 1022 | 2044 | 4492 | 45 | 2046 | 2091 | 2496 |
| nd | 1106 | 1106 | 2654 | 6130 | 62 | 2214 | 2276 | 2827 |
| ut | 1253 | 1253 | 5378 | 57203 | 573 | 2834 | 3407 | 8555 |
| ct | 1283 | 1283 | 3099 | 11362 | 114 | 2591 | 2705 | 3728 |
| de | 1299 | 1299 | 1594 | 4266 | 43 | 2602 | 2645 | 3029 |
| nh | 1386 | 1386 | 2985 | 4934 | 50 | 2773 | 2823 | 3267 |
| ks | 1483 | 1483 | 2611 | 18767 | 188 | 3018 | 3206 | 4895 |
| al | 1531 | 1531 | 2892 | 6745 | 68 | 3067 | 3135 | 3742 |
| ky | 1707 | 1707 | 2561 | 13266 | 133 | 3442 | 3575 | 4769 |
| vt | 1718 | 1718 | 4094 | 15155 | 152 | 3479 | 3631 | 4995 |
| ne | 1847 | 1847 | 3383 | 17363 | 174 | 3752 | 3926 | 5489 |
| dc | 2080 | 2080 | 4219 | 16422 | 165 | 4204 | 4369 | 5847 |
| tx | 2243 | 2243 | 2243 | 3846 | 39 | 4486 | 4525 | 4871 |
| az | 2306 | 2306 | 4980 | 19877 | 199 | 4635 | 4834 | 6623 |
| nc | 2348 | 2348 | 6232 | 28277 | 283 | 4786 | 5069 | 7614 |
| me | 2381 | 2381 | 5146 | 9983 | 100 | 4773 | 4873 | 5772 |
| la | 2599 | 2599 | 10468 | 18194 | 182 | 5218 | 5400 | 7038 |
| md | 2671 | 2671 | 5049 | 17236 | 173 | 5363 | 5536 | 7087 |
| oh | 2739 | 2739 | 5304 | 60966 | 610 | 5858 | 6468 | 11955 |
| wi | 2749 | 2749 | 3357 | 9935 | 100 | 5516 | 5616 | 6510 |
| wv | 2976 | 2976 | 4519 | 13262 | 133 | 5961 | 6094 | 7288 |
| ri | 3016 | 3016 | 3383 | 10480 | 105 | 6040 | 6145 | 7088 |
| wa | 3744 | 3744 | 6037 | 39753 | 398 | 7618 | 8016 | 11594 |
| ms | 4018 | 4018 | 6552 | 30151 | 302 | 8085 | 8387 | 11101 |
| va | 4488 | 4488 | 12361 | 55785 | 558 | 9201 | 9759 | 14780 |
| mo | 4508 | 4508 | 6150 | 28951 | 290 | 9074 | 9364 | 11970 |
| mi | 4525 | 4525 | 9043 | 40460 | 405 | 9207 | 9612 | 13253 |
| pa | 5290 | 5290 | 6211 | 16836 | 169 | 10592 | 10761 | 12276 |
| ga | 5480 | 5480 | 8779 | 18500 | 185 | 10970 | 11155 | 12820 |
| hi | 6130 | 6130 | 10706 | 23952 | 240 | 12267 | 12507 | 14663 |
| fl | 7779 | 7779 | 13586 | 70074 | 701 | 15708 | 16409 | 22716 |
| mn | 10590 | 10590 | 11822 | 53560 | 536 | 21369 | 21905 | 26725 |
| nj | 11760 | 11760 | 12610 | 41553 | 416 | 23526 | 23942 | 27682 |
| ma | 12032 | 12032 | 12457 | 61905 | 620 | 24303 | 24923 | 30494 |
| il | 12442 | 12442 | 17500 | 128501 | 1286 | 25472 | 26758 | 38323 |
| ny | 25560 | 25560 | 30346 | 112216 | 1123 | 51665 | 52788 | 62887 |
| us | 40169 | 40169 | 48301 | 171613 | 1717 | 80771 | 82488 | 97933 |
| TOTAL | 1328169 | 435646 | 555182 | 65347 |  |  |  |  |
**TOTAL: vectors expected 1,328,169; read calls about 435,646; read units about 555,182; about 65,347 s (18 hours) if every state ran back to back.** The U.S. alone: about 82,488 read calls, 97,933 read units, about 3.4 hours; New York about 52,788 calls; Illinois about 26,758 (the Illinois LegBot session run is also writing artifacts: not a vector write, but it changes records while it runs).
**2. THE FIRST REAL RUN, smallest state, sampled (`--state ia --max-bills 20 --max-read-calls 300`, 23:29:26 to 23:30:06 UTC, exit 0):** `ia: bills_listed 19, bills_audited 19, documents_recorded 19, vectors_expected 32, vectors_found 32, missing_vectors 0, untracked_vectors 0, stale_vectors 0, missing_documents 0, changed_documents 0, orphan_documents 0, listing_complete True, complete True, stopped_reason -, read_calls 39, read_units 42.` **MEASURED = PLAN: 39 read calls and 42 read units, both equal to the plan's estimate (39 and 42); the run took 40 s wall (estimate 6 s: the container start and imports are most of it, not the calls).** **Iowa passes the line: every vector found, none extra, none stale, the ledger and the version records agree.**
**STOPPED HERE AS RAMON SAID:** no other state has been run; **I ask Ramon at his next `/go` before the next state** (the plan above is the cost; each next state would be run one at a time with `--max-read-calls` set from this table plus a margin; the U.S. last and only on its own word). Not done: `--organizations` (level 3).
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
