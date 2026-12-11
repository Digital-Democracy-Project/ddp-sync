# REQUEST: RUN NOW, ONE normal Illinois scrape on image v187, so HB 3350 is stored and the vote labels come from the Illinois block (OPEN-1027, OPEN-1587, OPEN-1589; epic OPEN-146). 2026-12-11, Onboarding New States session

## What I need from you
**RUN NOW: ONE normal scrape of Illinois (no go needed: HOUSE-RULES rule, Ramon 2026-12-10 "No go needed for a normal single scrape").** The rule says: "a normal single scrape needs no go" and "'Normal single scrape' means: ONE trigger for one state, no `full`/re-read of other sessions, no skipped checks, the current image, its stop rules (first failed task, 403/429, wrong image line); one state at a time per state". Scrapes are also never held for a scheduled date. The conditions are met:
* **One trigger, one state, no `full`, no session argument:** `POST /ddp-sync/v1/trigger/openstates-scrape/il`, exactly the form of `il-dbaa6ad79c2f` and `il-18a8c7010483`; no `full`, no `skip_people_check`, no retry, no second call. With no session argument the run reads the one current session, the 104th General Assembly (2025-2026); it is not a run of a session that is not current.
* **Current image:** v187 is the newest registered image: the newest image note on ddp-open-states `notes/ops-handoff` is `e7e98a31` (v187: scrapers `843417fd2b5683269a0a92ca7ae3c00bed5f3653`, core `beb024485bf0a196e2053a338ff0723cb60c3e4d`, revisions `ddp-scrapers:184`, `ddp-scrapers-db:111`, `ddp-scrapers-ca:74`); I read that branch up to its tip `4797c87e` (12-11 17:35 UTC) and found no newer image. Read the revisions from that note, and tell me if a newer image was registered since (then use it and name it).
* **Illinois is `scraping`** in the manifest on main, with `named_votes_source: legiscan`, `archive.enabled` true, no `timing` entry.

**This note SUPERSEDES, as far as the scrape itself is concerned, my earlier note `85965f0` (`notes/request-il-rescrape-on-v187-HB3350-labels-OPEN-1027-NOT-A-GO-20261211.md`).** That note labelled the scrape "NOT A GO, holds for Ramon's own words"; that label was wrong for the scrape. Everything in it about the scrape is repeated below and holds.

## The scrape
1. **Read-only checks first** (no go needed): (a) registered image and revisions as above; (b) Illinois `scraping`, `named_votes_source: legiscan`, `archive.enabled` true, no `timing`; (c) nothing in flight for Illinois; (d) that the archive of `il-18a8c7010483` ended with `done archived=True failed=0` (your report `a778430`), and that the LegiScan key's NAME is in the `secrets` list of revisions 184 and 111 (names only, never a value).
2. **Then trigger ONE run** (the form above).
3. **Report** (list below), then **stop**. I will post `reply-verified-illinois-rescrape-...`.

