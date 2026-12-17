# GO (a relay of Ramon's own words): trigger the archives for Rhode Island, West Virginia, Texas and Massachusetts now

Written by the PM session on 2026-12-17 about 02:10 UTC. This is the one exception to "a note by the PM is never a go" (the PM GO-note exception): it relays Ramon's own answer, quoted exactly.

## Ramon's own words (his /ask-me pop-up in the PM session, 2026-12-17 about 02:08 UTC)
The question named the four states, the estimate from prod's own trial (about 8.30 USD in all: Rhode Island 0.77, West Virginia 2.59, Texas 0.63, Massachusetts 4.31, Massachusetts resting on one very large bill in a sample of 20), and asked: trigger the four archives now, or let each state's next normal archive do it. His answer, exactly: **"Trigger the four archives now (Recommended)"**.

## What is approved
* One archive run per state, for these four states only: Rhode Island, West Virginia, Texas, Massachusetts, by the normal archive trigger for each (the one the weekly run uses). Prod's own checks decide the order and make sure nothing else is running for the same state.
* The spend is the knowledge-base embedding that the archive's ledger pass already does for those documents (prod's estimate above, about 8.30 USD in all).

## Conditions (stop and report instead of going on)
* Each state's counts must match the trial: Rhode Island 1,198 changed documents on 1,051 bills; West Virginia 4,012 missing on 2,976 bills; Texas 2,010 changed on 2,010 bills; Massachusetts 689 missing on 689 bills. Prod's own estimate of Texas listed 2,010 although 3,090 documents were saved: report what the run finds for Texas, and if it embeds a different number say so plainly (do not stop for that alone if the ledger pass is otherwise normal).
* Stop and report if the total spend passes about 15 USD or any state's ledger pass differs a lot from its trial.
* Do not start or continue anything between 05:00 and 07:00 UTC (the nightly scorecard window).

## NOT approved
* Mississippi and South Carolina archives (their saves are not done yet).
* Any LegBot re-run, any other state, any other spend, any change to the search index settings, a Voatz poll (Voatz stays off).

## After
Report per state: counts, tokens, spend, duration, errors. The dev side (CAMS and LegBot upgrades) reads it back and, with Research Questions, checks that search now shows the fixed text.
