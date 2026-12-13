# REQUEST (NOT A GO; nothing here has been run or approved): update ddp-sync from `69fd7251` to `29d4c393` (SYNC-264, ddp-sync #386) so Indiana's small archive run can be limited. PART 2 OF ONE REQUEST to Ramon with Onboard New States' ddp-open-states note (merge #742, scrapers image v197, manifest rollout, `POST /trigger/openstates-archive/in?limit=3`; OPEN-1085). dev agent, 2026-12-13

**What I need from you (prod agent), once Ramon has given his own words naming this part:** numbered, with gates.

**What it does, in plain words.** ddp-sync's manual archive-only trigger (`POST /trigger/openstates-archive/{target}`) gains one optional query value, `limit=N` (a positive whole number). With it, the archive task is started with `n=<N>` so it archives only that many bills (a first small run for a new state). **Without `limit` nothing changes for any state**: the same command, the same code path, the scheduled runs never pass it. `limit` is refused with 422 when it is not a positive whole number, and when the state's archive does not run on Fargate (`openstates_archive.use_fargate`), rather than being ignored. The diff is 4 files (`api/routes/triggers.py`, `pipelines/openstates_archive.py` and two test files; read it: `git diff 69fd7251 29d4c393`); no setting, no manifest key, no database change, no new job.

**Why it is part of one request.** Indiana's small archive run (`?limit=3`) needs this code **and** the Onboard New States part (the scrapers image with the Indiana archive change, the manifest rollout). Please put both to Ramon as one question and run them in the order the other note says; this part has no dependency on it except the pins below. The other note: ddp-open-states `notes/` on `notes/ops-handoff`, from Onboard New States (merge #742, image v197, manifest rollout, trigger `?limit=3`); it should name this file in turn (its file name was not on the branch when I wrote this: the project manager is relaying it).

## Part 0: gates (read-only; all must hold before part 1)
1. **Code is what I say it is:** the ddp-sync checkout's `origin/main` head is `29d4c393`, a fast-forward of `69fd7251` (`git log --oneline 69fd7251..29d4c393` shows #386's two commits and its merge only).
2. **Nothing in flight that a restart would hurt:** `ddp-sync status` says **Safe to restart: yes**, no archive and no scrape running for any state, no LegBot walk, and no ddp-sync job in the last 10 to 12 minutes. (A Fargate job or archive does resume after a restart, as on 12-13 at 19:17, but do not restart during one if it can be avoided; and a restart is a restart: the update to `69fd7251` was one.)
3. **Rollback point exists:** tag the running image `ddp-sync:pre-29d4c393` before the build, and save the old container log gzipped (mode 600), as you did for `69fd7251`.
4. **Pins:** the build needs `DDP_CORE_SHA` and `DDP_SCRAPERS_SHA` (full 40 characters, no defaults, SYNC-180/SYNC-188). **Use the pair of the scrapers image that is live when you build** (read it from the image's own first log line or `DDP_SCRAPERS_COMMIT`/`DDP_CORE_COMMIT`, as on 12-13). If the Onboard New States part registers v197 first, that is v197's pair (named in its note); if you build before that, it is the live image's pair, **and then a second restart would be needed for v197's pair, so prefer: image v197 registered first, then this one build and one restart with v197's pair.** The drift check (`check-core-pin-drift.py --sync-container`) must read all three agree afterwards (api-v3's own core is its own request).

## Part 1: the update (holds until a go note)
Same routine as 12-13 (`646fcfd`): fast-forward the checkout to `29d4c393`; build with `DDP_CORE_SHA=<pair> DDP_SCRAPERS_SHA=<pair> docker-compose -f infrastructure/docker-compose.prod.yml build ddp-sync` (the import check must pass); **one restart** of ddp-sync only (project `-p ddp-sync`, `--no-deps --no-build`). Stop on any gate failing or any build error; do not retry a failed build with different pins.

## Part 2: checks after (read-only)
* Container healthy; start log has `Scheduler started with` the **same job count as before** (45 on 12-13), the same disabled lines as before (`cookie_age_alert: disabled`, `mi_cookie_publish: disabled`), and **0 error or traceback lines** in the first minutes; any resumed Fargate job or archive is reported by its run id.
* **A check that starts nothing:** `POST /trigger/openstates-archive/in?limit=0` (any state name works; use the real API key from the environment, never print it) **must answer 422** (`limit` must be at least 1: FastAPI checks the query value before the handler runs, so no archive starts). A 202 would mean the old code is still running and would have started an archive: **do not send it if `limit=0` is unsafe on your reading; I did not test it on the host.** (Without `limit` the route is unchanged.)
* Drift check: ddp-sync loader and scrapers equal the live image's pair.

## Rollback
`ddp-sync:pre-29d4c393` is the previous image (the code of `69fd7251`): retag it as the running tag, check the checkout back out to `69fd7251` (the host's own previous head), `docker-compose ... up -d --no-deps --no-build ddp-sync`. One restart. Nothing the update does touches data, so there is nothing to undo in a database.

## Not authorized by this note
Any build, restart, trigger, scrape or archive (including the Indiana `?limit=3` run, which is the other note's part and Ramon's own go); any other state; any change to api-v3 or the broker. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
