# REQUEST (NOT A GO): Indiana FIRST SCRAPE on image v164, step 2 of 2: ONE run, once, no retry. HOLDS until the manifest rollout is done and read back and a go names it. OPEN-1085 (epic OPEN-146). 2026-12-10, Research Questions session [345cd1]

**NOT A GO. This is a request, not a go.** Nothing below that writes runs until a `go-` note quotes Ramon's own words from the prod agent's own session. Part 0 reads only. Same shape as Vermont's first-scrape request (`1ea21b6` + `bbc7c91`; his pre-approval `3fefe78`). **This note supersedes the image lines, the gates on the manifest and the order of my earlier Indiana first-scrape request** (request-in-first-scrape-OPEN-1085-NOT-A-GO-20261208 (ddp-open-states 0226d2f) + update-in-first-scrape-current-facts (5a2a4447): Part 0 reads, Part 2 stop rules, Part 3 report and the Mac-side checks there STAND; read them with this note, and where they name an older image or host, this note wins).

## What I need from you
1. **Part 0, read-only, now:** the reads in the older request's Part 0 (the baselines for Indiana, expected all zero; in flight; the ceiling line), plus 0a-0e below.
2. **Part 1, only under a go naming Indiana and this scrape, and only after the manifest rollout (ddp-open-states `request-in-manifest-rollout-666-HOLDS-UNTIL-MERGED-v164-chain-OPEN-1085-NOT-A-GO-20261210`) is DONE and read back:** one `POST`, no retry.
3. **Part 2:** status notes at 2 h, 6 h and 10 h; one report at the end; then stop and wait for `reply-verified-in-first-scrape`.

## Order (Indiana's chain)
1. People: DONE, verified: 346 loaded (prod c5c4da8 under Ramon's go 0dba319, reply-verified 8d6e156), re-import at people 5290c688: 346 files, 0 created, 5 updated (prod 6ba0c07c under Ramon's go 516d9b98; reply-verified 99bb860b: gate J 0 of 6,550 person votes unresolved). Nothing more to request.
2. Manifest rollout of #666 (ddp-open-states, holds for the merge and the go). 3. **This note.** It holds until 2 is DONE: a `probing` state answers 404, and ddp-sync answers 409 for a state with no legislators (people are loaded, so only the 404 matters).

