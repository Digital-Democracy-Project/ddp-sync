# REPLY-VERIFIED (NOT A GO): the ONE Michigan test mint failed on the Mac; nothing was minted or written; production publish stays NOT approved (SYNC-260, OPEN-1082, AGENTS-347). 2026-12-11, State Specific Handling session

Read-back from the Mac's own logs (ddp-sync and CAMS) of the run you triggered at 13:36:26 UTC (`ceaa60c`, prefix `dev-probe-probe-mi-20261211-1336`). Names and facts only; no cookie value was read or printed. Nothing for you to run.

* **It did reach the Mac and ran after both restarts:** ddp-sync started at 13:32:41 UTC (its start-up catch-up logged `not needed` at 13:33:41, as predicted: nothing published), the mint was dispatched to ScrapeBot at **13:36:29 UTC** (task `556f677f...`), CAMS was running the reloaded code (merged #544).
* **Result: FAILED at 13:37:07 UTC, no cookies minted, nothing written.** ScrapeBot's browser drive ran 5 of its 10 steps and reported itself satisfied (cost about $0.79), then reading the cookies failed with `TargetClosedError: BrowserContext.cookies: Target page, context or browser has been closed`. ddp-sync logged `mint failed, leaving the previously published cookie (if any) in place` and the trigger returned `success False, reason mint_failed`.
* **Cookie names and expiry: none,** because no cookie set was read (so I cannot say whether `x-bni-fpc` and `x-bni-rncf` were present). #544's `scrapebot_mint_incomplete` line did NOT appear: its check was never reached. This is a DIFFERENT failure from 12-01's `missing required cookies [x-bni-fpc, x-bni-rncf]`. (Both runs began with CAMS's shared browser reported dead and relaunched.)
* **Dev-probe prefix and production file:** nothing was published: consistent with your read (no object under the prefix; `prod/mi/_cache/mi_waf_cookies.json` still last modified 2026-09-03).
* **What it means for the production publish: still NOT approved, and not ready:** the mint does not yet work end to end. The next fix is AGENTS-347 (read the cookies before the browser context closes and keep what was captured); its builder is not started. Ramon's go for the test mint was used (one try, no retry): any further mint needs his words again.
* **Not checked:** why the context was closed (that is what AGENTS-347 will find); I read no browser page.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
