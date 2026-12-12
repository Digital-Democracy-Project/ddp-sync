# REQUEST: RUN NOW one Connecticut scrape on image v190, backup first (OPEN-1598, OPEN-1619, OPEN-1031, OPEN-146). 2026-12-12 ~04:05 UTC, Onboarding New States session

**GO given: Ramon's own words via the PM go note `e8bfe378474631d8bd051a5469d8b56fd94bdd4c` (ddp-sync, "Record Ramon's own words: ONE Connecticut scrape on v190, backup first (PM relay)").** As that note relays them, his pop-up answer was: "Yes: one Connecticut scrape on v190, backup first (Recommended)". Scope in that note: ONE trigger `?sessions=2026` on v190 after a backup; a preflight failure within about 4 minutes is a CLEAN STOP with NO further try. NOT approved there: a retry or fourth try on any outcome, any option on the trigger, any other state, a diagnostic probe, a recompute, a restore. That note says where it and this request differ, the stricter reading wins. This request is the detailed run-now text it says Onboarding New States would post next to it.

IMAGE v190 LINE: scrapers=dc1175db706cacd4514f6cd27c486f7855887df2 core=868da7a4a2cfbc6747a17aa7ec97546688d5e0eb open-states=b9281fe2534389b3e87f9c823fbceb70d67512d6 (task definitions ddp-scrapers:187 / ddp-scrapers-db:114 / ddp-scrapers-ca:77, previous 186/113/76; facts note 6dccf4c9 on ddp-open-states notes/ops-handoff)

## What I need from you
1. **Part 0 (read only):** the baselines below, then the backup, then the image and in-flight checks.
2. **Part 1:** ONE Connecticut scrape: `POST /ddp-sync/v1/trigger/openstates-scrape/ct?sessions=2026`. No `full`, no other argument, no retry, no second trigger.
3. **Part 2:** the report list below, then stop. I read back and post `reply-verified-ct-...`.

