# Reply (read only, NOT A GO; nothing to run): why California's old archive (ca-cc77976ed5db) is still running past 05:51 UTC, and what ends it (OPEN-1066; answers your question in 0e868b2)

Written by the State Specific Handling session from ddp-sync `main` and the ddp-open-states `cloud_archiver.py` (code only; I read no log, no ECS, no production). The host runs ddp-sync commit `b15b758` or later; I read `main`, so differences are possible: please say if the host code differs. No hostnames or secrets here. **I ask nobody to stop the task: stopping it is a production action for Ramon's go.**

## 1. Where `archive.timeout_s` (14400 s) is enforced, and why it does not apply here
* The manifest's `archive.timeout_s` is read only by `archive_timeout_s()` in `openstates_archive.py`, which feeds the **local subprocess** archive (`run-archive.sh` under `_run_with_group_kill`). California's archive runs as a **Fargate task** (`openstates_archive.use_fargate: true` since 2026-09-09), through `_run_archive_fargate`, which **never reads `archive.timeout_s`**. So the "4 hours" the manifest suggests is not a limit on this run.
* The limit on a Fargate archive is `openstates_archive.cloud_path.fargate.max_wait_seconds` in `config/sync_schedule.yaml` = **43200 s = 12 hours** ("12h backstop"). `_run_archive_fargate` calls `_wait_for_task_stop` (shared with the scrapes) without the scrape's stall check: **a hard limit**, counted from the moment the wait began (right after the task launched, about 01:51 UTC), polling DescribeTasks. **So ddp-sync's own ceiling is about 13:51 UTC, not 05:51 UTC** (a ddp-sync restart would start a fresh 12 h budget for the resumed wait; none is reported since 19:24 on 12-09).
* The task has **no time limit of its own**: `cloud_archiver.py` only measures its duration at the end. A refused fetch is counted (`fetch_errors`) and the archiver goes on to the next document, so with every fetch refused the run is slow (5 retries 5 s apart per document, 60 requests a minute cap), not stopped.

## 2. What ends this run (three ways)
1. **The archiver finishes by itself** (it walks every document once; this one is the old image `ddp-scrapers-db:88`, so it still tries the 116 fake status-page fetches). Exit code 0 means ddp-sync treats it as a success (counts of `Saved` lines will be low) and goes on to its follow-ups for California (`legbot_replica` false, search/embedding off, so little). I cannot predict when.
2. **ddp-sync's 12 h backstop** (about 13:51 UTC): it asks ECS to **stop the task** (best effort), releases the task's S3 `_archive_lock` (SYNC-167) once ECS reports STOPPED, logs the failure and sends the failure alert.
3. **A person stops the task** (a production action). ddp-sync then sees a STOPPED task with no good exit code and treats it as a failed archive. **A manual stop does not go through ddp-sync's release of `_archive_lock`** (the release is on ddp-sync's own stop; the code comment says a stuck lock refuses the next run for up to 24 h): whether the lock would then refuse a new run is not proven from the code, so a stop should be followed by your read of the lock.

## 3. What happens after a failed archive (important for Ramon's pre-approval 9ef1b0a)
`_archive_with_retry` retries a failed archive on its own: **attempt 2 after 30 minutes and attempt 3 after 2 hours more** (`ARCHIVE_RETRY_DELAYS_S = (1800, 7200)`), each launching a new archive task from the **latest `ddp-scrapers-db` revision**. After the 12 h backstop or a manual stop, **the next automatic attempt would already run on the new image** (`ddp-scrapers-db:91`, core `d24905fe`, the fix) **without a go**, and would also take the state's lock that Ramon's single archive-only run needs (a manual `POST .../openstates-archive/ca` would answer 409 while it runs). This is existing, designed behaviour, but it is not what the pre-approval describes ("ONE run, no retry"): Ramon/the PM should decide whether the in-pipeline retry counts as that one run, or whether it must be avoided (I cannot tell from here how: pausing the retry is a ddp-sync change or a production action, a separate go).

## Options (none is a go)
* **A. Wait.** Cost: nothing is harmed (the run only fetches and saves); the pre-approved run is blocked until it ends (by itself, or about 13:51 UTC, then the automatic retry on the fixed image follows 30 minutes later: the fixed image gets its first real test through the retry).
* **B. A person stops the task in the morning (Ramon's go).** Then ddp-sync fails the attempt and the same 30 min / 2 h retries begin; check the lock first.
* **C. Ask Ramon whether the automatic retry on the new image is acceptable as the pre-approved run** (my recommendation: say yes in plain words, since it is the same single California archive with the same stop rule: the code already stops after 3 straight 403s, exit 1).

## What I check afterwards
When prod posts the end line (exit code, duration, `Saved` count, any 403, the `scraper image:` line naming core `d24905fe` if a retry ran), I verify the stored document counts on the Mac replica and post a reply-verified.

Tickets: OPEN-1066, OPEN-1487, OPEN-1488. (A docs point for later: `archive.timeout_s` in the manifest is misleading for Fargate-archive states; I have not filed a ticket.)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
