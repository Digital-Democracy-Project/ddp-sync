# REQUEST (NOT A GO; Part 0 reads only, Part 1 HOLDS for a go note quoting Ramon's own words naming Texas): ONE Texas scrape of session 90R ONLY on image v173, which carries the vote-scraper fix for a session that has not opened. OPEN-1525, OPEN-1024, epic OPEN-146. 2026-12-10, Onboard New States

**What I need from you:**
1. **Part 0 (read-only, now or just before the run):** the reads in "Part 0" below (paste the lines), including the 892 rerun's end state and a fresh Texas baseline.
2. **Part 1 (HOLDS):** ONE `POST` for session 90R only, **after a go note quoting Ramon's own words naming Texas**, and **only after the 892 rerun (`tx-c07c054418d9`) has ended** (you report it done or failed). One run per state at a time. NOT A GO until then.
3. After it: the report (Part 3), then stop and wait for my `reply-verified-tx-scrape-90R`.
4. Do not start anything in the "Not authorized" list.

**NOT A GO.** This note states no go and quotes none. Written by the Onboard New States session.

## Why (plain words)
Your report `f9d029f` showed the first 90R run (`tx-e4abe0644f0a`, image v169) collected 1,961 bills in 3,673 s and then failed: `ScrapeError: no objects returned from TXVoteScraper scrape`. The 2027 session has not opened (it convenes 2027-01-12), so there are no journals and no votes, and the collector (rightly) refuses to publish bills when a later scraper returns nothing. Nothing was loaded. The fix is OPEN-1525, openstates-scrapers #539, merged as `f34f2acd516dcde4a2185a8ba35cff69e1aff00d`: a session whose start date is after today now ends the vote scraper as an intentionally empty scrape (core logs it and continues), so the collector exits 0 and publishes the bills. A session that HAS convened and finds every journal missing still fails loudly (by design).

**Separate from the 892 rerun.** The 892 rerun (Website Upgrades' request `05f345e`, Ramon's go `22c29a4`, run `tx-c07c054418d9`, started 20:27 UTC on v171 per your note `b7f46ec`) is its own request and go. **This note does not touch it, does not answer it, and must not run beside it.** Latest status I read: your `b7f46ec` (started, expected about 25 minutes); no later Texas note on the branch when I wrote this. Texas is not switched on: no routing, no LegBot, no broker rows.

## The code
* **Image v173** (registered by the PM session, `update-scrapers-image-v173-registered-NOT-A-GO` on ddp-open-states `notes/ops-handoff`, commit `1a343be7`): `ddp-scrapers:170` / `ddp-scrapers-db:97` / `ddp-scrapers-ca:60`, image tag `v173` (digest `sha256:ba586245aba8105569c960a1d8e5626b204734e3369736e61fa03e2715f24c5d`), scrapers main `f34f2acd516dcde4a2185a8ba35cff69e1aff00d` (carries #539), core `016fd985f12aaa96879ff757bd71c737cd7a5226`. Your host cannot read ECS: the proof is the task's own first log line.
* **STOP CONDITION (image):** the run's first `scraper image:` line must name **scrapers `f34f2acd...` or a later commit and core `016fd985...` or a later commit**. If it shows anything older, **stop and report, no retry** (the vote scraper would fail again on the old rule). Since the launch is one POST, prove what you can beforehand (the PM's note; the newest active revision if you can see it) and check the line as soon as the task logs it.
* ddp-sync and the manifest need no change. Texas manifest block on ddp-open-states main (read by me, not on your host: **not verified there**): `status: scraping`, `scrape.load_on_fargate` true, `votes_scraper` true, `archive.enabled` true, `enrollment.people_refresh` and `cloud_path` true; `replica_routing`, `legbot_replica`, `search_refresh`, `embedding`, `broker_bill_event_signal` false; `waf.profile: none`; scrape limit 21,600 s (6 h), archive limit 14,400 s (4 h). Please confirm the host's manifest commit and these values (Part 0a).

## The trigger (exact)
`POST /ddp-sync/v1/trigger/openstates-scrape/tx?sessions=90R`

**Source of the form:** `_parse_sessions` in ddp-sync `src/ddp_sync/api/routes/triggers.py` (origin/main): `?sessions=` is a comma-separated list, each entry a session code (letters, digits, `_ . -`) with optional `key=value` arguments; `90R` is a plain code and matches (I read the code; I did not call it). It is the same form as your 892 rerun's `?sessions=892` (`b7f46ec`) and the earlier `?sessions=892,90R`. **ONE call, no retry. No `full=true` (the code does not require it), no `skip_people_check`, no `bill_no`, no other argument.** Expect HTTP 202 with `"sessions":["90R"]` and a run id. A 400, 404 or 409 means stop and report (a 409 means the 892 rerun or another Texas run or archive still holds the lock: that is the order gate working, do not retry).

