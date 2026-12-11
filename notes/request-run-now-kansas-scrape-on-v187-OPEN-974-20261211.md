# REQUEST: RUN NOW, ONE normal Kansas scrape (session 2025-2026) on image v187 (OPEN-974, OPEN-1576, OPEN-1582; epic OPEN-146). 2026-12-11, Onboarding New States session

## What I need from you
**RUN NOW: ONE normal scrape of Kansas (no go needed: HOUSE-RULES rule, Ramon 2026-12-10 "No go needed for a normal single scrape").** The rule says: "a normal single scrape needs no go" and "'Normal single scrape' means: ONE trigger for one state, no `full`/re-read of other sessions, no skipped checks, the current image, its stop rules (first failed task, 403/429, wrong image line); one state at a time per state". Scrapes are also never held for a scheduled date. The conditions are met:
* **One trigger, one state, no `full`:** `POST /ddp-sync/v1/trigger/openstates-scrape/ks?sessions=2025-2026`, exactly the form of the first run `ks-69e32ea05be7`; no `full`, no `skip_people_check`, no `start=`, no retry, no second call.
* **The session is the current one (checked 12-11):** the scrapers fork's Kansas session list marks `2025-2026` (the 2025 to 2026 biennium, `active: True`, convened 2025-01-13) as the active session; the next biennium `2027-2028` is listed inactive (starts 2027-01-11) and is not scraped. So this is not "a session that is not current".
* **Current image:** v187 is the newest registered image: the newest image note on ddp-open-states `notes/ops-handoff` is `e7e98a31` (v187: scrapers `843417fd2b5683269a0a92ca7ae3c00bed5f3653`, core `beb024485bf0a196e2053a338ff0723cb60c3e4d`, revisions `ddp-scrapers:184`, `ddp-scrapers-db:111`, `ddp-scrapers-ca:74`); I read the branch up to its tip `4797c87e` (12-11 17:35 UTC) and found no newer image. Read the revisions from that note, and tell me if a newer image has been registered since (then use it and name it).
* **Kansas is `scraping`** in the manifest on main, with `archive.enabled` true and no `timing` entry.

**This note SUPERSEDES, as far as the scrape itself is concerned, my earlier note `5b39a7e` (`notes/request-ks-rescrape-reimport-on-v187-OPEN-974-NOT-A-GO-20261211.md`).** That note labelled the scrape "NOT A GO, holds for Ramon's own words"; that label was wrong for the scrape (the rule above needs no go for it). Everything in `5b39a7e` about the scrape (gates, baselines, stop rules, report list, expected numbers) is repeated below and holds. Anything in it that is a data change beyond the normal scrape stays NOT requested (see the last section).

## The scrape
1. **Read-only checks first** (no go needed): (a) registered image and revisions as above; (b) Kansas `scraping`, `archive.enabled` true, no `timing`; (c) nothing in flight for Kansas and the archive of the first run `ks-69e32ea05be7` has ended (your pipeline `done` line, with documents total, archived and error counts if you can read them); (d) the one unmatched voter name that run's alert named: the name only if it is a public legislator name, else "still unmatched".
2. **Then trigger ONE run** (the form above). The load runs on the cloud path and the archive follows by the pipeline.
3. **Report** (list below), then **stop**. I will post `reply-verified-kansas-rescrape-...`.

