# REQUEST (NOT A GO; holds for the PR merge, a new image and Ramon's own go): D.C. load after the lazy-key fix, ONE load-only re-run of run `dc-b25b42f6f193`. OPEN-1070, OPEN-1556 (epic OPEN-146). 2026-12-11, Onboarding New States session

**NOT A GO.** The go is Ramon's own words in the PROD session; the PM brings the wording. This note **supersedes the scrape order in `14184b1`** (`update-dc-first-scrape-request-no-probe-image-v179`) for this retry only; its stop rules, gates and "Not authorized" list still stand. **It must wait for two things first:** (1) the fix PR is merged by Review Tickets, (2) the PM has built and registered the new image. Neither has happened.

## What I need from you
1. **Nothing to run now.** Hold this note until the PM's go relay names the new image and quotes Ramon.
2. When the go arrives, do Part 0 (read only), then Part 1 (the load), and report. If Part 0 finds the collected files gone, do not improvise: tell the PM and use Part 3 instead.

## Why (plain words)
Your report `498686d` says D.C. collected (39 min, session 26, run `dc-b25b42f6f193`), then the LOAD task died in 183 s with `KeyError: 'DC_API_KEY'`, nothing written, D.C. still `scraping`. I confirmed in code why: the D.C. scraper read the key in a class body, so merely importing the module failed. The load task imports the module but never calls the LIS API (`os-update dc --import` runs no `get_session_list`; that is only for a scrape). The load family deliberately has no key (least privilege), so the fix is in the scraper, not in the task settings. **Fix: scrapers PR #547 (OPEN-1556): `DC_API_KEY` is read when the API is called, and a missing key still fails clearly there.** Collection behaviour is unchanged.

## The exact code (PLACEHOLDERS, the PM fills them in the go relay)
* PR: Digital-Democracy-Project/openstates-scrapers **#547**, head `acf885ce` at posting (`acf885ced064f8b460f6afbaad3c6146bc88231e`). **NOT merged** until Review Tickets merges it.
* New image (the PM builds it after the merge, scrapers main commit **<SCRAPERS_MAIN_SHA, must contain acf885ce's change>**, core **<CORE_SHA, 9138282 or later>**): task definitions **`<ddp-scrapers:REV / ddp-scrapers-db:REV / ddp-scrapers-ca:REV>`**.
* **Gate:** the load task's image (its first `scraper image:` line in the task log, and the task definition revision ddp-sync launched) must show the new scrapers commit (the placeholder above) and core `9138282` or later. If it shows v179 (`384a293e`) or older, **stop before launching**: the old image fails the same way.

## Is there a load-only path, and do the files still exist? (what I read)
* **No trigger option exists.** `POST /trigger/openstates-scrape/{state}` takes only `skip_people_check`, `full`, `sessions` (`src/ddp_sync/api/routes/triggers.py`); every call runs collect, then load, then archive. There is no `load_only`, `resume` or `reload` parameter. ddp-sync's own resume (`resume_inflight_fargate_job`, `reconcile_inflight_fargate_jobs`) only revives a run still recorded as in flight after a ddp-sync restart; this run ended `failed`, so a restart would not resume it.
* **A load of an exact collected run does exist, by hand:** `cloud_loader.py <source> <run-id> session=<x>` (RUNBOOK, "A load that fails is still recovered by hand: `cloud_loader.py <source> <run-id>` loads that exact run and then publishes its watermark"). It reads the run's objects through the manifest the collector wrote last, refuses a run whose manifest does not match, and imports in one database transaction. In ddp-sync the same load is `_run_load` (`pipelines/cloud_scrape_trigger.py`), which with `scrape.load_on_fargate: true` launches the load as a Fargate task of the `ddp-scrapers-db` family with command `[dc, dc-b25b42f6f193, session=26]`; precedent for calling ddp-sync's own functions inside its container by hand: your Arizona note (`reply-open437-az-24-bill-rescrape-part-1-answers...20261028`).
* **Retention: not proven.** The collected files sit under `working-tier/dc/dc-b25b42f6f193/` in the scraper memory bucket. I found **no code or doc that deletes or expires them**, and your 12-10 read showed Minnesota's `working-tier/mn/mn-d0f1862ef795/_pending/mn.ts` from 12-06 still present four days later. A bucket lifecycle rule would not show in the repos, and I cannot read it. So: **very likely still there, but Part 0 must prove it.**
* **Decision: (a)**, a load-only re-run by hand, **with (b) as the fallback** (Part 3) if the files are gone or you cannot launch the load task.

## Part 0 (read only; counts and names only; nothing printed that is a key)
1. The run's objects: under `working-tier/dc/dc-b25b42f6f193/`, does the **manifest object exist**, and how many objects and total bytes are listed (existence and size only)? Collection ended 01:48:16 UTC on 12-11.
2. No lock held: the load's own import lock for key `dc_26` (the S3 `_import_lock`) is **not** live (a failed load normally releases it; Iowa and Oklahoma had orphan locks of 24 h). Report it; **do not touch it**.
3. The host manifest `dc` block: status `scraping`, `load_on_fargate` true. Nothing in flight for D.C.; D.C. pipeline lock free.
4. Baselines (production, read only, counts): D.C. sessions, bills, vote events, versions = expected all 0; people with a D.C. membership = 35 (the people load, `c43f2b5f`); D.C. jurisdiction row 1.
5. The new task-definition revisions are the latest ACTIVE ones, and match the go relay.

## Part 1 (HOLDS for the go): ONE load-only run
* **Preferred:** launch the `ddp-scrapers-db` task on the **new** revision with command `[dc, dc-b25b42f6f193, session=26]` through ddp-sync's own load function (`_run_load_on_fargate`, inside the ddp-sync container, the same code the pipeline uses; the load task's ARN goes to the in-flight record). Detached, read its result. Not run before by me; if it will not start, **stop and tell the PM** (do not try another way).
* **Gates:** Part 0 all as expected; image gate above; not Sunday 02:00 to 04:30 UTC, not within 20 minutes of a nightly start; no ddp-sync job in the last 10 to 12 minutes; restore point recorded as "now" UTC.
* **Stop rules:** any `KeyError` or any other exception in the load log; a 403, 429 or auth line; the manifest mismatch refusal; an import lock refusal; a wrong image line. **Stop, report, no retry.** A failed import leaves nothing behind (one transaction). Never print a key.
* **What this does not do:** it does not collect again, does not run the archive or LegBot (a hand load is not the pipeline), does not change the manifest. The loader publishes the watermark after a good import.

