# GO RELAY for the production agent (the PM session relays Ramon's own go; New York first FULL scrape on image v180), 2026-12-11

**Ramon's own words (12-11, /go pop-up "PRODUCTION: New York's first full scrape (about 14 hours), and when", in the PM session): "yes, immediately (we can run up to 32 fargate scrapers in parallel)".** The prod agent still acts only on his words in ITS session: this note is context, not his go.

**Approved (as he said it):** ONE full New York scrape now, not held for Monday: `POST /ddp-sync/v1/trigger/openstates-scrape/ny?full=true`, active session `2025-2026` (no `sessions` argument), no `skip_people_check`, no retry, on image v180, as in the request `request-ny-first-full-scrape-OPEN-1083-HOLDS-FOR-GO-20261210` and its update ddp-sync `3fabda4` (Website Upgrades, OPEN-1083). He said other long jobs (Illinois, Texas, Nevada, Minnesota) need not finish first: up to 32 Fargate scrapers run in parallel and per-state locks apply.

**Image gate (update 3fabda4):** v180 = `ddp-scrapers:177` / `-db:104` / `-ca:67`, scrapers `ecd68b48b5f91c866c3e13abfd565cd24363379c` (contains `ce80e30b`), core `9138282007c13c00449a3a7b4463890a842051ee` (facts ddp-open-states `0501ead5`); the first `scraper image:` line must show scrapers containing `ce80e30b` and core `9138282`.

**Gates that stay (the note's own, his 'immediately' replaces only the Monday wait):** Part 0 reads (people loaded about 553, manifest ny values by name, no NY run in flight); not inside the Sunday 02:00 to 04:30 UTC window (a 14 to 18 hour run started now ends well before it, say so in your report) and not within 20 minutes of a nightly start; stop on any 400/404/409, the nyassembly.gov 403/429, 0 vote events; status notes at 2, 6, 10 and 14 hours. The ddp-sync timing entry (SYNC-253) stays held. **NOT approved:** a retry, a second run, routing, LegBot, switch-on, Voatz (stays OFF). **Rollback:** removing New York's stored data needs a separate go from Ramon.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