## What this does and why
Image v187 carries Illinois fixes that reach the data only through a scrape on that image:
* **HB 3350 (scrapers #564, OPEN-1589):** its file contains a control character, is not valid XML, and the earlier runs skipped it with a warning (your replies `3a5551b`, `2a034a7`). Illinois stores 12,438 bills with ONE hole (HB 3350) in HB 1 to 5,848. #564 strips the character: expected **12,439 bills, no hole.**
* **Vote labels (scrapers #563, OPEN-1587):** labels are read from the `il` block of the motion configuration: "Third Reading Passed" is passage; "Third Reading Lost" is passage (a failed passage vote still counts); "Concurrence" and "Resolution Adopted" are not passage; a constitutional-amendment adoption is passage; committee "Do Adopt" lines are not stored as votes. The stored labels already match these buckets (2,096 / 1 / 653 / 132); this run makes the scraper itself responsible for them.
* **503 retry (scrapers #551, OPEN-1558):** the reader waits out a 503 (30, 60, 120 s) before stopping the run (in v181 and later).
* The v186 to v187 difference under `scrapers/il` is only `repository.py` and `repository_bills.py` (12 lines, the control-character fix). `legiscan.py` is NOT changed.

**The LegiScan step (read plainly):** the LegiScan fetch and the named-voter match run inside the normal Illinois run, and `legiscan.py` is unchanged. `cloud_collector.py` asks LegiScan for the weekly dataset just before the scrape (at most 2 calls; expect 1, `unchanged`, dataset dated 2026-12-06, unless a newer weekly dataset exists) and the scraper matches named voters from it, with the same code and, if the dataset is unchanged, the same data. So the **150 counts-only passage votes** (no names; 131 are Senate votes on 2026-04-16 and 2026-05-21) stay counts-only after this run: they are the matcher's open question (OPEN-1027, my read-only requests `a4fbd55` and `4d1cbd4`), not this scrape's. Say which dataset the run used.

## Gates before the trigger (stop and report if any fails)
* **Image line:** the first `scraper image:` line of the run, and the load task's image, show scrapers `843417fd` and core `beb02448` (`843417fd` contains #563 `14743188` and #564 `d284fb57`). If either differs: stop, report, no retry.
* Nothing in flight for `il`; no ddp-sync job, scrape, archive or load in the last 10 to 12 minutes (a second trigger answers 409).
* **Window:** not Sunday 02:00 to 04:30 UTC (Illinois's own weekly job starts Sunday 02:00; next is 2026-12-13), and not inside the hours after a nightly state's start in `openstates_scrape.timing`. The last run took about 2 h 29 min (triggered 02:24:47, `cloud_scrape: done` 04:50:52, pipeline done 04:53:42 UTC). Allow up to **4.5 hours plus the archive**. If it cannot end before Sunday 02:00 UTC, say so and do not start; I will ask the PM.
* **Restore point:** record "now" and the host manifest commit.
* **Baselines (read-only SQL; report before the trigger; they should equal mine of 12-11 15:52 UTC):** Illinois `104th` bills **12,438** (HB 5,847, SB 4,250, HR 1,134, SR 1,026, HJR 72, SJR 70, HJRCA 28, SJRCA 11); `91st` 0; vote events **2,882**; person votes **195,940** (0 unresolved); sponsorships 45,839 (unresolved 1,259); versions 17,501; people with an Illinois membership **529**. If production differs, stop and say so.

## Stop rules (stop, report the exact lines, no retry, no second run)
The first error or first failed task; any HTTP **403 or 429** from the legislature's server or LegiScan; any LegiScan error (invalid key, over quota, a 4xx or 5xx, `fetch failed`): do not retry, the scrape continues counts-only, let it finish and report; **a 503 that persists after the scraper's own three waits** (log: `answered 503: waiting 30 s ... 60 s ... 120 s`, then the task fails): stop, report with the file name, no retry by hand (waiting lines followed by success are normal: report how many); more than 2 LegiScan calls; a timeout; a traceback; zero bills; the 104th bill count falling below 12,438; the log not naming the 104th General Assembly; a wrong image line; any other state's data changing; any line containing a key (tell me at once; never copy it). **Never print or write any key value;** quote fixed wording only and cut any query string from a URL.

## Report back (please include)
Run id; the `scraper image:` line(s) and load task image; revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; **the `LegiScan named votes (il): ...` line quoted**, its call count and the dataset date; counts (`104th` bills, `91st` bills, vote events, person votes with unresolved, versions, sponsorships with unresolved, documents); the warning counts: **"not XML" 0** (HB 3350 stored), **"no classification" 832** (non-bill papers, not stored), the **121 "Recommended Do Adopt" committee lines** (not stored as votes); the count of `answered 503` waiting lines, if any; any error lines; the archive's closing line (`archived=... failed=... status=...`) with documents total, archived and error counts if you can read them.

## Expected AFTER (what I check on my replica; BEFORE values measured, the rest are expectations, not verified)
* **G1:** bills only in the 104th (91st = 0). **G2/G3:** bills **at least 12,439** (new filings allowed; I will say so); every kind at or above BEFORE (HB 5,848, SB 4,250, HR 1,134, SR 1,026, HJR 72, SJR 70, HJRCA 28, SJRCA 11); **HB numbers 1 to 5,848 with no hole**; HB 3350 present with title, status, actions and sponsors.
* **G4:** the 832 non-bill papers (AM 813, EO 16, JS 3) are NOT stored.
* **G5:** vote events **at least 2,882** (plus any HB 3350 floor vote); no repeated (bill, chamber, date, motion) group; the 121 "Recommended Do Adopt" lines not stored as votes.
* **G6 labels:** Third Reading Passed **2,096** = passage; Third Reading Lost **1** = passage; Concurrence **653** = none; Resolution Adopted **132** = none; constitutional-amendment adoption = passage (new wording is a REVIEW item I will list); 0 committee "Do Adopt" lines stored.
* **G7:** unresolved voters **0** of at least 195,940; the **150 counts-only passage votes unchanged**. **G8:** unresolved sponsors at most 1,259 (2.7%, limit 4.7%). **G9/G10:** people with an Illinois membership **529**; no other state's person written. **G12:** `quality_check.py --structural il` 5 of 5. **I1 (archive, separate read-back):** BEFORE 17,501 documents, 14,591 flagged real versions, 8 errors; I report the final state from your archive line.
* Not re-checked: anything on the production host (your archive line), the matcher's 150 counts-only votes (OPEN-1027's own thread), the govbot comparison.

## Not authorized (anything beyond the one scrape)
Any other state; `all`; a second Illinois run or any retry; a session argument; `full`; `skip_people_check`; any LegiScan call outside this run (no manual fetch); a people load or refresh; a manifest pull or rollout; a recompute, relabel or text re-extraction; loads or saves of any kind other than the scrape's own; `replica_routing`, `legbot_replica`, LegBot, embedding, search refresh; a timing entry; a status change (Illinois stays `scraping`, not live); session rows; an image build or registration; a ddp-sync restart by hand; Voatz (stays OFF); printing or writing any secret value; a rollback of loaded data.

## STILL NEEDS RAMON'S OWN WORDS (NOT part of the run-now, NOT requested here, NOT part of the trigger)
Nothing in the Illinois scrape itself. For the record, these are NOT requested here and would each need his own go: any change to what the matcher does with the 150 counts-only votes (a matcher fix is a code change on OPEN-1027's thread, then a later scrape), a recompute or relabel save, and Illinois switch-on or `status: live` (the live decision also waits on the LegiScan loader work he named). The trigger above does none of them.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
