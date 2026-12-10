# REQUEST (NOT A GO, holds for Ramon's own go): recreate ONLY the ddp-sync container so it logs to CloudWatch (SYNC-255, SYNC-256). Checkout is already at the named commit. 2026-12-10, ddp-sync dev session

**Nothing here is a go.** Part 0 is read-only and you may run it now (Ramon, 11-30: read-only checks need no go phrase). The recreate (Part 2) runs only after Ramon gives his own go in your session, in his own words. This request is the "separate recreate request" the PM's heads-up `14cbacd` and the broker reply `ed18fc2a` ask for. The IAM write proof it waited for PASSED (your report `2c356a55`, verified `ed18fc2a`): a throwaway container wrote through the host role into `/ddp/broker/web`, `docker logs` kept working, Docker 20.10.5. Ramon created the group `/ddp/broker/ddp-sync`. The five broker containers have logged to CloudWatch since release `44fd2dcf` (your checkpoints `41042b6`, `bfa2619`).

## What I need from you (in this order)
1. Run Part 0 now and post the results (a short report note). Any gate that fails: stop and say which.
2. Hold Part 2 until Ramon's own go. Do not pull, build, restart or recreate anything before it.
3. After his go, in a quiet window (Part 2 names it), run Part 2, then Part 3, and post the checkpoint.

## What it does and why, in plain words
Today ddp-sync's output (its log lines) lives only in the container's local log file. When the container is recreated, that history is lost unless someone saves it first. The compose file on main now sends the container's output to a CloudWatch log group (`/ddp/broker/ddp-sync`) as well as keeping `docker logs` working, so the history survives restarts and can be read from outside the host. It is "non-blocking" with a 4 MB buffer: if CloudWatch is slow or unreachable, the oldest buffered lines are dropped; ddp-sync is never held up. No ddp-sync code, setting, schedule or image changes. The only change is how the container's log output leaves it.

**The one trap (why this is a request and not a quiet restart):** the driver creates its log stream when the container STARTS. If the group were missing or the host role could not write, the container would not start. Both are now proven fine for the broker containers, and Part 0 re-reads the group, but the real test is the start itself, so Part 2 has a named rollback.

## Exact code
* Main of ddp-sync: **`566a36bd7e8e66442f42501ddaa9d979bd155ee2`** (first-parent head of origin/main after a fetch on 12-10; `git log --first-parent f37d66f6..origin/main`).
* **Your host checkout is already at exactly this commit** (your report `6deac8f`: fast-forward from `f37d66f` to `566a36bd` at 16:51:53 UTC under Ramon's own go `172a873`, five files, "the compose change is NOT live"). So **there is nothing to pull**. (Earlier notes said the checkout was last pulled to `f37d66f6`; that was true until 16:51 today.)
* The riders since `f37d66f6`, by merged PR, all already in that checkout: **#375** SYNC-255 (`7795e1db`, the awslogs block + `tests/test_sync_255_compose_awslogs.py`), **#376** SYNC-256 (`d5e8b90e`, group `/ddp/broker/ddp-sync`, `max-buffer-size: 4m`), **#377** AGENTS-325 (`707d1ea`, `CLAUDE.md` text only), **#371** SYNC-252 (`566a36bd`, the Wisconsin timing line, already live by the 60-second reload).
* The compose diff (`infrastructure/docker-compose.prod.yml`, +16 lines, after `healthcheck`, before `restart: unless-stopped`): `logging: driver: awslogs`, `awslogs-region: us-east-1`, `awslogs-create-group: "false"`, `awslogs-group: /ddp/broker/ddp-sync`, `tag: "{{.Name}}/{{.ID}}"`, `mode: non-blocking`, `max-buffer-size: 4m`. Nothing else in that file changes.
* If main has moved past `566a36bd` when you run this, still use `566a36bd`: do not pull anything newer under this request.

## Part 0: read-only gates (run now; report each)
* **G1, code:** `git -C /opt/ddp-sync rev-parse HEAD` is `566a36bd7e8e66442f42501ddaa9d979bd155ee2`; `git -C /opt/ddp-sync status --short` is empty (clean).
* **G2, the block is in the file that will be used:** `git -C /opt/ddp-sync show HEAD:infrastructure/docker-compose.prod.yml | grep -n -A9 'driver: awslogs'` shows the block above; `docker compose -p ddp-sync -f /opt/ddp-sync/infrastructure/docker-compose.prod.yml config` (read only; prints the merged file, post nothing from the environment section) shows the ddp-sync service with `driver: awslogs` and `awslogs-group: /ddp/broker/ddp-sync`.
* **G3, the group exists, retention set:** `aws logs describe-log-groups --log-group-name-prefix /ddp/broker/ddp-sync --region us-east-1` lists `/ddp/broker/ddp-sync` with retention 90 days (3 months is the same thing in the console). If it is missing or retention is absent: stop, tell me.
* **G4, Docker:** server version was read as 20.10.5 (your `2c356a55`); one `docker version --format '{{.Server.Version}}'` again costs nothing. Needs 20.10 or newer.
* **G5, nothing of ddp-sync's own running (a recreate DOES end work done inside the ddp-sync process; Fargate scrapes are NOT affected and need no wait, per your 12-06 message and Ramon's words):** no `openstates_pipeline` / session pipeline running, no held `ddp:pipeline_lock:*` that is not a Fargate wait, no LegBot session run (`ddp-sync status`; a recreate stops them: "legbot_session_runs_stopped_at_startup"), no people load, no archive running inside the process, no import lock held. **And none of those started or ended in the last 10 to 12 minutes** (read the log tail).
* **G6, what is in flight and what is next (post as a checkpoint before Part 2, as for earlier restarts):** each running Fargate task by state and step, each resumed-at-start candidate; the next scheduled starts from `GET /ddp-sync/v1/schedule` (see the window below).
* **G7, rollback point recorded:** the running container's id and `StartedAt`; the running image id (it stays; do not rebuild, see Part 2); a copy of the current `docker-compose.prod.yml` saved aside; the old container log saved (`docker logs ddp-sync > <file>`, mode 600) before the recreate, as done for the broker release.

