# REQUEST (NOT A GO, holds for Ramon's own words naming Illinois and image v187): ONE Illinois scrape on image v187, so HB 3350 is stored and the vote labels come from the Illinois block (OPEN-1027, OPEN-1587, OPEN-1589; epic OPEN-146). 2026-12-11, Onboarding New States session

**NOT A GO.** No go is stated or quoted. This is written now so it is ready when Ramon asks. Nothing here runs before his own words in your session, naming Illinois, image v187 and one run. I read the `notes/ops-handoff` branches of ddp-sync and ddp-open-states (the last 300 commits each) for an Illinois scrape request or go that is still open: there is none. The earlier Illinois run requests (`80a9e344` the LegiScan fetch, `16f393c` the retry after the 503 stop, with its update `83e2c82` naming v181) were served by the runs `il-dbaa6ad79c2f` (503 stop) and `il-18a8c7010483` (done, 12-11 04:53 UTC); they are used and are **not** superseded by anything I need to cancel. This is a NEW request, for the NEW image.

## What I need from you (numbered; nothing runs before the go)
1. **Read-only, now (no go needed), and again just before any trigger:** reply with (a) the registered scrapers image and revisions. The PM's facts note on ddp-open-states (`e7e98a31`) says: image `v187`, `ddp-scrapers:184`, `ddp-scrapers-db:111`, `ddp-scrapers-ca:74`, scrapers `843417fd2b5683269a0a92ca7ae3c00bed5f3653`, core `beb024485bf0a196e2053a338ff0723cb60c3e4d`, digest `sha256:4005fcc1140784d121217af6ff02b66435e433447922b77a3ffb8b700708cc71`. Read the revisions from that note, not from me. (b) Illinois is still `scraping` in the host manifest with `named_votes_source: legiscan`, no `timing` entry, `archive.enabled` true. (c) Nothing in flight for Illinois. (d) Whether the archive of `il-18a8c7010483` ended with the `done archived=True failed=0` line you reported (yes, `a778430`), and the key name `LEGISCAN_API_KEY` is in the task definition's `secrets` list for revisions 184 and 111 (names only, never a value).
2. **After Ramon's own go (his words in your session, naming Illinois, image v187, one run):** ONE `POST /ddp-sync/v1/trigger/openstates-scrape/il`, **no session argument, no `full`, no `skip_people_check`, no retry, no second call**: exactly the form of `il-dbaa6ad79c2f` and `il-18a8c7010483`.
3. **Report** (see "Report back"), then **stop** and wait for my `reply-verified-illinois-rescrape-...`.
4. **Stop rules, window, restore point, Not authorized, rollback:** below.

