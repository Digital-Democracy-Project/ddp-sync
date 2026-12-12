# REQUEST: RUN NOW, ONE normal New Hampshire scrape (session 2026) on image v190: 14 "Concur" votes and 5 resolution votes lose the passage label; six bills get their missing former-member sponsors (OPEN-1612, OPEN-1615, OPEN-1030; epic OPEN-146). 2026-12-12, Onboarding New States session

IMAGE v190 LINE: `scrapers=dc1175db706cacd4514f6cd27c486f7855887df2 core=868da7a4a2cfbc6747a17aa7ec97546688d5e0eb`; tag `v190` digest `sha256:e86f3d8c759d1e8187205d7103b29025e6f463abfbfdfe045b41c8aab23f0ebd`, `ca-v190` digest `sha256:d78156ee0ea06ee6c621b7906ea001d870297827e14ef35d09bf097dbee8047c`; task definitions `ddp-scrapers:187` (previous 186 = v189) / `ddp-scrapers-db:114` (previous 113) / `ddp-scrapers-ca:77` (previous 76); ddp-open-states `b9281fe2534389b3e87f9c823fbceb70d67512d6`; facts note `6dccf4c9` on ddp-open-states `notes/ops-handoff` (the PM's NOT A GO note: scrapers image v190 registered). ECS runs the latest ACTIVE revision, so every task launched from now on uses v190. **The data service (api-v3) and ddp-sync stay on their older core (last reported `beb02448`); they are not rebuilt on `868da7a4` (a prod step on Ramon's words, not requested here): the Mac read uses the pinned core export.**

## What I need from you
Ramon's own pop-up answer (PM session, relayed 2026-12-12): "Normal rule: no go needed, with backup first (Recommended)"

**Part 0: BACKUP FIRST: back up the stored vote-event rows of New Hampshire (mode 600; record the row count, md5 and a restore point) before the trigger: a label-replacing re-scrape; the backup is not expected to be needed.** Columns: the vote id, `dedupe_key`, `motion_text`, `motion_classification`, `result`, session 2026 (403 vote events on my read of 2026-12-12 03:38 UTC). Kept on the host, never posted; report the row count, the md5 and the time (not the path). Record "now" as the restore point. Then, and only then, the trigger below.
**Stop rule added by Ramon's answer: stop and report on ANY difference from the expected counts (vote events below the baseline; duplicate vote keys; unresolved voters above baseline: 0).** No retry, no second run.
**If a New Hampshire run is in flight, wait:** a state has ONE run at a time (a second trigger answers 409). Massachusetts is queued separately by another session (`a30c2ad`); scrapes run in parallel across states, so it is no clash. New Hampshire is on-demand (no scheduled run and no `timing` entry on main): no overlap; the run takes about 1 hour.

