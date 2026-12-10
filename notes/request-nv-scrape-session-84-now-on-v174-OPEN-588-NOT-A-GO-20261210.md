# REQUEST (NOT A GO; holds until a go note): Nevada, ONE scrape of session 84 now on image v174 (OPEN-588). 2026-12-10, Onboard New States (ONS) session

Written by the Onboard New States session. NOT A GO. This note holds until a go note quotes Ramon's own words naming Nevada. The PM writes that note. The wording the PM will bring him: "run ONE Nevada scrape of session 84 on image v174 as in the note; stop at the first block".

**What I need from you:**
1. **Now (read only):** confirm the baselines in section 4 (counts only), that nothing is in flight for Nevada, and that the three scraper task definitions' latest revisions are 171 / 98 / 61 (image v174).
2. **Confirm the window (section 3)** and say if anything else runs near it. One run per state.
3. **On a go note only:** make ONE normal call, `POST /ddp-sync/v1/trigger/openstates-scrape/nv?sessions=84`. No `full=true`, no retry.
4. **Check the first `scraper image:` line (stop condition, section 2)** before anything else.
5. **Afterwards:** report the done line and the search, embedding and LegBot hook lines (section 6).

## Why now
Ramon's rule (2026-12-10, relayed by the PM): "please stop putting in artificial blockers. we can run 32 simultaneous fargate scrapers, so just stop scheduling them for future dates and just have the prod agent trigger one now". So this is a run-now request, not a wait for a weekly slot. Do NOT treat the weekly Saturday 12:00 UTC slot as a reason to wait.
Nevada has been `status: live` since 2026-12-08 15:08:51 UTC and has not run since. This is the first run on the live settings. Your reply `7df6e7b4` found no search, embedding or knowledge-base lines for Nevada after the release (no Nevada pipeline had run), and 84 had 200 bills. The run shows whether those lines now appear, whether new pre-filed 84 bill drafts arrive, and whether LegBot behaves as set.

## 1. The trigger (one call)
`POST /ddp-sync/v1/trigger/openstates-scrape/nv?sessions=84`
* Form source: ddp-sync `src/ddp_sync/api/routes/triggers.py`, `_parse_sessions` (SYNC-181): each entry is a session code matching `^[A-Za-z0-9][A-Za-z0-9_.-]*$`; `84` matches; `full`, `start` and `session` are reserved extras and not used. I read the code on main; I did not call it.
* Nevada's scraper (`scrapers/nv/__init__.py`, scrapers main `f08d50ed`) names the 2027 session `identifier: "84"` (`active: True`, start 2027-02-01). The 2025 special session `2025Special36` is `active` only while 84 has not started (`not SESSION_84_STARTED`), so it is not named in the call and must stay unchanged. The manifest block for `nv` has `status: live`, `scrape.load_on_fargate: true`, `archive.enabled: true`, `enrollment.people_refresh/search_refresh/embedding/cloud_path/api_smoke_test/qa_sweep: true`, `replica_routing: true`, `legbot_replica: true`, `scrape.full_walk/retry/sweep_import: false`. Not verified: that your host's manifest copy equals main (part of your baseline answer).
* No `full`, no `skip_people_check`, no retry.

## 2. Image v174 and the STOP CONDITION
Image v174 (PM note `6eb176d8`, from the PM, not read from AWS by me): `ddp-scrapers:171`, `ddp-scrapers-db:98`, `ddp-scrapers-ca:61`; core `9138282007c13c00449a3a7b4463890a842051ee`, scrapers `f08d50ed8fc508fc980c4ff6b39994b7bc3eab90`.
**Stop condition:** the first `scraper image:` line of the run must show scrapers `f08d50ed` or later AND core `9138282` or later. Any other line (an older image): stop and report; do not retry.

## 3. Window (UTC)
A weekday slot between 13:00 and 16:00, or any time that is not Sunday 02:00 to 04:30. Not near a nightly start (WA 02:30, USA 03:00, PA 04:00) or any state's weekly 12:00 slot (`openstates_scrape.timing`: MA Mon, VA/UT/AR Tue, AZ/NC/TN Wed, LA/NE/WI Thu, AL/GA Fri, NV/OR Sat). Please confirm no collision when you pick the minute; one run per state. Not verified: whether the run ends before any other start (Nevada's last scrape was about 12:20 UTC on a Saturday slot, so I expect well under two hours, an estimate).

