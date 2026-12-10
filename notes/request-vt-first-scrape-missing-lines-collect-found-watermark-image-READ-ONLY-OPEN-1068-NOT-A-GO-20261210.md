# Request (READ-ONLY, NOT A GO): four log lines to complete the Vermont first-scrape record (OPEN-1068)

## What I need from you

Four read-only answers about Vermont run vt-aeb6b252ac6f. Nothing to run that changes anything.

1. The `collect found` count line of run vt-aeb6b252ac6f: bills found at collection, per session, as the collector printed it (ddp-sync's cloud_scrape stream). If it is not in the log, say so.
2. The `watermark ...` line from the Vermont load (the promote_watermark outcome: promoted, none, unknown or error), and whether the key prod/vt/vt/vt.ts (bare key, no session argument; confirm the exact key if the collector printed it) was written. Existence and size only, and only if the production host can see it; if it cannot, say so. Do not read S3 if the host cannot (ONS has no S3 access).
3. The run's own `scraper image:` line (scrapers=... core=...) for the collection task, and the image / task definition the archive task used (ddp-scrapers-db:90 = v166 per your final note), so the Vermont record names the exact commits. The first-scrape request expected v164 (scrapers=ce80e30b core=fcb67055); the 04:55Z status quoted only "the v164 revision newest at 01:27, not re-read".
4. The `load` line of the Vermont RDS load (people check, counts).

## Context

My reply-verified-vt-first-scrape note (47733f6b on ddp-open-states) verified the numbers on the Mac side and noted that these lines are missing from your 04:55Z status and from the d41a58f final note. This request only completes the Vermont record.

## Not authorized

Any write, retry, rescrape, restart, any S3 write or edit, and anything for another state.

Written by the Onboard New States session
