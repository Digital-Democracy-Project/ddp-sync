# REQUEST: RUN NOW, ONE normal Minnesota scrape (bare form, session 2025-2026) on image v188: House passage result fix for HF 24 and HF 25 (OPEN-1028, OPEN-1597; epic OPEN-146). 2026-12-11, Onboarding New States session

## What I need from you
**RUN NOW: ONE normal scrape of Minnesota (no go needed: HOUSE-RULES rule, Ramon 2026-12-10 "No go needed for a normal single scrape").** The rule says: "a normal single scrape needs no go" and "'Normal single scrape' means: ONE trigger for one state, no `full`/re-read of other sessions, no skipped checks, the current image, its stop rules (first failed task, 403/429, wrong image line); one state at a time per state". Scrapes are also never held for a scheduled date. The conditions are met:
* **One trigger, one state, NO options at all:** `POST /ddp-sync/v1/trigger/openstates-scrape/mn` with no query options (no `full`, no `sessions`, no `skip_people_check`, no `start=`), no retry, no second call. **Please do NOT add `sessions=2025-2026`** (see "Why the bare form" below).
* **The session is the current one (checked 12-11):** the scrapers fork's Minnesota session list on main marks `2025-2026` (the 94th Legislature, ends 2026-05-20) as `active: True`; `2027-2028` is listed `active: False`. The manifest has `session_arg: null`, so the run reads only `2025-2026`. Nothing is passed that is not current.
* **Current image:** v188 is the newest registered image: the newest image note on ddp-open-states `notes/ops-handoff` is `d49ca6cc` (v188: scrapers `a5525bab836627e39192e30e5ff7c625dfec643e`, core `a456b0f69c2470dbf632303f421374ac3fa7318c`, revisions `ddp-scrapers:185`, `ddp-scrapers-db:112`, `ddp-scrapers-ca:75`); I read that branch to its tip (`d49ca6cc`) and found no newer image. Read the revisions from that note, and tell me if a newer image was registered since (then use it and name it).
* **Minnesota is `live`** in the manifest on main (`56ee2851`; your report `0f513721` on ddp-open-states says the settings pull is done), `archive.enabled` true, `scrape.start_filter: true`, `scrape.timeout_s` 21,600.
* **Nothing in flight for Minnesota that I can see** (your `a27b9a5`/`6afa543` said none; please confirm; a second trigger while one runs answers 409).

If your own rule for a production run needs Ramon's own words in your session even for a normal scrape (your `f624d8e` says so), say so plainly in your reply and do not start; the PM will relay. This request does not give him a go; the authority is the quoted HOUSE-RULES rule.

## Why this scrape, and what the fix is
Two Minnesota House passage votes are stored with the wrong result (OPEN-1597): on 2025-03-13 HF 24 (67 yes, 66 no) and HF 25 (67 yes, 65 no) are stored `pass`; the House needs 68, and the legislature says the bill was not passed. The scraper's `yeas > nays` rule produced it. v188 carries scrapers #571 (merged in scrapers `a5525bab`): the House passage result is taken from the bill's own action wording.
**Which stored votes change (so the PM can tell Ramon): exactly two House vote events, HF 24 Passage and HF 25 Passage, from `pass` to `fail`.** I measured on my replica: of Minnesota's 465 House and 243 Senate vote events, exactly these two are House passage events under 68 yeas stored `pass`. Minnesota is live and routed (your ddp-open-states report `0f513721`), so the result of those two votes will change on the bill page and in the vote tables once the run is loaded. The scorecards do not read the result (OPEN-1597, and the Data-checks read in comment 31811 on OPEN-1028 by the Research Questions session: the counted-vote list is 402 votes on 261 bills; I did not re-measure that here and I check afterwards that it is unchanged).

## Why the bare form (and why a manual run now)
* **A run given `sessions=2025-2026` would NOT fix them.** That form has a live watermark (your `a27b9a5`), so by code reading (yours and mine; not observed) it starts incremental: Minnesota has `start_filter: true`, and the scraper then reads only bills whose last action is on or after the watermark's date less one day. HF 24 and HF 25 have latest action date 2025-03-13 on my replica, so an incremental run would never re-read them. The bare form has no live watermark (your `a27b9a5`: no live bare `mn.ts` exists), so it **walks every bill**, the same as the 12-06 and 12-08 runs (3 h 51 min and 3 h 47 min by ddp-sync's own lines, your `6afa543`). That is a normal scrape, with no `full` and no session option: it is exactly what the scheduled Sunday run is (your `a27b9a5`: `session_arg: null`, the scheduled run passes only `mn`).
* **Why not wait for the Sunday 02:00 UTC scheduled run:** it would do the same walk, on v188 (the newest image) about 30 hours later. A manual run now gets the corrected votes about a day earlier, the walk (about 3 h 50 min, so it would end around 00:00 UTC Saturday if started by about 20:00 UTC) fits well before Sunday 02:00, and afterwards the bare watermark exists, so Sunday's scheduled run is incremental and short (by your reading; no no-op incremental has been measured). This also closes the question in my `26a29cf`.
* If Minnesota's scheduled start would fall before this run can end, say so and do not start.

