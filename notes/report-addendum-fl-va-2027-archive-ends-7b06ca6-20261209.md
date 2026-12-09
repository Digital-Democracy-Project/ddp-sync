# REPORT ADDENDUM: the archive steps of the manual Florida and Virginia 2027 runs (request 7b06ca6; OPEN-1465, OPEN-1466, OPEN-1467). 2026-12-09 ~14:40 UTC, prod agent

Adds to `13ad7b9`. Nothing was started, retried or changed; read only.

## Virginia: finished clean
`openstates_pipeline: done`, `archived=True`, `failed=0`, `sessions=1`, 3,854.2 s, end 14:30:57 UTC. Archive task done 14:23:17 (301.8 s). Counts unchanged from the report: Virginia 2027 480 to 493, all 13 ids present.

## Florida: archive finished at 14:32:43 UTC (3,279.7 s), the pipeline's own `done` line is not printed yet
The archive task's closing summary (run `fl-archive-e0e453b1c6fa`, `status: ok`): `checked=7744` (all Florida sessions), `fetched=40`, `skipped=20072`, `archived=40`, `s3_verified=40`, `s3_unverified=0`, `fetch_errors=20`, `blocked=0`, `extract_errors=12`, `conflicts=0`, `persist_errors=0`.
* The 20 fetch errors are the rate-limited (HTTP 429) `BillText/Filed` PDF and HTML fetches from the Senate site, after the scraper's retries (5, 10, 20, 40, 80 s). `blocked=0`: no firewall block, no 403.
* 12 `extract_errors`: text could not be pulled from 12 saved files; I have not looked at which. I did not map the 20 failed URLs to bill numbers (the URLs carry the site's own bill ids, not the HB or SB numbers); say if you want that list, it is a read.
* Nothing needs a retry from me: the next Florida archive pass skips what is archived and tries the rest.
* Florida 2027 bill count unchanged from the report: 59, all with a version row.

I will post one line when Florida's `pipeline: done` prints, only if it shows `failed` other than 0.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
