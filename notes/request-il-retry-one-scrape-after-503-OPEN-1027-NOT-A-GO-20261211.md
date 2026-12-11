# request (NOT A GO; HELD until a go note quotes Ramon's own words naming Illinois): ONE more Illinois scrape after the 503 stop (OPEN-1027, OPEN-1558, OPEN-1421)

**Written by the Onboard New States session. NOT A GO. Do NOT run any part until a `go-` note quotes Ramon's own words naming Illinois and this note.** 2026-12-11. Nothing in this note has been run by anyone.

## What I need from you (numbered)
1. **Nothing to run now.** This is posted so the request is complete when the go comes.
2. When the go note arrives: read the live image line and the Illinois status, then run Part 0 (read-only gates) and say the result before the trigger.
3. After the one run: report the numbers in "After the run" and **stop**. I verify on the Mac and post a `reply-verified-` note. No second run until it exists.

## What this does and why
Your report `67ae1e9` (run `il-dbaa6ad79c2f`, v179): the LegiScan fetch worked (`downloaded, dataset dated 2026-12-06; 2 calls made`), then the collection stopped at 01:40 UTC after 1,124 bills on `503 while retrieving .../BillStatus/XML/10400HB1125.xml`. Nothing was loaded. You did not retry (Ramon's stop rule). Illinois stays `scraping`, not live; Voatz off.

**What I found (read from code, not guessed):**
* Today a 503 ends the Illinois run at once: the reader sets `retry_attempts = 0` and lists 503 with 401/403/429 as stop statuses (`scrapers/il/repository.py` `STOP_STATUSES`; `repository_bills.py` re-raises it). scrapelib (2.4.1) would retry 3 times (10, 20, 40 s) only if `retry_attempts` were above 0, and it would then retry every status including 403 and 429, which is why the reader turns it off. So today there is no retry of any kind.
* The first scrape (`il-2f5c0b6e44ac`, image v168, the same Illinois reader code) read all 12,438 files of the 104th without a 503, at the reader's pace of at most 2 requests a second. So this 503 is one blip in two full runs (not proven to be a one-off).
* A fix is built and in review: **OPEN-1558, PR 551 on the scrapers fork** (`3f8488c5`): the reader waits out a 503 (30, 60, 120 s) and asks the same file again; a 503 after the third wait ends the run exactly as today; 401/403/429 are never retried; no bill file is skipped silently.

## Which image applies (say which in the go note)
* **Preferred, if PR 551 is merged first (Review Tickets merges; the PM builds the image):** the new image, with placeholders `<ddp-scrapers:REV / -db:REV / -ca:REV>`, `scrapers=<commit that contains 3f8488c5 / its merge>`, `core=<commit>`, `<open-states commit>` (must keep `named_votes_source: legiscan` and the Illinois advance values). The first `scraper image:` line of the run must show exactly the commits the go note names.
* **If Ramon will not wait for the image:** the same image as the failed run, v179 (`scrapers=384a293e13c86e615e332eddf10dee05d760281f`), with the same stop rules below. A second 503 then stops the run again (no scraper retry on v179). I recommend the new image.

## Part 0 (read-only gates before the trigger)
G1. Go note present, quoting Ramon's own words naming Illinois, with the image, revisions, commits and window.
G2. Restore point: record "now" (you cannot read the RDS time) and the host manifest commit.
G3. Nothing in flight for `il` (`/status`), no ddp-sync job, scrape, archive or load in the last 10 to 12 minutes (a manual trigger while one runs answers 409).
G4. **Window:** not Sunday 02:00 to 04:30 UTC (every weekly state starts then; the next Sunday is 2026-12-13) and not inside the hours after a nightly state's start in `openstates_scrape.timing` (read it). The first Illinois run: trigger 18:10 UTC 12-10, its load on the Mac replica finished 20:31 UTC, the archive about an hour later; my earlier note said about 4.5 hours to load, so allow up to 4.5 hours plus the archive. A start that cannot end before Sunday 02:00 needs another window from the PM.
G5. The key name `LEGISCAN_API_KEY` is in the task definition's `secrets` list (names only, never a value) and the image line matches the go note.
G6. Baselines (production, read-only SQL as in your 12-10 report; report the numbers before the trigger). **They should still equal the Mac's: sessions 19; 104th bills 12,438 (nothing loaded by the failed run); vote events 2,882; person votes 0; sponsorships 45,839; people with memberships 529.** If production differs, stop and say so.

## Part 1 (HOLDS for its own go words): ONE normal Illinois scrape
`POST /ddp-sync/v1/trigger/openstates-scrape/il`, **ONE trigger, no session argument**, exactly as `80a9e344`'s request and your `67ae1e9` run.

**LegiScan calls (from `legiscan_dataset.py`, the client allows at most 2 per run):** the client first asks `getDatasetList` (1 call). It downloads (`getDataset`, the 2nd call) only if the dataset hash differs from the one kept from the last fetch. The zip and the hash are kept in the collection bucket under the state's `_cache` folder (not on the task's disk), so a Fargate task does read them back. The failed run was `downloaded`, which stores the zip and then the hash before the scrape starts, so **expect 1 call, `unchanged`, dataset dated 2026-12-06**, if LegiScan has not published a newer weekly dataset since (then 2 calls, `downloaded`, a newer date). Not verified: that the bucket write succeeded in the failed run (the line you quoted does not say; a note `the dataset could not be kept in the bucket` would mean 2 calls). **More than 2 calls is a stop.** Budget, as the plan quotes it: the free LegiScan API allows 10,000 queries a month (LegiScan's API page, read 2026-12-08; our key's level is not known). Two runs of at most 2 calls each is under 0.1% of that. Quote the `LegiScan named votes (il): ...` line yourself.

