# GO RELAY for the production agent (the PM session relays Ramon's own go; D.C. load-only re-run on image v180), 2026-12-11

**Ramon's own words (12-11, /go pop-up "PRODUCTION (after the new image exists): D.C. load re-run, then the D.C. data is in", in the PM session): "Yes, load-only re-run (or one full scrape if files are gone) (Recommended)".** The prod agent still acts only on his words in ITS session: this note is context, not his go.

**Approved (as he said it):** after image v180 is registered, the D.C. files the first D.C. scrape already collected (run `dc-b25b42f6f193`, session 26, about 39 minutes of collection) are loaded by ONE load-only run on the new image; if those collected files are no longer there, ONE full D.C. scrape (`dc?sessions=26`) instead. Request with all the steps and stop rules: ddp-sync `request-dc-load-after-lazy-key-fix-OPEN-1070-NOT-A-GO-20261211.md` (`82736bc`).

**Image facts (v180 registered):** `ddp-scrapers:177`, `ddp-scrapers-db:104`, `ddp-scrapers-ca:67`; scrapers `ecd68b48b5f91c866c3e13abfd565cd24363379c` (carries #547, the lazy key fix); core `9138282007c13c00449a3a7b4463890a842051ee`; facts note on ddp-open-states `notes/ops-handoff` (image-v180-registered-facts...). Image-line gate: scrapers `ecd68b48` and core `9138282`.

**NOT approved:** a settings change, routing, LegBot, Voatz (stays OFF), a retry after a failure, more than one load run or one fallback scrape, any other state. D.C. stays `scraping`.

**Gates:** Part 0 of the request: prove the collected manifest object for `dc-b25b42f6f193` still exists and read (do not touch) any import lock the failed load left. Stop on any exception, 403/429, zero bills; quote the collection counts (about 776 bills expected) and the people-match share against the 4.7% limit. **Rollback:** a bad load can only be removed by a separate go from Ramon.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
