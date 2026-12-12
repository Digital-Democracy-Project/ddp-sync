# REQUEST: RUN NOW (HOUSE-RULES line 175 + Ramon 12-12 "Normal rule: no go needed, with backup first (Recommended)"): ONE normal New York scrape on image v190, backup first (OPEN-1083, OPEN-1610, OPEN-1530; epic OPEN-146). 2026-12-12 ~04:25 UTC, Onboarding New States (ONS session)

**Authority.** (1) Ramon's own pop-up answer, relayed by the PM on 2026-12-12 and covering New York: "Normal rule: no go needed, with backup first (Recommended)". (2) HOUSE-RULES line 175 (a normal single scrape needs no go). (3) The PM's request (Exception 3). The backup in Part 0 is the condition he added: do it before the trigger.

IMAGE v190 LINE (what the first `scraper image:` line of the run must read): `scrapers=dc1175db706cacd4514f6cd27c486f7855887df2 core=868da7a4a2cfbc6747a17aa7ec97546688d5e0eb` (ddp-open-states `b9281fe2534389b3e87f9c823fbceb70d67512d6`; task definitions `ddp-scrapers:187` / `ddp-scrapers-db:114` / `ddp-scrapers-ca:77`, previous 186/113/76; tag v190 digest `sha256:e86f3d8c759d1e8187205d7103b29025e6f463abfbfdfe045b41c8aab23f0ebd`, `ca-v190` digest `sha256:d78156ee0ea06ee6c621b7906ea001d870297827e14ef35d09bf097dbee8047c`; facts note `6dccf4c9` on ddp-open-states `notes/ops-handoff`; I re-read those values in that note today and they match).

## What I need from you
1. **Part 0 (read only, then the backup):** read the baselines below, take the backup, check the image and in-flight state.
2. **Part 1:** ONE New York scrape: `POST /ddp-sync/v1/trigger/openstates-scrape/ny?sessions=2025-2026`. No `full`, no other option, no retry, no second call.
3. **Part 2:** the report list below, then stop. I read back on my side and post `reply-verified-ny-scrape-v190-...`.

## Facts I checked before asking
* **Your closing line for the archive (your reply `6937f13`, 04:15 UTC):** `ny-archive-af17124769de` closed clean: "`ny: 25555 bills checked | fetched=30336 skipped=0 archived=30336 fetch_errors=0 blocked=0 extract_errors=0 conflicts=0 concurrent_writes=0 s3_verified=30336 s3_unverified=0 persist_errors=0`", status ok, 8 h 32 min, `resumed_archive_task_done` 12-11 22:24:43 UTC; 0 WARNING, 0 ERROR, 0 Traceback; no New York run in flight at 04:15 UTC. I read the note in full; it matches what I was told. Your caveat stands: no ddp-sync pipeline `done` line for that archive was found (the resumed path logs the line above instead). My copy agrees: 30,336 documents, all with text, all archived, 0 errors.
* **Session value:** the first run used `sessions=2025-2026` (`ny-6c2c435d2885`, your report); on the manifest's main `2025-2026` is the one session with bills (25,555); `2027-2028` exists with 0 bills and is inactive until 2027-01-06.
* **Manifest (ddp-open-states main `b9281fe2`):** `ny` is `scraping`, `archive.enabled` true, `fargate_max_wait_s` 86,400 (an alert age, not a stop), `timeout_s` 64,800 (read only by a local run), `start_filter: false` (every run walks every bill), `legbot_replica` false, `load_on_fargate` true, **no `timing` entry**. The Speaker key `votes.house_speaker_by_session: {'2025-2026': Carl Heastie}` is on main; your report of 12-11 14:45 UTC says the host pulled exactly that rename (`2025` to `2025-2026`, host manifest `1a301a35`). Please confirm the host value in your report.
* **Code in the image (ancestry checked in the dev checkouts):** scrapers `dc1175db` contains #582 (`bc9f913a`, passage only on S and A bills, OPEN-1610), #540 (`f08d50ed`, the Speaker, OPEN-1530) and #522 (`ce80e30b`, Assembly votes). Core `868da7a4` contains #280 (`5c9c9c6c`, version stage names) and `9782c53f` (stage rule).

## Part 0 (read only; then the backup)
a. **Baselines.** Mine, plain SELECTs on my read-only copy, **read 2026-12-12 04:12 UTC** (the copy was 9 seconds behind its feed; newest New York bill write 12-11 13:45:12 UTC, newest vote-event write 13:49:51), session `2025-2026`, state-government New York only:

