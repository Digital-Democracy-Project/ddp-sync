# REQUEST: RUN NOW, ONE normal Massachusetts scrape (session 194th) on image v188, the empty co-sponsor page guard (OPEN-1601, OPEN-68; epic OPEN-146). 2026-12-11, Onboarding New States session

## What I need from you
**RUN NOW: ONE normal scrape of Massachusetts (no go needed: HOUSE-RULES rule, Ramon 2026-12-10 "No go needed for a normal single scrape").** The rule says: "a normal single scrape needs no go" and "'Normal single scrape' means: ONE trigger for one state, no `full`/re-read of other sessions, no skipped checks, the current image, its stop rules (first failed task, 403/429, wrong image line); one state at a time per state". Scrapes are also never held for a scheduled date. The conditions are met:
* **One trigger, one state, no options:** `POST /ddp-sync/v1/trigger/openstates-scrape/ma` with no query options at all (the manifest has `session_arg: null`, so the run reads every session the scrapers image marks active); no `full`, no `skip_people_check`, no `start=`, no retry, no second call.
* **The session is the current one (checked 12-11):** the scrapers fork's Massachusetts session list on main marks `194th` (2025-2026, ends 2026-07-31) as `active: True`. The `195th` (starts 2027-01-06) is listed with its `active` flag tied to its start date (off until then), so a run today reads only the 194th. Nothing is passed that is not current.
* **Current image:** v188 is the newest registered image: the newest image note on ddp-open-states `notes/ops-handoff` is `d49ca6cc` (v188: scrapers `a5525bab836627e39192e30e5ff7c625dfec643e`, core `a456b0f69c2470dbf632303f421374ac3fa7318c`, revisions `ddp-scrapers:185`, `ddp-scrapers-db:112`, `ddp-scrapers-ca:75`); I read that branch to its tip (`d49ca6cc`) and found no newer image. Read the revisions from that note, and tell me if a newer image was registered since (then use it and name it).
* **Massachusetts is `live`** in the manifest on main (`56ee2851`), `archive.enabled` true, `scrape.timeout_s` 57,600, `fargate_max_wait_s` 86,400, `start_filter: false` (every run walks every bill).
* **Nothing in flight for Massachusetts that I can see:** the last Massachusetts notes I read end with the failed run `ma-55dbeb87e084` (your `8321509`, `2f2635b`). Please confirm nothing is running (a second trigger while one runs answers 409).

## Why this scrape, and what the fix is
The Massachusetts run `ma-55dbeb87e084` (started 12-10 20:33:12 UTC) failed at 17:17:06 UTC on 12-11 after 20 h 43 min (`duration_s` 74,610) in collection: `lxml.etree.ParserError: Document is empty` at `scrape_cosponsors` (`lxml.html.fromstring(response.text)`), on the bill `SD3020`, session 194, whose `/CoSponsor` page was the last request before the traceback (your `2f2635b`). A failed collection stores nothing, so Massachusetts still holds what the earlier run stored (my replica's newest Massachusetts bill write is 12-08 20:43 UTC).
v188 carries scrapers #570 (OPEN-1601, in scrapers `a5525bab`): `scrape_cosponsors` now treats an empty or whitespace-only body like the failed-fetch case. It logs `Skipping cosponsors for <bill url> -- empty page`, adds the bill to the scraper's failed list (the code comment says: saved without cosponsors, so read again next run) and returns; the run goes on. Nothing else in Massachusetts' scraper changed in the four scrapers changes the v188 facts note lists (#569, #570, #571, #572).

## Is a manual run wanted now, or the scheduled run?
My view: **a manual run now is better.** Your `8321509` says Massachusetts' next scheduled run is Sunday 02:00 UTC (ddp-sync's `sync_schedule.yaml` on main still lists `ma` as weekly Monday 12:00; please say which one the host runs). Either way the scheduled run is a day or more away, and a full pass is likely to take about 21 hours (estimate from the failed run, see the timing flag): a manual run started tonight would end around Saturday afternoon, and the scheduled one about a day or more later. Massachusetts' data has not moved since 12-08. The scheduled run would also pass on v188, so this is a normal scrape, not a special one. If Massachusetts' own scheduled start falls before this run can end, say so and do not start; I will ask the PM.

