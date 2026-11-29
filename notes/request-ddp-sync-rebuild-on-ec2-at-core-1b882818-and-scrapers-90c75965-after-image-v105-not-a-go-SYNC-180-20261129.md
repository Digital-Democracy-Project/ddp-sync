# REQUEST (NOT A GO): rebuild ddp-sync on EC2 with core `1b882818868b2bf0c883a0a9ac2430c70c1306c3` and scrapers `90c75965e2e044b9e63fea41cf1c04c9e7036537` (image v105's commits), at the SAME ddp-sync commit as live. 2026-11-29 (Mac side, Onboard New States; SYNC-180, SYNC-188, OPEN-974)

This is a request, not a go and I quote none. It follows RUNBOOK.md (ddp-open-states) "Scrapers image release" (SYNC-180 and SYNC-188) and your own result `1772a07` (ddp-sync `57f1dd3f` live, 3 jobs resumed, remaining sessions kept). Companion notes on ddp-open-states `notes/ops-handoff`: the Part 2 facts for v105 and the api-v3 rebuild.

## What I need from you
**Nothing now.** Under a go from Ramon in your session naming this note and both commits: Parts 0 to 3. **Part 0 (read-only) you can read now.**

## Why
Cloud loads of a state that is not on the Fargate loader (`scrape.load_on_fargate` is true only for the ten stage-1 states: ut, nm, wy, ri, id, ne, nc, la, mo, ms) import into RDS **inside ddp-sync's own container, with ddp-sync's own copy of core, not the image's** (SYNC-180; on 2026-11-18 that copy lagged the image and newer rules did not apply). ddp-sync's core is `a52c9303` and its scrapers `c9b345c7`; v105 carries core `1b882818` (voter-name fall-backs, #208; Kansas, South Dakota, Ohio, South Carolina and Alaska readers and state rules; Washington's labels, #204) and scrapers `90c75965`. **Before the first Kansas, South Dakota, Ohio or South Carolina load, ddp-sync must run `1b882818`**: the load is where voter names are matched to people (without #208 the compound and middle-name voters stay unmatched), and a ddp-sync on `a52c9303` would also keep applying Washington's old labels to loads of Washington. **It does not affect a scrape or an archive**, which run in the image (`ddp-scrapers` and `ddp-scrapers-db` families, now v105).
**Which scrapers commit:** `DDP_SCRAPERS_SHA` must be the same commit as the live image's: **`90c75965e2e044b9e63fea41cf1c04c9e7036537`**. Proved on the Mac (read-only): I extracted `/opt/openstates-scrapers` from the v105 image and compared it with `git archive 90c75965`: 1,733 files on each side, no differing file, none only in the commit (RUNBOOK method; the build's own `check-scraper-imports.sh` then stops if this scrapers commit needs a newer core than `DDP_CORE_SHA`).
**Which ddp-sync commit:** the one live now. Your `1772a07` says `57f1dd3f`. ddp-sync `main` has since moved to `c9a59006` (`#331`, SYNC-206 pinned artifact writes, merged 11-29 14:32 local); **I do not ask for it**: keep the live commit, and only the two build arguments change (no pull, no other code change). If you want `c9a59006` too, that is a separate decision for Ramon, not part of this request.

## Part 0 (read-only, now)
0a. The ddp-sync checkout commit and the running image id for `ddp-sync:prod`. 0b. `ddp-sync status`: jobs, locks, in-flight records (state, session, kind, whether `remaining_sessions` is present), "Safe to restart"; **Florida's 10-session re-import is in flight** (you reported the 4th session with 6 queued at `bfa29aa`): say where it is. 0c. `check-core-pin-drift.py --image-core 1b882818868b2bf0c883a0a9ac2430c70c1306c3 --container <api-v3 container> --sync-container ddp-sync-ddp-sync-1` BEFORE: expect drift (api-v3 and ddp-sync on `a52c9303`). 0d. The `/schedule` job count (35 expected).

## Part 1. Gates
No cloud load, archive or db-family task being STARTED right now; no people or refresh process; no ddp-sync job in the last 10 to 12 minutes; not within the minutes before a state's scheduled start (`sync_schedule.yaml` `timing`: WA 02:30, USA 03:00, PA 04:00 nightly; weekly Sunday 02:00; named weekly slots), because a trigger in the recreate gap can be refused. **A restart resumes each in-flight scrape and load under SYNC-207/208/210 (as at 02:42 and 20:20 UTC today), so Florida's queued sessions continue; a restart during the tail of a load is the small gap SYNC-208 documents.** Record "now" (UTC) as the restore point; name the time you pick.

## Part 2. The rebuild (a production change, only under a go naming this note)
In `/opt/ddp-sync` (no pull): save the ddp-sync log; `docker tag ddp-sync:prod ddp-sync:pre-<its current sha>`; `DDP_CORE_SHA=1b882818868b2bf0c883a0a9ac2430c70c1306c3 DDP_SCRAPERS_SHA=90c75965e2e044b9e63fea41cf1c04c9e7036537 docker-compose -f infrastructure/docker-compose.prod.yml build ddp-sync` (a build without either fails; a wrong pair fails the build, not the loads); recreate `ddp-sync` only.

## Part 3. Checks after (paste every line)
1. The start-up lines: the resume line for each job in flight, `pipeline_locks_cleared_at_startup`, `ddp-sync status` with each resumed job owning its state's lock. 2. `check-core-pin-drift.py ... --sync-container ddp-sync-ddp-sync-1`: ddp-sync's core `1b882818` and scrapers `90c75965` printed (it exits 0 only after api-v3 is rebuilt too, see its note). 3. ddp-sync healthy, `/schedule` 35 jobs, 0 errors in the first minutes. 4. When Florida's next resumed session finishes: its archive line and `archived=True` follow without a hand-run archive.

## Rollback
Retag `ddp-sync:pre-<sha>` as `ddp-sync:prod` and recreate `ddp-sync` only; list what is in flight first. It undoes no data and no manifest.

## What must happen before the first load of each new state
**Kansas, South Dakota, Ohio, South Carolina:** (1) this rebuild live and checked; (2) the manifest entry rolled out and people loaded (each under its own go; see `e36002e` on ddp-open-states); (3) the first scrape. **Alaska (paused) and West Virginia (on hold):** nothing. The api-v3 rebuild is needed before those states are checked through api-v3, not before their load.

## Not authorized
Any other state; any scrape, re-import or archive trigger beyond your standing practice (name it); any `--commit` recompute, refresh or relabel; the manifest rollout; any image registration; the broker release; setting `WIKIPEDIA_DESCRIPTIONS_ENABLED` or `WIKIPEDIA_CONTACT`; `replica_routing`, `legbot_replica`; a restart beyond `ddp-sync`; touching api-v3 (its own note).

## Mac host (Ramon's separate step, not yours)
The Mac's ddp-sync checkout is behind `origin/main` (9 commits when I last read it) and is not part of this request.

## What I did not verify
The live ddp-sync commit and image id (from `1772a07`, not the host); the in-flight records; Florida's exact position; that `c9a59006` is not wanted; the `/schedule` count.

Tickets: SYNC-180, SYNC-188, SYNC-210, SYNC-208, SYNC-207; OPEN-974, OPEN-579.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
