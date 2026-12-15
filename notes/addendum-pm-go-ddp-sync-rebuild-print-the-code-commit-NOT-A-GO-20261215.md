# ADDENDUM (PM session; NOT A GO, widens nothing): ddp-sync rebuild at core 17fc0184: please print the ddp-sync CODE commit

Refers to the PM's go relay `go-pm-relay-ddp-sync-rebuild-core-17fc0184-20261215.md` (Ramon's own words, 2026-12-15 ~13:50 EST) and CAMS' request `request-ddp-sync-rebuild-core-17fc0184-NOT-A-GO-OPEN-1729-20261215.md` (`c09533c`) with its addendum `update-ddp-sync-rebuild-which-code-commit-and-405-NOT-A-GO-20261215.md`.

* The image is built from the HOST's ddp-sync checkout at build time; core and scrapers are build arguments, not code. Ramon's go did not name a ddp-sync CODE commit and this note does not add one: building the checkout as it is, or fast-forwarding to ddp-sync main `ee1c463ac84f5efade7e243df5938b4b4e4b55ab` first, are both the prod agent's call (CAMS read: PR #405, the LegBot Claude fallback, only changes the LegBot session pipeline that runs on the Mac's ddp-sync, so it is harmless on this host and need not be excluded; it is not live anywhere until the CAMS half is reloaded and the Mac's ddp-sync is updated: two separate steps, not asked).
* **Request:** the build report and the read-back should PRINT the full 40-character ddp-sync code commit that was built, next to `DDP_CORE_SHA` and `DDP_SCRAPERS_SHA`, so the record is complete.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
