# REQUEST (NOT A GO; the run HOLDS for a go note): ONE Minnesota re-scrape of session 2025-2026 on image v172, so every Senate vote event gets its order key (OPEN-1518, OPEN-1028). 2026-12-10

Written by the Onboard New States session (OPEN-146, Minnesota OPEN-1028). **This note is NOT A GO.** Nothing in it may be started until a `go-` note on this branch quotes Ramon's own words naming Minnesota. Part 0 (reads) needs no go.

## What I need from you
1. **Part 0 (read-only, do now):** paste the baselines in section "Baselines" (the SQL is below), the host's manifest commit and the `mn` lines, what is in flight, and the next scheduled starts. Say "not read" for anything you cannot read.
2. **Part 1 (the one run): HOLDS until a go note quoting Ramon's own words naming Minnesota.** When it arrives, run exactly the one call in "The trigger", after every gate passes, and no retry.
3. **When the run ends, one report** with the lines listed in "What you paste", then the Part 0 queries again. Then stop and wait for my `reply-verified-mn-rescrape-v172`.
4. **Part 3 (what happens afterwards at the archive and hooks)** is only for you to read back and report; nothing for you to run.

## What this does and why (plain words)
Minnesota's Senate vote events carry no order key. Counted once per bill and chamber, the passage votes re-measure at exactly 402 votes on 261 bills; the broker's same-day rule needs an order key to pick one of two same-day Senate votes, and without one it keeps both (414 votes, Senate 176 instead of 164). Twelve Senate bills have a same-day pair: HF 1141, 2432, 2438, 3900, 4063 and SF 1714, 1959, 2077, 2216, 4401, 4476, 4612 (OPEN-1028 comments 30854 and 30855). OPEN-1518 fixed the scraper in scrapers PR #538 (merged as `9003eeb410f8c1d414fb7d25049a9d3ae2dbc28a`): each Senate vote event gets extras `senate-rollcall-num` = its 1-based position in the bill's Senate action list, and Senate entries on one bill with the same date, same tally and identical voter lists become one event (only the HF 2432 and SF 4612 pairs in the 245-event corpus). The data changes only after a scrape on an image that carries #538, and the key reaches every Senate event only if the whole session is re-read.

## The code and image
* Image v172 (the PM's registration note, ddp-open-states `update-scrapers-image-v172-registered-revision-169-db-96-ca-59-core-966f991b-NOT-A-GO-20261210.md`): tag `v172` digest `sha256:05bf108b16e1982aae8395228a091146357b696e3c836036a07ff80b5bfb9ca0`; task-definition revisions `ddp-scrapers:169`, `ddp-scrapers-db:96`, `ddp-scrapers-ca:59` (previous v171 = 168 / db 95 / ca 58). Core `966f991b9b7dfe1bff4f1113ec68379cd2a318ee`; scrapers main at build time `9003eeb4` (carries #538, Texas listing retry #537, Louisiana #534/#536, Colorado dates #535). Not verified by me: which revision is the ACTIVE one when you start (your role cannot read ECS); the first log line settles it.
* **IMAGE STOP CONDITION (gate, before the POST is even trusted to run):** the run's first `scraper image:` line must read `scrapers=9003eeb4...` (or a later commit that contains it) and `core=966f991b...` (or later). If it shows anything older, **stop**: the Senate events would not get the key. Because you can only read that line after the task starts, the order is: this is the one POST; if the line is wrong, report it at once and do not trigger again (the in-flight run stays yours to report on, stopping a task is not yours or mine to decide). If a v173 or later is the active revision, say so; it is acceptable only if its line shows the two commits above or newer.
* Disclosure from the PM's v172 note: the LOAD step of this run is a separate Fargate task (Minnesota's `load_on_fargate` has been true since the 12-09 23:31 UTC rollout) and resolves the latest active `ddp-scrapers-db` revision (96 on v172). Please say in the report which image each step (collect, load, archive) used.

## The trigger (exact)
`POST /ddp-sync/v1/trigger/openstates-scrape/mn?sessions=2025-2026&full=true`