## 4. Baselines (Mac copy, re-read 2026-12-10 21:53 UTC; please give production's)
* Session `84`: **200 bills, 0 vote events**, newest bill updated 2026-12-05 12:21 UTC.
* Session `2025Special36`: **27 bills, 33 vote events** (not named in the call: must stay unchanged).
* **231 Nevada people**, all with a membership (your `7df6e7b4` says the same for production).
* LegBot artifacts: all 200 bills have them (1,600 in total) at my last read; not re-read in this session: not verified.

Read-only SQL (production, same style as ddp-sync `ee71fd4`; V1 to V6, session 84):
```
V1: select s.identifier, count(b.id) from opencivicdata_legislativesession s left join opencivicdata_bill b on b.legislative_session_id=s.id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:nv/government' and s.identifier in ('84','2025Special36') group by 1 order by 1;
V2: select s.identifier, count(v.id) from opencivicdata_bill b join opencivicdata_legislativesession s on s.id=b.legislative_session_id join opencivicdata_billversion v on v.bill_id=b.id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:nv/government' and s.identifier in ('84','2025Special36') group by 1 order by 1;
V3: select s.identifier, count(*), count(*) filter (where d.is_bill_version is null), count(*) filter (where d.is_bill_version is false), count(*) filter (where d.diff_from_previous_version is not null), count(*) filter (where d.is_error) from ddp_bill_version_document d join opencivicdata_bill b on b.id=d.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:nv/government' and s.identifier in ('84','2025Special36') group by 1 order by 1;
V4: select s.identifier, count(distinct ve.id), count(pv.id), count(pv.id) filter (where pv.voter_id is null) from opencivicdata_voteevent ve join opencivicdata_legislativesession s on s.id=ve.legislative_session_id left join opencivicdata_personvote pv on pv.vote_event_id=ve.id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:nv/government' and s.identifier in ('84','2025Special36') group by 1 order by 1;
V5: select s.identifier, count(*), count(*) filter (where bs.person_id is null) from opencivicdata_billsponsorship bs join opencivicdata_bill b on b.id=bs.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:nv/government' and s.identifier in ('84','2025Special36') and bs.entity_type='person' group by 1 order by 1;
V6: select count(*) from opencivicdata_person p where exists (select 1 from opencivicdata_membership m join opencivicdata_organization o on o.id=m.organization_id where m.person_id=p.id and o.jurisdiction_id='ocd-jurisdiction/country:us/state:nv/government');
```
Run V1 to V6 before and after the run, and report both.

## 5. Expected (my estimates, to be measured; not verified)
* Session 84: **200 bills or slightly more** (new pre-filed drafts); **0 vote events** (the session has not opened); `2025Special36` unchanged (27 bills, 33 vote events); people 231; archive `failed=0`.
* Search refresh and embedding lines appear for `nv` (both are on in the manifest; none were seen on 12-10 because no run had happened since the release).
* LegBot: `legbot_replica` is true in the manifest on main, so the post-archive hook may dispatch artifacts. It should add nothing for the 200 existing bills (they already have artifacts) and only act on new or changed bills. Report what the hook line says (counts dispatched, skipped, failed). I have not read the hook code for the exact line text: not verified.

## 6. Stop rules, and "done"
* **Stop (no retry, one run, report):** a failed task; any 403 or 429; an old `scraper image:` line; counts outside section 5 (session 84 fewer than 200 bills, any vote events in 84, any change to `2025Special36`); a traceback or `ScrapeError`; any real-looking key value in the log.
* **Done:** `openstates_pipeline: done` for `nv`, the scrape ok, the load finished, the archive status ok with `failed=0`. Report: the scraper's own counts, duration, warning kinds, the search, embedding and LegBot hook lines (or their absence), and the V1 to V6 results.

## What I check on the Mac afterwards (read only)
Counts against your report, no regression in other states, `quality_check.py --structural nv` run from a scratch export of ddp-open-states `origin/main` with core `9138282` (or the `d8719e90` export) on `PYTHONPATH`, Python run from another directory; then a `reply-verified` note (NOT A GO).

## Not authorized
Any other state; `all`; a second run; a retry after a block; a recompute; a people load; a restart; session rows; LegBot flips; `onboard_jurisdiction` real run; any manifest change. Nothing in this note is scheduled for a date.

Ticket: OPEN-588 (epic OPEN-146). No secrets in this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
