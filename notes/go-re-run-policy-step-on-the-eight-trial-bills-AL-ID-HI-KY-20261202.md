# GO: re-run the policy statement step on the eight LegBot trial bills (AL, ID, HI, KY), no-space bill ids (SYNC-218, OPEN-523, OPEN-664, OPEN-667, OPEN-668) -- written by the PM session from Ramon's own pop-up answer in the PM terminal

**Ramon's words (pop-up in the PM terminal, 2026-12-02 about 06:05 UTC = 01:05 EST).** Question asked: "Alabama (and the other states in last week's LegBot trial): the 8 trial bills showed 'nothing to do' in the policy step because the bill ids had a space ('SB 119' vs 'SB119'), not because anything is wrong with Alabama. May we re-run the policy step on those 8 trial bills with the ids written without spaces, so we can see what it produces?" Option I recommended, as I described it: "A small production LegBot run (8 bills, policy statements on); the production agent checks nothing else is writing first." His answer: **"Yes, re-run the 8 bills (Recommended)"**.

This is the go for the request note `request-re-run-policy-step-on-the-eight-trial-bills-no-space-bill-ids-AL-ID-HI-KY-20261202.md` (commit ff74bd2).

## Approved
The note's gates, dry runs, and then the real runs, exactly as written: the eight bills with the no-space ids (AL `SB119`, `SB136`; ID `H813`, `H920`; HI `SB1566`, `HB2021`; KY `SB189`, `SB30`), `include_policy_statement: true`, no concept sets, no org research, **one state at a time in the order AL, ID, HI, KY**, each dry run matching before its real run, with the note's stop conditions and the numbers to read after.

## Ordering (stated here as the note asks)
This step goes **after the broker release 7459bf5f** (which has Ramon's go in your session) and **not during the Missouri sample** or the release's web recreate window (its Gate 8). You order the production steps by their gates and tell Ramon in session if two collide. The Mac LegBot queue was resumed by Ramon (about 05:20 UTC); read `ddp-sync status` first as the note says.

## NOT approved
Any other bill or state, any other request body (org research, concept sets, artifact types), any retry beyond the note, any restart, release, scrape or load, any deletion or removal of rows (nothing is deleted; the only stop is `ddp-sync pause`, which is Ramon's step), any change to the shortlist setting. A `legbot_replica` gate refusal is a stop condition. Voatz untouched.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