One call. No `skip_people_check` (Minnesota's 200 legislators are loaded; a 409 on the people check means stop and report), no other argument, **no retry**. A 202 answers `{"status":"started","target":"mn","sessions":["2025-2026"],"full":true}`; paste it and the run id.

Where the form comes from (all read, not invented):
* ddp-sync `main`, `src/ddp_sync/api/routes/triggers.py`, `trigger_openstates_scrape` and `_parse_sessions` (SYNC-181): `?sessions=` is a comma-separated list of session codes, each in the form of `timing.<state>.sessions`; `?full=true` makes every collection full with no `start=` cutoff (cloud path only; Minnesota is on it).
* The bare-code form is the one the earlier lines used: Wisconsin `?sessions=2026S1,2025`, Texas `?sessions=892,90R`, Virginia `sessions=2027`; the Minnesota full re-scrape of 12-08 (run `mn-3fe471268ec5`) used `?full=true` with no session.
* The Minnesota session code is the scraper's own identifier: openstates-scrapers `scrapers/mn/__init__.py`, `identifier: "2025-2026"` (name "2025-2026 Regular Session", `_scraped_name` "94th Legislature, 2025-2026", `active: True`). The code is also a legal `_SESSION_CODE` (letters, digits, hyphen). The special session `2025s1` and every other session are NOT run.
* Why `full=true` although the host's `scrape.start_filter` is now true (live at `d02b1424`): with the filter on and a saved "last read" present, a plain run would walk only bills with a newer action line and would not rewrite the other Senate events. `full=true` removes that cutoff. (Per your 12-10 00:08 note no Minnesota watermark has been promoted yet, so a plain run would also be a full walk; `full=true` makes it certain.)

## Gates (all must hold; report each with its evidence; if one fails, do not start and report which)
A. A `go-` note on this branch quoting Ramon's own words naming Minnesota. The wording the PM will bring him: "run ONE Minnesota scrape of session 2025-2026 on image v172 as in the note; stop at the first block".
B. Baselines (Part 0) captured immediately before and match the "expected before" lines, or the difference explained; if V1 or B1 differ and you cannot explain it, stop.
C. No Minnesota run or archive in flight and no Minnesota pipeline lock held (the trigger answers 409 if one is; stop and report, do not add options).
D. **Window (UTC):** not from Sunday 02:00 (every weekly state starts then; the full walk of Sunday 2026-12-13 02:00 is expected to publish the Minnesota watermark); start early enough to end before then (the 12-08 run took about 3 h 48 min to the end of the load; start by Saturday 12-12 about 18:00 at the latest); not within 10 to 12 minutes before or after any ddp-sync scheduled start for Minnesota's run window, and no ddp-sync job for Minnesota in the last 10 to 12 minutes; avoid the nightly starts (wa 02:30, usa 03:00, pa 04:00) and any weekly 12:00 slot you cannot overlap safely. One run per state; other states' parallel Fargate runs are fine.
E. No ddp-sync restart planned in the next 12 hours (a restart orphans the in-flight run and resumes it).
F. Your own restore point: record "now" (you cannot read the latest restorable time) and take your usual backup of Minnesota's affected tables.

## Expected duration (an estimate, from the 12-08 re-scrape)
From your 12-08 report on run `mn-3fe471268ec5`: collector 12,296 s (3 h 25 min), collection done 16:47:50 UTC, load done 17:02:57 (13,669 s from start), archive done 17:04:59, pipeline done `failed=0 sessions=1`. This time the load is a Fargate task (a new thing; the 12-08 load ran inside ddp-sync) and the archive should be short (nothing new to extract). **This is an estimate**, expect about 4 h end to end. Limits as I read them in the manifest on main: `scrape.timeout_s` 21,600 (6 h, the local-scrape ceiling), `archive.timeout_s` 86,400 for Minnesota (the 4 h default is raised), `fargate_max_wait_s` 259,200 (an alert age, not a stop; the 45-minute stall stop still applies). A scrape beyond 6 h is a stop rule (below).

## Baselines (read-only SQL on the production database; I run the same on the Mac replica)
```sql
-- V1 Minnesota 2025-2026 vote events by label
select count(*) events,
       count(*) filter (where 'passage' = any(ve.motion_classification)) passage,
       count(*) filter (where 'amendment' = any(ve.motion_classification)) amendment,
       count(*) filter (where cardinality(ve.motion_classification)=0) unlabelled
from opencivicdata_voteevent ve join opencivicdata_legislativesession s on s.id=ve.legislative_session_id
where s.jurisdiction_id like '%/state:mn/%' and s.identifier='2025-2026';
-- expected before: events 710, passage 505, amendment 113, unlabelled 92
-- V2 Senate and House vote events, and how many Senate ones already carry the order key
select o.classification chamber, count(*) events,
       count(*) filter (where ve.extras ? 'senate-rollcall-num') with_senate_key
from opencivicdata_voteevent ve join opencivicdata_legislativesession s on s.id=ve.legislative_session_id
join opencivicdata_organization o on o.id=ve.organization_id
where s.jurisdiction_id like '%/state:mn/%' and s.identifier='2025-2026' group by 1 order by 1;
-- expected before: lower 465 / 0, upper 245 / 0
-- V3 the 12 same-day Senate passage pairs (bill, day) and the HF 2432 / SF 4612 rows
select count(*) same_day_senate_passage_groups from (
  select ve.bill_id, ve.start_date::date d from opencivicdata_voteevent ve
  join opencivicdata_organization o on o.id=ve.organization_id
  join opencivicdata_legislativesession s on s.id=ve.legislative_session_id
  where s.jurisdiction_id like '%/state:mn/%' and s.identifier='2025-2026' and o.classification='upper'
    and 'passage'=any(ve.motion_classification) group by 1,2 having count(*)>1) x;
-- expected before: 12
select b.identifier, ve.start_date::date d, count(*) n from opencivicdata_voteevent ve
join opencivicdata_bill b on b.id=ve.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id
join opencivicdata_organization o on o.id=ve.organization_id
where s.jurisdiction_id like '%/state:mn/%' and s.identifier='2025-2026' and o.classification='upper'
  and b.identifier in ('HF 2432','SF 4612') group by 1,2 order by 1,2;
-- expected before: HF 2432 2025-04-30 1, 2025-05-18 2; SF 4612 2026-04-29 1, 2026-05-17 2
-- B0 Minnesota 2025-2026 bills and the person-vote count
select count(*) bills from opencivicdata_bill b join opencivicdata_legislativesession s on s.id=b.legislative_session_id
where s.jurisdiction_id like '%/state:mn/%' and s.identifier='2025-2026';
-- expected before: 10588 (person votes for all of Minnesota: 77,659 at your 12-08 report; paste today's)
-- B1 Minnesota documents and stored comparisons (all Minnesota sessions, as in the 12-08 request)
with mn as (select d.* from ddp_bill_version_document d join opencivicdata_bill b on b.id=d.bill_id
            join opencivicdata_legislativesession s on s.id=b.legislative_session_id
            where s.jurisdiction_id like '%/state:mn/%')
select count(*) documents, count(distinct bill_id) bills,
       count(*) filter (where diff_from_previous_version is null) comparison_null,
       count(*) filter (where diff_from_previous_version = '') comparison_empty,
       count(*) filter (where diff_from_previous_version <> '') comparison_nonempty,
       count(*) filter (where diff_baseline_id is not null) with_baseline,
       count(*) filter (where is_bill_version is null) flag_unset,
       count(*) filter (where is_bill_version is false) flag_not_a_version,
       count(distinct (bill_id, version_note, version_date)) versions
from mn;
-- expected before (your 12-08 17:35 report): 11794 / 10566 / 10588 / 23 / 1183 / 1206 / 0 / 0 / 11794
```
The Mac replica gave (read 2026-12-10, replication lag not stated): bills 10,588; events 710 (passage 505, amendment 113, unlabelled 92); Senate 245 events on 184 bills, 0 with the key; House 465; 12 same-day Senate passage groups; HF 2432 and SF 4612 rows as above. Not measured by me: B1 and person votes today (your numbers stand).

## Expected after (what I will compare; numbers not measured yet are estimates)
* **Senate vote events: the key `senate-rollcall-num` present on ALL Senate vote events.** Count expected 243-245: two duplicate pairs merge into one each (HF 2432 and SF 4612), so 243 if both merge, 245 if neither; the exact figure is measured by ONS.
* **House vote events unchanged (465).** Total vote events 708-710. Total passage-labelled votes change by at most -2 (505 down to 503-505); amendment 113 and unlabelled 92 unchanged unless a merged pair carried one of those labels (any difference is reported with the rows).
* Bills 10,588, versions 11,794, documents 11,794 and the B1 line unchanged. Person votes may fall by the voters of a merged event (about 67 per merged event; an estimate, I will report the exact drop).
* 0 new errors in the run (collector `failed`, load rejects, archive aborts).

## Stop rules (stop = trigger nothing more, post a note, wait for me and Ramon; no retry, no automatic rollback)
* Any 403, 429, captcha, timeout or traceback from the legislature's site or the scraper: **no retry, one run**, report the lines.
* A 400, 404 or 409 from the trigger.
* The first `scraper image:` line shows scrapers older than `9003eeb4` or core older than `966f991b`.
* The run exceeds the limits above (6 h to the end of the collection; ddp-sync's 45 minutes with no log line applies as before; stopping the task is not yours or mine to decide).
* The load prints a duplicate-key error or rejects bills; the collector line shows a session other than 2025-2026.
* Bills, versions or documents differ from the expected-after lines.

## What you paste when it ends (one report)
Run id; the `scraper image:` line and the task-definition revision of each step if you can read it; start and end times of collect, load and archive; the collector line (found, failed, fetch errors, the session line); the `cloud_scrape: done` line (bills, vote events, documents, person votes, `new_names`); whether the `watermark promoted (SYNC-226)` line was logged for `mn` (it should be this time, since the load is a Fargate task; say "no such line" if none); the archive done line and the closing `openstates_pipeline: done` line; then the Part 0 queries again, as printed.

## Part 3: the archive and LegBot hooks (read, report, nothing to run)
After the scrape and load, ddp-sync runs the archive for Minnesota (`archive.enabled: true`, ceiling 24 h, two retries then an alert), then the post-archive LegBot hook. **LegBot for Minnesota is NOT on** (`enrollment.legbot_replica: false` in the manifest): per ddp-sync's `triggers.py` (SYNC-186) the dispatch answers `legbot_replica_off` and does nothing. Please report the archive result and that line (or "no LegBot line"). Also: the loader should promote the Minnesota watermark after this good load, so Sunday's run (start_filter true) becomes incremental; say what the promoted value is if you can read it ("not read" is fine).

## Not authorized by this note
Any other state; `all`; a second run or any retry after a block; `sessions` other than `2025-2026`; `skip_people_check`; a recompute (the stored comparisons are expected to survive, as on 12-08); a people load; a restart of anything; a broker or session-row step; LegBot or `legbot_replica`; switch-on or `replica_routing`; an image build, registration or deregistration; a manifest change or rollout; `onboard_jurisdiction` real run (it overwrites every session row from 2022 on; never without Ramon's go and a list of what it overwrites); any Voatz action; any value or secret in a reply.

## What I check on the Mac side afterwards (then `reply-verified-mn-rescrape-v172`, NOT A GO)
1. Counts: bills, versions, documents, person votes, vote events by chamber and label against "Expected after" (replication lag stated; if the numbers have not arrived I say so and wait).
2. The key `senate-rollcall-num` is present on every Senate vote event, plain digits, monotonic within a bill; House events untouched; the HF 2432 and SF 4612 pairs are one event each; HF 4063's repassage (64-3) has the higher key than its third reading (63-3).
3. **The re-measure on the broker's own same-day rule** (the broker's function or its equivalent from code, on the replica; I will not run anything on production): expected **402 votes on 261 bills (House 238, Senate 164)**, with the 12 same-day pairs counted once each.
4. Stage 3 `quality_check --structural mn`, the bill-stage check, and the other states' vote-label and comparison checksums unchanged (a state with a run of its own in the window is named and explained).
Everything not measured above is "not verified": the host manifest commit, the active image revision, and whether Minnesota has a timing entry (none was read; it is registered weekly Sunday 02:00 per your 12-10 report).

Tickets: OPEN-1518 (the fix, scrapers #538, merge `9003eeb4`), OPEN-1028 (Minnesota go-live, line 15b).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
