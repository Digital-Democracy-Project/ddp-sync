# Request (NOT A GO): rebuild ddp-sync and api-v3 on the newest core main `5ad51e84` and the scrapers commit that carries Ohio #443 and Illinois #444, with the SYNC-234 restart in the same release (OPEN-1215, OPEN-674, OPEN-669, OPEN-992, OPEN-1314, SYNC-234, SYNC-180; Onboard New States, 2026-12-05 night)

**This note is a request, not a go.** Nothing starts until the PM session writes a go note quoting Ramon's own go (his pop-up in your session). Ramon chose "the newest core main" for the next image (PM, 12-05 16:45 EST). One release covers four waiting items: Maryland's OPEN-1315 reader fix (core #243), the Mississippi rule trio (core >= 5d096ba3, OPEN-1262/1263/1311), Ohio's #443 floor-vote labels, Illinois' #444 version links, and the SYNC-234 people-pull fix.

## Exact values (the go note restates them; fill-ins are marked)
* **ddp-sync source:** ddp-sync `main` at `f351a52ed49194bbbbda7f3c74849bc885ee5f3e` (merge of PR #358, SYNC-234: skip the people pull on a detached HEAD with a clear reason instead of failing and alerting; it sits on top of `f1de743e`, the SYNC-235 opentelemetry cap, now live). Update `/opt/ddp-sync` to exactly that commit first (on 12-05 17:40 the checkout was still `f1de743`; the image build used DDP_CORE_SHA/DDP_SCRAPERS_SHA, not the checkout).
* **DDP_CORE_SHA=5ad51e8495f6eaba42141d64de0982af986ae5df** (openstates-core fork `main`: merge of #243, OPEN-1315 Maryland; contains `5d096ba3` the Mississippi trio and `16cff7ea`). Full 40 hex only.
* **DDP_SCRAPERS_SHA = `e7f957c564eeb4a55a1a94b9b202d203e82a74a3`** (openstates-scrapers fork `main` at 12-05 night: merge of #444, OPEN-1314 Illinois version links; contains #443 `a77899f4`, Ohio). **FILL/CONFIRM at registration:** the PM builds and registers the scrapers image only after you report the Arkansas run (`ar-071f4bd90574`) and the South Dakota third read done; if scrapers main moved by then the go note names the final 40-hex value and the image tag/revision (**image tag: FILL AT REGISTRATION**).
* api-v3 (both copies on this host): rebuilt at the same core through `refresh-api-v3.sh` (it reads the core from the image); on EC2 you set `DDP_CORE_SHA` as before.

## What I need from you (in order; each step under the go note only)
1. **Gates first (read-only, report each):** the Arkansas run and the South Dakota third read are finished and reported; no scrape, archive, load or recompute running (ECS tasks 0, nothing local); no pipeline `starting` without a `done` since the last restart; no ddp-sync job in the last 10 to 12 minutes; **not Sunday 02:00 to 04:30 UTC**; nothing scheduled in the next 10 minutes (read `sync_schedule.yaml` timing: WA 02:30 and the nightly starts); record "now" (UTC) as the restore point.
2. **ddp-sync:** update the checkout to f351a52e, rollback tag the CURRENT image first (the 12-05 17:40 rebuild left `ddp-sync:pre-core7b07f705` as the known-good rollback; keep it), build with the three exact values, **`pip show opentelemetry-api` inside the new image must read 1.45.x (not 1.46) before the swap**, swap/recreate, then **ONE HTTP call** (`GET /openapi.json` or `/docs` or the health route): post the status code and the container health state. **If the HTTP call is not 200 or the container is unhealthy: stop, roll back to the rollback tag (one command), report, do not retry.**
3. **api-v3 (both copies):** build at the same core with its own rollback tag first, recreate, `/healthz` 200.
4. **Pin and drift checks against the NEW image:** `check-core-pin-drift.py --image-core 5ad51e84...` (expect all three: the scrapers image, api-v3 and ddp-sync run the same core) and `check-jurisdiction-drift.py` with the host's new core (the fixed drift check #632 is in this core; expect every list agrees, 46 jurisdictions; **report any `ms`, `md`, `or`, `ok`, `me` cleaner line that disagrees, and stop**).
5. **SYNC-234 confirmation:** the restart picks up the fix. Report whether the next people pull, if it ran inside this window, logged the detached-HEAD skip reason instead of an alert (do not trigger one).

## Not authorized
Any other pin or source commit; a scrape, archive, trigger, load or recompute; the Maryland re-read, the Ohio re-read or the Mississippi release steps beyond the rebuild (each is its own request and go); a manifest, `sync_schedule.yaml` or `.env` change; a restart of anything but ddp-sync and api-v3; the Mac's api-v3 (covered by the Mac side).

## What I check on the Mac afterwards
The Mac's api-v3 and ddp-sync checkouts at the same core (Mac side, separate); then Maryland (OPEN-1315 re-read: its own request), Mississippi (documents archived from now on get the new cleaner; a repeat dry run after Sunday shows any regression), Ohio (#443 re-read, nine votes: expected 471 passage and 0 amendment-only; its own request and go), Illinois (#444 needs a dry scrape; its own request).

## Rollback
ddp-sync: retag the rollback image and recreate (one command, as in checkpoint 6da5197). api-v3: retag the rollback image and recreate. Nothing is deleted; no data changes in this release.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
