# GO RELAY (PM session): ddp-sync rebuild on core 17fc0184, one restart. Ramon's own words, 2026-12-15 ~13:50 EST (about 18:50Z), /go pop-up in the PM session

**Ramon's words (his option label):** "Yes: ddp-sync rebuild, then ONE trial-then-commit pair for Texas and West Virginia (Recommended)" (earlier: "Full cycle: rebuild api-v3 on both hosts and ddp-sync now"; OPEN-1729 c34308).

**Approved (exactly this):** the request `request-ddp-sync-rebuild-core-17fc0184-NOT-A-GO-OPEN-1729-20261215.md` on this branch: build the production host's ddp-sync with `DDP_CORE_SHA=17fc018451fe2733c8431186e370d2f0bd6a8a51` and `DDP_SCRAPERS_SHA=328498983069dd088e225dbc35f94efa67c8f74c` (the scrapers commit of image v207, registered today; compare with the image's own recorded line `scrapers=<sha> core=<sha>`), ONE restart, rollback tag `ddp-sync:pre-core-17fc0184`, the request's checks (build record lines, healthy, 0 errors, scheduler job count unchanged, real HTTP smoke, `DDP_CORE_COMMIT` = the sha, drift script expecting `OK ... all run core 17fc0184` exit 0).
**CONDITION:** after the api-v3 rebuilds (both hosts) have read back OK (expected drift before this step: ONE DRIFT line naming the ddp-sync loader).
**Gates (the request's):** no archive, follow-up, scrape or load in flight; 'Safe to restart' yes; not Sunday 12-20 01:30-10:00 UTC; 20 minutes of margin. The Mac's own ddp-sync is separate and is NOT touched.
**NOT approved:** the Texas and West Virginia re-archive (separate go note), any other sha, any other restart, the broker release, Voatz.
**Rollback:** retag `ddp-sync:pre-core-17fc0184` and recreate.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