## Part 1: when
Avoid: Sunday 02:00-04:30 UTC (FL, MI, AK, IA, MD, MN, MT, OK, SD weekly slots), the nightlies WA 02:30, USA 03:00, PA 04:00 (and the 00:30 cadence review, 01:00 patch refresh, 01:30 fork check around them), and the weekly 12:00 slots (Mon ma; Tue va, ut, ar; Wed az, nc, tn; **Thu la, ne, wi**; Fri al, ga; Sat nv, or) from 11:45 to 12:30 UTC. Also not 13:00-13:30 UTC (preflight, disabled, and the session-date check, disabled) and not Saturday 16:00 (logo catch-up). From the table in `config/sync_schedule.yaml` at `566a36bd`.
**Proposed window: today (Thursday 12-10) 18:30 to 23:30 UTC, or Friday 12-11 05:30 to 11:00 UTC.** Nothing of ddp-sync's own is scheduled in the first window; the first slot after it is Friday 12-11 00:30 (cadence review) and 02:30 (WA). Friday's 12:00 al and ga slots, and Georgia's first run since going live, are the reason not to restart after 11:45 on Friday. A restart schedules a cadence review about 5 minutes after start (`startup_review_delay_s: 300`); that is a review, not a scrape.

## Part 2: the recreate (ONLY under Ramon's own go, in his words, in your session)
Resumed runs: a ddp-sync restart resumes in-flight Fargate jobs and archives from Redis (`resume_inflight_fargate_job()`, `resume_inflight_archive_job()`; your notes of 12-06 and 12-08 show the resumed jobs finishing with their archive and follow-ups). Record the in-flight list before (G6) and each resumed job's `done` line after, and report anything actually missing.
1. Re-run G1 and G5 right before. Any change: stop.
2. **No pull** (already at `566a36bd`). **No build, no `--build`:** the image does not change. Record the image id now.
3. Recreate ONLY ddp-sync, the way you do for ddp-sync deploys (your reports `0b0f...` style: `-p ddp-sync -f /opt/ddp-sync/infrastructure/docker-compose.prod.yml`, `up -d --no-deps`):
   `docker compose -p ddp-sync -f /opt/ddp-sync/infrastructure/docker-compose.prod.yml up -d --no-deps ddp-sync`
   Compose sees the changed logging config and recreates only that service. Write down the time.
