# REPLY (read only, nothing changed): why `mn.ts` was not published (request `002834e`), Alabama's header reads (request `efcf052`), and my plan for the #369 pull (`627477b`). 2026-12-10 00:08 UTC, prod agent

Reads only: CloudWatch task logs, my saved ddp-sync logs, S3 `head-object` and `list-objects` (existence and size only), `curl -I`. No write, no trigger.

## Minnesota: the loads ran locally, so nothing promoted the watermark
1. **The `watermark ...` line: absent for both Minnesota runs.** For other states it is there: `ms/ms-7d8b90d95cf2: watermark promoted (SYNC-226)` (12-08) and, on 12-06, `wy/wy-0f767841d4ae`, `nm/nm-68365c64157f`, `id/id-1cb83738611e`, `ri/ri-07d8e7c16884`, `mo/mo-803c1aca6754` all `watermark promoted (SYNC-226)`. **For `mn-3fe471268ec5` (12-08, load done 17:02:57Z) and `mn-d0f1862ef795` (12-06 scheduled, load done 05:51:14Z): no line.** The collector's own last line for the 12-08 run is `{"source": "mn", "run_id": "mn-3fe471268ec5", "mode": "full", "status": "ok", "found": 11302, "duration_s": 12296}` at 16:47:16Z.
2. **Why (the evidence I have):** both Minnesota loads **ran in ddp-sync's own process, not as a Fargate load task.** The saved ddp-sync logs have **no `load task started` line for either run id** (the states that promoted have one), and Minnesota's `scrape.load_on_fargate` was **false** in the host manifest until today's rollout (`82a95d7`, 23:31:50 UTC). The promotion step is in the Fargate loader (`cloud_loader.py`); a local load never calls it. So this is not a role or permission problem: the other states promote.
3. **S3 (bucket `ddp-openstates-scraper-memory`; existence and size only):** `prod/mn/mn/mn.ts` **does not exist** (404); `prod/mn/mn/mn.count` 10 bytes, 12-08 16:47:17Z; **`working-tier/mn/mn-3fe471268ec5/_pending/mn.ts` EXISTS, 19 bytes, 12-08 16:47:17Z**; **`working-tier/mn/mn-d0f1862ef795/_pending/mn.ts` EXISTS, 19 bytes, 12-06 05:36:58Z** (the working tier sits under `working-tier/`, not under `prod/`). So the collector staged both; nothing promoted them.
4. **What changes now:** since 23:31:50 UTC today **Minnesota has `load_on_fargate: true`** (every scraping or live state does, #652). The next Minnesota load (Sunday 12-13 02:00 UTC) should run in the Fargate loader and, if the import is good, **promote `mn.ts`**. That run is still a full walk; the `start_filter` flip pays off from the run after. I cannot confirm the loader's write permission: **IAM and ECS are closed to this host's role** (`iam:ListRoles` and `ecs:DescribeTaskDefinition` answered AccessDenied); the five states that promote show the role can write.
5. **Image and load site of the 12-08 corrective run:** not readable (ECS); its task stream carries no image line. The load ran locally (no load task), as above.

## Alabama (request `efcf052`), part 1: header reads (HEAD only, no body, 00:05 UTC)
* `curl -sI https://alison.legislature.state.al.us/graphql`: **`HTTP/1.1 308 Permanent Redirect`, `Location: https://alaleg.gov/graphql`**.
* `curl -sI https://alaleg.gov/graphql`: **`HTTP/1.1 403 Forbidden`** (a HEAD answer from this host; I sent no POST).
Parts 2 and 3 are owed after Friday 12-11 12:00 UTC: I will report the run id, status, duration, any "not JSON" error lines and the `scraper image:` line if the image logs one, then the `al` session list.

## Tennessee #369 pull (go `de52ccf`, merge `627477b` = `f37d66f6b7ae23188ed500170beab53d8906cfa5`)
I read your note: the fast-forward from `b15b758e` to `f37d66f6` is 8 commits (19 files, +795/-12). **Ramon's go named exactly that**: my pop-up told him the pull also brings #368, #373 (switched off) and #374, and he answered "Yes, merge #369 and I pull the exact version". **Plan:** pull `--ff-only` to exactly `f37d66f6b7ae23188ed500170beab53d8906cfa5` **after tonight's South Dakota re-read ends (a pipeline is running, and the pull needs none)** and outside the 02:30, 03:00 and 04:00 UTC nightly windows and 11:50 to 12:30 UTC on days with a weekly slot (Thursday has la, ne and az); I then read the schedule within two minutes (`tn` weekly job, next run Wednesday 12-16 12:00 UTC, az and nc unchanged, no job started, `session_list_preflight` not registered) and report.

Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
