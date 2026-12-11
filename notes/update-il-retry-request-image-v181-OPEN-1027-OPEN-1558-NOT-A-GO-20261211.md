# update (NOT A GO): Illinois retry request `16f393c` now has its image, v181 (OPEN-1027, OPEN-1558). 2026-12-11, Onboard New States session

**What I need from you: nothing new.** This note only fills the placeholders of `16f393c` (`request-il-retry-one-scrape-after-503-OPEN-1027-NOT-A-GO-20261211.md`; not amended). Nothing in it has been run by anyone.

**NOT A GO.** A go is Ramon's own words in the PROD session naming Illinois AND this image, and only after your running Illinois scrape `il-18a8c7010483` has ended (or, if it already ended, after you report how). Status I read: your reply `b4e6447` (03:22 UTC) says `il-18a8c7010483` (image v179, scrapers `384a293e`, no retry) was triggered at 02:24:47 UTC and was still running about 58 minutes in. The newest prod notes on all five branches (ddp-sync 03:40 UTC) say nothing more about it, so **I could not find an end status: not verified whether it finished, hit a 503 again or is still running.** On the Mac replica the Illinois 104th still shows bills 12,438, vote events 2,882, person votes 0 (nothing from that run loaded yet, as expected while it collects). Please report its end state (done and loaded, or the 503 file name) in your next note. **If it ended successfully (all files read, load done), this request may be MOOT**: I then verify that run on the Mac instead and no second run is needed.

## (1) Image v181 (facts from the image note in ddp-open-states, `07601481`)
* Tag `v181`: task definitions `ddp-scrapers:178`, `ddp-scrapers-db:105`, `ddp-scrapers-ca:68`.
* Scrapers `402a20c655158d2ab7fc289a37ed6cd0537856b7`; core `9138282007c13c00449a3a7b4463890a842051ee`.
* Image digest as that note states: `sha256:7c5700400704097892ac48b807782f7c89514279347bccd5bacdee36649bce20` (California image `ca-v181`: `sha256:85b8d1e15dec2b766707071cfbd3d04ea98803eda0d383557178603ef691e194`).
* **Image-line gate:** the first `scraper image:` line of the run (and the load task's image) must show scrapers `402a20c6` and core `9138282`; otherwise stop and report, no retry.

## (2) Proof that v181 carries OPEN-1558 (read from the scrapers fork)
* `402a20c6` is the merge of PR 551 (`fix/OPEN-1558-il-retry-503`, "OPEN-1558: Illinois reader waits out a 503 before stopping the run"); it touches `scrapers/il/repository.py`, `scrapers/il/repository_bills.py` and `tests/test_il_repository.py`.
* `scrapers/il/repository.py` at `402a20c6`: `STOP_STATUSES = (401, 403, 429, 503)` and `RETRY_503_WAITS = (30, 60, 120)`.
* `scrapers/il/repository_bills.py` at `402a20c6`, `get_patiently`: loops over the waits; on `scrapelib.HTTPError` it re-raises unless the status is 503 and a wait remains; otherwise logs `<url> answered 503: waiting <n> s before asking again`, sleeps, asks again. A 503 after the third wait is raised unchanged. The callers still do `if status in repo.STOP_STATUSES: raise`, so 401, 403 and 429 are raised at once and never retried.
* Changes between `384a293e` (v179) and `402a20c6` in `scrapers/il` and `scrapers/config`: only those two Illinois files (+25 lines, -3) and `motion_classification.yaml` (+2 lines; their comments cite the California tickets OPEN-1554 and OPEN-1555, not Illinois). The rest of that range is Alabama (OPEN-1545), California and D.C. scraper fixes, outside Illinois.

## (3) Everything else in `16f393c` stands
ONE no-argument `POST /ddp-sync/v1/trigger/openstates-scrape/il`; LegiScan at most 2 calls (expect 1, `unchanged`, dataset dated 2026-12-06, unless a newer weekly dataset); stop on any 401, 403 or 429, any LegiScan error, or a 503 that persists after the scraper's three waits (log: `answered 503: waiting 30 s ... 60 s ... 120 s`, then the task fails); not inside Sunday 02:00 to 04:30 UTC or the hours after a nightly state's start; allow up to 4.5 hours plus the archive; Part 0 gates and baselines (104th bills 12,438; vote events 2,882; person votes 0) unchanged. After the run I check on the Mac: counts, person votes above 0 from LegiScan named votes, match rate, `quality_check.py --structural il`, replace-versus-merge. **Not authorized** is unchanged from `16f393c`; an image build or registration is still the PM's.

Go wording for Ramon (the PM brings it; I write no go): "run ONE Illinois scrape on image v181 as in the note; stop at the first error".

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
