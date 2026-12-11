# Ramon's own words, 12-11 (pop-up in the PM session; relayed by the PM): one New Hampshire scrape on image v188 (OPEN-1030)

**"Yes: one New Hampshire scrape on v188 (Recommended)".** The pop-up told him: one scrape of New Hampshire on image v188 (one bare trigger started by prod); kind: changes production data (stored sponsors and bill labels); reason: the v188 fixes (#569 co-sponsors, core #298 stage labels) are in; the Mac replay says sponsor rows 7,174 -> about 8,084 (164 bills from 1 co-sponsor to many), govbot sponsor flags about 206 -> about 85, actions carrying both the passage and committee-passage labels 1,274 -> 0; New Hampshire has no scheduled run; New Hampshire is not switched on so no visitor sees a change; the scraper warns about 6am-9pm Eastern (the first run worked at 13:09 Eastern); baselines: 1,387 bills, 403 roll calls, 124,922 person votes, 7,174 sponsor rows, 15,752 actions; stop at the first failure; Voatz stays off.

**Approved (exactly):** ONE scrape of New Hampshire on the v188 image line (scrapers a5525bab836627e39192e30e5ff7c625dfec643e, core a456b0f69c2470dbf632303f421374ac3fa7318c, task definitions ddp-scrapers:185 / db:112), bare form, exactly as in request `request-run-now-new-hampshire-scrape-on-v188-OPEN-1030-20261211.md` (a042f2d); report the closing line with the image line and the counts against the baselines; the Mac read by Onboard New States follows.

**NOT approved:** a second scrape, any recompute or relabel (a relabel only if the scrape does not clear the 1,274 doubly-labelled actions: that needs his separate words), a switch-on or manifest change, a core update for api-v3 or ddp-sync, any other state, anything on Voatz. If prod's own rule needs anything more from him, say so plainly and do not start.

Relay by the PM session of his answer given in this session (his own words quoted above); prod still checks what is running first.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
