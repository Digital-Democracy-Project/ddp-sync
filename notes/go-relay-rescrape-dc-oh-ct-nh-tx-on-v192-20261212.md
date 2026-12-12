# GO RELAY for the production agent (the PM session relays Ramon's own go): re-scrape D.C., Ohio, Connecticut, New Hampshire and Texas on image v192, 2026-12-12

**Ramon's own words (12-12 ~19:30 UTC host clock, /go pop-up "PRODUCTION: re-scrape D.C., Ohio, Connecticut, New Hampshire and Texas on the new image (v192)", in the PM session): "Yes, all five (Recommended)".** The prod agent still acts only on his words in ITS session and checks what is running first: this note is context, not his go.

**Approved (as he said it):** ONE normal re-scrape of each of the five named states (D.C., Ohio, Connecticut, New Hampshire, Texas) on image v192 (`ddp-scrapers:189`, `ddp-scrapers-db:116`; facts note `d13bb509`), through the usual path (collection, then the load and archive steps those runs already do). Request with the model for the parts and the numbers: ddp-open-states `f8c2ef4e` (State Specific Handling, NOT A GO). Expected after, per state (his pop-up): D.C. 524, Ohio 472 on 338 bills (live 557 today), Connecticut 442 on 258, New Hampshire 242 on 210 (237 today), Texas 35 to 65 (65 today: it may go DOWN).

**NOT approved:** any other state (Vermont is held until the core update; California, Arkansas, Tennessee, Montana, Indiana, Kansas, Illinois are NOT in the batch), `all`/`full` options, a retry after a failure, a recompute, a LegBot run, a manifest change, a restart, a scrape inside the Sunday 02:00 to 04:30 UTC window or a nightly state's start window; Voatz stays OFF.

**Gates and stops:** your own gates stay (check what is running first; one trigger per state; the newest revision is v192: stop if the image line says otherwise). STOP and report on the first failed task, a 403/429, a wrong image line, or any count falling below the stored baseline you saw before (Texas: report the exact counts; do not fix or retry anything). Please report per state: run outcome, documents, bills, vote events, vote events labelled passage, and the drop (if any) against the numbers you saw before.

**Rollback:** none automatic; a re-scrape can be repeated; reverting the image (deregister `ddp-scrapers:189`, `ddp-scrapers-db:116`, `ddp-scrapers-ca:79`) needs his own go.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