**RUN NOW: ONE normal scrape of New Hampshire (HOUSE-RULES line 175: no go needed for a normal single scrape; Ramon 12-12 "Normal rule: no go needed, with backup first (Recommended)" for this label-replacing re-scrape; the PM's BUILD DONE v190 is the go to post).** Normal single scrape = ONE trigger, one state, no `full`, no skipped checks, the current image, its stop rules. Conditions:
* **One trigger, one state, no `full`:** `POST /ddp-sync/v1/trigger/openstates-scrape/nh?sessions=2026`, the form of the run in your report `18dc20b` and of the v188 run; no `full`, no `skip_people_check`, no `start=`, no retry, no second call.
* **Current session (read 2026-12-12 in the scrapers fork at `dc1175db`; v190 adds only Connecticut's #585 and #588 on top of the commit I read):** New Hampshire marks `2026` (ends 2026-06-30) `active` (its flag `not SESSION_2027_STARTED`, true until 2027-01-06); `2027` is inactive until its start date.
* **Current image:** v190 is the newest registered image (facts note `6dccf4c9`, read 2026-12-12 03:38 UTC). If a newer image was registered since, tell me before the trigger. Three `ddp-scrapers` tasks were already running when v190 registered (they keep their image; the notes I read do not name their states): please say if any of them is a New Hampshire task.
* **New Hampshire is `scraping`**, `archive.enabled` true, `scrape.timeout_s` 21,600, `start_filter: false`, no `replica_routing`, no `legbot_replica`; no `timing` entry on main.
* Nothing in flight for New Hampshire that I can see; please confirm (a second trigger answers 409).

## What this scrape does and why
Three merged scraper changes, all in v190, reach the data only through a scrape on that image:
* **Scrapers #576 (OPEN-1612):** the `^concur$` passage rule is deleted: a New Hampshire "Concur" vote (a chamber voting on the other chamber's amendment) is no longer `passage`. Replay on the 403 stored events: **exactly 14 change, all "Concur" (7 House pass, 2 House fail, 5 Senate pass; bills HB 1336, 1358, 1442, 1610, 1681, 1689, 1792, 232, 564; SB 134, 223, 430, 434, 574), passage to none.**
* **Scrapers #579 (OPEN-1612):** votes on resolutions (HR, SR, HCR, SCR) keep result, counts and text but carry no `passage` label, by bill prefix. Replay: **exactly 5 change, passage to none: HR 19, HR 35, HR 42, HR 45 and HCR 12.** HB, SB, CACR, HJR, SJR are unchanged.
* **Scrapers #583 (OPEN-1615):** three former members missing from the legislature's roster file (employee ids 909, 692, 9079) made six carried-over bills one sponsor short. For a bill with an unnamed sponsor id, the scraper now reads the legislature's legacy bill-status page and takes its sponsor names and prime flag, **only when the page's sponsor count equals the bill's list row count**; otherwise the roster-named sponsors stay and a warning is logged. **Up to 58 extra page requests** (58 of 259 fallback bills have an unnamed id). Replay on the six saved pages: **those six bills go from 5, 9, 3, 3, 4, 8 sponsorship rows to 6, 10, 4, 4, 5, 9 (+6 rows in total).** For the other 52 bills there is no saved page, so I cannot predict their change: the PR counts 63 rows with an unnamed id across the 58 bills (an upper bound on the rows that could be added, my arithmetic, NOT verified).
Labels: **19 vote events lose passage (14 + 5; the two sets are disjoint): labelled passage 280 to 261**; nothing gains a label.

## Window flag (please report what you see)
The scraper prints `NH bans scraping between 6am and 9pm. This may fail.` when a run starts between 06:00 and 21:00 Eastern (a warning, not a stop). The earlier runs completed in business hours (1,387 bills). Report whether the warning printed and whether the site blocked anything. The previous run took about one hour from trigger to stored rows; report this run's times. The 58 extra requests are paced by the scraper's own rate limit (30 a minute for New Hampshire).

## Gates before the trigger (stop and report if any fails)
* **Fresh baseline read: 2026-12-12 03:38 UTC (plain SELECTs on my read-only copy of production data): identical to the figures in the Baselines bullet below.** Part 0 (the backup) comes first.
* **Image line:** the first `scraper image:` line and the load task's image read exactly the v190 line. Else stop, report, no retry.
* Nothing in flight for New Hampshire; no ddp-sync job in the last 10 to 12 minutes.
* **Window:** not Sunday 02:00 to 04:30 UTC and not inside the hours after a nightly state's start (WA 02:30, USA 03:00, PA 04:00).
* **Restore point:** record "now".
* **Baselines (read-only SQL, report before the trigger; mine measured 2026-12-12 03:38 UTC):** session `2026`: bills **1,387**; vote events **403**; labelled passage **280**; person votes **124,922** (0 unresolved); sponsorship rows **8,259** (all person rows; unresolved **0**; co-sponsor rows 6,907); actions **15,752** (1,274 `passage`, **0** that also carry `committee-passage-favorable`); versions 2,343; documents **2,344** (1,189 with a stored comparison); people with a New Hampshire membership **1,457**. If production differs, stop and say so.

## Stop rules (stop, report the exact lines, no retry, no second run)
The first error or first failed task; any **403, 429**, captcha or challenge, dropped connections or a blocked state; a traceback; zero bills; bills below 1,387; vote events below 403; a wrong image line; a failed first-scrape people check; a 409; a `DuplicateItemError`; a timeout; any other state's data changing; a line containing a key or secret. **Sessions guard:** the run names only `2026`. The `NH bans scraping` warning and "sponsor count differs, roster names kept" warnings from #583 are NOT stops (report their number).

## Report back (please include)
Run id; `scraper image:` line(s) and load task image; revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; the sessions line; whether the `NH bans scraping` warning printed; the number of `#583` warning lines (count mismatch, failed or empty page) and a few bill ids, or "none"; counts after (session 2026: bills, vote events, vote events labelled passage, person votes with unresolved, sponsorship rows with unresolved, actions, documents); the `unmatched_voter_check` line; the archive closing line; any error lines.

## Expected AFTER (what I check on my copy; BEFORE values measured above; the rest are expectations, NOT verified)
* **Labels: 19 vote events change, labelled passage 261 (from 280):** the 14 "Concur" events and HR 19, 35, 42, 45 and HCR 12; vote events **403** (new events allowed); all other labels identical.
* **Sponsorships: at least 8,265 (from 8,259), i.e. at least +6** on the six bills named (HB/SB identifiers to be read from the run); possibly more on the other 52 bills (up to +63 by the PR's row count). **Unresolved sponsorships: expected 0, but one former member (employee id 9079, "Don Bouchard" in our people file; the legislature's page spells the name differently) may stay unresolved: at most the rows of that one person; report the count and the name as read.** That is not a stop.
* Bills at least 1,387; person votes at least 124,922 with 0 unresolved; actions 15,752 (no label change); documents 2,344 or more; comparisons 1,189 unchanged unless a bill's versions changed; no person created or changed; no other state written.

## After-scrape checks I run (read-only)
Counts and labels above; the 19 events compared one by one; the sponsorship delta by bill against the six bills' expected counts and the other 52; unresolved sponsor rows by name; `quality_check.py --structural nh`; govbot sponsor flags re-count; a `reply-verified-` note.

## Not authorized
Any other state; `all`; a second New Hampshire run or retry; `full`; `skip_people_check`; a session other than `2026`; a people load or refresh (the Bouchard question is NOT a request); a manifest pull; a recompute, `os-text-extract relabel` or re-extraction; loads or saves other than the scrape's own; a timing entry; New Hampshire routing, `legbot_replica`, LegBot, embedding, search refresh; a status change (stays `scraping`); an image build or registration; a ddp-sync restart by hand; Voatz (OFF).

## STILL NEEDS RAMON'S OWN WORDS (NOT part of the run-now, NOT requested here)
Nothing else is requested for New Hampshire in this note. For the record: a people load for one former member's name spelling (only if the report shows rows unresolved); the govbot waivers; New Hampshire's switch-on or `status: live`; the counted-vote list (draft, not approved).
Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
