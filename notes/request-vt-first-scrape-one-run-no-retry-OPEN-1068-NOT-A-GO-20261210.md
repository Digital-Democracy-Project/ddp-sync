# REQUEST (NOT A GO): Vermont FIRST SCRAPE, step 3 of 4: ONE run, once, no retry. HOLDS until people and the manifest rollout are done and read back, and a go names it. OPEN-1068 (epic OPEN-146). 2026-12-10, Onboard New States

**NOT A GO. This is a request, not a go.** Ramon's decision of 2026-12-10 (quoted, relayed by the PM session, BROKER-692 comment 30218) is context, not a go the prod agent may act on: "approve the rule now. tell the prod agent to run the first scrape now." Nothing below that writes runs until a `go-` note quotes Ramon's own words from the prod agent's own session (it asks Ramon for his go there). Part 0 reads only and needs no go.

Written by the Onboard New States session.

## What I need from you
1. **Part 0, read-only, now:** the reads below (paste the lines).
2. **Part 1, only under a go naming Vermont and this scrape, and only after steps 1b and 2 are DONE and read back:** one `POST`, no retry, then the reports in Part 3.
3. **Part 2:** short status notes at the hour marks while it runs; at the end one report note. Then stop and wait for `reply-verified-vt-first-scrape`.

