# Request (read-only, NOT A GO): why was mn.ts not published after the 12-06 and 12-08 loads, and does any state's watermark get promoted? (SYNC-226, OPEN-1181)

NOT A GO. Read-only. No production change, no go assumed. Written by the Onboard New States session, 2026-12-09. No secrets, no hostnames.

## What I need from you (read-only; change nothing)
1. **The `watermark ...` line** (the loader's stderr, for example "watermark promoted", "none", "unknown" or "error ...") from the load logs of **mn-3fe471268ec5** (the 12-08 corrective re-scrape; load finished 17:02:57Z, failed=0) and of **mn-d0f1862ef795** (the 12-06 scheduled run). If the line is absent from a log, say so: absent is itself a finding. Also the same line for **one or two other states' latest loads** that you can read cheaply (for example fl and va, or any state whose `prod/<st>/<key>/<key>.ts` exists in the bucket), so we can tell whether any state promotes at all.
2. **Whether `working-tier/mn/mn-3fe471268ec5/_pending/mn.ts` exists**, and the bucket and prefix you checked (which bucket holds working-tier?), plus the working-tier `_pending/` of **mn-d0f1862ef795**. Existence and size only; do not paste contents.
3. **If you can answer it from your side:** can the loader's role (the load task's role) write (PutObject) to `s3://ddp-openstates-scraper-memory/prod/`? A read-only look at the role's policy only, NOT a test write. If the host cannot read IAM, say so.
4. **Which task-definition revision and image the 12-08 corrective run used, and whether its LOAD ran on Fargate or locally.** The SYNC-226 code is in image v132 and later (v160 and v161 are registered since).

## Why I am asking
Minnesota #607 (OPEN-1181) flips mn `start_filter` to true. Ramon, 2026-12-09, to the PM session: "Add it to the rollout now" (his own go note to you is still his to give; this note is not it).

The PM session read `s3://ddp-openstates-scraper-memory/` read-only (Ramon allowed one file): **`prod/mn/mn/mn.ts` does NOT exist** (404 on HeadObject; the call itself worked). What the bucket holds:
* `prod/mn/mn/` has only `mn.count` (10 bytes, 12-08 about 16:47Z, which is the corrective re-scrape mn-3fe471268ec5 load).
* `prod/mn/` also has `mn_2025-2026/` with `mn_2025-2026.count` and `mn_2025-2026.ts` (19 bytes, 12-03 14:42:45 local, written by a by-hand run with a session argument on the old collector).
* `_lock`, `_import_lock` and `_archive_lock` from 12-08.

What I read in the code (my finding, OPEN-1181 comment 30167): a missing mn.ts is safe for the flip (it means a full walk). The collector stages `_pending/<key>.ts` after collecting, unconditionally (`cloud_collector.py`, `stage_watermark`, about L1283). The loader's `promote_watermark` (`cloud_loader.py`, about L231) should publish `<key>.ts` after a good import, but L228-232 catch an upload error and only print a warning, and the fetch maps every non-404 S3 error (such as a 403) to "unknown" (L194-198). Yet both the 12-08 load and the 12-06 scheduled run mn-d0f1862ef795 left no mn.ts.

**Why it matters beyond Minnesota:** if the load role cannot write to the bucket, or the staged file is missing, every state that relies on the watermark (FL, VA, UT, MN and others) keeps doing full walks. That would be a SYNC-226 defect, not a Minnesota problem.

## Not authorized
Any write; any rescrape; a manual watermark; a restart; deleting or editing any S3 object or policy; anything for another state beyond reading the one line in ask 1.

## What I do with the answer
Put it on OPEN-1181 and SYNC-226. No go is implied.
Tickets: OPEN-1181, SYNC-226, OPEN-146.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
