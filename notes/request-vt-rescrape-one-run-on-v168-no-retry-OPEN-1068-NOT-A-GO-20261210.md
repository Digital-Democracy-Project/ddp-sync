# REQUEST (NOT A GO; Part 0 reads only, Part 1 HOLDS for Ramon's own go naming Vermont and this rescrape): Vermont ONE rescrape on the new scrapers image (v168), no retry. OPEN-1068, epic OPEN-146. 2026-12-10, Onboard New States

**NOT A GO.** This note states no go and quotes none. **It needs Ramon's own go in the prod agent's session naming Vermont and this rescrape** before Part 1 writes anything. Part 0 only reads. Written by the Onboard New States session.

## What I need from you
1. **Part 0 (read-only, now, once the image is registered):** the reads below (paste the lines), including the image proof.
2. **Part 1 (HOLDS for a go note):** ONE `POST`, no retry. Then status notes at the hour marks and one report (Part 3). Then stop and wait for my `reply-verified-vt-rescrape`.
3. Do not start the recompute (a separate request and a separate go).

## Why (plain words)
Vermont's first scrape (run `vt-aeb6b252ac6f`, 12-10: 1,719 bills, 4,094 versions, 151 vote events, 13,512 person votes) failed Stage 3 on four findings. Four scraper fixes and one core fix are merged and reviewed, but not live; the new image carries them. The rescrape applies them to the stored data: (1) same-surname House members get the right person (OPEN-1490, scrapers #530); (2) Senate vote labels follow the motion text (OPEN-1492, scrapers #529); (3) the hidden link text "Opens in a new window" leaves all 4,094 version names (OPEN-1493, scrapers #531); (4) every vote event gets a stable key from its roll call's own address (OPEN-1494, scrapers #532). The core fix for version stages (OPEN-1491, #266) acts in the later recompute, not in this rescrape. **Vermont is not switched on: no routing, no LegBot, no broker session rows (the broker has 0 Vermont bills).**

## The code
* **Image v168:** ddp-scrapers:165 / ddp-scrapers-db:92 / ddp-scrapers-ca:55 (tag v168, ca-v168; v168 digest sha256:6be401e55c181b509a98265e6470aacaf916158b47c37ea3575b38f95aaaf5c3; the PM's registration note `795fb8d1`, 12-10 16:06 UTC, states core d8719e90f3d1af73c17f2a8d9e8b572de12a6b8f and scrapers 3e1b6a20d64de5a8abc24fb22741b4ec390c0016; previous v167 = 164 / 91 / 54 stays registered; ECS launches the latest active revision, so the next task of every state runs v168). Your host cannot read ECS: quote the PM's note, and read the first log line of the run's task: `scraper image: scrapers=<sha> core=<sha>` (OPEN-1478). **If it does not name scrapers `3e1b6a20...` (or a later commit that contains all of the below) and core `d8719e90...` (or later), stop: the votes would be labelled by older rules.**
* **Gate A (I proved by `git merge-base --is-ancestor` in the scrapers clone today: each is an ancestor of `3e1b6a20d`):** #529 `7b862a0c` (OPEN-1492), #530 `d22ff761` (OPEN-1490), #531 `de91005e` (OPEN-1493), #532 `9f7a54e979c03f9683948b6273745b026c179cf7` (OPEN-1494), #486 `c740d11d` (OPEN-1393, conference-report votes; it was already in the first scrape's image) and `5defdd22` (v167's scrapers). `3e1b6a20` adds only #533 (California, `ca-` image) on top of `9f7a54e9`. Core `d8719e90` contains #266 `846d3e73`.
* **ddp-sync and the manifest need no change:** Vermont's manifest entry is live as rolled out (`status: scraping`, `cloud_path`, `archive.enabled`, `scrape.load_on_fargate`, `enrollment.people_refresh` true; `replica_routing`, `legbot_replica` and `scrape.start_filter` false). ddp-sync does not need the core move for this run (the load and the archive run on Fargate tasks of the image).

## The trigger (exact)
`POST /ddp-sync/v1/trigger/openstates-scrape/vt`: **no `sessions` argument** (the run uses the active session `2025-2026`; the report must show the line naming it; anything else: stop), **no `full=true`, no `skip_people_check`, no other argument, no retry.**
**Vermont has no `openstates_scrape.timing` entry, and a `scraping` state with no entry is not scheduled (SYNC-223), so ddp-sync will not start Vermont by itself, on Sunday 12-13 or any other day: this manual run is the only one.** Do not add a timing entry (SYNC-231 / #349 stays held) and do not restart ddp-sync for it.

## Gates (Part 0 proves each; stop if any fails)
1. **Image proven** (Gate A, and the run's first log line).
2. **Nothing in flight for Vermont** (a 409 from the trigger means a run or archive holds the lock: stop and report). Other states' runs do not block it (per-state locks), but **do not overlap it with the California fresh scrape and archive-only run Ramon pre-approved on v168 without telling me**, and do not restart ddp-sync while it runs (a restart marks the in-flight run orphaned and resumes it).
3. **Outside the windows (UTC):** not within 20 minutes of Sunday 12-13 02:00 (every weekly state starts), of a nightly start (WA 02:30, USA 03:00, PA 04:00; read the live timing yaml) or of a weekly 12:00 slot (Mon ma; Tue va ut; Wed az nc; Thu la ne; Fri al ga; Sat nv or). **The run takes about 4.4 hours: start it on a weekday between 13:00 and 16:00 UTC, so it ends before the next night's 02:00 window; a start after 20:00 UTC on a Friday would run into Sunday's weekly slot.** Read the live timing and tell me the start you chose.
4. **Restore point recorded:** "now" in UTC (you cannot read the RDS latest restorable time). The rescrape is an upsert plus deletes of the 151 old vote events (below); there is no data rollback except the restore point.
5. **Baselines taken first** (Part 0c), so the after numbers can be compared.
6. **The broker has no Vermont bills and no session row** (read-only, one line): the 151 vote events get new ids, and nothing may be keyed on the old ids. If the broker reads any Vermont bill, stop and tell me.

## What the rescrape does to stored data (so a number that moves is expected, not a surprise)
* **The 151 vote events get NEW ids** (OPEN-1494; Review Tickets read core's importer and the author emulated it, **the real importer was not run on Vermont**): the importer matches a keyed vote on the key alone, so the 151 key-less rows are not found and 151 are inserted; the bill's post-import step then deletes the 151 old ones. End state: 151 rows, 151 distinct keys (each a roll-call address), no duplicates. A second rescrape would update them in place (ids unchanged).
* **The 356 same-surname House votes get a person** (Casey 150, White 150, Long 56); **Hooper (110 rows) and Taylor (95 rows) are corrected** (they were attached to one person each; the district now picks the right one).
* **All 4,094 version names lose the hidden text "Opens in a new window".**
* **Senate passage labels change on 35 vote events (Senate `passage` 72 to 37); the House's 6 stay.** The scrapers rule (#529) is applied exactly as merged.
* **One judgement call is still Ramon's, and it is NOT decided by this note:** two Senate bills (S 190, S 193) have a concurrence in the House's amendment followed by a bare roll call; the merged rule labels such a vote **passage** (matches Vermont's "Read 3rd time & passed in concurrence"; other states label concurrence votes not-passage). **The rescrape applies the labels as merged.** If Ramon changes the rule, that needs a scrapers PR and a new image **before** this rescrape; changing it afterwards means a second rescrape. I do not ask you to decide it.
* Nothing else changes: no new session, no new bill. The version stage and comparison changes come only from the later recompute.

## Expected size and time (from the first scrape; show the real numbers next to these)
Collection about 3.0 hours (10,778 s), load about 151 s (the Vermont load ran on Fargate: 11,160 s for collect plus load), archive about 1.25 hours (4,513 s), whole run about 4.4 hours (15,692 s). **Archive note:** I do not know whether the archive re-downloads the 4,094 documents or skips them as already stored (the version names change but their links do not); report what the archive does (documents archived, duration); a short archive is not a failure.

## Part 0 (read-only; paste the lines)
0a. The active image's revisions and the Gate A proof (or the PM's note, quoted); 0b. in flight now (ddp-sync locks, Fargate tasks, the next scheduled starts, the California runs); 0c. baselines (expected on the production database as the Mac replica reads today; yours win, a difference is a finding):
```sql
-- bills, versions, version names with the hidden text, documents. Mac: 1719 | 4094 | 4094 | 4094 docs (0 NULL flag, 0 not-a-version, 1219 with a comparison, 0 error)
select count(*) from opencivicdata_bill b join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:vt/government';
select count(*), count(*) filter (where v.note ilike '%Opens in a new window%') from opencivicdata_billversion v join opencivicdata_bill b on b.id=v.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:vt/government';
select count(*), count(*) filter (where d.is_bill_version is null), count(*) filter (where d.is_bill_version is false), count(*) filter (where d.diff_from_previous_version is not null), count(*) filter (where d.is_error) from ddp_bill_version_document d join opencivicdata_bill b on b.id=d.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:vt/government';
-- vote events, keys. Mac: 151 | 0 keys | 0 distinct
select count(*), count(dedupe_key), count(distinct dedupe_key) from opencivicdata_voteevent ve join opencivicdata_legislativesession s on s.id=ve.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:vt/government';
-- labels by chamber. Mac: lower {passage} 6 | lower {} 69 | upper {passage} 72 | upper {} 4
select o.classification, ve.motion_classification::text, count(*) from opencivicdata_voteevent ve join opencivicdata_legislativesession s on s.id=ve.legislative_session_id join opencivicdata_organization o on o.id=ve.organization_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:vt/government' group by 1,2 order by 1,2;
-- person votes. Mac: 13512 | 356 unresolved
select count(*), count(*) filter (where pv.voter_id is null) from opencivicdata_personvote pv join opencivicdata_voteevent ve on ve.id=pv.vote_event_id join opencivicdata_legislativesession s on s.id=ve.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:vt/government';
-- the five surnames. Mac: Casey 150 rows, 0 ids, 150 unresolved | Hooper 110, 1 id, 0 | Long 103, 1 id, 56 | Taylor 95, 1 id, 0 | White 226, 1 id, 150
select pv.voter_name, count(*), count(distinct pv.voter_id), count(*) filter (where pv.voter_id is null) from opencivicdata_personvote pv join opencivicdata_voteevent ve on ve.id=pv.vote_event_id join opencivicdata_legislativesession s on s.id=ve.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:vt/government' and pv.voter_name in ('Casey','White','Long','Hooper','Taylor') group by 1 order by 1;
-- sponsorships. Mac: 16430 (85 with no person)
select count(*), count(*) filter (where sp.person_id is null) from opencivicdata_billsponsorship sp join opencivicdata_bill b on b.id=sp.bill_id join opencivicdata_legislativesession s on s.id=b.legislative_session_id where s.jurisdiction_id='ocd-jurisdiction/country:us/state:vt/government';
```
0d. The broker's Vermont line (gate 6). 0e. That no ddp-sync restart is planned within 6 hours after the intended start.

## Part 1 (HOLDS for a go note naming Vermont and this rescrape)
Gates met; restore point recorded; baselines pasted. **One call:** `POST /ddp-sync/v1/trigger/openstates-scrape/vt`. Paste the HTTP answer, the run id and the start time. A 409 or 404 means stop and report. **No retry, ever, from this note.**

## Part 2. Stop rules while it runs (stop = trigger nothing, post a note, wait for me and Ramon)
1. **Any 401, 403, 429 or challenge page** in the task log or ddp-sync log (quote the first such line and the time since start), any traceback or ERROR line, or ddp-sync marking the run failed or stalled.
2. **4 hours with no end of the collection** (the first scrape's collection took 3 h 02 min); ddp-sync's own 45-minutes-without-a-log-line stall rule applies as before. Stopping the task is not yours or mine to decide.
3. Status notes at 2 h and 5 h since the trigger (last log line, the rate).
4. After the run: **stop and report (do not retry or fix)** if bills are not 1,719, versions or documents not 4,094, vote events not 151, distinct keys not 151, or the load rejected any bill.

## Part 3. What you report (`report-vt-rescrape-OPEN-1068-<date>.md`, one note at the end)
Run id; the `scraper image:` line; start, end, and the durations of collect, load and archive; the collector line (bills found, failed, fetch errors; the "using active sessions ... 2025-2026" line); the load line and the pipeline line (`status=completed failed=0`); the archive result (documents archived, duration, retries, any 401 or 403); the unmatched-voter check line; **the Part 0c queries again, as printed.**

## Expected final numbers (my arithmetic from the merged fixes; the Mac numbers are today's replica; mark each as matched or not)
| Item | Before (first scrape) | Expected after the rescrape |
|---|---|---|
| Bills, session 2025-2026 | 1,719 | **1,719** |
| Versions / documents | 4,094 / 4,094 | **4,094 / 4,094** (a different number is a stop: it would mean the changed names made new rows) |
| Versions with "Opens in a new window" | 4,094 | **0** |
| Vote events | 151 | **151, with 151 non-null distinct dedupe keys** (new ids) |
| Senate `passage` / unlabelled | 72 / 4 | **37 / 39** (35 labels change) |
| House `passage` / unlabelled | 6 / 69 | **6 / 69** (unchanged) |
| All vote events, passage | 78 | **43** (derived: 37 + 6) |
| Person votes | 13,512 | **13,512** |
| Unresolved person votes | 356 (Casey 150, White 150, Long 56) | **0 among those 356** (the surnames' district picks the member); whole-table unresolved **0** unless a new name appears: report any |
| Hooper / Taylor | 110 rows on 1 person / 95 rows on 1 person | **corrected: rows move to the right member; `count(distinct voter_id)` for each is 2 or more where both members voted** (I verify the split on the Mac) |
| Sponsorships | 16,430 (85 with no person) | **16,430 / 85, unchanged** |
| Documents flagged not-a-version | 0 | **0** (Act Summary rows are flagged by the later recompute, not by the rescrape) |
| Documents with a comparison | 1,219 | **1,219 for now** (the recompute changes them) |

## Not authorized
Any other state; **any retry or second trigger**; `sessions`, `full=true`, `skip_people_check`; a recompute, relabel or re-extract (the recompute is its own request); a LegBot run or `legbot_replica` change; `replica_routing`; `status: live` or any switch-on; session rows; the broker's onboarding check; Voatz; a `timing.vt` entry or any ddp-sync config change, rebuild or restart; an image build or registration; a manifest change; a people load; stopping or killing the task by hand; any value or secret in a reply.

## What I check on the Mac side after your report (read-only)
`quality_check.py --structural vt` on the replica (core exported from `d8719e90`): **version stage coverage will still FAIL until the recompute** (28.4 percent before; #266's reader acts in the recompute and in the checker on the new core: I run the checker with core `d8719e90`, which should read 0.0 percent on the new names); **unique vote keys RUN and PASS** (151 keys, 0 collisions); same-surname unresolved 0; House 6 / Senate 37 passage labels; 0 notes containing "Opens in a new window"; the five surnames' split; 151 vote events; bills 1,719; other states unchanged. Then `reply-verified-vt-rescrape`, which is not a go. What I cannot check: RDS-side lag and the host's logs.

Tickets: OPEN-1068, OPEN-1490, OPEN-1491, OPEN-1492, OPEN-1493, OPEN-1494, OPEN-1393; epic OPEN-146. Related: BROKER-692, SYNC-223, SYNC-231 (held).

Written by the Onboard New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