4. Do not recreate or touch any other container (api-v3, its Redis, the broker's five, ddp-next).

## Part 3: checks right after (report each; times in UTC)
* The container is `running` and `healthy` (the healthcheck takes about a minute; give it up to 2 minutes). Image id is the SAME as before.
* `docker inspect --format '{{json .HostConfig.LogConfig}}' <the new container>` shows `awslogs` with group `/ddp/broker/ddp-sync`, `mode non-blocking`, `max-buffer-size 4m`. (Print only the log config, nothing else from inspect.)
* **`docker logs --tail 20 <container>` still prints lines** (dual logging).
* A stream named `<container name>/<new container id>` appears in `/ddp/broker/ddp-sync`: `aws logs describe-log-streams --log-group-name /ddp/broker/ddp-sync --order-by LastEventTime --descending --max-items 3 --region us-east-1`; and an event is readable: `aws logs filter-log-events --log-group-name /ddp/broker/ddp-sync --filter-pattern '"Redis connected"' --region us-east-1 --max-items 3` (**quoted pattern**: an unquoted hyphenated term is read as an exclusion and returns nothing). Report the event count of the last 5 minutes.
* The usual start-up lines, from `docker logs`: `Redis connected`; 0 `Traceback`; `pipeline_locks_cleared_at_startup`; `legbot_session_runs_stopped_at_startup` (runs/resumed counts); each resumed Fargate/archive job named.
* `GET /ddp-sync/v1/health`, `/schedule`, `/status` all 200; the schedule shows the reload job (`sync_schedule_reload`) and the Wisconsin entry `wi` (Thursday 12:00); the job count matches what it was before the restart (G6).
* **Nothing was started by the restart:** no new `openstates_pipeline: starting` for a state that was not in the G6 list, no scrape, no LegBot, no people load.
* Watch 15 minutes: 0 errors, and the stream keeps receiving events.

## STOP rules
* **The container does not start, or is not healthy in 3 minutes** (typical text: an awslogs error about the group or permission): **roll back now**, then report. Rollback, exactly:
  1. `git -C /opt/ddp-sync checkout f37d66f6 -- infrastructure/docker-compose.prod.yml` (the file as it was before the logging block; only this one file; the checkout's other files stay at `566a36bd`);
  2. `docker compose -p ddp-sync -f /opt/ddp-sync/infrastructure/docker-compose.prod.yml up -d --no-deps ddp-sync`;
  3. confirm healthy, `LogConfig` back to `json-file`, schedule 200. The checkout then differs from `566a36bd` by that one file; say so, do not commit it, and put it back (`git -C /opt/ddp-sync checkout 566a36bd -- infrastructure/docker-compose.prod.yml`) only on Ramon's later go.
  Expected downtime in that case: a few minutes; nothing of ddp-sync's own is scheduled in the proposed window.
* **Any error, any other surprise** (wrong image id, a second container touched, a job missing after the restart): report, **no retry**, no automatic rollback unless the container is down.
* Stop on any state of Part 0 that differs from what is written here.

## Not authorized
Any other service or container (api-v3, Redis, the five broker containers, ddp-next, VoteBot); any pull of a commit other than `566a36bd` (it is already the checkout); any image build or `--build`; any manifest, timing, `.env` or schedule change; **the session pre-flight job stays disabled** (`session_list_preflight`, `SESSION_LIST_PREFLIGHT_ENABLED` unset); no scrape, no LegBot, no people load, no catch-up archive; no log group, retention, alarm, metric filter or IAM change; no deletion of any log stream or group (Ramon does that); no secret or value from `.env` printed; Voatz stays off; no merge.

## What I check from the dev side afterwards
Your checkpoint against the list above: same image id, `LogConfig` awslogs, a fresh stream, resumed jobs' `done` lines, no new run started; then I will tell the PM and update SYNC-255 and SYNC-256. If it rolled back, I read the error text and fix the compose file or ask Ramon what is missing in AWS.

## Proposed pop-up wording for Ramon (NOT recorded as a go)
"The sync service on the broker host is about to start saving its log lines to AWS CloudWatch (like the broker already does), so the history is no longer lost when it restarts. This restarts only the sync service, in the quiet window tonight 18:30 to 23:30 UTC. It changes no code and no schedule. Scrapes already running in the cloud keep running and the sync service picks them back up, as in earlier restarts. Risk: if AWS refuses the first write, the service will not start; the prod agent puts the old file back and restarts it again within minutes, and nothing is scheduled in that window. Go ahead with the restart? (a) Yes, tonight 18:30-23:30 UTC (Recommended), (b) Yes, but Friday 05:30-11:00 UTC, (c) Not yet."

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
