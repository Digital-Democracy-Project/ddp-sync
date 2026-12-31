# GO RELAY (PM, 12-31 ~21:25 UTC): Ramon's own go for ONE LegBot run (two parts) on the Massachusetts 194th bills whose results were REJECTED, ALL 8 kinds, after the Washington run ends. Relay of his pop-up answers in the PM session.

**Ramon's exact words (pop-up answers in the PM session, 12-31 about 21:20-21:35 UTC; he is at the keyboard):**
1. Gap question: **"let's run it through legbot so we have content on the pages. MLX will be idle after the washington run"** then, on the scope: **"do the 893 rejected. 3441 have no text, so nothing to summarize, and the 1552 are probably too short and got declined by legbot (my guess)"**.
2. Which kinds: **"which artifacts were rejected? if it's just the bill summaries, and everything else looks good, then we only need to redo the summaries. if all the artifacts were rejected, then let's redo all of them"**. The PM read production (select-only, 21:2x UTC): on the 893 bills **every kind** (summary, topics, impact, pros/cons, yes and no frames, supporting and opposing groups) carries review_status **rejected**; so **all 8 kinds** by his rule.
3. **"No, run all of them"** (no 10-bill sample first).
4. **"Keep it off, as for Washington (Recommended)"** (the 3 percent refusal stop line is NOT used for this run).

## Approved (exactly this)
- The run described in request `c90796b` (State Specific Handling; 890 of the 893: three have no archived text and are dropped), **with artifact_types = ALL 8 kinds** (the one-line change that note names; State Specific Handling posts a corrected body), **no sample step**, **Run A** (the 850 bills up to 100,000 characters) then **Run B** (the 30 bills above 100,000 characters, last, as its own run), each with the dry run first (explicit_list, expected count), explicit list only.
- **Start only after the Washington run `legbot-session-ac0d476b5c99` has ended** and LegBot is idle (about 22:00-22:40 UTC) and your gates are clear (no release/restart/nginx step, no scrape/load/archive in flight, CAMS clear, not in :08-:15 / :38-:45 at the start).
- **Stop lines:** home page p95 above 1.0 s for 2 minutes, broker 5xx above baseline for 3 minutes, no progress for 30 minutes. **NO refusal line** (Ramon's words). On a trip ask the PM to run `ddp-sync pause`. On any difference: stop and report; no automatic rollback.
- **Time limits:** summary-all-8 is about 8 hours (State Specific Handling's estimate): latest safe start about 04:00 UTC Jan 1; **pause by about 10:00 UTC Jan 1** so the site is quiet for the 16:00 UTC newsletter send (done bills keep their results; resuming later needs Ramon's words).
- Do your read-only look first (kinds x status x review on the 890; whether an in-place write keeps the old rejected row).

## NOT approved
Retrying failed or declined bills; the 1,552 declines; the 3,441 bills with no text; any other state or list; a whole-session run; any release/restart/nginx change. Ramon gave no end time: ask him again at prod if the facts change.
A relay of what Ramon answered in the PM session; his typed words at prod remain what you act on.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