## Timing flag (please report what you see)
The failed run was 20 h 43 min in when it died, close to the end of the Senate dockets (your `2f2635b`: the last bills read were in the SD3000 range), so **a clean run is likely to take about 21 hours or more of collection, then the load and the archive.** The manifest's `scrape.timeout_s` is 57,600 (16 h) yet the failed run went past it without a timeout line, and `fargate_max_wait_s` is 86,400 (24 h). I have not established which limit applies. **Please report which timeout applied and how the wall time compares.** A timeout line during this run is a stop (below), not a retry.
* **Window:** not Sunday 02:00 to 04:30 UTC and not inside the hours after a nightly state's start in `openstates_scrape.timing`; it must end before Massachusetts' own next scheduled start.

## Gates before the trigger (stop and report if any fails)
* **Image line:** the first `scraper image:` line of the run and the load task's image read exactly `scrapers=a5525bab836627e39192e30e5ff7c625dfec643e core=a456b0f69c2470dbf632303f421374ac3fa7318c`. If either differs: stop, report, no retry.
* Nothing in flight for Massachusetts; no ddp-sync job in the last 10 to 12 minutes.
* **Restore point:** record "now".
* **Baselines (read-only SQL, report the numbers before the trigger; they should equal mine):** session `194th`: bills **12,030**; vote events **515**; person votes **51,382** (0 unresolved voters); sponsorships **41,753** (unresolved person sponsorships **583**; co-sponsor rows 30,932); people with a Massachusetts membership **415**. If production differs, stop and say so.

## Stop rules (stop, report the exact lines, no retry, no second run)
The first error or first failed task; any **403, 429**, captcha or challenge, or a blocked state; a traceback (a `ParserError` again would mean the guard does not cover that page: report the line and the bill); zero bills; a bill count falling below 12,030; a wrong image line; a failed first-scrape people check; a 409; a `DuplicateItemError`; a timeout; any other state's data changing; a line containing a key or secret (tell me at once; never copy it). **Sessions guard:** the run must name only `194th` (any other session is a stop). No other state, no refresh. A `Skipping cosponsors ... -- empty page` warning is EXPECTED if a page is still empty: it is NOT a stop.

## Report back (please include)
Run id; the `scraper image:` line(s) and load task image; revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; the sessions line; **every `Skipping cosponsors ... -- empty page` and `-- fetch failed` warning line (bill url), or "none" (does it name SD3020?)**; counts after (session 194th: bills, vote events, person votes with unresolved, sponsorships with unresolved, versions, documents); the `unmatched_voter_check` line; the archive's closing line (`archived=... failed=...`) and the hooks that follow (LegBot, search refresh, embedding) as they run for any scheduled run; the number of ddp-sync restarts during the run; which timeout applied; any error lines.

## Expected AFTER (what I check on my replica; BEFORE values measured above, the rest are expectations, not verified)
* The run completes: no `ParserError`, no failed task; the warning(s) name any empty co-sponsor page (SD3020 if it is still empty).
* Bills **at least 12,030** (new bills allowed; I will say so); vote events at least 515; 0 unresolved voters; no person created or changed; no other state's data written.
* A bill that was saved without co-sponsors because of an empty page has fewer co-sponsor rows until a later run reads it; I will list how many and whether SD3020 is one.

## Not authorized (anything beyond the one scrape)
Any other state; `all`; a second Massachusetts run or any retry; `full`; `skip_people_check`; a session other than `194th`; a people load or refresh; a manifest pull; a recompute, relabel or text re-extraction; loads or saves of any kind other than the scrape's own; a timing entry; any change to Massachusetts' routing or LegBot settings; an image build or registration; a ddp-sync restart by hand; Voatz (stays OFF); a rollback of loaded data.

## STILL NEEDS RAMON'S OWN WORDS (NOT part of the run-now, NOT requested here, NOT part of the trigger)
Nothing else is requested for Massachusetts in this note. For the record, anything that changes what the site shows beyond a normal scrape (a re-import, a recompute or relabel save, a text refresh, the knowledge-base backfill) would need his own go; I am not asking for any.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
