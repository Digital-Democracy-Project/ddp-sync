# GO RELAY for the production agent (the PM session relays Ramon's own go; Alabama, ONE scrape on image v180), 2026-12-11

**Ramon's own words (12-11, /go pop-up "PRODUCTION: Alabama, ONE scrape on the new image (v180)", in the PM session): "Yes, one Alabama scrape on v180 (Recommended)".** The prod agent still acts only on his words in ITS session: this note is context, not his go.

**Approved (as he said it):** ONE normal Alabama scrape (no options, no `full`, no `skip_people_check`, no retry) on image v180, as in the request ddp-sync `c39ed75` (`request-...alabama...-NOT-A-GO`, State Specific Handling, OPEN-523 / OPEN-1545). Image facts (ddp-open-states `0501ead5`): `ddp-scrapers:177` / `-db:104` / `-ca:67`, scrapers `ecd68b48b5f91c866c3e13abfd565cd24363379c` (carries #550, the Alabama rewrite), core `9138282007c13c00449a3a7b4463890a842051ee`; gate: the first `scraper image:` line shows scrapers `ecd68b48` and core `9138282`.

**NOT approved:** a second run, a retry after a failure, any option, any other state, routing/LegBot/Voatz changes (Voatz stays OFF). **Expected:** three site-format details are unconfirmed (roll-call member full name, detail filter, history order): a wrong one stops the run in about 3 seconds with a diagnostic line and nothing is written: stop, quote the line, report; do not retry. Stop at the first error, 403, 429. Baseline 1,507 Alabama bills. Rollback: nothing written on an early stop; a bad load needs a separate go from Ramon.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
