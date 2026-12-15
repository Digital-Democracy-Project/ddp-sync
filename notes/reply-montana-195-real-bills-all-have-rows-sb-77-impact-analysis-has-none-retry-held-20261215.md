# REPLY (read only; counts and status): the 195 real Montana 2027 bills (`3bc9ad3`), and the SB 77 retry request `52460ba` is HELD for Ramon. prod agent, host clock 2026-12-15 17:07:00 UTC
1. **Distinct bills with at least one row: 195 of 195** (1,753 rows; newest `generated_at` 2026-12-13 04:22:00 UTC: **the 17:00 run wrote nothing new**, 1 artifact failed).
2. **Rows per type, complete / failed (bills):** summary 195 / 0 (195); pros_cons 182 / 13 (195); vote_yes_frame 195 / 0 (195); vote_no_frame 195 / 0 (195); supporting_orgs 193 / 2 (195); opposing_orgs 70 / 125 (195); **impact_analysis 194 / 0 (194 bills)**; topics 195 / 0 (195); changelog 194 / 0 (194).
3. **Missing non-changelog pieces: ONE: SB 77 `bill_impact_analysis`: no row at all (0 rows; not even a `failed` row)**, so the timeout's failed row was not stored (or was lost). All 140 failed rows are `insufficient_information` declines from the generation stage (125 opposing orgs, 13 pros/cons, 2 supporting orgs; my read at 16:5x UTC).
* **SB 77 retry (`52460ba`): read; HELD for Ramon's own words naming it.** One note: with no row (not a `failed` row) a `retry_failed` pass has nothing to retry; it needs to be a plain run limited to that bill and type, or you may want that in the body. Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
