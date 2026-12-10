# REQUEST (NOT A GO): Wisconsin RESCRAPE, ONE run, once, on the image that carries scrapers #519 and #520. HOLDS for Ramon's own go naming Wisconsin and this scrape. OPEN-1462, OPEN-1471, OPEN-1025 (epic OPEN-146). 2026-12-10, Votebot Upgrades session (for Onboard New States)

**NOT A GO. This is a request, not a go.** No go exists for a Wisconsin rescrape. Ramon decided the labelling on 12-09 ("Count them: fix the labelling", /ask-me, relayed by the PM session): a decision about what the label should be, not a go to run anything. **Part 0 is read-only and needs no go.** Nothing else here writes until a `go-` note quotes Ramon's own words naming Wisconsin and this scrape.

## What I need from you
1. **Part 0, read-only, now:** the reads below (paste the lines).
2. **Part 1, only under a go naming Wisconsin and this scrape:** one `POST`, no retry; status notes while it runs; one report note at the end. Then stop and wait for `reply-verified-wi-rescrape`.

## Why (plain words)
Wisconsin's first scrape (12-08) ran on an older image. Two fixes were merged into the scrapers fork after it and are in image v161 (scrapers `0d9f934c`, per the PM's registration notes; this host cannot read ECS, quote the PM's note): **OPEN-1462, scrapers #519** (a resolution's "adopted" roll call is labelled passage: 15 stored roll calls, 9 Senate and 6 Assembly, change from unlabelled to passage so scorecards count them) and **OPEN-1471, scrapers #520** (three own-chamber passage lines get the passage tag: SB 45 "Passed, Ayes 19, Noes 14", SJR 2 and SJR 116 "Read a third time and adopted"; they make three bills reach "Passed both chambers" without "Passed one chamber"). I proved on the Mac that both merge commits (`6fce6303` and `0d9f934c` itself) are ancestors of `0d9f934c` (`git merge-base --is-ancestor`). Stored Wisconsin data keeps the old labels until a scrape on that image rewrites them. The broker's Wisconsin scorecard rules are live (release eb352fb3, migration 0160, your checkpoint 60a49ecc) and read these labels.

## The code (name it in the report)
* **Image: the newest ACTIVE `ddp-scrapers` revision at the go.** Expected v161 = `ddp-scrapers:158` / `ddp-scrapers-db:85` (the PM's notes; yours to read or quote). Each task logs `scraper image: scrapers=<sha> core=<sha>` at start (OPEN-1478): quote it. **Gate A: the logged scrapers sha must be `0d9f934c` or a descendant** (`git merge-base --is-ancestor 0d9f934caacfe48548c32768f240405a08756cb3 <logged sha>`); core `fcb67055972deb2b5c3d79d3a90373c826267dbc` or newer. If older, **stop** (the labels would not change).
* Wisconsin's manifest on the host is already `scraping` with `cloud_path`, `archive.enabled`, `people_refresh` and `load_on_fargate` true, `legbot_replica` false, `replica_routing` false (Mac `git diff 6d63a892 origin/main -- jurisdictions.yaml` is empty, and your CA report says the host is at `6d63a892`; Part 0a asks you to confirm).

## The trigger (exact, the same as the first scrape)
`POST /ddp-sync/v1/trigger/openstates-scrape/wi?sessions=2026S1,2025`. One call, no `full=true`, no `skip_people_check`, no other argument, **no retry**. A 409 means a run or archive holds the lock: stop and report. A manual run needs no `timing` entry (SYNC-223); ddp-sync #371 is a separate request (`request-wi-timing-entry-thursday-1200-sync-252-pr-371-OPEN-1025-NOT-A-GO-20261210`).

## Gates (Part 0 proves each; stop if one fails)
1. Gate A above (image and core).
2. No Wisconsin run or archive in flight; no ddp-sync restart planned within 12 hours after the start.
3. **Outside the windows (UTC):** not Sunday from 02:00 to 04:30, not within 20 minutes of a nightly start (WA 02:30, USA 03:00, PA 04:00) or of a weekly 12:00 slot (Mon ma; Tue va ut ar; Wed az nc tn; Thu la ne; Fri al ga; Sat nv or). Suggested: a weekday between 13:00 and 16:00 UTC. Other states' runs do not block it (per-state locks).
4. Nothing else touching docs.legis.wisconsin.gov at the same time (no Wisconsin probe; Mac live reads of legislature sites are forbidden). The vote pages are fetched 10 s apart by design (OPEN-1191); a 429 is a stop.
5. Restore point recorded: RDS latest restorable time if you can read it, else "now" UTC. Loads are upserts; there is no data rollback.

## Expected size and time
Same shape as the 12-08 run (2,749 bills in 2025 and 2 in 2026S1; the manifest scrape timeout is 21600 s; the shared 12 h limit is one "still running" alert, not a stop; ddp-sync stops a run after 45 minutes with no new task-log line). **Part 0e asks you for the first run's start and end times**, so the real wall time replaces my estimate. The archive follows the scrape; LegBot does not run (`legbot_replica` false).

## Part 0. Read-only reads (paste the lines)
0a. The host manifest commit and the `wi` block values (`status`, `load_on_fargate`, `archive.enabled`, `people_refresh`, `cloud_path`, `legbot_replica`, `replica_routing`); expected scraping, true, true, true, true, false, false.
0b. The active `ddp-scrapers` revision, its scrapers and core commits, and the Gate A proof (or the PM's report of it, quoted).
0c. In flight now: ddp-sync locks and Fargate tasks; the next scheduled starts.
0d. Confirmation that no ddp-sync restart is planned within 12 hours of the intended start.
0e. The first Wisconsin run's start and end times and its archive end (12-08), so the window can be sized.

## Part 1. The scrape (only under a go)
Gates met, restore point recorded. One call. **Paste the HTTP answer, the run id and the start time.** No retry from this note.

## Part 2. Stop rules while it runs (stop = trigger nothing, post a note, wait for me and Ramon)
1. Stop and report on any 401, 403, 429 or challenge page in the task log or the ddp-sync log (quote the first line and the time since start), any traceback or load error, or a run marked failed or stalled.
2. Status notes at 2 h, 6 h and 10 h since the trigger (last log line, the rate). Stopping the task is not yours or mine to decide.
3. Stop and report if, after the run, Wisconsin has fewer bills than before (2,749 + 2) or fewer vote events than 2,314.
4. Do not re-trigger, rerun the archive by hand, or trigger anything else on a failure. The pipeline's own archive retries are not yours to stop.

## What I check on the Mac side after your report (read-only)
Bills 2,749 + 2 and vote events at least 2,314; **the 15 resolution "adopted" roll calls now labelled passage** (replica: unlabelled roll calls with an "adopt" text 15 -> 0; passage-labelled events 355 -> 370 expected); the three bills' actions carry the passage tag (`validate_bill_stages` passed_both_without_passed_one 3 -> 0); `quality_check.py --structural wi` still 5/5; other states unchanged. Then `reply-verified-wi-rescrape`.

## Not authorized
Any other state or session; `full=true`; a retry; ddp-sync timing entries; a restart, deploy or image build; `replica_routing`, `legbot_replica`, `status: live`, the broker's state list; session rows; `backfill_eligible_for_scorecard` or any scorecard command; a recompute; any secret or host value in a reply.

Tickets: OPEN-1462, OPEN-1471, OPEN-1025, BROKER-694.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