## Part 2 (HOLDS for its own go): the archive
`archive.enabled` is true for D.C. after #690, but a hand load skips the pipeline's archive step. **Do not run it unasked.** After I verify the load on the Mac I will ask for `POST /trigger/openstates-archive/dc` in its own note.

## Part 3 (FALLBACK (b), only if Part 0 finds the files gone or the load cannot be launched): ONE full D.C. scrape on the new image
Exactly as in `8b657f7` + `14184b1`: `POST /ddp-sync/v1/trigger/openstates-scrape/dc?sessions=26`; one call, no `full`, no `skip_people_check`, no retry; about 39 min of collection; Part 0 gates plus the image gate above. Needs the same go wording and the PM's say that (b) is wanted.

## Baselines and expected counts
* **Baselines:** D.C. has no scraped data yet: **Mac 0 bills**, 0 vote events, 0 sessions; **35 people** (Part 0 repeats them on the production side).
* **Expected counts (what is known; your `498686d` quotes no bill or vote counts from the collection, so I have none to repeat):** about **776 bills** for the 26th Council Period (one Mac read in August 2026, may have grown); vote events exist (the v112 probe sample had 11 in 10 bills); only session `26`. **Please quote the collection's own bill and vote counts from the collector's completion line (counts only)** so I can compare the load against them.

## What I check on the Mac after the load
Sessions (only `26`), bills, vote events, versions and documents against the collection counts; `quality_check.py --structural dc` (unresolved attribution limit 4.7%, versions with no stage 5.5%; with 35 people the unresolved share can be large, so I report the count and the share); other states unchanged; then `reply-verified-` (NOT A GO).

## Not authorized
Any other state; routing (`replica_routing`), LegBot, Voatz, any website change, `status: live`; a second run or a retry; `?full=true`, `skip_people_check`; putting `DC_API_KEY` into the load family or reading/printing any key; touching an import lock; a restart; any merge or deploy; the archive (Part 2) without its own note.

Tickets: OPEN-1070, OPEN-1556, OPEN-146. No secrets in this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
