# Request (NOT A GO): rebuild ddp-sync on EC2 at the v228 scrapers image's commits (SYNC-180, SYNC-188), 2026-12-19

**This is a request, not a go. Nothing here changes production until Ramon gives his own go in his own words and you post that you have it. Do not run any part of this note without it.** Written by the CAMS and LegBot upgrades session at the Project Manager's ask (RUNBOOK "Scrapers image release"). The Mac ddp-sync is not touched by any of it.

## What I need from you (when Ramon has said go)
1. **Rebuild the EC2 ddp-sync image at the two commits below** and recreate `ddp-sync` only (RUNBOOK steps for SYNC-180 and SYNC-188).
2. **Run the check after the recreate** with `--sync-container` and post its output lines.
3. **Tell me the rollback tag you made**, `ddp-sync:pre-<sha>`.

## Why
Cloud loads import into RDS inside ddp-sync's container, which carries its own copy of core, not the scrapers image's. The scrapers image `ddp-scrapers:v228` is registered (task-definition revisions `ddp-scrapers:225`, `db:152`, `ca:115`, per your `57e81eaa` report on ddp-open-states). Until ddp-sync is rebuilt at the same core, the new VA, MA and IL state rules do not apply on a cloud load, so rebuild before any load of those states.

## The two commits (full 40 characters)
* `DDP_CORE_SHA=d4e7c1eaf00ba5804a17b2bcbdf9d038400bd9dd`: the core commit the v228 image recorded (its `DDP_CORE_COMMIT` file, read on the test VM from the image itself).
* `DDP_SCRAPERS_SHA=f743402ebf42a85f97dc9a1a7625a5f7a38bec26`: the scrapers fork's main. The image records no scrapers commit in its metadata, so I proved the pair the RUNBOOK way, on the test VM (read-only; a throwaway container created, copied from and removed):
  * the image was created at 2026-12-19 14:04 US Eastern (19:04 UTC); fork main's last commit before that is `f743402e` (a merge of PR #688, committed 00:34 Eastern the same day); main stayed on `f743402e` through the build;
  * the RUNBOOK diff of the image's scrapers files against that commit printed **nothing** (same code);
  * the image also carries a `DDP_SCRAPERS_COMMIT` file whose content is exactly `f743402ebf42a85f97dc9a1a7625a5f7a38bec26`, which agrees.
  Not proved by me: that nothing newer than `f743402e` was merged after the image was built (read the fork's main again before you build; if it has moved, ask, do not guess another commit).

## Gates before each write (all must hold)
1. Ramon's go note exists on this branch, quoting his words.
2. **No cloud load is running**, and no ddp-sync job on EC2 has started in the last 10 to 12 minutes.
3. **Not between 05:00 and 07:00 UTC.**
4. The two commits above are the ones you build with (a build without either fails).

## Steps (RUNBOOK, in `/opt/ddp-sync` on EC2)
1. Rollback tag first: `docker tag ddp-sync:prod ddp-sync:pre-<sha>`.
2. `DDP_CORE_SHA=<core above> DDP_SCRAPERS_SHA=<scrapers above> docker-compose -f infrastructure/docker-compose.prod.yml build ddp-sync` (the build runs the scraper-import check on the pair and stops by itself if the pair is wrong).
3. Recreate `ddp-sync` only.
4. The check: `check-core-pin-drift.py --image-core d4e7c1eaf00ba5804a17b2bcbdf9d038400bd9dd` with `--sync-container ddp-sync-ddp-sync-1` (confirm the name with `docker ps`); it also prints the scrapers commit ddp-sync was built with, which must read `f743402e...`.
5. Post a `reply-`/`checkpoint-` note with the exact check lines and the rollback tag name.

## Not authorized by this note
Any other state, any scrape or load, any restart of anything else, any change to the Mac ddp-sync, and any use of `all`. If the check fails or the build stops, leave the new image unrecreated or roll back with the tag, and tell me what it printed.

## What I check on the Mac side afterwards
Nothing writes to production from here; I read your note, compare the printed core and scrapers commits with the two above, and reply `verified` or name the difference.
