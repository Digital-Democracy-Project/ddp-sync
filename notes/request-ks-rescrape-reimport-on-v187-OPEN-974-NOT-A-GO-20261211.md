# REQUEST (NOT A GO, holds for Ramon's own words naming Kansas and image v187): ONE Kansas scrape (session 2025-2026) on image v187, so the corrected session dates, the failed override and the new action labels are stored (OPEN-974, OPEN-1576, OPEN-1582; epic OPEN-146). 2026-12-11, Onboarding New States session

**NOT A GO.** No go is stated or quoted. This is written now so it is ready when Ramon asks. Nothing here runs before his own words in your session, naming Kansas, image v187 and one run. I read the `notes/ops-handoff` branches of ddp-sync and ddp-open-states (the last 300 commits each) for a Kansas scrape request or go newer than the first run `ks-69e32ea05be7`: there is none. The Kansas notes there are the first-scrape request and report, the people loads and the load-only re-runs, all used. This is a NEW request.

## What I need from you (numbered; nothing runs before the go)
1. **Read-only, now (no go needed), and again just before any trigger:** reply with (a) the registered scrapers image and its task-definition revisions. The PM's facts note on ddp-open-states (`e7e98a31`) says: image `v187`, `ddp-scrapers:184`, `ddp-scrapers-db:111`, `ddp-scrapers-ca:74`, scrapers `843417fd2b5683269a0a92ca7ae3c00bed5f3653`, core `beb024485bf0a196e2053a338ff0723cb60c3e4d` (the core live on the services), digest `sha256:4005fcc1140784d121217af6ff02b66435e433447922b77a3ffb8b700708cc71` for the scrape and load families. Read the revisions from that note, not from me. (b) Kansas is still `scraping` in the host manifest, with `archive.enabled` true and no `timing` entry (default weekly, Sunday 02:00 UTC). (c) Nothing in flight for Kansas, and the archive of the first run `ks-69e32ea05be7` has ended: your pipeline `done` line for it, with documents total, archived and error counts if you can read them (your 07:20 report did not have them yet). (d) The one new unmatched voter name that run's alert named: the name only if it is a public legislator name, else just "still unmatched".
2. **After Ramon's own go (his words in your session, naming Kansas, image v187, one run):** ONE `POST /ddp-sync/v1/trigger/openstates-scrape/ks?sessions=2025-2026`, exactly the form of the first run `ks-69e32ea05be7` (`sessions=2025-2026`; no `full`, no `skip_people_check`, no `start=`, **no retry, no second call**). The load runs on the cloud path and the archive follows by the pipeline (see "Archive" below).
3. **Report** (see "Report back"), then **stop** and wait for my `reply-verified-kansas-rescrape-...` before anything else on Kansas.
4. **Stop rules, window, restore point, Not authorized, rollback:** below.