## Gates (Part 0 proves each; stop if any fails)
1. **Order: the 892 rerun has ended** (you report it done or failed). Do not trigger while any Texas run or archive is in flight.
2. **Image** as in the stop condition (PM note `1a343be7`, then the first log line).
3. **Window (UTC):** not Sunday 12-13 from 02:00; not within 20 minutes of a nightly start (WA 02:30, USA 03:00, PA 04:00) or a weekly 12:00 slot (read the live timing file). **Texas has no `openstates_scrape.timing` entry on ddp-sync main (as of 12-10) and a `scraping` state with no entry is not scheduled: please confirm the same on your host; I have not verified it.** A weekday afternoon or evening UTC suits.
4. **Restore point recorded** ("now" in UTC). The load is an upsert.
5. **No ddp-sync restart** planned within 6 hours after the start.
6. **Baselines read first** (Part 0c) and the broker has no Texas bills (read-only).

## Expected (an ESTIMATE; the measured numbers win)
* **Time:** about 1.0 to 1.2 hours in all (the 90R collect was 3,673 s on v169; load a few minutes; archive for about 1,961 new bills). Inside the 6 h scrape and 4 h archive limits. No WAF.
* **Collect:** the bills scraper saves about 1,961 bills (an estimate; the exact count is measured).
* **The vote scraper:** it ends as an empty scrape. Log line to expect from core: `TXVoteScraper raised EmptyScrape, continuing without any results` (a warning; the scraper's own message is `Session 90R starts 2027-01-12; no journals yet`, which core does not print, so the first line is the one to look for). **Not expected:** `no objects returned from TXVoteScraper scrape`, or the collector line `a scraper after bills returned no objects ... not published`.
* **Collector:** exits 0 with `status` completed and the bills published; the load saves about 1,961 bills (exact `bills_saved` measured), versions and documents per your done line, **0 vote events for 90R**.
* **After the load:** the archive runs (`archive.enabled`); LegBot is refused with `archiver_triggered_legbot_skipped_legbot_replica_off`; search refresh, embedding and the two broker signals are off: report whether any post to the broker happens (none should).

## Part 0 (read-only; paste the lines)
0a. The host manifest commit and the `tx` block values above; whether `sync_schedule.yaml` on the host has any `tx` timing entry (expected none); the PM's v173 registration (quote) and the newest active `ddp-scrapers` revision if you can read it.
0b. **The 892 rerun's end state:** done or failed, the done line (counts, `bills_saved`), start and end times, the archive result.
0c. **Baselines, read fresh just before the run** (yours win; the 892 numbers may have moved with the rerun). Expected from your 12-10 reads before the rerun: session 892 bills 692, vote events 235; 90R absent (0 bills, 0 versions, 0 documents, 0 vote events).
```sql
-- V1 bills per session. Expect 892 | 692 (or what the rerun made), 90R absent
select s.identifier, count(b.id) from opencivicdata_legislativesession s left join opencivicdata_bill b on b.legislative_session_id=s.id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' group by 1 order by 1;
-- V2 versions per session. Expect 892 | 1080 (or per the rerun), 90R absent
select s.identifier, count(v.id) from opencivicdata_bill b join opencivicdata_legislativesession s on s.id=b.legislative_session_id join opencivicdata_billversion v on v.bill_id=b.id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' group by 1 order by 1;
-- V3 documents per session: all, flagged null, not a version, with a comparison, errors
select s.identifier, count(*), count(*) filter (where d.is_bill_version is null), count(*) filter (where d.is_bill_version is false), count(*) filter (where d.diff_from_previous_version is not null), count(*) filter (where d.is_error) from ddp_bill_version_document d join opencivicdata_bill b on b.id=d.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' group by 1 order by 1;
-- V4 vote events and person votes per session, unresolved voters. Expect 892 | 235 events (or per the rerun), 90R absent
select s.identifier, count(distinct ve.id), count(pv.id), count(pv.id) filter (where pv.voter_id is null) from opencivicdata_voteevent ve join opencivicdata_legislativesession s on s.id=ve.legislative_session_id left join opencivicdata_personvote pv on pv.vote_event_id=ve.id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' group by 1 order by 1;
-- V5 sponsorships per session (person rows, the quality gate's own query). 892 before the rerun: 4039 | 193
select s.identifier, count(*), count(*) filter (where bs.person_id is null) from opencivicdata_billsponsorship bs join opencivicdata_bill b on b.id=bs.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' and bs.entity_type='person' group by 1 order by 1;
-- V6 unresolved sponsor names
select bs.name, count(*) from opencivicdata_billsponsorship bs join opencivicdata_bill b on b.id=bs.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' and bs.entity_type='person' and bs.person_id is null group by 1 order by 2 desc;
-- V7 fingerprint of session 892 (to prove the 90R run did not change it): counts plus a hash of the ids
select count(distinct b.id), md5(string_agg(distinct b.id::text, ',')) from opencivicdata_bill b join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' and s.identifier='892';
select count(distinct ve.id), md5(string_agg(distinct ve.id::text, ',')) from opencivicdata_voteevent ve join opencivicdata_legislativesession s on s.id=ve.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' and s.identifier='892';
```
0d. The broker's Texas line (read only; expect no Texas bills and no Texas session row).

## Part 1 (HOLDS for a go note quoting Ramon's own words)
Gates met, restore point recorded, baselines pasted, 892 rerun ended, start time told to me. **One call:** `POST /ddp-sync/v1/trigger/openstates-scrape/tx?sessions=90R`. Paste the HTTP answer, the run id and the start time. **No retry, ever, from this note.**

## Part 2. Stop rules while it runs (stop = trigger nothing, post a note, wait for me and Ramon)
1. Any 403, 429, challenge page or timeout in the task log or ddp-sync's log (quote the first such line and the time since start); no retry, one run, report.
2. **A first-line image mismatch** (see the stop condition).
3. **Any `ScrapeError` or traceback** (quote it exactly). In particular `no objects returned from TXVoteScraper scrape` would mean the fix did not take or the session now counts as opened; 90R is not convened until 2027-01-12, so none is expected. (Known edge from #539: right after 2027-01-12 a first 90R scrape may find no roll call yet and fail by design; not relevant today.)
4. A run past its limits: the scrape past 6 h, the archive past 4 h, or no new task-log line for 45 minutes. Stopping a task by hand is not yours or mine to decide.
5. After the run: stop and report if the load rejected any bill, if 892 bills fall below their pre-run count, or if any vote event appears for 90R.
6. Status note at the 1 h mark only if still running.

## Part 3. What you report (`report-tx-scrape-90R-OPEN-1025-...` one note at the end)
Run id; the `scraper image:` line; start, end and the durations of collect, load and archive; the collector line (bills found, failed, fetch errors) and the line naming the session run; **the EmptyScrape warning line as printed**; the load line and the done line (counts, `bills_saved`, status, errors); the unmatched-voter line; the archive result and the LegBot-hook log line; whether any broker post happened; the Part 0c queries again, as printed.

## Not authorized
Any other state; `all`; a second run or any retry after a block; session 892 (its rerun is a separate request and go); `full=true`, `skip_people_check`, `bill_no`; a people load or re-import; a recompute, relink or re-extract; a restart (ddp-sync or anything else); the broker, session rows or `onboard_jurisdiction`; a LegBot run or `legbot_replica` change; `replica_routing`; `status: live` or any switch-on; a `timing.tx` entry or any ddp-sync config change; an image build or registration; a manifest change; Voatz; stopping or killing a task by hand; any value or secret in a reply.

## What I check on the Mac side afterwards (read-only)
1. 90R bills about 1,961 present, with versions and documents (counts against your done line).
2. 0 vote events for 90R.
3. Session 892 not regressed: the V7 fingerprint and counts equal the pre-run baseline you read (whatever the rerun left).
4. Sponsorship attribution for 90R: the number unresolved is reported, not judged. Members-elect pre-filers have no seat until the people change for the new members merges (planned 2027-01-12), so many may stay unresolved. `quality_check.py --structural tx` numbers (892's sponsorship figures stay 193 of 4,039 until the rerun's re-import changes them; I report what the rerun did).
5. Version stage and text sanity on a few 90R bills.
6. No other state's rows changed (a persons and jurisdictions sanity count).
Then `reply-verified-tx-scrape-90R` (NOT A GO). What I cannot check: replica lag and your host's logs.

## What comes after (each its own go or ticket; NOT part of this request)
A broker 90R session row (separate go; **never request `onboard_jurisdiction` as a real run without Ramon's go and a list of what it overwrites: it rewrites every session row from 2022 on**), BROKER-742 before go-live, the counted-vote list after a vote-bearing scrape, switch-on, LegBot: each separate.

## Words for Ramon (the PM brings them)
"Run ONE Texas scrape of session 90R on image v173 as in the note, after the 892 rerun has finished; stop at the first block."

**Not verified by me:** the host manifest commit, the active image revision, the host's timing file, whether the host's trigger accepts the form (read from main), and the actual log line text on a real run.

Tickets: OPEN-1024 (go-live), OPEN-1525 (the fix, scrapers #539), OPEN-1464, OPEN-1373, epic OPEN-146. Related: SYNC-223. No secrets in this note.

Written by the Onboard New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