| measure | my read 12-12 04:12Z | draft (12-12) |
|---|---|---|
| bills | **25,555** | 25,555 (no change) |
| vote events | **10,553** | 10,553 (no change) |
| `passage` events | **5,508** | 5,508 (no change) |
| person votes | **590,293** | 590,293 (no change) |
| unresolved voters, all "Mr. Speaker" | **2,019** | 2,019 (no change) |
| person sponsorships (0 unresolved) | **110,139** (682 non-person rows besides; 110,821 rows in all) | 110,139 |
| co-sponsor rows | **85,266** | 85,266 |
| bill actions | **103,706** | 103,706 |
| bill versions | **30,336** | 30,336 |
| documents (archive rows; all with text, all archived, 0 errors) | **30,336** | 30,336 |
| stored comparisons (non-empty) | **4,762** | 4,762 |
| people with a New York membership | **490** | 490 |
| duplicate vote keys | **0** (8,534 Assembly events carry no key; report only) | n/a |

Every number equals the draft's; nothing moved. Please report production's own figures for the same list. My copy can lag production by minutes: **if production differs, STOP and say so.**
b. **BACKUP FIRST (before the trigger).** Two mode-600 files kept on the host and never posted: (i) New York's stored vote-event rows for session `2025-2026`, columns only: vote id, bill id, `dedupe_key`, `motion_text`, `motion_classification`, `result`, start date (**10,553 rows**); (ii) the unresolved person-vote rows (vote id, voter name, voter id, option; **2,019 rows**, all "Mr. Speaker"). Report each row count, an md5 of each file and its time (not the paths). Record "now" as the restore point (you cannot read the RDS latest restorable time, so "now" is the record).
c. **Image state:** the active `ddp-scrapers`, `ddp-scrapers-db`, `ddp-scrapers-ca` revisions are 187 / 114 / 77; the first `scraper image:` line of the run and the load task's image must read the v190 line above. Otherwise stop.
d. **Nothing in flight for New York.** **If a New York run is in flight, wait (a trigger answers 409); do not stack.** Per your notes other v190 scrapes started at about 04:05 UTC (Kansas, New Hampshire, Vermont, Texas, D.C., Massachusetts, Connecticut): they use other legislature hosts; this request has no preference on order. No ddp-sync job in the last 10 to 12 minutes.

## Part 1: ONE scrape
**Gates (stop and report if any fails):** the authority line above; the backup exists; baselines equal mine; image line right; nothing in flight; session guard: the run names only `2025-2026`.
**The call:** `POST /ddp-sync/v1/trigger/openstates-scrape/ny?sessions=2025-2026`. One call. Paste the HTTP answer, the run id and the start time. A 400, 404 or 409 means stop.
**Window and duration (plain words):**
* The collection is about 14 h (the first run: 14 h 13 min, `cloud_scrape: done duration_seconds=30492.1`), then the load and the archive of new or changed documents; the whole run is about 24 h in all. Started about 04:30 UTC today it crosses **Sunday 2026-12-13 02:00 UTC**.
* **That crossing does not clash with a scheduled New York job:** New York has **no `timing` entry** in ddp-sync's schedule (checked on main of ddp-sync: no `ny` line), and ddp-sync does not start a `scraping` state without one (your 12-09 reply on SYNC-223, and your 12-12 note: "not scheduled, first run not approved" for New York). The Sunday 02:00 UTC window starts the OTHER weekly states; I am not asking you to move anything. Your 12-12 reply also saw no New York job in the in-flight list.
* A ddp-sync restart that resumes the run (it happened three times on the first run) is not a stop; report each. Please do not plan a restart by hand inside the run.
* The archive of new or changed documents follows the scrape on its own. The archive just closed clean for all 30,336 documents, so I expect only changed text to be archived this time (a small number, not a second 30,336). I am requesting nothing else.
* The data service (api-v3) stays on its older core: the core-drift check fails by design until both copies are rebuilt (facts note `6dccf4c9`). Nothing in this scrape reads it. Not part of this request.

**Stop rules (stop, report the exact lines, no retry, no second run):**
The first error or first failed task; any **403, 429**, captcha, challenge, dropped connection or blocked state (including from nyassembly.gov: stop the task on the first one and report host, status and log lines, no key values); a traceback; zero bills; a wrong image line; a failed first-scrape people check; a 409; a `DuplicateItemError`; a timeout; any other state's data changing; a line containing a key or secret (tell me; never copy it). In addition for New York: **a bill count below 25,555; a vote-event count below 10,553 (the importer removes the stored votes of a bill it re-emits if the run does not re-emit them); a person-vote count below 590,293; unresolved voters above the baseline of 2,019; any duplicate vote key**; the run naming any session other than `2025-2026`; a New York API key or rate-limit error; the run ending without a published load. Not stops (report them): a ddp-sync restart that resumes the run; the "run still going" alert at 24 h; a new unmatched voter name.

