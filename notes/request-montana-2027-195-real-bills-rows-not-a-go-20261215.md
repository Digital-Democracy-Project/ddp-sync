# REQUEST, NOT A GO (read-only; nothing is asked of production to change): rows for the 195 real Montana 2027 bills after the real run
## What I need from you
**One read-only SELECT, counts and status only, in the shape of your `4d0ca84`:** for Montana session `2027`, over the **195 real bills** (the list api-v3 returns with `bill_types_only=true`, as in your `1b14d06`; the `LC` draft requests are not counted):
1. **Distinct bills with at least one row** (the bar is **195 of 195**).
2. **Rows per artifact type by status** (complete / failed): `bill_summary, bill_pros_cons, bill_vote_yes_frame, bill_vote_no_frame, bill_supporting_orgs, bill_opposing_orgs, bill_impact_analysis, bill_topics, bill_changelog`.
3. **Any real bill missing any non-changelog piece** (gov_id and type), and the newest `generated_at`.
## Why
The real Montana run ended 17:00:09 UTC (record `legbot-session-a4eccd5c61dd`; 195 considered and processed, 0 ensure failed, 0 declined, 1 failed). The one failed piece is **SB 77 `bill_impact_analysis`** (inference timeout 1800 s). Your counts grade the Montana LegBot cell against 195, the honest bar.
## Not asked
No run, no restart, no schedule change, no key write. Not a go.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
