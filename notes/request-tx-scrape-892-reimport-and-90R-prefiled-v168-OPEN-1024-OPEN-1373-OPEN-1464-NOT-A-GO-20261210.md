# REQUEST (NOT A GO; Part 0 reads only, Part 1 HOLDS for Ramon's own go naming Texas and this scrape): Texas ONE scrape of sessions 892 and 90R on image v168, no retry. OPEN-1024, OPEN-1373, OPEN-1464, epic OPEN-146. 2026-12-10, Onboard New States

**NOT A GO.** This note states no go and quotes none. **It needs Ramon's own go in the prod agent's session naming Texas and this scrape** before Part 1 writes anything. Part 0 only reads. Written by the Onboard New States session.

## What I need from you
1. **Part 0 (read-only, now):** the reads below (paste the lines), including the image proof and the order gate (the people re-import read back).
2. **Part 1 (HOLDS for a go note quoting Ramon's own words):** ONE `POST`, no retry. Then a status note at the hour marks and one report (Part 3). Then stop and wait for my `reply-verified-tx-scrape`.
3. Do not start a recompute, a relink, a people load or anything in the "Not authorized" list.

## Why (plain words)
Two things need one Texas scrape, and one run does both:
* **Session 892 re-import (692 bills).** The Texas people re-import is done (below), but a bill's sponsors and voters are matched to people only when the bill is imported, and an unchanged bill is not imported again. So 23 sponsorship rows (Fairly 16, "Perez, Vincent" 7) stay unmatched until the 692 bills are walked and imported again. Stage 3's sponsorship gate reads 193 of 4,039 = 4.8% today (limit 4.7%). The vote-order and voter-name fixes in v168 may also change some bills' content.
* **Session 90R (the 2027 regular session), about 1,500 pre-filed bills.** The 90R row is marked active now (OPEN-1464, scrapers #515, an ancestor of the v168 scrapers commit; I read `scrapers/tx/__init__.py` at that commit: 90R `active: True`, and 892 is active until 2027-01-12). The pre-filed bills are listed on the legislature's site but nothing has read them yet.

**Texas is not switched on: no routing, no LegBot, no broker session rows, no broker bills.**

## The code
* **Image v168:** `ddp-scrapers:165` / `ddp-scrapers-db:92` / `ddp-scrapers-ca:55` (tag v168; digest `sha256:6be401e55c181b509a98265e6470aacaf916158b47c37ea3575b38f95aaaf5c3`, as registered by the PM; scrapers `3e1b6a20d64de5a8abc24fb22741b4ec390c0016`, core `d8719e90f3d1af73c17f2a8d9e8b572de12a6b8f`). Your host cannot read ECS: quote the PM's registration note, and read the first log line of the run's task.
* **STOP CONDITION (image):** the run's first line `scraper image: scrapers=<sha> core=<sha>` (OPEN-1478) must name scrapers `3e1b6a20...` (or a later commit that contains it) and core `d8719e90...` (or later). **If it does not, stop before launching** (the 90R pre-filed bills and the vote fixes would be read by older rules). Since the launch is one POST, "before launching" means: prove the active revision from the PM's note and the previous run's first line in Part 0a, and if the task's own first line shows an older image after the trigger, stop at once, report, and do not retry.
* **Gate A (I proved on my side with `git merge-base --is-ancestor`):** scrapers #515 (`3201c2e3`, 90R active) is an ancestor of `3e1b6a20`; core #251 (version order) and #252 (the Texas cleaner) are inside `d8719e90`.
* **ddp-sync and the manifest need no change:** the Texas manifest entry is `status: scraping`, `scrape.load_on_fargate`, `archive.enabled`, `enrollment.people_refresh` and `cloud_path` true; `replica_routing`, `legbot_replica`, `search_refresh`, `embedding` and `broker_bill_event_signal` false; `waf.profile: none`; scrape limit 21,600 s (6 h), archive limit 14,400 s (4 h). The host manifest is at a commit that contains the Texas cleaner rollout (read on my side from the commit, not on your host: Part 0a asks you to confirm).

## The trigger (exact)
`POST /ddp-sync/v1/trigger/openstates-scrape/tx?sessions=892,90R`

**Where the form comes from.** ddp-sync's trigger takes `?sessions=` as a **comma-separated list**, one entry per session code (`_parse_sessions` in `src/ddp_sync/api/routes/triggers.py`: "comma-separated, each in the form of `timing.<state>.sessions`", codes of letters, digits, `_ . -`; `90R` and `892` both match). It is the same form as the Wisconsin request (`?sessions=2026S1,2025`, note `332597a`), the Virginia 2027 run (`?full=true&sessions=2027`, note of 12-09) and the Texas first scrape of 12-06 (`sessions=892` alone, go `d88500d`). One trigger runs both sessions in turn, so no second trigger is needed. **No `full=true`, no `skip_people_check`, no `bill_no`, no other argument, no retry.** Expect `202` with `"sessions":["892","90R"]` and a run id. A 400 (the entry did not parse), 404 or 409 means stop and report.
**Texas has no `openstates_scrape.timing` entry in ddp-sync's `sync_schedule.yaml` on main, and a `scraping` state with no entry is not scheduled (SYNC-223): this manual run is the only one, and nothing starts Texas by itself on Sunday 12-13.** (Read from main; your host's file may differ: Part 0b asks.) Do not add a timing entry and do not restart ddp-sync for this.

## Gates (Part 0 proves each; stop if any fails)
1. **Order: the people re-import is read back first.** Your report of 12-10 (`report-tx-people-reimport`, commit `e81c21ba`, go `b7ed9503`): trial `processed 581 person files, 0 created, 5 updated`, ONE real run (18:30:53 to 18:31:09 UTC) with the same line, repeat `--safe` `0 created, 0 updated`; Texas people with a membership 580 before and after; printed names 7 rows; sponsorship unresolved still 193 of 4,039. **I verify the read-back on my side (read-only) and post `reply-verified-tx-people-reimport`; that note is the gate. Do not trigger before it exists.** (Status when this note was written: the report exists; my reply-verified is not posted yet; my own replica read of it is not done: not verified.)
2. **Image proven** (Gate A, the PM's note, and the first log line of the run).
3. **Nothing in flight for Texas** (a 409 from the trigger means a run or archive holds the lock: stop and report). Other states' runs do not block it (per-state locks, Fargate runs in parallel; one run per state). Do not restart ddp-sync while it runs (a restart marks the in-flight run orphaned and resumes it), and none planned within 6 hours after the start.
4. **Outside the windows (UTC):** not Sunday 12-13 from 02:00, not within 20 minutes of a nightly start (WA 02:30, USA 03:00, PA 04:00; read the live timing file) or of a weekly 12:00 slot. Suggested: a weekday between 13:00 and 16:00 UTC. This is an estimate: about 1.5 to 1.7 hours.
5. **Restore point recorded:** "now" in UTC (you cannot read the latest restorable time). The load is an upsert; there is no data rollback except the restore point.
6. **Baselines taken first** (Part 0c).
7. **The broker has no Texas bills and no Texas session row** (read-only, one line). If it reads any Texas bill, stop and tell me.

## What the scrape does to stored data (so a number that moves is expected)
* Session 892: the 692 bills are walked and imported again. Sponsors and voters are matched to people at import, so the 23 alias rows should now match: sponsorships unresolved about 170 of 4,039 (4.2%). The remaining 170 are Cook 54, King 43, Flores 37, Johnson 31 and Hinojosa 5 (bare surnames shared by two members: they stay unresolved by design).
* Session 90R: about 1,500 new bills with versions, sponsors and (few, if any) votes. **Pre-filers who are members-elect have no seat until the people change for the new members merges (planned 2027-01-12), so many 90R sponsorships may stay unresolved: that is measured and reported, not a failure of this run.**
* Nothing else changes: no new session row in the broker, no routing. The version stage and comparison changes come only from a later recompute (not part of this request).

## Expected size and time (an ESTIMATE from the 12-06 run on 892: collection 25 min, load 1 min, archive 20 min; the PR comment on OPEN-1464 sizes the 90R walk)
Collection about 54 minutes, archive 27 to 42 minutes, load a few minutes: **about 1.5 to 1.7 hours for 90R plus the 892 re-walk**, inside the 6 h scrape and 4 h archive limits. No WAF. Show the real numbers next to these.

## What runs after the scrape for Texas (read from ddp-sync main; Part 0b confirms on your host)
The pipeline is scrape, load, unmatched-voter check, then the archive, then the archive's hooks.
* **LegBot: does NOT start.** The archive's LegBot hook returns at once for a state whose manifest `legbot_replica` is false, and logs `archiver_triggered_legbot_skipped_legbot_replica_off` (Texas: false; LegBot for Texas is not approved or switched on). **Please report that log line.**
* **Archive: runs** (`archive.enabled` true): text extraction of every new and changed bill version, which is the 27 to 42 minutes above. Report documents archived, duration, any 401/403 and retries.
* **Search refresh and embedding: off** for Texas (`search_refresh`, `embedding` false). **The two broker signals** (bill events and scorecard refresh) are off in ddp-sync's settings on main and in the Texas manifest: **report whether any post to the broker happens**; none should.
* The unmatched-voter check runs after the load: report its line (Texas had `new_names=24` on 12-06).

## Part 0 (read-only; paste the lines)
0a. The active `ddp-scrapers` revision, its scrapers and core commits and the Gate A proof (or the PM's registration note, quoted); the host manifest commit and the `tx` block values; the people re-import read-back is mine to verify (gate 1).
0b. Whether `sync_schedule.yaml` on the host has any `tx` timing entry (expected none); the next scheduled starts; the log lines the archive hooks print.
0c. **Baselines** (expected as the replica I read shows them today; yours win, a difference is a finding). Session 892: bills 692, versions 1,080, vote events 235, person votes 21,093 of which 833 unresolved; sponsorships 193 of 4,039 unresolved. 90R: 0 bills.
```sql
-- bills per session. Expect 892 | 692, every other session 0 (90R absent)
select s.identifier, count(b.id) from opencivicdata_legislativesession s left join opencivicdata_bill b on b.legislative_session_id=s.id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' group by 1 order by 1;
-- versions per session. Expect 892 | 1080
select s.identifier, count(v.id) from opencivicdata_bill b join opencivicdata_legislativesession s on s.id=b.legislative_session_id join opencivicdata_billversion v on v.bill_id=b.id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' group by 1 order by 1;
-- documents per session, flagged and with a comparison
select s.identifier, count(*), count(*) filter (where d.is_bill_version is null), count(*) filter (where d.is_bill_version is false), count(*) filter (where d.diff_from_previous_version is not null), count(*) filter (where d.is_error) from ddp_bill_version_document d join opencivicdata_bill b on b.id=d.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' group by 1 order by 1;
-- vote events and person votes per session. Expect 892 | 235 events | 21093 person votes | 833 unresolved
select s.identifier, count(distinct ve.id), count(pv.id), count(pv.id) filter (where pv.voter_id is null) from opencivicdata_voteevent ve join opencivicdata_legislativesession s on s.id=ve.legislative_session_id left join opencivicdata_personvote pv on pv.vote_event_id=ve.id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' group by 1 order by 1;
-- sponsorships per session (person rows only: the quality gate's own query). Expect 892 | 4039 | 193
select s.identifier, count(*), count(*) filter (where bs.person_id is null) from opencivicdata_billsponsorship bs join opencivicdata_bill b on b.id=bs.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' and bs.entity_type='person' group by 1 order by 1;
-- the unresolved sponsor names. Expect Cook 54, King 43, Flores 37, Johnson 31, Hinojosa 5, Fairly 16, Perez Vincent 7
select bs.name, count(*) from opencivicdata_billsponsorship bs join opencivicdata_bill b on b.id=bs.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:tx/government' and bs.entity_type='person' and bs.person_id is null group by 1 order by 2 desc;
```
0d. The broker's Texas line (gate 7). 0e. That no ddp-sync restart is planned within 6 hours after the intended start.

## Part 1 (HOLDS for a go note quoting Ramon's own words)
Gates met (my `reply-verified-tx-people-reimport` exists), restore point recorded, baselines pasted, start time chosen and told to me. **One call:** `POST /ddp-sync/v1/trigger/openstates-scrape/tx?sessions=892,90R`. Paste the HTTP answer, the run id and the start time. **No retry, ever, from this note.**

## Part 2. Stop rules while it runs (stop = trigger nothing, post a note, wait for me and Ramon)
1. **Any 403, 429, challenge page or timeout** in the task log or ddp-sync's log (quote the first such line and the time since start), any traceback or ERROR line, or ddp-sync marking the run failed or stalled. **No retry; one run; report.**
2. **A run that exceeds the limits:** the scrape past 6 h, the archive past 4 h, or no new task-log line for 45 minutes (ddp-sync's own stall rule). Stopping the task by hand is not yours or mine to decide.
3. **A first-line image mismatch** (see the stop condition above).
4. Status notes at 1 h and 2 h since the trigger (last log line, the rate).
5. After the run: stop and report (do not retry or fix) if the load rejected any bill, or session 892 bills fall below 692.

## Part 3. What you report (`report-tx-scrape-892-90R-OPEN-1024-<date>.md`, one note at the end)
Run id; the `scraper image:` line; start and end and the durations of collect, load and archive; the collector line (bills found, failed, fetch errors) and the line naming the sessions run; the load line and the done line (counts, `bills_saved`, `status=completed failed=0`, errors); the unmatched-voter line; the archive result and the LegBot-hook log line; whether any broker post happened; **the Part 0c queries again, as printed.**

## Expected after (my arithmetic; mark each matched or not; anything not measured is "not verified")
| Item | Before | Expected after |
|---|---|---|
| Session 892 bills | 692 | 692 |
| Sponsorships 892 (person rows) unresolved | 193 of 4,039 = 4.8% | about 170 of 4,039 = 4.2% (limit 4.7%) |
| Vote attribution (all Texas) | 833 of 21,093 = 3.9% | to be re-measured |
| Version stage coverage | 0 of 1,080 | to be re-measured (90R added) |
| 90R bills | 0 | about 1,500 (an estimate) |
| 90R sponsorships unresolved | none yet | first measurement; may stay unresolved for members-elect |

## Not authorized
Any other state; "all"; **a second run or any retry after a block**; `full=true`, `skip_people_check`, `bill_no`; a people load or re-import; a recompute, relink or re-extract; a restart (ddp-sync or anything else); the broker, session rows, BROKER-742 or any broker step; a LegBot run or `legbot_replica` change; `replica_routing`; `status: live` or any switch-on; a `timing.tx` entry or any ddp-sync config change; an image build or registration; a manifest change; Voatz; stopping or killing the task by hand; any value or secret in a reply.

## What I check on my side after your report (read-only)
`quality_check.py --structural tx` on the replica with core `d8719e90`: sponsorships near 4.2% for 892 (limit 4.7%), vote attribution, version stage coverage; a first measurement of 90R (sponsors unresolved, versions, documents); the 23 alias rows resolved; bills 692 for 892; other states unchanged. Then `reply-verified-tx-scrape` (not a go). What I cannot check: replica lag and your host's logs.

## What the broker needs AFTER (each its own go or ticket, NOT part of this request)
A 90R session row in the broker (a separate go; the pending set of session rows for Texas), BROKER-742 live before go-live, the counted-vote list approval after this rescrape, then switch-on.

## Words for Ramon (the PM brings them)
"Run ONE Texas scrape of sessions 892 and 90R on image v168 as in the note, after the people re-import is read back; stop at the first block."

Tickets: OPEN-1024, OPEN-1373, OPEN-1464 (epic OPEN-146). Related: SYNC-223.

Written by the Onboard New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