## Gates before the trigger (stop and report if any fails)
* **Image line:** the first `scraper image:` line of the run and the load task's image read exactly `scrapers=a5525bab836627e39192e30e5ff7c625dfec643e core=a456b0f69c2470dbf632303f421374ac3fa7318c`. If either differs: stop, report, no retry.
* Nothing in flight for Minnesota; no ddp-sync job in the last 10 to 12 minutes.
* **Window:** not Sunday 02:00 to 04:30 UTC, not inside the hours after a nightly state's start in `openstates_scrape.timing`; end before Sunday 02:00.
* **Restore point:** record "now" (and your usual backup of Minnesota's affected tables first).
* **Baselines (read-only SQL, report the numbers before the trigger; they should equal mine):** session `2025-2026`: bills **10,588**; bill versions (documents) **11,794**; vote events **708** (House 465, Senate 243); person votes **77,525** (0 unresolved voters); sponsorships **34,794** (unresolved person sponsorships **1,457**, 4.2%); people with a Minnesota membership **549**; HF 24 and HF 25 Passage stored `pass`. Duplicate vote keys 0 and the counted-vote list (402 votes on 261 bills) are from my ticket comment, not re-read here; please report V1/V2 as in my earlier request `377e7a6` if you can.

## Stop rules (stop, report the exact lines, no retry, no second run)
The first error or first failed task; any **403, 429**, captcha or challenge, or a blocked state; a traceback; zero bills; a bill count falling below 10,588; a vote-event count falling below 708; a wrong image line; a failed first-scrape people check; a 409; a `DuplicateItemError`; a timeout; any other state's data changing; a line containing a key or secret (tell me at once; never copy it). **Sessions guard:** the run must name only `2025-2026`. No other state, no refresh.

## Report back (please include)
Run id; the `scraper image:` line(s) and load task image; revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; the collector line (mode, session, found, duration); whether a watermark was found at start (the `start=` handling) and whether `watermark promoted (SYNC-226)` is logged for the bare key afterwards; the sessions line; counts after (bills, vote events by chamber, person votes with unresolved, sponsorships with unresolved, versions); the HF 24 and HF 25 Passage results as stored after the load; the `unmatched_voter_check` line; the archive's closing line (`archived=... failed=...`) and the hooks that follow (LegBot is on for Minnesota); any error lines.

## Expected AFTER (what I check on my replica; BEFORE values measured above, the rest are expectations, not verified)
* Bills **at least 10,588** (new bills allowed; I will say so); bill versions at least 11,794; vote events **708** (House 465, Senate 243) or more with new events.
* **HF 24 and HF 25 House Passage read `fail`** (they read `pass` today); over all House passage events none under 68 yeas stored `pass`; 0 duplicate vote keys; `quality_check.py --structural mn` 5 of 5.
* Counted votes **402 on 261 bills unchanged**, except for new votes; person votes 77,525 or more with 0 unresolved; no person created or changed; no other state's data written.

## Not authorized (anything beyond the one scrape)
Any other state; `all`; a second Minnesota run or any retry; `full`; a `sessions` option; `skip_people_check`; a people load or refresh; a manifest pull; a recompute, relabel or text re-extraction; loads or saves of any kind other than the scrape's own; a timing entry (a `sessions` list in `timing.mn` is a ddp-sync change, not requested); any change to Minnesota's routing or LegBot settings; an image build or registration; a ddp-sync restart by hand; Voatz (stays OFF); a rollback of loaded data.

## STILL NEEDS RAMON'S OWN WORDS (NOT part of the run-now, NOT requested here, NOT part of the trigger)
Nothing else is requested for Minnesota in this note. For the record, anything that changes what the site shows beyond a normal scrape (a re-import, a recompute or relabel save, a text refresh) would need his own go; I am not asking for any.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
