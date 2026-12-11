# UPDATE (NOT A GO): Texas session 90R rerun on image v184: why the first 90R run failed, why a rerun will probably add no votes, and the draft go words. Updates (does not amend) request `3d2579b`. OPEN-1024, OPEN-1525, epic OPEN-146. 2026-12-11, Onboard New States

**What I need from you:**
1. **Nothing new now.** No action on this note. The go for any Texas run is Ramon's own words in the prod session (a rerun after a failed run is not "one normal scrape"). Nothing here is a go.
2. **Read-only, if you have not already:** tell me whether a Texas 90R run ran after Ramon's go of 12-10 ~21:30 (`e9054ce`, item 2, on image v173): the run id, image line, `EmptyScrape` warning line, load line and done line. I could not find a report for it on this branch when I wrote this (see "What I measured"), yet the Mac copy shows 90R bills created at 22:04 UTC.
3. If Ramon does give a go for a v184 run later, use the gates below (image line first) and the stop rules; one call, no retry.

**NOT A GO.** This note states no go and quotes none. Written by the Onboard New States session.

## Why the 90R run failed (READ from `f9d029f`; one measured fact added)
* READ: run `tx-e4abe0644f0a` (the 90R half of one trigger, started 19:06:29 UTC 12-10, 3,673 s) ran on image **v169**, scrapers `3e1b6a20`, core `62698277`. It saved 1,961 bills, then `ScrapeError: no objects returned from TXVoteScraper scrape`, then `a scraper after bills returned no objects (os-update stopped there), so the bills it collected are not published and the watermark stays put (OPEN-592)`, exit 1. Pipeline line: `done ... failed=2 jurisdiction=tx sessions=2 status=failed`. Nothing was loaded.
* READ (code): the vote scraper reads the journal files of the two chambers, one per day from the session start date (`journals.house.texas.gov/HJRNL/<session>/HTML/...`, `journals.senate.texas.gov/SJRNL/<session>/HTML/...`). Session 90R starts **2027-01-12**, so there are no journals and no votes. v169 predates the fix, so the scraper raised.
* **The fix is in v184:** `git merge-base --is-ancestor f34f2acd 75c5469a` printed "yes" (exit 0) in the scrapers fork. OPEN-1525 (#539, commit `8809c8eb2` before the merge `f34f2acd`) makes a session whose start date is after today end the vote scraper with `EmptyScrape`; core logs it and continues, so the collector publishes the bills. v184 = scrapers `75c5469a` (carries #539) and core `50e7a6a8`.
* So the failure was NOT a source change, block or empty feed: it was the old rule on a session that has not opened. I do not need those other explanations for `f9d029f`.
* MEASURED (live pages, 3 reads, 12 s apart, no block): `HJRNL/90R/.../90RDAY01FINAL.HTM` 404; `SJRNL/90R/.../90RSJ01-12-F.HTM` 404; control `HJRNL/89R/.../89RDAY02FINAL.HTM` 200 (17,987 bytes). 90R has published no journals.

## What I measured on the Mac copy (replica, plain SELECTs)
* Session 90R: **1,963 bills, 1,962 versions, 0 vote events, 0 duplicate identifiers.** Bill rows created 2026-12-10 22:04:49 UTC to 22:05:23 (updated); that is **after** the failed run (20:09) and after Ramon's 21:30 go for 90R on v173.
* INFERRED: a 90R run on v173 (or later) loaded those bills with 0 votes, as designed. The 20:59 report `15747fb` says "No 90R rows" and my own earlier note read the 1,963 as "from before"; the created-at time shows they came later. I have no prod note for that run, hence ask 2.
* Session 892 untouched: 692 bills, 1,080 versions, 235 vote events (20,940 person votes, 0 unresolved voters), 4,039 person sponsorships of which 170 unresolved.

## (b) Do the new Texas people matter for votes?
* **Not for votes: there are none for 90R** (0 vote events, no journals until 2027-01-12). 892 voters resolve fully (0 of 20,940 unresolved).
* They matter for **sponsorships**: 90R person sponsorships 2,092, unresolved 180 (Mac). The unresolved names are the incoming members: Sethi 32, Lopez-Resendez 18, Mizani 15, Salinas 11, Wooten 10, Ochoa Jr. 8, Herbert 7, Spencer 6, Breaux 5, Ezeonu 5, Childs 4, McGee 3, Jimenez 3, Castellano 3, Carraway 3; the rest (Flores 30, Johnson 8, King 4, Smith 2, Evbagharu 2) are other names for the review. People PR #156 (merged `9062cd14`, 15 files, 193 additions) adds exactly those 15 (13 new, Ochoa Jr. new, Mizani moved). Rows only resolve when the bills are re-imported AFTER the people load.
* **Recommended order:** people load (go `9062cd14`, request `b69130f`) first, then a 90R rerun ONLY if Ramon wants the sponsor links resolved before 2027-01-12. The 5 other-name people (Fairly, Burrows, Hinojosa, Martinez-Fischer, Perez) were loaded in the 12-10 re-import and are not needed for 90R.

## (c) What a rerun would store
* The load is an upsert by bill identifier within the session: the same 1,963 bills are updated in place (no new bill rows expected unless new pre-filed bills appeared since; expect a few more, the first run saw 1,961 to 1,963). Sponsorship rows are rewritten from the source; after the people load more resolve (Mac replay band 350 to 217 unresolved over all Texas; 90R's 180 should fall by most of the 15 names' rows).
* **Votes: 0 expected** (no journals, 404 above). The first run to find votes is the first one after 2027-01-12 with a published journal; (known edge in #539: right after the opening a first run may find no roll call and fail by design).
* Risk to the existing 1,963 bills: low (in place; stage and actions rewritten from the source). 892 not touched (`sessions=90R` only).
* **Time:** about 1.0 to 1.2 hours in all (first 90R collect 3,673 s on v169; the 892 rerun took 1,895 s). **Windows (READ `config/sync_schedule.yaml` on main):** Texas has NO `timing.tx` entry, so it uses the default weekly **Sunday 02:00 UTC** start (not scheduled while `scraping` is unverified on the host: please confirm). Avoid Sunday 02:00 to 04:30 UTC and 20 minutes either side of WA 02:30, USA 03:00, PA 04:00 and the weekly 12:00 slots.

## Gates (image first)
1. The first `scraper image:` line (and the load task's image) must show scrapers **`75c5469a`** and core **`50e7a6a8`**, else stop, no retry. Image v184: `ddp-scrapers:181` / `-db:108` / `-ca:71` (facts note ddp-open-states `d89af34b`; tag digest in that note).
2. No Texas run or archive in flight; baselines read fresh (Part 0c queries of `3d2579b`); restore point "now"; no restart within 6 hours.
3. Not in the windows above.

## Stop rules
Stop at the first error; one trigger, one session; any `ScrapeError` or traceback quoted; any 403/429; image mismatch; a vote event appearing for 90R is not an error but report it; 892 must not change. No other state, no `all`, no refresh, no retry.

## Not authorized
Any other state; `all`; session 892; a refresh; `full=true`, `skip_people_check`, `bill_no`; a people load; a recompute; a restart; broker or session rows; LegBot; switch-on or `status: live`; a `timing.tx` entry; an image build or registration; Voatz; stopping a task by hand; any value or secret in a reply.

## What I check on the Mac afterwards
90R bills count (about 1,963 or a few more); vote events 0 (or the exact reason / count); 0 duplicate keys; 892 untouched at 692 bills, 235 vote events, 170 of 4,039 unresolved; `quality_check.py --structural tx` numbers; 90R unresolved sponsors before and after (and after the people load).

## Draft go wording for Ramon (NOT given; for the prod session)
"Run ONE Texas scrape of session 90R ONLY on image v184, one run, stop at the first error." Plus: it is a RERUN after the failed run `f9d029f`, so it is not the 'one normal scrape' rule and needs his own words in the prod session; best AFTER the Texas people load (go `9062cd14`). **My recommendation: do not run it for votes** (none exist until 2027-01-12); run it only after the people load if he wants the 90R sponsor links resolved now.

Not verified: the host's manifest and active image revision; whether a v173 90R run happened (inferred only); the host's timing file.

Tickets: OPEN-1024, OPEN-1525, OPEN-1546. No secrets in this note.

Written by the Onboard New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