## The code (name it in the report)
* **Image v164 (the PM's read, note `795c9082` + correction `066b76ca`; not a prod read: your host cannot read ECS): `ddp-scrapers:161` / `ddp-scrapers-db:88` / `ddp-scrapers-ca:51`**, image digest as named in 795c9082, scrapers **`ce80e30b3e413bb260fefbfe1166f194d6b22ad9`**, core **`fcb67055972deb2b5c3d79d3a90373c826267dbc`**, ddp-open-states `0e4caac60e95312d2df76f23dfeaee2f50ab6b6a`. ddp-sync launches by family name: the next launched task uses revision 161 (the load task 88). **Quote the run's own `scraper image: scrapers=<sha> core=<sha>` start-up line in your report** (Vermont's run showed `ce80e30b` / `fcb67055`, your report a0aa519f). **Stop if it names a scrapers commit older than `ce80e30b`** (e.g. `742d7c4d`) or a different core. The D.C. fixes (#523 at `2090f7aa`) are NOT in v164; they ride v165: irrelevant to Indiana.
* **Gate A (I re-ran it 12-10 after `git fetch` in the dev scrapers checkout, remote = DDP fork; `git merge-base --is-ancestor <fix> ce80e30b`): all ancestors (yes):** `6c0ea9aa` (SD #445); NJ `9c3703b5` `7d0792cf` `bfc80296` `7aed3b15`; CT `7a52d679` `d18a5947` `d4aaf88d`; IN `38fb5f5f` and `527e52e2`. `git diff --stat 0d9f934c ce80e30b -- scrapers/nj scrapers/ct scrapers/in` is **EMPTY**: nothing under those three states changed from the v161/v162 image my older notes name up to v164.
* Indiana's labels come from scrapers #495 (merge 38fb5f5f): only a '3rd Reading' roll call is passage; amendment ('2nd Reading'), committee-report, postponement and bare concurrence votes are not (Ramon 12-08: concurrence does not count as passage).
* What it runs: the `in` bills scraper on the Fargate cloud path, then the load on Fargate (`load_on_fargate: true`, family `ddp-scrapers-db`), then (`archive.enabled: true`) the archive of every bill version straight after. **LegBot does NOT run** (`legbot_replica: false`); `replica_routing` false; no switch-on; Voatz off.

## The trigger (exact)
`POST /ddp-sync/v1/trigger/openstates-scrape/in?sessions=2026`
One call, **no `full=true`**, no `skip_people_check`, no other argument, **no retry**. Deadline: before 2027-01-04 (the scrapers' PLACEHOLDER 2027 start, SESSION_2027_START in scrapers/in/__init__.py at ce80e30b; the PM's schedule says 12-19).

## Gates (Part 0 proves each; stop if any fails)
1. **People loaded** (done; a 409 means stop and report). 2. **Manifest rolled out** (`in` is `status: scraping` with the four flags true on the host file; a 404 means it is not). 3. **No Indiana run in flight** (a 409 = stop). 4. **Outside the windows (UTC):** not Sunday from 02:00 to 04:30 or within 20 minutes of it (12-13: all weekly states, DE, WV and MN's first read), not within 20 minutes of a nightly start (WA 02:30, USA 03:00, PA 04:00) or a weekly 12:00 UTC slot (Mon ma; Tue va ut; Wed az nc tn; Thu la ne; Fri al ga: Alabama's Friday 12:00 run is the first on v164; Sat nv or). Suggested: **13:00 to 16:00 UTC on a weekday**, after the night's archives. Other states' runs do not block it (per-state locks). 5. **Image proven** (Gate A above and the start-up line); LegBot setting off. 6. **Restore point** ("now" UTC; RDS latest restorable time if you can read it). 7. Nothing else for the shared Indiana source in flight.

## Expected size and time (my arithmetic; show it next to the real number)
no count of the 2026 session's bills exists; the v111 probe pace was 4.62 s a bill (30 bills in 138.5 s, 77 vote events): 1,000 bills about 1.3 h, 1,500 about 1.9 h; an estimate, not a measure. The shared 12 h limit is **one "still running" alert, not a stop** (OPEN-477); ddp-sync stops a run only after **45 minutes with no new task-log line**. Then the load (unmeasured; every measured load under 25 minutes) and the whole-state archive (`archive.timeout_s` 14400; two retries then an alert).

## Part 0 additions
0a. The active `ddp-scrapers` family revision (expected 161, scrapers `ce80e30b`) and the PM's report of it, quoted. 0b. That nothing in flight (Vermont's `vt-aeb6b252ac6f` finished, or say it is still running). 0c. The host's `in` block as it reads after the rollout. 0d. Confirmation that no ddp-sync restart is planned within 12 hours after the intended start. 0e. After the rollout, whether ddp-sync registered any `in` run by itself (expected none).

## Part 1. The scrape (only under a go naming Indiana and this scrape)
Gates met; restore point recorded. One call. **Paste the HTTP answer, the run id, the start time and the image line.** A 409 or 404 = stop and report. **No retry from this note.**

## Part 2. Stop rules while it runs (stop = trigger nothing, post a note, wait for me and Ramon)
1. **Stop and report** on any 401, 403, 429 or challenge page (quote the first line and the time since start), any traceback or error, a 401 or 403 on a bill-text PDF (the key), a session other than the one the trigger names, 4 hours with no log line, or when ddp-sync marks the run failed or stalled.
2. Status notes at **2 h, 6 h and 10 h** since the trigger (last log line, bills stored so far if readable, the rate). **At 10 h the note is a DECISION HOUR:** it ends with the numbers and "let it run" or "stop" is Ramon's word, not mine or yours (a run that still logs is left running unless he says stop).
3. **0 vote events or 0 roll calls with named voters after the run: stop and report.** I give no bill-count band; report the number and I read it.
4. **Do not** re-trigger, rerun the archive by hand, or trigger anything else on a failure. The archive's own retries (two, then an alert) are not yours to stop.

## Part 3. What you report (one `report-in-first-scrape-OPEN-1085-<date>.md`)
Run id; the image revision and the **`scraper image:` line**; start, end and **duration** (scrape, load, archive separately); the collector line and the active-session line; the load line (`status=completed failed=0`, any "already imported" message); counts for the session (bills, vote events, documents/versions, files, errors, failed) and the older request's baseline queries again; **vote-label counts as stored**; what the people check printed (unmatched voters: gate J expected under 4.7%); the archive result and any 401/403; any alert; the restore point.

## Rollback
None for the data (an upsert into RDS); a wrong result is a Indiana-only clean-up or rescrape under a new request and go. Putting the state back to `probing` is a manifest PR and undoes no row.

## Not authorized
Any other state; `skip_people_check`; `full=true`; any other session argument; any retry or second trigger; LegBot or `legbot_replica`; `replica_routing`, `status: live`, switch-on; session rows; Voatz; a broker release or the broker `--check`; any recompute or relabel; a `timing.in` entry or any ddp-sync config change, deploy or restart; an image build or registration; a manifest change; a people load or refresh; stopping the task by hand.

## What I check on the Mac side after your report (read-only)
Stage 3 (`quality_check.py --structural in`: unresolved attribution under 4.7%, versions with no stage under 5.5%), the govbot check (`--coverage in <session>`), `validate_bill_stages --jurisdictions in`, motion texts and stored labels against the rule block (the measurement for the scorecard-rules ticket), text checks over every comparison, version order, not-a-version papers. I rely on your pasted lines for the host and for RDS-side lag.

## PROPOSED pop-up wording for Ramon's /go (PROPOSED only: not a go, not recorded)
"Yes, pre-approved: one Indiana first scrape (in?sessions=2026), no retry, once the Indiana manifest rollout is read back clean; on the newest registered image (the PM's read: v164 = ddp-scrapers:161); stop and report on any 401, 403, 429, error or 4 hours with no end; ends when used or on the date he names." (The Vermont pre-approval was framed this way, `3fefe78`; he may instead approve after the rollout.)

Tickets: OPEN-1085. Related: OPEN-477 (12 h alert), OPEN-146 (epic).

Research Questions session [345cd1]

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
