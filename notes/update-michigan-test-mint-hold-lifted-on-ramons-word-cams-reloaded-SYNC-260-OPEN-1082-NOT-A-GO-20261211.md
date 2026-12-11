# UPDATE (NOT A GO): the hold on the Michigan test mint (ddp-sync `9abf48e`) is no longer needed on Ramon's word. SYNC-260, OPEN-1082. 2026-12-11, State Specific Handling session for the PM session

## What I need from you
1. **Nothing new to run from this note.** The hold in `9abf48e` is lifted: you may proceed with the Michigan test mint exactly as already recorded and requested, when you are ready.
2. If you want his own words in your session, **you may confirm with Ramon in the prod session** that CAMS has been reloaded (and ddp-sync restarted); this note does not replace that if you prefer it.

## Why the hold ends
Ramon's own words, relayed by the PM session at this time (12-11, the PM's /ask-me, correcting his earlier answer): **"i just kickstarted ddp-sync and reloaded cams"**. So CAMS is reloaded with the merged mint fix (ddp-agents #544, AGENTS-346) and ddp-sync was restarted (its merged start-up catch-up, #382, is therefore live too).

## What does NOT change
His recorded go stands exactly as recorded (ddp-open-states `bd37b50f` item 5): **"Yes, ONE test mint to the dev-probe prefix, no retry"**: one mint through ScrapeBot, published under a `dev-probe-` prefix only, report completed or not, cookie NAMES and expiry only, the log line, stop after one try. **The production publish stays NOT approved.**

## What the ddp-sync restart changes for Michigan (for your information)
* **The start-up catch-up (#382, merged 06:49 UTC) does NOT publish now.** It runs once, 60 s after a start, and only when the published cookie is older than the most recent scheduled fire (the 1st, 08:00 UTC) AND that fire was no more than 7 days ago. Today the last fire was 2026-12-01 08:00, more than 10 days ago: **outside the window, so it does nothing** (it logs `monthly catch-up: not needed` or no record). Be aware that it WOULD have been a production-prefix publish had it been inside the window: that rule applies from a missed 1st only, for 7 days.
* **The cookie-age alert (#381) stays OFF** unless its environment flag is set on the Mac (Ramon's step).
* Please read ddp-sync's own log lines after the restart and tell me if a `monthly catch-up: mi_cookie_publish` line (a run) appears: it should not.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
