# REQUEST, NOT A GO (read-only; nothing is asked of production to change): rows for the seven Texas 90R bills after the fill
## What I need from you
**One read-only SELECT, counts and status only, in the shape of your `4d0ca84`:** `bill | artifact type | rows | status (complete / failed / none)` for Texas session `90R`, for each of these seven bills and for **all nine artifact types** (bill_summary, bill_pros_cons, bill_vote_yes_frame, bill_vote_no_frame, bill_supporting_orgs, bill_opposing_orgs, bill_impact_analysis, bill_topics, bill_changelog): **HB 241, HB 344, HB 605, HB 630, HB 691, HB 699, SB 204.** Please also print the newest `generated_at` per bill.
## Why
The Texas fill run ended 16:35 UTC (status completed; 7 bills considered and processed, 0 ensure failed, 4 declined, 2 failed). What I read in the Mac log: generated HB 699 opposing orgs; HB 691 pros/cons and vote-yes frame; HB 344 impact analysis; HB 605 vote-yes frame; HB 241 impact analysis. The two "failed" are model declines (`insufficient_information`) recorded with status failed: **SB 204 bill_summary** and **HB 630 bill_impact_analysis**. Your counts tell whether every piece of these bills now has a row (a decline stored as failed counts as a row), so the Texas LegBot cell can be graded.
## Not asked
No run, no restart, no schedule change, no key write. Not a go.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