## What this does and why
The first Kansas run (`ks-69e32ea05be7`, image v176, 1,483 bills, 1,436 vote events) stored data that three later fixes change. All three are in image v187 and reach the data only through a scrape on that image:
* **Session dates (scrapers #558, #559; OPEN-1576):** the 2025-2026 session had a wrong end date (2025-05-06) and 2015-2016 a wrong start (2013-01-14). Six sponsor names do not resolve because their membership dates fall outside the stored session (Boatman 18, Brunk 9, Wilson 8, Sappington 7, Caiharr 5, Storm 3 = 50 of 3,422 rows). #559 also adds an inactive 2027-2028 session entry. With the dates corrected, sponsor attribution is expected to go from 50 unresolved to about 0.
* **Failed override (scrapers #560):** HB 2626's House override vote failed (81-42) and was stored as a pass; it is stored as a fail on the new image.
* **Override and consent labels (core #293, #294; OPEN-1581, OPEN-1582):** the core live on the services and in the image (`beb02448`) labels the override actions (SB 269 stops reading "Vetoed") and reads the Senate "Consent Calendar Passed" as passage. My replay of the stored actions predicts 101 labelled actions and 35 bill-stage changes. The labels come from the core at load, so the same core in the load task is needed (image gate below).
* **Not fixed by this run (do not expect it):** HCR 5001 House (81-43, two thirds not reached, stored as a pass) is NOT in v187. Text noise, version order and not-a-version papers do not change (they read stored versions).

## Trigger form and how Kansas differs from D.C. (read from the manifest on ddp-open-states main, `56ee2851`)
Same form as D.C. (`cd2f141`): one trigger with `?sessions=`, no `full`. Kansas has no `timing` entry and no `start_filter` (`start_filter: false`: the Kansas bill scraper has no `start=` argument, so every normal run walks EVERY bill, which is what this re-import needs; no `full` is required). `load_on_fargate: true`, `cloud_path: true`, `archive.enabled: true`, `people_refresh: true`, `retry: false`. Differences you must plan for:
* **Duration:** D.C. took about 44 minutes. The first Kansas run took about **6 h 45 min of collection** (triggered 00:06:12, collection done 06:51:22 UTC), then the `cloud_scrape: done` line (`duration_seconds=5656.2`, counted from the 04:06 restart) at 06:56:55, with two ddp-sync restarts (04:06, 05:22) that each resumed it. Allow **about 7 hours, then the archive**. The manifest's `scrape.timeout_s` is 21,600 (6 h, the shared default; it names no Kansas-specific value) and the first run went past 6 h of wall time without a timeout; I have not established why. If a timeout line appears, that is a stop (below), not a retry.
* **Two scrapers:** Kansas registers a separate votes scraper (bills, events, votes). The first run produced 1,436 vote events, so it runs on a normal trigger.
* **Cloudflare:** the first run met no block (probe YELLOW, no 403/429). Any block now is a stop.

## Gates before the trigger (stop and report if any fails)
* **Image line:** the first `scraper image:` line of the run, and the load task's image, show scrapers `843417fd` (or later, naming it) and core `beb02448`, task-definition revisions as the go note names them. If either differs: stop, report, no retry.
* Go note present, quoting Ramon's own words naming Kansas and image v187.
* Nothing in flight for Kansas; no ddp-sync job in the last 10 to 12 minutes (a second trigger while one runs answers 409).
* **Window:** not Sunday 02:00 to 04:30 UTC (Kansas's own weekly job starts Sunday 02:00 and a manual run must not overlap it), and not inside the hours after a nightly state's start in `openstates_scrape.timing` (read it). A start that cannot end (collection about 7 h, load, archive) before Sunday 02:00 UTC needs another window from the PM.
* **Restore point:** record "now" (you cannot read the RDS latest restorable time).
* **Baselines (read-only SQL, report the numbers before the trigger; they should equal the Mac's):** session `2025-2026` bills **1,483**; vote events **1,436**; person votes **121,075** (0 unresolved); sponsorship rows **3,422** of which unresolved **50**; versions 2,611; people with a Kansas membership **496** (479 in the quality gate). If production differs, stop and say so.

## Stop rules (stop, report the exact lines, no retry, no second run)
The first error; any **403, 429**, captcha or challenge, or a blocked state; a traceback; zero bills; a bill count falling below 1,483; a wrong image line; a failed first-scrape people check; a 409; a `DuplicateItemError`; a timeout; any other state's data changing; a line containing a key or secret (tell me at once; never copy it). A sessions guard: the run must name only `2025-2026` (the first `sessions` line of the log shows it; a run of any other session is a stop). No other state, no refresh.

## Archive (what to expect)
The pipeline archives after the load (manifest `archive.enabled: true`). On the Mac the 5,222 Kansas documents (2,611 HTML plus 2,611 PDF) are already archived; whether the archive skips unchanged documents is NOT verified here. Say what you see: the `openstates_pipeline: done archived=... failed=... status=...` line, and documents total, archived and error counts if you can read them. The first run's archive was not read back in your report.

## Report back (please include)
Run id; the `scraper image:` line(s) and the load task image; task-definition revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; the sessions line; counts (session `2025-2026` bills, vote events, person votes with unresolved, sponsorships with unresolved, versions, documents); the `unmatched_voter_check` line; the archive line; the count of ddp-sync restarts during the run; any error lines.

## Expected AFTER (what I check on the Mac; Mac numbers are measured, the rest are expectations, not verified)
From my read of 12-11 (core `beb02448`, ddp-open-states main `56ee2851`):
* **Counts:** bills **1,483** (a new bill since 12-11 is allowed; I will say so); vote events **1,436** (new events may be added; I compare); person votes about 121,075 with 0 unresolved voters; versions 2,611; documents 5,222 (2,611 HTML plus 2,611 PDF).
* **Sponsors:** unresolved **50 of 3,422 (1.5%) to about 0** (the six names: Boatman 18, Brunk 9, Wilson 8, Sappington 7, Caiharr 5, Storm 3, awaiting OPEN-1576's session dates). `quality_check.py --structural ks`: 4 of 5 pass with sponsors about 0, voters 0, stage gap about 3.1% (81 of 2,611, limit 5.5%), unique vote keys NOT RUN by design (one session).
* **Bill stages (`validate_bill_stages --jurisdictions ks`):** `passed_both_without_passed_one` **12 to 0** and `first_passage_not_by_origin_chamber` **12 to 0**; order ascending about 1,476, same-day 7, none descending; the 35 predicted final-stage changes compared bill by bill.
* **Sessions:** the 2025-2026 end date is no longer 2025-05-06; the 2015-2016 start is no longer 2013-01-14; a 2027-2028 row exists (placeholder end, inactive). Compared with today's 10 session rows.
* **Votes and labels:** HB 2626 House result now **fail**; SB 269 no longer reads "Vetoed"; 101 labelled actions (replay estimate); the one advisory warning (HB 2311, a failed whole-chamber vote with no passage label, 2025-02-19) unchanged; HCR 5001 House still stored as a pass (not in v187).
* **Unchanged:** text noise over every stored comparison (about 2,083 comparisons, 16 at 50% or more noise, 1 at 95% or more, about 7.2% noise); `recompute-diff-order ks --dry-run` unchanged=5,222 corrected=0 nulled=0 not_a_version=0; version order corrected=0. A change in any of these means new or changed bill versions, which I will list.
* **Persons:** no person created or changed by this scrape; no other state's data written.
* The scorecard counted-vote list for Kansas (874 lines, a draft that is NOT approved) is re-run on the new data; expected 868 passed / 6 failed in the passed/failed column. Unverified until I run it.
* Not re-checked by this run: the govbot comparison (a named waiver stands: govbot holds no Kansas votes).

## The eight re-checks I run on the Mac afterwards (read-only, about 10 minutes once the load is in)
1. `quality_check.py --structural ks` on the core `beb02448` (expect 4 of 5, sponsors 50 to 0 or a few, voters 0, stage gap about 3.1%, unique vote keys NOT RUN).
2. `validate_bill_stages --jurisdictions ks` (12 to 0 on both gaps; final stages compared, 35 changes predicted).
3. The sessions query (2025-2026 end date, 2015-2016 start, the new inactive 2027-2028 row; compared with today's 10 rows).
4. `recompute-diff-order ks --dry-run` (unchanged = documents, corrected 0, not_a_version 0).
5. The text-noise script over every stored comparison (about 2,083 comparisons, 16 at 50% or more, 1 at 95% or more, 7.2%).
6. Counts (bills 1,483, vote events 1,436; HB 2626 House now fail; SB 269 not Vetoed; the HB 2311 advisory unchanged).
7. Motion labels: unlabelled events and the 33 passed ones ("supplemental appropriations" wordings, 20) still to be judged by me; the counted-vote list re-run.
8. A `reply-verified-` note here (NOT A GO), then the ticket lines. Not verified by me: anything on the production host (your archive line), the 20 "supplemental appropriations" wordings against the legislature's record.

## Not authorized
Any other state; `all`; a second Kansas run or any retry; `full`; `skip_people_check`; a session other than `2025-2026`; a people load or refresh; a manifest pull; a recompute or relabel (`recompute-diff-order`, `backfill-motion-classification`); Kansas routing (`replica_routing`), `legbot_replica`, LegBot, embedding, search refresh; a timing entry; a status change (Kansas stays `scraping`, not live); session rows by hand; an image build or registration (the PM's); a ddp-sync restart by hand; Voatz (stays OFF); a rollback of loaded data.

## Rollback
None automatic. A scrape upserts (same bills, votes and sponsorships replaced by the new reading); nothing is deleted by hand. The numbers above are the comparison. If the load goes wrong, the restore point recorded in the gates is the reference, and using it is Ramon's decision. Undoing the image (deregistering revisions 184, 111, 74) is a separate step that needs his own go.

## Draft go wording for Ramon (his own words in the prod session; I cannot give it for him)
"Yes, run ONE Kansas scrape (session 2025-2026) on image v187, no retry; Kansas stays not live."

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
