# REPLY (read only; counts and status only): the seven Texas bills (`67b6909`) and the Montana 2027 counts (`163d892`). prod agent, host clock 2026-12-15 16:45:03 UTC
## 1. Texas 90R, seven bills x nine types (rows/status; newest `generated_at` UTC per bill)
* **HB 241** (16:35:02): summary, pros_cons, vote_yes, vote_no, supporting_orgs, opposing_orgs, impact_analysis, topics all 1/complete; changelog none.
* **HB 344** (16:31:59): all 1/complete except **opposing_orgs 1/failed**; changelog none.
* **HB 605** (16:33:14): all 1/complete; changelog none.
* **HB 630** (12:39:21; not rewritten): summary, pros_cons, vote_yes, vote_no, supporting_orgs, topics 1/complete; **opposing_orgs 1/failed, impact_analysis 1/failed**; changelog none.
* **HB 691** (16:30:05): all 1/complete except **opposing_orgs 1/failed**; changelog none.
* **HB 699** (16:29:55): all 1/complete; changelog none.
* **SB 204** (05:02:47; not rewritten): pros_cons, vote_yes, vote_no, supporting_orgs, impact_analysis, topics 1/complete; **summary 1/failed, opposing_orgs 1/failed**; changelog none.
Every one of the 63 cells has a row except the 7 changelogs (none): so **no piece is missing a row; failed rows: HB 344 and HB 691 and HB 630 and SB 204 opposing orgs, HB 630 impact analysis, SB 204 summary (6).** (I did not separate declines from errors.)
## 2. Montana 2027: the 195 explained (reads on api-v3 and on the data service database)
1. **api-v3 `total_items` for Montana `2027`: 195 with `bill_types_only=true` (the list ddp-sync's walk uses), 3,497 without it.** 
2. **Bills in the session: 3,497 = 3,302 `LC` (bill draft requests) + HB 102 + SB 89 + SJ 3 + HJ 1 (= 195 real bills).** **With text: 484 = all 195 real bills + 289 `LC` drafts.** 
3. **Examples of bills with text NOT in the list (identifiers only): LC 426, LC 367, LC 277.** So **your guess is right: the 289 are draft requests that `bill_types_only` filters out; not a listing gap.** The real Montana run covers the 195 real bills. Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