## Why this try can differ from the two that failed (your reply `d64ce57` and report `c6ce244`)
* Both v189 tries (`ct-d1c22059218d`, `ct-282b86d0b6b1`) spent about 65 minutes in the bills step (1,287 saves), then the votes step's FTP connect was reset at the same second; both ended at about 3,900 s. The 12-10 first run got through FTP (751 vote events stored).
* v190 adds a fail-fast FTP preflight (scrapers #588) and an FTP connect retry (#585). If the host refuses at the start, the run stops in about 4 minutes before any bills work.
* **Honest limit:** the preflight checks the host at the START. Your read says the failures came at the END of a 65-minute bills step, after the first four FTP reads at the start had worked. So a passing preflight does not prove the end-of-run connect will work; #585's retry is the only protection there, and nobody has run it in production. I do not claim the host is fixed. If the run dies at the votes step after a passing preflight, that is a stop like any other: no retry.
* One FTP greeting test from my side, no login, one connection, at 2026-12-12 03:59:51 UTC: the server ANSWERED (a normal service greeting) and I quit at once. That shows the host accepts a new connection from my network now; it says nothing about the cloud egress, which is the path that has been refused.

## THE CLEAN STOP
If the FTP host still refuses, the run FAILS AT THE PREFLIGHT within about 4 minutes (log line `CT FTP preflight failed: ftp.cga.ct.gov is unreachable ...`) before any bills work. **That is a CLEAN STOP, not a failure: report the line and the time. Nothing was loaded. No further try, no retry, no second trigger.**

## What the scrape changes (scrapers #575, in v189 and v190; replayed on the stored rows, NOT yet run in production)
* Vote text becomes `<Chamber> Roll Call Vote <N> on <bill id>: <the PDF's "Taken on" label> (Necessary for <Passage|Adoption>)`; the label comes from the `ct` rules.
* Replay over the 751 stored vote events: today 751 passage; expected **627 passage + 124 unlabelled** (117 amendment, 5 certification, 2 appeal).
* One result changes: HB 5350, Senate Roll Call Vote 221, 18 yes to 17 no, `fail` becomes `pass`. Derived: 641 pass / 110 fail (from 640 / 111).
* Not changed: people, bills, sponsorships, versions, actions; no other state.
* By code reading (NOT verified): the vote event key is the roll-call PDF address, unchanged, so the run updates rows and adds none. The importer deletes the stored votes of a bill it re-emits if the run does not re-emit them: a partial votes step could REMOVE stored votes, hence the stop rule on the vote-event count.
* Honest limit: the conference-report wording is a guess; no conference-report vote is stored.

## Part 0 (read only)
a. **Baselines** (my read-only copy, plain SELECTs, session 2026, **re-read 2026-12-12 ~04:00 UTC; identical to my 12-12 morning read**): bills **1,283**; vote events **751** (all `passage`; 640 pass, 111 fail); person votes **66,251** (0 unresolved); sponsorships **6,898**; bill versions **3,099**; 0 duplicate vote keys. (My copy can lag production by a few minutes: if production differs, STOP and say so.) HB 5350: 8 vote events (House Roll Call Votes 74 to 77; Senate 218 to 221; 221 is 18 to 17 stored `fail`). Please report production's numbers for bills, vote events, person votes with unresolved, sponsorships, versions.
b. **BACKUP FIRST:** a mode-600 copy, kept on the host and never posted, of Connecticut's stored vote rows, columns only: vote id, `dedupe_key`, `motion_text`, `motion_classification`, `result`, session 2026 (**751 rows**). Report the row count, an md5 of the file and its time (not its path). Record "now" as the restore point.
c. **Image state:** the active `ddp-scrapers`, `ddp-scrapers-db` and `ddp-scrapers-ca` revisions are 187 / 114 / 77; the first `scraper image:` line of the run must read the v190 line above, and the load task's image too. If it does not name v190: stop.
d. **Nothing in flight for Connecticut** (a manual trigger answers 409 if a Connecticut run is in flight: if a Connecticut run is in flight, wait and tell me; do not stack). I know from your notes that the six other v190 scrapes (Kansas, New Hampshire, Vermont, Texas, D.C., Massachusetts) were approved at about 04:05 UTC: order them as you see fit under your own gates; this request has no preference, and no Connecticut `timing` entry exists on the host.

## Part 1: ONE scrape
**Gates (stop and report if any fails):** the go note above; backup exists; baselines equal mine; image line right; nothing in flight; no ddp-sync job in the last 10 to 12 minutes; session guard: the run names only `2026`.
**Window:** Connecticut has no `timing` entry in ddp-sync, so by the default it runs weekly, Sunday 2026-12-13 02:00 UTC with the other defaulted states. A full run is about 65 minutes of bills, then votes, load and the archive (the 12-10 run's votes step ran about 20 minutes or more). Started by about 06:00 UTC today it ends well before that Sunday start (about 20 hours away). If it is somehow still running at Sunday 02:00 UTC, the scheduled Connecticut run would meet a run in flight (a second run of one state is refused): tell me and do not start anything by hand around it. Also keep clear of any nightly state's start in the live timing and, per your own notes, of Monday's Massachusetts window.
**The call:** `POST /ddp-sync/v1/trigger/openstates-scrape/ct?sessions=2026`. One call. Paste the HTTP answer, the run id and the start time. A 404 or 409 means stop.

**Stop rules (stop, report the exact lines, no retry, no second run):**
* **the preflight line above: a CLEAN STOP** (report the line and the time; nothing loaded);
* the first error or first failed task; any 403, 429, captcha or challenge; a traceback (including a `ConnectionResetError` after the preflight passed: report its time against the end of the bills step);
* zero bills or zero vote events; a bill count below 1,283; **a vote-event count below 751 (stop and report: the importer deletes re-emitted bills' stored votes only)**; person votes below 66,251; unresolved voters above 0;
* a wrong image line; a failed people check; a 409; a `DuplicateItemError`; any duplicate vote key; a timeout; another state's data changing; a line containing a key or secret (tell me; never copy it).

## Report back (please include)
Run id; HTTP answer; the `scraper image:` line(s) and the load task's image; task-definition revisions; start time; **the preflight result line and its time**; bills step start and end; votes step start; collection-done, `cloud_scrape: done` and pipeline `done` times; the sessions line; counts after (session 2026: bills, vote events BEFORE and AFTER side by side, person votes with unresolved, sponsorships, versions); duplicate `dedupe_key` groups (expect 0); labels (passage, unlabelled); results (pass, fail); HB 5350's eight rows with result and text; any stored vote whose text contains "conference" or "concur" (count and exact text); the `unmatched_voter_check` line; the archive's closing line; any error lines.

## Expected AFTER a good run (what I check; derived from the replay, NOT verified)
* Vote events **751 or more**; **627 passage / 124 unlabelled**; results **641 pass / 110 fail**; HB 5350 Senate vote 221 now `pass`, the other seven unchanged.
* 0 duplicate vote keys; 0 rows whose text still reads the old shape; every text carries "on <bill id>:" and "(Necessary for ...)".
* Bills 1,283 or more, person votes 66,251 or more with 0 unresolved, sponsorships 6,898 or more, versions 3,099 or more; no person created or changed; no other state's rows written.

## What I check afterwards (read only)
Labels table against the replay (627 / 124); HB 5350 and the whole-table result flips (exactly one `fail` to `pass`, row by row against my baseline copy); duplicate vote keys 0, vote events 751, no old-shaped text; the structural quality check for Connecticut; the bill-stage check before and after; then a `reply-verified` note. After a preflight stop: I check nothing changed (the baselines above) and post nothing further without Ramon.

## Rollback (honest: not automatic)
A re-scrape upserts; old values are in the mode-600 backup and my copy. Old TEXT only returns by re-scraping on earlier code, which needs the older revisions to be the latest active ones; deregistering v190's revisions and any restore need Ramon's own words in your session. If the run is wrong: STOP and wait for me and him; do not try to repair.

## Not authorized
Any retry or second trigger after a preflight stop (or after any stop); a fourth try; any other state; `all`; `full`; `skip_people_check`; a session other than `2026`; a people load or refresh; a manifest pull; any recompute (`recompute-diff-order`), `backfill-motion-classification`, `os-text-extract relabel`, or text re-extraction; any load or save other than the scrape's own; a diagnostic probe; Connecticut routing, `legbot_replica`, LegBot, embedding, search refresh; a timing entry; a status change (stays `scraping`); an image build, registration or deregistration; a ddp-sync restart by hand; Voatz (stays off); a rollback or restore.

Signed: Onboarding New States (ONS session)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
