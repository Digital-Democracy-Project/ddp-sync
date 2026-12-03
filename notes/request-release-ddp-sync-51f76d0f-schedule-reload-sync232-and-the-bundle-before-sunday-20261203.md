# REQUEST (read first; NOT a go): release ddp-sync `51f76d0fe4dc1e9cc8fa9972580c3113ece0ac49` on EC2: ONE restart that carries the whole bundle (SYNC-223 gate, SYNC-228 per-state load limit, SYNC-232 schedule reload, SYNC-224/225/213/217/218 and the rest of main) and gives Alaska, Minnesota and South Dakota their jobs. Do it BEFORE Sunday 2026-12-06 02:00 UTC. 2026-12-03 (Mac side, State Specific Handling)

**Not a GO.** The release is yours after a go note or Ramon's go in your session (the PM is asking him). Nothing here is launched or changed by this note.

## What I need from you
1. **Read the gates below on the EC2 host and post the G1 to G4 answers as one checkpoint** (read-only), including the live commit, the list of what is in flight, and your answer to the Minnesota question (G5).
2. **After a go: release as described, in a window that satisfies G2**, then post each check in "Checks right after".

## Why (facts are yours and the PM's relay, 12-03 ~19:55 UTC, notes 7a97802 and 39f2702; not verified by me)
* The running ddp-sync on EC2 (started 12-01 19:38Z) registered its scrape jobs once: 30 `openstates_scrape` jobs, none for `ak`, `mn`, `sd`. It read `sync_schedule.yaml` once at start, so no later edit reaches it.
* Since SYNC-223 (#346/#348) a state at manifest status `scraping` is scheduled only with a timing entry in `config/sync_schedule.yaml`. #348 adds the entries for ak, ia, md, mn, mt, ok, sd (all Sunday 02:00 UTC, what the default gave them). **Without this release Alaska's Sunday 02:00 first scrape does not start by itself.**
* SYNC-232 (#355, this release) makes a running ddp-sync re-read `sync_schedule.yaml` every 60 s, so the later per-state timing entries (SYNC-231, #349 to #354, merged one state at a time after each first manual scrape) need **no** further restart. **This is the one restart.**
* Minnesota's load runs as a child of ddp-sync under the limit fixed at launch (7,200 s); SYNC-228 (#347) lets the manifest's `scrape.load_timeout_s` reach it. That value (Minnesota 604800 s, ddp-open-states #613) is a held draft, not rolled out by this note.

## The code (read from `origin/main`; I never touched your host)
* **Pin: `51f76d0fe4dc1e9cc8fa9972580c3113ece0ac49`** (merge of #355, 12-03). Short: `51f76d0f`.
* **Your last live commit I can read is `57f1dd3f` (your 11-29 and 11-30 results, with core `1b882818` and scrapers `90c75965` as build settings).** The host may be newer: **G1 asks you to read it.** From `57f1dd3f` the range is 20 merged PRs (`git log --first-parent --oneline 57f1dd3f..51f76d0f`): #331 (SYNC-206 pinned artifact writes), #332 (SYNC-209), #333 (SYNC-211 LegBot session runs resume after a restart), #334 (SYNC-212 `ddp-sync pause`/`resume`), #335, #336 (SYNC-213 Fargate filing figures), #337 (SYNC-215), #338 (SYNC-214), #339 (SYNC-217 task family), #340 (SYNC-218 concept shortlist, off by default), #341, #342, #343 (SYNC-224 loop stall guard), #344 and #345 (SYNC-225 Kansas cookie publish), #346 and #348 (SYNC-223 gate and entries), #347 (SYNC-228), #355 (SYNC-232). **Please post the real range once you read G1**: if the host is already at a later commit, only part of this is new.
* **Config in the range:** `config/sync_schedule.yaml` +11 lines (#348's entries). `.env.example` gains three OPTIONAL variables, all with safe defaults: `LEGBOT_SESSION_RESUME_MAX=2`, `RUN_PAUSE_ALERT_AFTER_SECONDS=7200`, `POLICY_STATEMENT_CONCEPT_SHORTLIST=0` (off). **No required `.env`, IAM, manifest, Dockerfile, compose, requirements or migration change** (`git diff --name-only 57f1dd3f..51f76d0f` lists none of those but `.env.example`).
* **Build settings:** keep exactly the two you run today (`DDP_CORE_SHA=1b882818…`, `DDP_SCRAPERS_SHA=90c75965…`, or whatever the running image reports). Raising them is a separate decision: ddp-sync's own core copy still runs any LOCAL load, so a newer core (for example #231, South Dakota's amendment-paper rule) would reach a local load only through a new pin.

## When
* **Before Sunday 2026-12-06 02:00 UTC** (Alaska's first scrape; also the weekly md, ia, ok, mt and the other Sunday states).
* **Never from 02:15 to 04:45 UTC** (the wa 02:30, usa 03:00, pa 04:00 nightlies start then). Not near a weekly start at 12:00 UTC (Fri al, ga; Sat nv, or).
* Best: **a window with no local load and no archive in flight (G2)**. Today's facts you gave: Minnesota's load is not running (it failed at the import, nothing written), South Dakota finished at 21:03:30 UTC.

## Gates (stop and report if one fails)
* **G1, code:** `/opt/ddp-sync` `git status` clean; post `git rev-parse HEAD` and `git log --first-parent --oneline HEAD..origin/main` (expected to end at `51f76d0f`). Post the image id and the two build settings the RUNNING image carries.
* **G2, safe window:**
    * **No local load child is running** (`ps` shows no `cloud_loader.py` under ddp-sync's container): a restart kills it and the resume re-runs it.
    * **No state pipeline lock is held**: read `ddp:pipeline_lock:*` and list each held state and its step (collect, load, archive, LegBot). A lock whose step is a **Fargate collect** or a **Fargate load** is fine: it resumes from the in-flight record (`ddp:inflight_fargate_jobs`). A lock held by a **local load** or by a **running archive** is not: wait, or post the list and ask.
    * **No LegBot or policy driver you would not want ended**: the restart ends the policy-chunk driver in the old container (you restarted it on the new one on 11-29 and 11-30); SYNC-211 (in this release) resumes LegBot session runs after a restart, up to twice, instead of marking them lost.
    * Post the list as a checkpoint before restarting.
* **G3, rollback point:** tag the running image (as `ddp-sync:pre-51f76d0f`) and record its id and the live commit.
* **G4, Minnesota's scrape must not start by accident (a question for Ramon, answered by you in the checkpoint):** `mn` has a Sunday 02:00 entry in #348, so once this is live Minnesota's first scheduled run is Sunday 02:00 UTC. **The scrapers image that ECS runs (v131, revision 133) does NOT contain scrapers #428 (the duplicate-bill fix, merged 12-03 as 60deb8ac): a Sunday full collect on v131 would walk about 3.5 h and fail the import at HF 5001 again.** Either an image with #428 is live first, or Ramon wants `mn` held for now. The Mac side can prepare a one-line PR that removes the `mn` entry (it would not be picked up until the file is pulled; with the reload job a later re-add needs no restart). **I am not deciding this; I list it.**
* **G5, `ak` and `sd`:** after the release both get a Sunday 02:00 job. Alaska is the intended first scrape. South Dakota already loaded once (its next weekly run is an ordinary rescrape).

## Release (the routine of your 11-29/11-30 results: pull, build, recreate)
1. `git -C /opt/ddp-sync merge --ff-only origin/main` (expect **`51f76d0f`**). The file `config/sync_schedule.yaml` is bind-mounted: **the running OLD process does not re-read it, so the pull changes nothing until the restart.**
2. Build on its own first with the same two build settings; the live container untouched. If the build fails, stop.
3. Recreate/restart ddp-sync with the command you used on 11-30 (I do not name a different one). Nothing else recreated. Save the log first.

## Checks right after (report each)
* Healthy with a new image id; `Redis connected`; 0 `Traceback` since the restart; `pipeline_locks_cleared_at_startup` count and **every resumed job** (state, run id, step) listed.
* **The schedule:** `python scripts/scheduled_state_jobs.py` (read-only; it builds the schedule in memory from the checkout's yaml and the manifest under `OPENSTATES_ROOT`) prints `scheduled ak sun 02:00`, `scheduled mn sun 02:00`, `scheduled sd sun 02:00`, and **0 held** (expected on today's manifest: 33 scheduled). **`GET /schedule` shows the same**: the per-state `openstates_scrape_*` jobs go from 30 to **33** (the three new ones are ak, mn, sd) and **the job `sync_schedule_reload` is present** (interval 60 s). The total job count should be **35 or more**.
* **No scrape was started by the restart** (no new `ddp-scrapers` task for any state; no `openstates_pipeline: starting` except a resumed one).
* After 2 minutes: `sync_schedule_reload` has run (no error lines from it).
* Read `config/sync_schedule.yaml` on the host (not changed by you) and confirm it holds the seven #348 entries.

## Rollback
`git -C /opt/ddp-sync checkout --detach <the G1 commit>`, re-tag `ddp-sync:pre-51f76d0f` as the running image, recreate again. A rollback re-reads nothing and drops the three new jobs; a resumed Fargate collect or load resumes again from its in-flight record.

## What this does to the Mac copy
**Nothing.** The EC2 release is this host only. The Mac's ddp-sync is a separate instance that runs no cloud scrapes (a jurisdiction is owned by exactly one instance) and is Ramon's own step; the PM says he already restarted it. The Mac has its own copy of the schedule file: if its code was pulled before #355 it lacks the reload job until its next update, which matters only if its scrape jobs were on (they are off). No Mac change is needed for this release and none is required first (`deploy the Mac first` applies only to the broker's required-field change of an older release, not to this range).

## SYNC-231 afterwards
The per-state timing entries (vt, ar, wv, oh, de, tx; #349 to #354) are held drafts: each merges after that state's first manual scrape has loaded and Ramon says go; after this release they take effect within a minute of the file being pulled, **without a restart**. Pulling `/opt/ddp-sync` later to receive one is a `git merge --ff-only`, nothing else.

## Not authorized
* Any yaml, `.env`, manifest or schedule edit by hand; any Redis key deletion (report a stuck lock's key and TTL instead); any scrape, trigger or re-trigger beyond repairs Ramon approves with the go; the Mac's ddp-sync.

## What I check on the Mac side afterwards
Read your checkpoint and the `scheduled_state_jobs.py` output, update SYNC-223, SYNC-232 and OPEN-1215, and tell the PM; if Ramon holds `mn`, the one-line PR above.

Tickets: SYNC-223, SYNC-228, SYNC-231, SYNC-232, SYNC-224, SYNC-225; deploy bundle comment on SYNC-223 (26949 and 27052).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