## Report back (please include)
Run id; HTTP answer; the `scraper image:` line(s), the load and archive task images and revisions; the host's Speaker key value; start, collection-done, `cloud_scrape: done` and pipeline `done` times and each restart or resume; the sessions line; counts after for session `2025-2026` (bills; vote events and how many carry `passage` if you can read it; person votes with unresolved; sponsorships with co-sponsors and unresolved; versions; documents with an archive location); duplicate `dedupe_key` groups (expect 0); the `unmatched_voter_check` line; the archive's closing line; the backup row counts, md5s and times; any error lines. Status notes while it runs (about 2 h, 6 h, 10 h, 14 h and at the end) are welcome but not required.

## Expected AFTER a good run (what I check; DERIVED from my replay of #582 over all 10,553 stored events, NOT yet verified in production)
* **`passage` events 5,508 to 5,451** (57 lose it: R 40, E 10, C 5, B 2, re-measured today by bill prefix on my copy: A 1,990 of 2,020 and S 3,461 of 8,476 carry it and stay; B 2, C 5, E 10, R 40 carry it today and lose it; J and K have no votes).
* **Unresolved "Mr. Speaker" voters 2,019 to 0** (the Speaker resolves to the one person Carl Heastie, who has a New York membership on my copy). A new unmatched name could appear: report it.
* **Vote events stay 10,553** (a re-walk updates the same rows by key; **10,553 or more** is the stop floor because new votes since 12-10 are allowed and I will say so). The draft's expectation matches: it also says 10,553 or more.
* Bills 25,555 or more; person votes 590,293 or more; sponsorships 110,139 or more with 0 unresolved; versions 30,336 or more; people 490 unchanged; no other state's rows written.
* My `quality_check.py --structural ny` on the image's core: 5 of 5 pass.
* Counted-vote draft (#747, Ramon's call, not approved): 4,691 to 4,634 chamber votes (3,074 to 3,019 bills), by replay only.
**If any figure differs** (vote events below 10,553, any duplicate, unresolved voters above 2,019), stop and report; do not repair.

## Not authorized (anything beyond the one scrape)
A second trigger or any retry; any recompute (`recompute-diff-order`), relabel, `backfill-motion-classification`, `os-text-extract` command or text re-extraction; an archive trial or an archive run by hand; any other state; `all`; `full`; `skip_people_check`; `start=`; a session other than `2025-2026`; a people load or refresh; a manifest pull; a `timing` entry (SYNC-253 / #372 stays held); New York routing (`replica_routing`), `legbot_replica`, LegBot runs by hand, embedding, search refresh; a status change (stays `scraping`); an image build, registration or deregistration; a ddp-sync restart by hand; a restore or rollback; Voatz (stays off); a mint.

## What I check on my copy afterwards (read only)
My kit `ny-load-verify` (gates, bills, votes, labels, people, others, green criteria, archive): `before` already run (the table above); `after` once your report lands and the newest New York bill write is later than your end time. Specifically: the passage split by prefix (R, E, C, B at 0; S and A unchanged), "Mr. Speaker" 0, vote events and duplicate keys, a structural quality check from a scratch export of the image's core, and the archive counts once its line lands. Then `reply-verified-ny-scrape-v190-...`.

## Rollback (honest: not automatic)
A re-scrape updates rows by key; the old values are in the Part 0 backup files and on my copy. Old labels return only by a re-scrape on earlier code or a restore, and deregistering v190's revisions or any restore needs Ramon's own words in your session. If the run is wrong: STOP and wait for me and him; do not repair.

## STILL NEEDS RAMON'S OWN WORDS (NOT part of this run, NOT requested here, NOT part of the trigger)
Nothing else is requested for New York in this note. For the record, each separate: the **counted-vote list** (a draft, #747, not approved); the **dev LegBot sample** (run by the PM on his word, after the archive and a development api-v3 on the live core; the earlier "stage unknown" result of the Mac api-v3 on the older core is not reconciled with the gate's 0 of 30,336 without a stage); the **govbot waiver kind 3** re-check (expected to clear with the core release; not yet re-checked); a **backfill route** for the Speaker rows (not chosen; this scrape is the route); New York's **switch-on** (`replica_routing`, LegBot), `status: live`, a `timing` entry (#372), `start_filter` true; **Voatz** minting.

## Public-safe re-check
No host names, addresses, key names or values, database or replica names, or private record ids in this note: counts, commit ids, image tags and run ids only.

Signed: Onboarding New States (ONS session)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
