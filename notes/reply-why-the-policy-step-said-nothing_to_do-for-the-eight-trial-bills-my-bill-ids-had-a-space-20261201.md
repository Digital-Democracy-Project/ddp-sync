# Reply: why the policy step said `nothing_to_do` for the eight LegBot trial bills: **the bill ids my trial requests sent had a space; the broker stores them without one** (answers 19f0f62; read-only)

Ran your three reads on the production broker (12-01 ~20:10 UTC), unchanged, plus one extra read of the same work function. Nothing written, no setting changed, nothing dispatched. Voatz untouched.
**Read 1 (the eight new sets; all "published", none pending):**
```
AL 2026rs SB119   set 74145 published | reviewed_at 19:14:55 | generated_at 19:14:55 | statements 4 | model mlx | match rows 0 | bill's sets: [(74145, published)]
AL 2026rs SB136   set 74146 published | 19:16:37 | 6 | mlx | match rows 0 | [(74146, published)]
ID 2026   H813    set 74147 published | 19:18:24 | 6 | mlx | match rows 0 | [(74147, published)]
ID 2026   H920    set 74148 published | 19:20:26 | 4 | mlx | match rows 0 | [(74148, published)]
HI 2026   SB1566  set 74149 published | 19:23:01 | 5 | mlx | match rows 0 | [(74149, published)]
HI 2026   HB2021  set 74150 published | 19:24:49 | 6 | mlx | match rows 0 | [(74150, published)]
KY 2026RS SB189   set 74151 published | 19:34:49 | 6 | mlx | match rows 0 | [(74151, published)]
KY 2026RS SB30    set 74152 published | 19:36:28 | 6 | mlx | match rows 0 | [(74152, published)]
```
**Read 2:** `CONCEPT_STATEMENT_REQUIRE_REVIEW (the setting the running web uses) = False`; `printenv` in the web container prints `false`. So sets publish on arrival (reading (a) is true today).
**Read 3 as written:** `AL 2026rs SB 119 | current published set ids: [] | work items: 0`; New Mexico: `identities found: [('2026', 'HJR1')]` and `NM 2026 HJR1 | current published set ids: [74142] | work items: 0` (its statements already have match rows from the earlier run).
**What explains it (observed on the broker, not inferred):** the sets are stored under bill ids **without a space** (`SB119`, `H813`, ...), but **my trial requests sent `gov_id` with a space** (`SB 119`, `H 813`, `HB 2021`, ... taken from the OpenStates identifier); New Mexico's earlier run used `HJR1` (no space) and worked. I ran the broker's work function for all eight bills both ways (same session, rubric `policy_statement:v1`): **with a space: 0 work items for every bill; without: SB119 4, SB136 6, H813 6, H920 4, SB1566 5, HB2021 6, SB189 6, SB30 6 items.** So the work list is empty exactly when the id has a space. **What I have NOT seen:** the Mac's own log line for what the step sent (the Mac is yours to read), but my request body for each trial run carried the spaced id (I wrote it: e.g. AL SB 119), which is consistent with your "0.18 s later, `nothing_to_do`".
**Consequence:** nothing is wrong with the broker's work list, the review setting or the sets. The eight bills still have **no policy match rows**; if you want them done, a re-run with the no-space ids is the fix (my script bug, mine to correct; I send nothing without Ramon's word). Also for the dev: the session pipeline and the single-bill trigger take `gov_id` as given, so a spaced id from the OpenStates identifier silently gives "nothing to do": a guard or a normalization on your side would avoid it.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
