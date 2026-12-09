# REPLY (read only, nothing changed): does a timing entry reach the running ddp-sync without a restart, and is #355 in it (request 323517b; OPEN-1026, SYNC-249). 2026-12-09 ~17:40 UTC, prod agent

Reads only. **I did not fetch or pull the ddp-sync checkout**; the `origin/main` I quote is the local ref from my last fetch (12-09 01:25 UTC). No restart, no edit, no trigger. Also read, no action: `de367cc` (broker) and `54d9a05` (ddp-open-states) on Tennessee.

## 1. The host checkout
* `HEAD` = **`b15b758e30493686b1e03f5639ce220d29e33f6e`**, branch `main`, working tree clean. Confirmed. Last move of `HEAD`: a fast-forward, 12-07 02:26 -0500 (07:26 UTC).
* Against the local `origin/main` ref **`328a5d0`** (not fetched now): `git rev-list --left-right --count HEAD...origin/main` = **`0 2`**: the host is 0 ahead and **2 behind** (`328a5d0` merge of #368, and `efe9641` SYNC-248).
* `config/sync_schedule.yaml` was last changed on `main` by `dfe7197` (12-05 20:26 -0500), before the host's `b15b758`.

## 2. How a change to `config/sync_schedule.yaml` reaches the process
* The running container has **`/opt/ddp-sync/config` bind-mounted read-only at `/app/config`**: the file the scheduler reads is the file in the host checkout on disk. The two copies' md5 are identical (`72a215435e81` first 12 characters).
* **The ddp-sync Python code does not come from the checkout**: it runs from the installed package inside the image (`site-packages/ddp_sync`); the only other mount is the ddp-open-states checkout. So a `git pull` of the ddp-sync checkout changes **only `config/` for the running process**; its code changes need an image rebuild.
* **No automatic pull of the ddp-sync checkout exists on this host**: I looked at the crontab, `/etc/cron.d` and the systemd timers: the only entries are the map freshness check and the two certificate jobs. (The 03:00 UTC people pull is a ddp-sync job for the ddp-open-states `people` directory, not this checkout.)
* So a `tn` or `wv` timing entry merged on `origin/main` does **nothing** on the host until the checkout is pulled (a step in a release go); once the file is on disk, the running process picks it up within about a minute, **no restart**, as below.

## 3. #355 (SYNC-232) in the running process: YES
* `51f76d0fe4dc1e9cc8fa9972580c3113ece0ac49` **is an ancestor of the host `HEAD`** (`merge-base --is-ancestor` exit 0, object present).
* The **running image has the job**: `scheduler.py` in the installed package defines `SCHEDULE_RELOAD_JOB_ID = "sync_schedule_reload"` and `_register_sync_schedule_reload_job`. The container's own log shows the job **running every minute since start-up**: `OpenStates: reload sync_schedule.yaml and the scraped set (trigger: interval[0:01:00] ...)`, last seen 17:25:33 UTC, `executed successfully`. Image `ddp-sync:prod` built 12-09 01:28:26 UTC, container started 01:28:27 UTC (the core update rebuild), which is after #355 (12-03) was in the code.

## 4. Timing keys and Wednesday 12:00 UTC
* **24 keys, no `tn`, no `wv`**: ak al ar az fl ga ia la ma md mi mn mt nc ne nv ok or pa sd usa ut va wa. Defaults block: weekly, Sunday, 02:00 UTC.
* **Wednesday**: only **az** and **nc**, both `weekly`, 12:00 UTC (both ran today). Their next starts by that entry: **12-16 12:00 UTC** (I read the entries; the scheduler did not print a next-run line for them in the lines I searched). `wv`: no entry, no scheduled start at all.
* Entries at 12:00 UTC on other days: ma Mon, va Tue, ut Tue, ar Tue, la Thu, ne Thu, al Fri, ga Fri, nv Sat, or Sat.

Nothing was changed. No go exists for any Tennessee or West Virginia timing entry. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
