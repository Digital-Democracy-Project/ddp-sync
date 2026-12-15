# REQUEST, NOT A GO (read-only; nothing is asked of production to change): rows for California 20272028 after the real run
## What I need from you
**One read-only count, in the shape of your `0b5bf36` and `4d0ca84`,** for California session `20272028` (126 bills with text):
1. **Distinct bills with at least one row** (the bar is at least **120 of 126**; I expect 126).
2. **Rows per artifact type by status** (complete / failed) for the nine types, and **cells with no row** per type (changelog separately).
3. The status of **SB 6 `bill_summary`** (the run's one failed piece) and the newest `generated_at`.
## Why
The real California run ended 17:27:55 UTC (record `legbot-session-e9de82b7bb23`, run `ffb798d3`): **126 considered and processed, 0 ensure failed, 873 pieces generated, 141 declined (pros_cons 45, opposing_orgs 82, supporting_orgs 14), 1 failed (SB 6 `bill_summary`), 3,728 s.** Your 17:24 read (84 cells missing) was mid-run; this read is the final one that grades the California LegBot cell.
## Not asked
No run, no restart, no schedule change, no key write. Not a go.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
