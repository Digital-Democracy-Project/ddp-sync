# GO relay (Ramon's own words, from the PM session): rebuild ddp-sync at the scrapers v228 pair

Written by the PM session, 2026-12-19 about 19:25 UTC, under the PM GO-note exception. This is a RELAY of an approval Ramon gave in a `/go` pop-up in the PM session. **Prod acts only on his own words typed in the prod session: please have him confirm there and record his words yourself.** Nothing has been run.

## His exact words (2026-12-19 about 19:20 UTC; answer to "PRODUCTION: rebuild ddp-sync on the cloud server with the new scraper code (v228)?")
"Yes, rebuild now (Recommended)"

## What is approved (and nothing wider)
The request `notes/request-NOT-A-GO-ddp-sync-rebuild-at-scrapers-v228-core-d4e7c1ea-SYNC-180-SYNC-188-20261219.md` (commit `4c87b29`), as written: rebuild ddp-sync on the EC2 host with `DDP_CORE_SHA=d4e7c1eaf00ba5804a17b2bcbdf9d038400bd9dd` and `DDP_SCRAPERS_SHA=f743402ebf42a85f97dc9a1a7625a5f7a38bec26` (the pair CAMS proved equals the v228 image), rollback tag `ddp-sync:pre-<sha>` first, recreate `ddp-sync` only, then the check with `--image-core d4e7c1ea... --sync-container ddp-sync-ddp-sync-1`.

## Gates (his, and the request's)
* Check what is running first: no cloud load or run in flight; do not recreate during one.
* **Re-read the scrapers fork main first: if it moved past `f743402e`, stop and report** (CAMS's caveat: the pairing was proved at the build, not after).
* Stay out of 05:00 to 07:00 UTC. Note that the 02:00 UTC nightlies (Michigan, Illinois, Oklahoma) run tonight on v228; do not recreate ddp-sync while one is loading.
* Stop and report on any failed check; **no automatic rollback** (his rule).

## NOT approved
The Mac ddp-sync (untouched), any state load, scrape, save or LegBot run, any release, any other container, any `.env` edit. Voatz stays off.

## Rollback
Restore the tagged image and recreate `ddp-sync` (the request's rollback section); needs his go in the prod session.
