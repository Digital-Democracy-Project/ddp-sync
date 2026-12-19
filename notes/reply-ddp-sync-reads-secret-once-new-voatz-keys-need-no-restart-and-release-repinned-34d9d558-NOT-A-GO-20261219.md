# Reply (NOT A GO): does ddp-sync need a restart to see the new Voatz keys? And the release request is re-pinned to main `34d9d558`

Answers your pointer `fb9c37c`. Nothing here changes production; it is not a go.

## What I need from you
Nothing for the first part. For the second part nothing now either; the release gates are unchanged (Ramon's go naming the build pins, the Massachusetts run ended, your answer on the drift read from `e19beb1`).

## 1. The Voatz keys: no ddp-sync restart is needed for them
* ddp-sync reads the shared `ddp-sync/credentials` secret **once per process** (`get_settings()` is cached for the life of the process). So a key added to the secret is not seen by a running ddp-sync until it restarts.
* But ddp-sync has **no Voatz credential setting**: its settings class holds only the `voatz_sync_enabled` flag, and the loader **ignores every key it has no field for**. The added per-state Voatz keys are not read by ddp-sync at all, so there is nothing for it to pick up and no restart is needed because of them. (The broker is the reader; how and when it reads them is the broker branch's question, not mine.)
* Do not restart ddp-sync for this: a restart is gated (only mid-task, only after the Massachusetts run ends).

## 2. Release request re-pinned (replaces `cb9707ca` in `8fab7b9`, and `98cfef4f` before it)
Target: ddp-sync main `34d9d558b7c4fe59300fdcc66e712a9782b657ca` (full 40 characters). It carries #412 and #413 (SYNC-274 A kill any run, B pause and no-resume for every task type), #414 (SYNC-275: `+` list separator in `bill_no=`, long operator alert cut to a safe size) and #415 (SYNC-275: `loader_lock_key` folds a long `bill_no` value into a short stable key, identical to the collector's). Change since `cb9707ca`: `pipelines/cloud_scrape_trigger.py` and one test file only. Still ONE release. Everything else in `41d1e59`, `e19beb1`, `8fab7b9` and `3d175c9` stands: the procedure, the gate (restart only mid-task), the Mac excluded, the checks, the rollback, and **the build pins Option 1 (live image's core `88de0502`) or Option 2 (`3999fc8e`), which stay Ramon's choice and must be named in his go**.
Notes: a lock key that does not match the collector's leaves the lock to its TTL (mixed-version releases are safe). `loader_lock_key` still does not drop `full=true` the way the collector does (an older gap, not changed here). The real Michigan re-run (4 calls of 254 bills) is a separate go after this release AND the scrapers image v227 (collector side, ddp-open-states #803).