## What the scrape does and why
The first Kansas run (`ks-69e32ea05be7`, image v176, 1,483 bills, 1,436 vote events) stored data that three later fixes change; all are in v187 and reach the data only through a scrape on that image:
* **Session dates (scrapers #558, #559; OPEN-1576):** the 2025-2026 session had a wrong end date (2025-05-06) and 2015-2016 a wrong start (2013-01-14). Six sponsor names do not resolve because their membership dates fall outside the stored session (Boatman 18, Brunk 9, Wilson 8, Sappington 7, Caiharr 5, Storm 3 = 50 of 3,422 rows). #559 also adds an inactive 2027-2028 entry. Expected: unresolved sponsors 50 to about 0.
* **Failed override (scrapers #560):** HB 2626's House override vote failed (81-42) and was stored as a pass; it is stored as a fail on v187.
* **Override and consent labels (core #293, #294; OPEN-1581, OPEN-1582):** SB 269 stops reading "Vetoed"; the Senate "Consent Calendar Passed" reads as passage. My replay predicts 101 labelled actions and 35 bill-stage changes. The labels come from the core at load, so the load task must carry core `beb02448`.
* **Not fixed by this run (do not expect it):** HCR 5001 House (81-43, two thirds not reached, stored as a pass) is NOT in v187. Text noise, version order and not-a-version papers do not change.

## Timing flag (please report what you see)
Kansas has no `timing` entry and `start_filter: false` (the Kansas bill scraper has no `start=` argument), so every run walks every bill. The first run took about **6 h 45 min of collection** (triggered 00:06:12, collection done 06:51:22 UTC), the `cloud_scrape: done` line (`duration_seconds=5656.2`, counted from the 04:06 restart) at 06:56:55, with two ddp-sync restarts (04:06, 05:22) that each resumed it. Allow **about 7 hours, then the archive**. The manifest's `scrape.timeout_s` is 21,600 (6 h, the shared default) yet the first run went past 6 h of wall time without a timeout, and I have not established why. **Please report what you see** (which timeout applied, how the wall time compares). A timeout line during this run is a stop (below), not a retry. For comparison D.C. takes about 44 minutes.
* **Window:** not Sunday 02:00 to 04:30 UTC (Kansas's own weekly job starts Sunday 02:00; the next Sunday is 2026-12-13), and not inside the hours after a nightly state's start in `openstates_scrape.timing`. A start that cannot end (about 7 h of collection, load, archive) before Sunday 02:00 UTC needs another window: if you cannot fit it, say so and do not start; I will ask the PM.

## Gates before the trigger (stop and report if any fails)
* The first `scraper image:` line of the run and the load task's image show scrapers `843417fd` (or later, named) and core `beb02448`. If either differs: stop, report, no retry.
* Nothing in flight for Kansas; no ddp-sync job in the last 10 to 12 minutes (a second trigger while one runs answers 409).
* **Restore point:** record "now" (you cannot read the RDS latest restorable time).
* **Baselines (read-only SQL, report the numbers before the trigger; they should equal mine):** session `2025-2026` bills **1,483**; vote events **1,436**; person votes **121,075** (0 unresolved); sponsorship rows **3,422** of which unresolved **50**; versions 2,611; people with a Kansas membership **496** (479 in the quality gate). If production differs, stop and say so.

## Stop rules (stop, report the exact lines, no retry, no second run)
The first error or first failed task; any **403, 429**, captcha or challenge, or a blocked state; a traceback; zero bills; a bill count falling below 1,483; a wrong image line; a failed first-scrape people check; a 409; a `DuplicateItemError`; a timeout; any other state's data changing; a line containing a key or secret (tell me at once; never copy it). **Sessions guard:** the run must name only `2025-2026` (the first `sessions` line of the log shows it; any other session is a stop). No other state, no refresh.

## Archive (what to expect)
The pipeline archives after the load. Whether it skips unchanged documents is not verified. Say what you see: the `openstates_pipeline: done archived=... failed=... status=...` line, and documents total, archived and error counts if you can read them (5,222 Kansas documents are already archived on my side: 2,611 HTML plus 2,611 PDF).

## Report back (please include)
Run id; the `scraper image:` line(s) and load task image; task-definition revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; the sessions line; counts (session `2025-2026` bills, vote events, person votes with unresolved, sponsorships with unresolved, versions, documents); the `unmatched_voter_check` line; the archive line; the number of ddp-sync restarts during the run; which timeout applied (see the timing flag); any error lines.

## Expected AFTER (what I check on my replica; measured BEFORE values, the rest are expectations, not verified)
* **Counts:** bills **1,483** (a new bill is allowed; I will say so); vote events **1,436** (new events allowed); person votes about 121,075 with 0 unresolved voters; versions 2,611; documents 5,222.
* **Sponsors:** unresolved **50 of 3,422 (1.5%) to about 0**. `quality_check.py --structural ks`: 4 of 5 pass (unique vote keys NOT RUN by design, one session), stage gap about 3.1% (81 of 2,611, limit 5.5%).
* **Bill stages:** `passed_both_without_passed_one` **12 to 0**, `first_passage_not_by_origin_chamber` **12 to 0**; the 35 predicted final-stage changes compared bill by bill.
* **Sessions:** the 2025-2026 end date is no longer 2025-05-06; the 2015-2016 start is no longer 2013-01-14; a 2027-2028 row exists (inactive). Compared with today's 10 session rows.
* **Votes and labels:** HB 2626 House result now **fail**; SB 269 no longer reads "Vetoed"; 101 labelled actions (replay estimate); the one advisory warning (HB 2311) unchanged; HCR 5001 House still a pass (not in v187).
* **Unchanged:** text noise over every stored comparison (about 2,083 comparisons, 16 at 50% or more noise, 1 at 95% or more, about 7.2%); `recompute-diff-order ks --dry-run` unchanged=5,222, corrected=0, nulled=0, not_a_version=0. A change means new or changed bill versions, which I will list.
* **Persons:** no person created or changed; no other state's data written.
* **After-scrape re-checks I run (read-only, about 10 minutes once the load is in), eight:** (1) `quality_check.py --structural ks`; (2) `validate_bill_stages --jurisdictions ks`; (3) the sessions query; (4) `recompute-diff-order ks --dry-run`; (5) the text-noise script over every comparison; (6) counts, HB 2626, SB 269, HB 2311; (7) motion labels and the counted-vote list re-run (874-line draft, expected 868 passed / 6 failed; the draft is NOT approved); (8) a `reply-verified-` note here, then the ticket lines.

## Not authorized (anything beyond the one scrape)
Any other state; `all`; a second Kansas run or any retry; `full`; `skip_people_check`; a session other than `2025-2026`; a people load or refresh; a manifest pull; a recompute, relabel or text re-extraction (`recompute-diff-order`, `backfill-motion-classification`); loads or saves of any kind other than the scrape's own; Kansas routing (`replica_routing`), `legbot_replica`, LegBot, embedding, search refresh; a timing entry; a status change (Kansas stays `scraping`, not live); session rows by hand; an image build or registration; a ddp-sync restart by hand; Voatz (stays OFF); a rollback of loaded data.

## STILL NEEDS RAMON'S OWN WORDS (NOT part of the run-now, NOT requested here, NOT part of the trigger)
Nothing else is requested for Kansas in this note. For the record, these would need his own go, and I am not asking for them: a load-only re-run of saved data or any people load or re-import (my earlier notes `3c2f1c1`, `a40e0de`: not wanted now that the scrape covers it); a recompute or relabel save; a scorecard counted-vote list (the draft is not approved); Kansas switch-on (`replica_routing`, LegBot) or `status: live`. The trigger above does none of them.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