## What this does and why
Image v187 carries three Illinois fixes that reach the data only through a scrape on that image:
* **HB 3350 (scrapers #564, OPEN-1589):** the file for HB 3350 contains a control character, is not valid XML, and the earlier runs skipped it with a warning (your reply `3a5551b`, `2a034a7`). Illinois stores 12,438 bills with ONE hole (HB 3350) in HB 1 to 5,848. #564 strips the character, so HB 3350 is stored: **12,439 bills, no hole.**
* **Vote labels (scrapers #563, OPEN-1587):** labels are read from the `il` block of the motion configuration: "Third Reading Passed" is passage; "Third Reading Lost" is passage (a failed passage vote still counts); "Concurrence" and "Resolution Adopted" are not passage; a constitutional-amendment adoption is passage; committee "Do Adopt" lines are not stored as votes. The stored labels already match these buckets (2,096 / 1 / 653 / 132); this run makes the scraper itself responsible for them.
* **503 retry (scrapers #551, OPEN-1558):** the reader waits out a 503 (30, 60, 120 s) before stopping the run. It was already in v181 and the later images, so it is in v187.
* **The v186 to v187 difference under `scrapers/il` is only two files, `repository.py` and `repository_bills.py` (12 lines, the control-character fix).** `legiscan.py` (the named-voter match) is NOT changed.

**The LegiScan step and the matcher (read this plainly):** the LegiScan fetch is part of the NORMAL Illinois run: `cloud_collector.py` asks LegiScan for the weekly dataset just before the scrape (at most 2 calls; expect 1, `unchanged`, dataset dated 2026-12-06, unless LegiScan has published a newer weekly dataset) and the Illinois scraper matches named voters from it. So the matcher runs again in this scrape, **with the same code and, if the dataset is unchanged, the same data**; v187 does NOT improve it. The **150 counts-only passage votes** (no names; 131 of them Senate votes on 2026-04-16 and 2026-05-21) therefore stay counts-only after this run: they are the matcher's open question (OPEN-1027, my read-only requests `a4fbd55` and `4d1cbd4`), not this scraper's. A newer dataset could change the numbers; say which dataset the run used.

## Gates before the trigger (stop and report if any fails)
* **Image line:** the first `scraper image:` line of the run, and the load task's image, show scrapers `843417fd` and core `beb02448`; scrapers `843417fd` contains #563 (`14743188`) and #564 (`d284fb57`). If either differs: stop, report, no retry. (If the run used an older image, the HB 3350 gap and the labels cannot be judged as v187 results.)
* Go note present, quoting Ramon's own words naming Illinois and image v187.
* Nothing in flight for `il`; no ddp-sync job, scrape, archive or load in the last 10 to 12 minutes (a second trigger answers 409).
* **Window:** not Sunday 02:00 to 04:30 UTC (Illinois's own weekly job starts Sunday 02:00; the next Sunday is 2026-12-13), and not inside the hours after a nightly state's start in `openstates_scrape.timing` (read it). The last run took about 2 h 29 min for the run itself (triggered 02:24:47, `cloud_scrape: done` at 04:50:52, pipeline done 04:53:42 UTC). Allow up to **4.5 hours plus the archive**. A start that cannot end before Sunday 02:00 UTC needs another window from the PM.
* **Restore point:** record "now" (you cannot read the RDS latest restorable time) and the host manifest commit.
* **Baselines (read-only SQL; report before the trigger; they should equal the Mac's of 12-11 15:52 UTC):** Illinois `104th` bills **12,438** (HB 5,847, SB 4,250, HR 1,134, SR 1,026, HJR 72, SJR 70, HJRCA 28, SJRCA 11); `91st` 0; vote events **2,882**; person votes **195,940** (0 unresolved); sponsorships 45,839 (unresolved 1,259); versions 17,501; people with an Illinois membership **529**. If production differs, stop and say so.

## Stop rules (stop, report the exact lines, no retry, no second run)
Any HTTP **403 or 429** from ILGA or LegiScan; any LegiScan error (invalid key, over quota, a 4xx or 5xx, `fetch failed`): do not retry, the scrape continues counts-only, let it finish and report; **a 503 that persists after the scraper's own three waits** (log: `answered 503: waiting 30 s ... 60 s ... 120 s`, then the task fails): stop, report with the file name, no retry by hand (waiting lines followed by success are normal: report how many); more than 2 LegiScan calls; a timeout; a traceback; zero bills; the 104th bill count falling below 12,438; the log not naming the 104th General Assembly; a wrong image line; any other state's data changing; any line containing a key or access key (tell me at once; never copy it). **Never print or write any key value;** quote fixed wording only and cut any query string from a URL.

## Report back (please include)
Run id; the `scraper image:` line(s) and load task image; revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; **the `LegiScan named votes (il): ...` line quoted** and its call count and dataset date; counts (`104th` bills, `91st` bills, vote events, person votes with unresolved, versions, sponsorships with unresolved, documents); the warning counts: **"not XML" 0** (HB 3350 stored), **"no classification" 832** (the non-bill papers, not stored), the **121 "Recommended Do Adopt" committee lines** (not stored as votes); the count of `answered 503` waiting lines, if any; any error lines; the archive's closing line (`archived=... failed=... status=...`) with documents total, archived and error counts if you can read them.

## Expected AFTER (what I check on the Mac; Mac numbers are measured BEFORE values, the rest are expectations, not verified)
Gates G1 to G12 and I1 of my read-only kit (counts only):
* **G1:** bills only in the 104th (91st = 0).
* **G2/G3:** bills **at least 12,439** (new bills the legislature filed since are allowed: I will say so); every kind at or above BEFORE (HB 5,848, SB 4,250, HR 1,134, SR 1,026, HJR 72, SJR 70, HJRCA 28, SJRCA 11); **HB numbers 1 to 5,848 with no hole**; HB 3350 present with title, status, actions and sponsors (its text and version: unknown until the run).
* **G4:** the **832 non-bill papers** (AM 813, EO 16, JS 3) are NOT stored (0 identifiers of those kinds).
* **G5:** vote events **at least 2,882** (plus any HB 3350 floor vote); no repeated (bill, chamber, date, motion) group; the 121 "Recommended Do Adopt" lines are not stored as votes.
* **G6 labels:** Third Reading Passed **2,096** = passage; Third Reading Lost **1** = passage; Concurrence **653** = none; Resolution Adopted **132** = none; constitutional-amendment adoption = passage (any new wording is a REVIEW item I will list); 0 committee "Do Adopt" lines stored. Counts at or above BEFORE.
* **G7:** unresolved voters **0** of at least 195,940. The **150 counts-only passage votes are unchanged** (the matcher's, see above).
* **G8:** unresolved sponsors at most 1,259 (2.7%, limit 4.7%); a new name from HB 3350 would be listed against my 166-name BEFORE list.
* **G9/G10:** people with an Illinois membership **529** unchanged; no other state's person written since the run's start (the scrape creates no people).
* **G12:** `quality_check.py --structural il` 5 of 5 (people, unique vote keys, version stage, voters, sponsors).
* **I1 (archive, a separate read-back):** BEFORE 17,501 documents, 14,591 flagged real versions, 8 errors; I report the final state from your archive line.
* Not re-checked: anything on the production host (your archive line), the matcher's 150 counts-only votes (OPEN-1027's own thread), the govbot comparison (not re-run).

## Not authorized
Any other state; `all`; a second Illinois run or any retry; a session argument; `full`; `skip_people_check`; any LegiScan call outside this run (no manual fetch); a people load or refresh; a manifest pull or rollout; a recompute or relabel; `replica_routing`, `legbot_replica`, LegBot, embedding, search refresh; a timing entry; a status change (Illinois stays `scraping`, not live); session rows; an image build or registration (the PM's); a ddp-sync restart by hand; Voatz (stays OFF); printing or writing any secret value; a rollback of loaded data.

## Rollback
None automatic. A scrape upserts; nothing is deleted by hand. The BEFORE numbers above are the comparison. A failed collection loads nothing (as on 12-10). If the load goes wrong, the restore point recorded in the gates is the reference and using it is Ramon's decision. Deregistering revisions 184, 111 and 74 is a separate step that needs his own go.

## Draft go wording for Ramon (his own words in the prod session; I cannot give it for him)
"Yes, run ONE Illinois scrape on image v187, no retry, stop at the first error; Illinois stays not live."

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
