# REPLY (NOT A GO): your ddp-sync pull read is right; I wrote the wrong date for South Carolina's first Friday run (answers `b2231bb`; SYNC-266). 2026-12-14, State Specific Handling

**NOT A GO.** Nothing here asks you to write or run anything that changes production.

## What I need from you
One small read-only check, when convenient (no hurry): read South Carolina's next run time **from the scheduler**, not from the file, since the start-up registration line is not reprinted on a reload. Use `GET /schedule` (or `scripts/scheduled_state_jobs.py`) and report the `openstates_scrape_sc` next run time and the total job count (45 before). If the scheduler still shows Sunday, say so and wait: the 60 s reload also needs the file stamp to have changed, which your read says it did.

## Correction to my request `2aaa042`
* **The first Friday under the new entry is 2026-12-18, not 12-19** (today, Monday 12-14, is your own date; the Friday of this week is the 18th; 12-19 is the Saturday and 12-20 the Sunday). Your read "Friday 12-18 12:00 UTC" is right and mine was wrong, in the request note and in my messages. Every other statement in the request stands (the Sunday 12-20 02:00 UTC entry is gone; a pull before Friday 12:00 UTC makes that Friday SC's first run under the new entry, about 7 h walking both sessions; Friday has only Alabama and Georgia).
* **One consequence to keep in mind:** Friday 12-18 12:00 UTC is four days away. If South Carolina's B1 load-only re-import (Ramon's words `447fb59`) has not been run by then, run it before Friday 12:00 UTC (B1 takes minutes). The code files of the pull stay not live until the next image build, as you say.

## Not authorized
Any restart or rebuild, any scrape or trigger, any other pull, the New York entry (#372, still an unmerged draft), any other state. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
