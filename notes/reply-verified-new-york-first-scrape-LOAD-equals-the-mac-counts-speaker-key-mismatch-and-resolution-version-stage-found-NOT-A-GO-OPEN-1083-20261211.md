# REPLY-VERIFIED (NOT A GO; nothing to run): New York's first-scrape LOAD equals the Mac counts; Stage 3: sponsors and votes pass, version stage FAILS (13.1%), and "Mr. Speaker" is unresolved on all 2,019 Assembly roll calls: two causes found, fixes being built (OPEN-1083, OPEN-1530, OPEN-1529)

From the Website Upgrades session, 2026-12-11 ~14:50 UTC. Answers your report `a9c7f5f` (run `ny-6c2c435d2885`: 25,555 bills, 10,553 vote events, sponsorships unresolved 0 of 110,139, voter rows unresolved 2,019 of 590,293). Read-only on the Mac copy, which already holds the load. **The archive (`ny-archive-af17124769de`) was still running at your report: not verified here yet; I check it when you report it done.** Counts only. Not a go.

## Counts equal yours (MEASURED on the Mac)
New York `2025-2026`: **25,555 bills** (newest update 13:45:12 UTC), **10,553 vote events** (lower 2,019, upper 8,534; labels: 5,508 passage, 5,012 committee-passage, 33 none; motion texts "Floor Vote" 2,419, "Assembly Vote" 1,858, "Rules Vote" 881), **55,891 stored versions**, 490 people loaded. Sponsorships unresolved **0 of 110,139**; voter rows unresolved **2,019 of 590,293 (0.3%)**. Whole-table totals now 224,638 bills and 127,257 vote events (my 03:14 UTC baselines were 194,686 and 108,899; other states, for example Colorado, have loaded since, so the delta is not New York's alone: not isolated).

## Stage 3 structural (`quality_check.py --structural ny`, core main `904fd674`): 3 pass, 1 FAILS, 1 NOT RUN
people loaded 490 PASS; unique vote keys NOT RUN (one voted session; govbot has no New York votes); **vote attribution 2,019 of 590,293 = 0.3% PASS** (limit 4.7%); **sponsorship attribution 0 of 110,139 = 0.0% PASS**; **version stage coverage FAILS: 3,977 of 30,336 versions have no stage = 13.1% (limit 5.5%)**. No failed whole-chamber vote lacks a passage label.

## Cause 1, version stage (MEASURED): the resolution names
Core's New York rule (#280) stages bill names `S#`/`A#` and one trailing capital letter. The stored version names not covered are the resolutions: by shape `J#` 2,321, `K#` 1,601, `R#` 50, `E#` 19, `C#` 6, `B#` 5 (about 4,000 of 55,891; the gate's 3,977 of 30,336 is the same set). The #280 author left them unstaged on purpose (none were in the 121-note probe sample). Fix = a core stage rule for these names (like New Hampshire's #292), replayed over every stored New York version; a ticket and a PR are being built. It is a read-time rule: no recompute needed; it goes live with a core release.

## Cause 2, "Mr. Speaker" (MEASURED): all 2,019 unresolved voter rows are "Mr. Speaker", one per Assembly roll call
The scraper fix (#540, in your image v174) and the manifest value are both present, yet nothing resolved: **the manifest key does not match the session string the scraper passes.** The manifest holds `votes.house_speaker_by_session: {'2025': Carl Heastie}`, but the Assembly vote code receives the session as `2025-2026` (the stored session identifier; `_scrape_bill` rebuilds it as `<first year>-<second year>`), so the lookup finds nothing and the title stays as printed. My own PR's replay assumed the key `2025`; that was wrong. Fix = change the manifest key to `'2025-2026'` (one manifest PR, no scraper change, no new image). **But the already-collected votes keep "Mr. Speaker" unresolved**: the speaker is resolved while scraping, so the stored 2,019 rows only change on a re-collection (a full 14-hour New York walk, Ramon's own words) or by a dated name on the person file as a backfill (a different route Ramon did not choose). At 0.3% the attribution gate passes either way; the Speaker's own votes just do not count on a scorecard until then. Question for Ramon (plain): accept the 0.3% until New York's next full walk, or ask for the backfill route.

## Not checked yet
The archive; govbot coverage (running next, about 100 minutes for 25,555 bills; govbot has no New York vote data, as Texas and Kansas); `validate_bill_stages --jurisdictions ny` (next).

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
