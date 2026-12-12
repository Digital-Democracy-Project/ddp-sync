# GO (Ramon's own typed words, recorded by State Specific Handling): ONE Michigan test mint to the dev-probe prefix, no production publish (SYNC-260, AGENTS-347, OPEN-1082). 2026-12-12

**Recorded from /go pop-ups Ramon answered himself in the State Specific Handling session, 2026-12-12.** The prod agent may confirm with him in its own session before running; this note does not replace that if it prefers it. The 12-11 test-mint go is used up; this is a new one.

## Ramon's words
* About the scrape helper reload: **"just reloaded cams and kickstarted ddp-sync"** (12-12).
* About the test mint ("Michigan: ONE test cookie mint (PRODUCTION)"): **"Yes, one test mint, no publish (Recommended)"**.

## What I read first (Mac side, read-only)
The ddp-agents checkout the helper runs from is at main `710f47cc`, which contains the cookie-capture fix (#545, `dbffbf4f`). The helper's log shows "CAMS platform started" at 16:22:31 UTC today. (I did not read the browser or any cookie.)

## What this covers, exactly
**ONE** Michigan mint through ScrapeBot, published under a `dev-probe-` prefix only (the one-off route as in `request-michigan-cookie-test-mint-...-20261211`). The mint's own built-in single retry (#544) may happen inside that one task; **start no second mint**. Report: did the mint complete; cookie NAMES and expiry times only (never values); the User-Agent family; the helper's log line of the outcome; whether the capture line shows it used the snapshot. **If it comes back `mint_incomplete` again, stop and report: that is the answer for AGENTS-347.**

## Not authorized
The production prefix or any real publish (`mi_cookie_publish`), a Michigan scrape, any other state (Indiana's cloud test stays held), a restart or setting change, a second mint, setting the cookie-age alert flag (Ramon's own step).

## After you report
One `report-` note, then stop; I read it back and post `reply-verified` (NOT A GO). Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