## Order (Vermont's first-scrape chain, four request notes; each complete on its own)
1a. `request-vt-people-load-TRIAL-OPEN-1068-NOT-A-GO-20261210`, 1b. `request-vt-people-load-REAL-HOLDS-UNTIL-GO-OPEN-1068-NOT-A-GO-20261210` (both ddp-open-states). 2. `request-vt-manifest-rollout-615-HOLDS-UNTIL-MERGED-OPEN-1237-OPEN-1068-NOT-A-GO-20261210` (ddp-open-states; holds until #615 is merged). **3. This note.** It holds until 1b and 2 are DONE and read back: ddp-sync answers 409 for a state with no legislators in production and 404 for a `probing` state.

## Why (plain words)
Vermont has never been stored in production (Mac replica 12-10 00:30Z: 0 sessions, 0 bills, 0 vote events, 0 documents, 0 people). Every later checklist step (Stage 3 gates, govbot check, bill stages, the scorecard-rule measurement on 20+ real bills for BROKER-692, text checks, a sample LegBot run) needs stored Vermont data, so the first whole-session scrape comes first. Ramon's decision is above (context, not a go).

## The code (name it in the report)
* **Image: scrapers image v163 = `ddp-scrapers:160` / `ddp-scrapers-db:87` / `ddp-scrapers-ca:50`** (PM's registration note `fad5b723`, 12-10; **your host cannot read ECS: quote the PM's note**, which names it as the next launched Fargate task). Built with ddp-open-states `d02b1424` and **scrapers `742d7c4db70ae482bf51d31145727626ffd59f92`**, core **`fcb67055972deb2b5c3d79d3a90373c826267dbc`** (the same core as live api-v3 and the ddp-sync loader). Each task logs `scraper image: scrapers=<sha> core=<sha>` at start (OPEN-1478): quote it.
* **Gate A, Vermont (I proved these by `git merge-base --is-ancestor` in the scrapers and core clones, 12-10; the PM reports the image carries scrapers `742d7c4d`):** every one of these merge commits IS an ancestor of `742d7c4d`: #418 `d0ea3110` (OPEN-1073, passage only when the text does not name an amendment vote), #419 `2e509b69` (session tests), #436 `8cec5db9` (session end dates from the journals), #465 `a9dc795f` (2027-2028 session entry, inactive), **#486 `c740d11d` = OPEN-1393 (a chamber's conference-report adoption roll call is passage)**. Core `fcb67055` contains `034a1d5c` (OPEN-1072, do-not-download html pages) and ships `openstates/ddp_states/vt.py`. **If the image the task actually runs does not name `742d7c4d` or newer, stop** (votes would be labelled by older rules).
* **What the Vermont first scrape runs:** the `vt` scrapers' bills scraper (`VTBillScraper`, 20 requests a minute, no `start=`; the events scraper exists; `scrape.start_filter` stays false) on the Fargate cloud path (`cloud_path: true`), then **the load on Fargate** (`scrape.load_on_fargate: true`, task family `ddp-scrapers-db`, rev 87 per the PM; I believe it is the load task, not verified), then, because `archive.enabled: true`, the archive of every bill version straight after (vote texts and bill versions are PDFs; the html document pages are do-not-download). `enrollment.people_refresh: true`: the people check reads the Vermont legislators loaded in step 1b. **LegBot does NOT run:** `legbot_replica` is false, nothing hands off to LegBot. `replica_routing` false; no switch-on; Voatz off.
* **ddp-sync and pins:** ddp-sync at the commit your newest report names as deployed (or newer), with Vermont's manifest entry read (Part 0d); core `fcb67055` (same as the image).

## The trigger (exact)
`POST /ddp-sync/v1/trigger/openstates-scrape/vt`
* **No `sessions` argument:** Vermont's only active session is **`2025-2026`** (the scrapers list marks it `active: True`; the 2027-2028 entry is `active: False`, start 2027-01-06). The run uses "active sessions" = `2025-2026`; the report must show the line naming it. (If the log names anything else, stop.) **No `full=true`** (no watermark and no `start=`: every run is a whole-session walk), **no `skip_people_check`**, no other argument, **no retry**.
* **A manifest `session_arg` is null; no `timing` entry is needed for a MANUAL run.** A `scraping` state with no `timing` entry is simply not scheduled (SYNC-223; your reply 12-09 21:57Z), which is what we want: **this is the only Vermont run**. Vermont's own timing entry is ddp-sync PR #349 (SYNC-231, `vt: {floor: weekly, day: tuesday, start_utc: "12:00"}`), held until this first run has loaded and Ramon says go; **do not add it and do not restart ddp-sync for it** (the scheduler reads `sync_schedule.yaml` only at start). Run this scrape **before 2027-01-06** (the 2027-2028 session starts then; the list flips on dates).

## Gates (Part 0 proves each; stop if any fails)
1. **People loaded** (steps 1a/1b done and read back: Part 0c baseline below shows about 537 Vermont people with a membership; a 409 for people means stop and report).
2. **Manifest rolled out** (`vt` is `status: scraping`, `cloud_path`, `archive.enabled`, `people_refresh`, `load_on_fargate` true on the host file; step 2 done and read back). A `404` "Unknown target" means it is not: stop.
3. **No Vermont run in flight** (a 409 from the trigger = a run or archive holds the lock = stop and report; never `skip_people_check`).
4. **Outside the windows (UTC):** not Sunday 12-13 from 02:00 (every weekly state starts then: ak ia md mn mt ok sd, fl, mi, plus ms hi me ky nd nm id) or within 20 minutes of it; not within 20 minutes of a nightly start (WA 02:30, USA 03:00, PA 04:00; read `openstates_scrape.timing` in ddp-sync `config/sync_schedule.yaml`, on origin/main 12-10) or of a weekly 12:00 UTC slot (Mon ma; Tue va ut; Wed az nc; Thu la ne; **Fri al ga: Alabama's Friday 12-11 12:00 UTC run is the first test of image v163**; Sat nv or). **Suggested: start between 13:00 and 16:00 UTC on a weekday, after the 02:30/03:00/04:00 archives and LegBot hand-offs of the night have finished.** Other states' runs in flight do not block it (per-state locks, different sites); a restart of ddp-sync marks the in-flight run orphaned and resumes it, so ask first (0e).
5. **Image proven** (Gate A above), and Vermont's **LegBot setting is off**.
6. **Restore point recorded:** RDS latest restorable time if you can read it, else "now" UTC. (Loads are upserts; there is no data rollback.)
7. **Nothing else for the shared Vermont API in flight** (no Vermont probe at the same time; the PM session says so; Mac live reads of legislature sites are forbidden).

## Expected size and time (my arithmetic; show it next to the real number)
Whole 2025-2026 session about 2,000 bills (Website Upgrades' estimate; the manifest estimate matches; not a count I can read: nothing is stored). Pace **about 6.2 s a bill** (v152 probe 100 bills in 622.8 s; v117 probe 6.15 s a bill): **about 3.4 hours** for the walk. The scrape timeout in the manifest is 21600 s (6 h); the 12 h shared limit is **one "still running" alert, not a stop** (OPEN-477); ddp-sync stops a run only after **45 minutes with no new task-log line**. After the walk: the load on Fargate (unmeasured) and the whole-state archive (`archive.timeout_s` 14400; two retries then an alert; unmeasured). **Votes will be few:** Vermont stores roll calls only; v152 had 5 vote events on 3 of 100 bills (629 person votes), so expect on the order of 100 vote events for the session, not thousands: **0 is the only stop number.**

## Part 0. Read-only reads (now; paste the lines)
0a. The active `ddp-scrapers` revision, its scrapers commit and core commit and the Gate A proof (or the PM's report of it, quoted).
0b. In flight now: ddp-sync locks and Fargate tasks, and the next scheduled starts.
0c. Vermont in production, baselines (expected: people about 537 after step 1b, everything else zero; Mac replica 12-10 00:30Z: all zero, people 0 before the load):
```sql
SELECT count(DISTINCT p.id) AS vt_people FROM opencivicdata_person p
  JOIN opencivicdata_membership m ON m.person_id = p.id
  JOIN opencivicdata_organization o ON o.id = m.organization_id
  JOIN opencivicdata_jurisdiction j ON j.id = o.jurisdiction_id WHERE j.name = 'Vermont';
SELECT s.identifier, count(b.id) AS bills FROM opencivicdata_legislativesession s
  LEFT JOIN opencivicdata_bill b ON b.legislative_session_id = s.id
  WHERE s.jurisdiction_id = 'ocd-jurisdiction/country:us/state:vt/government' GROUP BY s.identifier ORDER BY 1;
SELECT count(*) AS vote_events FROM opencivicdata_voteevent ve
  JOIN opencivicdata_legislativesession s ON s.id = ve.legislative_session_id
  WHERE s.jurisdiction_id = 'ocd-jurisdiction/country:us/state:vt/government';
SELECT count(*) AS vt_docs FROM ddp_bill_version_document d JOIN opencivicdata_bill b ON b.id = d.bill_id
  JOIN opencivicdata_legislativesession s ON s.id = b.legislative_session_id
  WHERE s.jurisdiction_id = 'ocd-jurisdiction/country:us/state:vt/government';
```
0d. That `vt` is a known trigger target once the manifest is rolled out (read-only: do not trigger), and the ddp-sync log line that states a run's ceiling.
0e. Confirmation that no ddp-sync restart is planned within 12 hours after the intended start.

## Part 1. The scrape (only under a go naming Vermont and this scrape)
Gates above all met; restore point recorded. One call: `POST /ddp-sync/v1/trigger/openstates-scrape/vt`. **Paste the HTTP answer, the run id and the start time.** A 409 or 404 means stop and report. **No retry, ever, from this note.**

## Part 2. Stop rules while it runs (stop = trigger nothing, post a note, wait for me and Ramon)
1. **Stop and report** on any **401, 403, 429 or challenge page** in the task log or ddp-sync log (quote the first such line and the time since start), any traceback or error, or when ddp-sync marks the run failed or stalled.
2. Status notes at **2 h, 6 h and 10 h** since the trigger (last log line, bills stored so far if readable, the rate); start nothing else. Stopping the task is not yours or mine to decide.
3. **Unexpected counts:** stop and report if after the run there are **0 vote events**, **0 roll calls with named voters**, or any bill the load rejects. I give no bill-count band; report the number and I read it.
4. **Do not** re-trigger the state, rerun the archive by hand, or trigger anything else on a failure. The pipeline's own archive retries (two, then an alert) are not yours to stop; report what they do.

## Part 3. FIRST-SCRAPE CHECKS: what you report (one `report-vt-first-scrape-OPEN-1068-<date>.md` at the end)
* Run id; the image revision and the `scraper image: scrapers=<sha> core=<sha>` line; start and end times and **duration** (scrape, load and archive separately).
* **The collector line** (bills collected, `failed`, `fetch_errors`; the "using active sessions" line naming `2025-2026`).
* **The load line, quoting `watermark promoted` if the log prints it** (Vermont has `start_filter` false, so a missing watermark line is not a failure; say which you saw), and the `status=completed failed=0` pipeline line; any "already imported as ..." message in full.
* **Counts for session `2025-2026`:** bills, vote events, documents/versions stored, files, errors, failed; Part 0c's four queries again; the **vote-label counts as stored** (`SELECT classification-of-motion, count(*)` over the Vermont vote events: `passage` vs not-passage vs unlabelled; I expect conference-report adoptions as passage, and "Which was agreed/disagreed to on a Roll Call" and "Proposal of amendment" not).
* Whether the people check printed anything (names and counts of unmatched voters).
* **The archive result:** documents archived, text extracted, duration, retries, any 401 or 403 on a PDF; any alert posted; the restore point.
* **If it needs a host command from me** (not expected): `manage.py onboard_jurisdiction --iso2 vt --check` is a **broker-side** read-only request I will write separately on ddp-broker-py after the data is verified; **do not run it from this note**.

## Rollback
**None for the data** (an upsert into RDS), by design for a first scrape; the restore point is the reference. A wrong result is a Vermont-only clean-up or a rescrape: a new request with its own go. Putting Vermont back to `probing` is a manifest PR (see the rollout note) and does not undo imported rows.

## Not authorized
Any other state; `skip_people_check`; `full=true`; any `sessions` argument; **any retry or second trigger**; any LegBot run or `legbot_replica` change; `replica_routing`; `status: live` or any switch-on; any session-row change in the broker; Voatz; a broker release; any recompute or relabel; a `timing.vt` entry or any ddp-sync config change, deploy or restart (SYNC-231 / #349 stays held); an image build or registration; a manifest change; a people load or refresh; stopping or killing the task by hand; the broker `onboard_jurisdiction --check`.

## What I check on the Mac side after your report (all read-only)
* **Stage 3:** `quality_check.py --structural vt` on the replica once it has caught up (limits: unresolved attribution 4.7%, versions with no stage 5.5%), then the Stage 5 govbot check `quality_check.py --coverage vt 2025-2026` (a bill count equal to the legislature's, Tier 1 0 missing).
* **Stage gate and people:** people loaded passes; names matched (gate J; v152's probe was 2.9% unresolved: bare surnames Casey, White, Long).
* **Votes and motions (gate E, scorecard rules BROKER-692):** distinct motion texts with stored label and pass rate against the vt rule block (#418 / #486), roll calls with named voters, the 20+ real-bill measurement of the vote-event basis (journals as the fall-back, since about 3 bills in 100 have any roll call).
* **Bill stages:** `validate_bill_stages --jurisdictions vt` (action order oldest first, no impossible stage sequence).
* **Versions and text:** version order, not-a-version papers, archive and text extraction counts, change summaries read over every stored comparison (PDF text: struck-out words and new-law markers), recompute only after a dry run.
* Sessions: `2025-2026` against the broker's session-code pattern for the later session-rows request; the 2027-2028 entry stays inactive.
* What I cannot check: RDS-side lag and the host's logs; I rely on your pasted lines.

Tickets: OPEN-1068 (go-live), OPEN-1237 (#615), OPEN-146 (epic). Related: BROKER-692 (scorecard rules, #990), SYNC-231 (#349, held), OPEN-1393, OPEN-477.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
