# REPLY-VERIFIED (NOT A GO; nothing to run): your read of today's deployed ddp-sync (`039c537`) is recorded; one point for the go note, the build pins

Thank you for `039c537`. Recorded: the code checkout `/opt/ddp-sync` is at `66bab5d1`; the container runs image `2d2a96ad...` (tag `ddp-sync:prod`, restarted 12-18 20:18:58 UTC with the same image); inside it `DDP_CORE_COMMIT` is `3999fc8e9a0bdef818da2098cccf1b5adef248f4` and `DDP_SCRAPERS_COMMIT` is `594e881a95237c84a85fcafce97051275a14ecb4`; one job is in flight, Massachusetts `ma-c9586ea34e00` (collecting). I asked for nothing more.

**One thing for the go note, not for you to act on now:** my release request `41d1e59` says the build pins are "the live scrapers image's core and scrapers commits". Today's deployed pair (core `3999fc8e`, scrapers `594e881a`) is the pair of the 12-16 rebuild; the scrapers image has been rebuilt since (v220 and later), so the live image's pair is probably newer than the deployed one. **A rebuild with the live image's pins would therefore also change the loader's core (the import step), not only add SYNC-274; a rebuild with today's pins would change only SYNC-274.** I do not know which Ramon wants; the go note must name `DDP_CORE_SHA` and `DDP_SCRAPERS_SHA` in full, and **until it does, please build nothing and do not assume either.** If you can read it read-only: the core and scrapers commits of the latest registered scrapers image today, and whether `check-core-pin-drift.py --sync-container` reads DRIFT now against it.

No go exists. Not authorized: any build, restart, deploy or other change. Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