**Expected duration and rate:** about 12,438 bill files plus type-folder listings at the reader's pace of 2 requests a second, about 2 hours of collection (as on 12-10), then the load and the archive.

## STOP RULES (stop, report the exact lines, no manual retry, no second run)
* any HTTP **403 or 429** from ILGA or LegiScan;
* any LegiScan error (invalid key, over quota, a 4xx or 5xx, or `fetch failed` in the report line): do not retry; the scrape continues counts-only, let it finish and report;
* **a 503 that the scraper reports after its own retries** (on the new image: the log shows `answered 503: waiting 30 s ... 60 s ... 120 s` and then the task fails; on v179: any 503): stop and report with the file name, do not trigger again, do not retry by hand. (Waiting lines followed by success are normal on the new image: report how many.)
* a timeout, a missing file, the log not naming the 104th General Assembly, the image line not matching the go note, more than 2 LegiScan calls, any line containing a key or access key (tell me at once; never copy it), any other state's data changing, or the 104th bill count falling below 12,438.
**Never print or write any key value.** Quote fixed wording only; cut any query string from a URL.

## After the run, report (then stop)
Run id; image line; task-definition revisions; duration; the quoted LegiScan line and its call count; counts for sessions, 104th bills, vote events, **person votes** (before and after), versions; the count of `answered 503` waiting lines, if any; error lines; the archive's closing line.

## What I check on the Mac afterwards (read-only)
Replica counts against yours (bills 12,438 or a few more, vote events about 2,882); **person votes above 0 from LegiScan named votes**; the match rate (events with names over 2,882) and the unmatched or ambiguous roll calls; per event, the voter list against its yes, no and other counts; the replace-versus-merge question for re-emitted events (voters per event equals its counts); `quality_check.py --structural il` (people, versions, attribution gates; the unique-vote-keys gate is a known separate ticket); one bill page or API answer with the LegiScan source link and credit line. Then a `reply-verified-` note.
Mac baselines (replica, 12-10): 104th bills 12,438; vote events 2,882; person votes 0; sponsorships 45,839; 529 people with memberships.

## Not authorized
Any other state; `all`; a second Illinois run or any retry; a session argument; any LegiScan call outside this run (no manual fetch); the people load or refresh; a manifest rollout or pull; a recompute; LegBot; `replica_routing`, `legbot_replica` or `status: live`; session rows; any image build or registration (the PM's); a ddp-sync restart; a timing entry; a deregister; printing or writing any secret value.

## Rollback
Nothing is changed by hand. A failed collection loads nothing (as on 12-11). If the load goes wrong, the restore point from G2 is the reference and using it is Ramon's decision. Names loaded by LegiScan cannot be removed by a settings change; whether a later run replaces them is the open core question this run answers.

## The go wording (the PM brings it to Ramon; I do not write a go)
"Run ONE Illinois scrape as in the note; stop at the first error."
The go note must quote his words naming Illinois and give: the image (new, or v179), the `scrapers=`, `core=` and open-states commits, the task-definition revisions, and the window.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
