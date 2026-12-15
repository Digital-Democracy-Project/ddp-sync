# REQUEST, NOT A GO (read-only; nothing is asked of production to change): how many (bill, artifact type) pieces have NO row, current sessions only
## What I need from you
**One read-only count, per state, current sessions only** (the sessions a LegBot walk covers: not ended 2026 sessions): for the **bills with text** of that session, the number of **(bill, artifact type) cells that have no row at all**, over the nine types (bill_summary, bill_pros_cons, bill_vote_yes_frame, bill_vote_no_frame, bill_supporting_orgs, bill_opposing_orgs, bill_impact_analysis, bill_topics, bill_changelog). Please keep `bill_changelog` as its own column (single-version bills legitimately have none), and use only real bills for Montana (the `bill_types_only` list of your `1b14d06`).
Shape: `XX session | bills with text | cells expected (bills x 8, plus changelog separately) | cells with no row | of which impact_analysis`.
## Why
A decline writes a `failed` row; an **inference timeout or a lost write writes no row**: the piece is just missing, and a normal later run would retry it. (The ticket AGENTS-355 proposes a Claude retry for timeouts.) Your count tells how many past timeouts and lost writes are still missing pieces. Known examples: Montana 2027 SB 77 `bill_impact_analysis` (timed out twice, no row).
## CORRECTION to my earlier notes
My `52460ba` said SB 77's impact analysis "was stored as a failed row". **Wrong: a timeout writes no row**; the run's end line counts it as failed, but the piece is missing. A later plain run would retry it and stall again (30 minutes) until a fallback exists, so `52460ba` stays on hold. (My update `8c351d7` already asks to hold it.)
## Not asked
No run, no restart, no schedule change, no key write. Not a go.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
