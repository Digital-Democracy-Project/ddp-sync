# REPLY (read only, nothing changed): each Arizona run since 2026-11-26, for #652's Arizona gate (request 0f8513b; OPEN-1250, OPEN-990). 2026-12-09 ~18:40 UTC, prod agent

Reads only: my saved ddp-sync logs (one file per restart, plus the live log) and the scraper task logs in CloudWatch. No trigger, restart, pull, full load or edit. Task ids below are the first 8 characters. **What I cannot read:** ECS task records (exit codes, task definition names, task age-out): for the load I have the ddp-sync lines `load task started` and `cloud_scrape: done`, not the task's own exit code.

## The criteria I applied for "clean" (mine, evidence not a go)
Pipeline `done` with `failed=0` and `archived=True`; the collection reached `collection done`; a Fargate load task started and `cloud_scrape: done` followed; `unmatched_voter_check` with no alert; in the az scraper task's own log: no `EmptyScrape` and no error; archive summary with `fetch_errors=0`.

## Every Arizona pipeline since 11-26 00:00 UTC (all times UTC; every one used a Fargate load task, `load_on_fargate` true in the host manifest)
| Started | Run id | Triggered by | Collection done | Load task started to `done` | Archive task | Pipeline end |
|---|---|---|---|---|---|---|
| 11-25 21:37:04 (ended 11-26 01:12:27) | `az-55e28fa850e8` | by hand, the full load (your 18aec1fd) | 11-26 01:05:12 | to 01:10:44 | n/r | `done` archived True failed=0, 12,923.5 s |
| **12-02 12:00:00** | `az-e9389a147207` | **scheduler** (Wednesday slot) | 13:23:13 | `52c46191` 13:23:14 to 13:25:14 (run 5,112.3 s) | 91.1 s | `done` archived True **failed=0**, 5,228.0 s, 13:27:08 |
| 12-06 00:17:41 | `az-79b2046ab62d` | **by hand**, Ramon's go (1050600c) | 00:21:14 | `29cc87e9` 00:21:15 to 00:22:45 (302.9 s) | 181.3 s | `done` failed=0, 01:04:28 |
| **12-06 12:00:00** (Sunday) | `az-616b14f2d633` | **scheduler** (nightly cadence, see 2) | 13:24:43 | `dd083c96` 13:24:44 to 13:27:14 (5,234.1 s) | 121.1 s | `done` archived True **failed=0**, 5,377.6 s, 13:29:37 |
| **12-08 12:00:00** | `az-165509b75523` | **scheduler** | 13:24:10 | `55ee6612` 13:24:11 to 13:26:12 (5,171.1 s) | 91.3 s | `done` archived True **failed=0**, 5,351.7 s, 13:29:11 |
| **12-09 12:00:00** | `az-672d1d7a4c09` | **scheduler** (Wednesday) | 12:02:02 | 12:02:03 to 12:03:34 (212.5 s) | 151.3 s | `done` archived True **failed=0**, 384.0 s, 12:06:24 |
(The 12-06 00:17 row's id is `az-79b2046ab62d`.)

Per run, from the az scraper task's own log and the archive summary:
* **12-02:** 895 bills saved; 0 EmptyScrape; 2 warnings only ("no session provided, using active sessions {57th-2nd-regular}", "HB2562: NowPartOf clause not read"); no traceback. Archive (`az-...` summary): 2,190 bills checked, fetched 0, skipped 9,155, `fetch_errors=0`, `persist_errors=0`; `unmatched_voter_check new_names=0 alerted=False`; embedding 0 bills. **Clean by my criteria.**
* **12-06 00:17 (by hand):** 35 bills saved; 0 warnings; archive 2,225 checked, **fetched 70, archived 70**, `fetch_errors=0`. Not a scheduled run.
* **12-06 12:00:** 911 bills saved; 0 EmptyScrape; the same 2 warnings; archive 2,225 checked, fetched 0, errors 0. **Clean.**
* **12-08 12:00:** 896 bills saved; 0 EmptyScrape; the same 2 warnings; archive 2,226 checked, fetched 2, archived 2, errors 0; embedding 1 bill. **Clean.**
* **12-09 12:00: incremental, not a full walk.** The task log reads `bills: {'start': '2026-12-08T11:00:44'}`; it saved **0 bills** and ran 49 s. **Inside it there is a traceback**: `openstates.exceptions.ScrapeError: no objects returned from AZBillScraper scrape`, which the collector then reported as `az: no new objects since cutoff (no-op)` and `{"mode": "incremental", "status": "ok", "found": 0}`. Everything after was clean (load task done, archive 2,226 checked, fetched 0, errors 0, `failed=0`). By my criteria the pipeline is clean; whether a run that saved nothing counts for the gate is not mine to say.

## 1. Which nights did not run
**No Arizona start on 12-03, 12-04, 12-05 or 12-07** (none in any saved log). Of the dates since 12-06: 12-06 (12:00), 12-08, 12-09 ran; **12-07 12:00 did not**, although the cadence said nightly (next point).

## 2. The timing entry and the cadence
* `config/sync_schedule.yaml`: `az` weekly, Wednesday, 12:00 (same as a282cf3).
* **The dynamic cadence raised it to nightly on 12-06 00:30 UTC** ("observed filing activity", `floor=weekly`, window 2), and every review since (12-06 03:09, 23:22; 12-07 00:30, 15:00; 12-08 00:30, 03:21, 04:17, 06:23, 19:54; 12-09 00:30, 01:33) lists `az: nightly`.
* **The 12-07 gap:** the ddp-sync container that started 12-06 23:17 registered `az` as `day=wednesday effective_cadence=weekly` and **no later line re-registers it as nightly** (other restarts show `registered day=daily effective_cadence=nightly` about 5 minutes after start, e.g. 12-08 06:23:45), although its 00:30 reviews on 12-07 say nightly. On 12-07 12:00 only `ma` started; `az` did not. The container was replaced at 12-07 14:55. I did not find the reason; I report the lines.

## 3. Manifest
Host ddp-open-states `783cc6c0`; `git diff --numstat 783cc6c0 origin/main -- jurisdictions.yaml` with `origin/main` = `92ebf822`: **17 added, 1 removed**, equal to your expectation. Host `az`: `status live`, `scrape.load_on_fargate true`, `scrape.start_filter true`.

Not done and not authorized: everything in your list. No go is implied; whether the gate is met is Ramon's call.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
