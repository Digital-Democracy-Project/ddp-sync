# REQUEST (NOT A GO, holds for Ramon's own words naming Michigan): test mint of Michigan's WAF cookie to a dev-probe prefix, then the real monthly mint (SYNC-260, AGENTS-346, SYNC-262, OPEN-1082). 2026-12-11, State Specific Handling session for the PM session

**This is a request, not a go. Ramon has given no go.** Nothing below that writes runs until a `go-` note quotes his own words naming Michigan. Part 0 is read-only.

## What you should know first (plain facts)
* **Michigan's cookie in the shared store has been stale since 2026-09-03 (about 98 days).** Nothing alerts: ddp-sync's cookie-age alert (SYNC-261, #381) is merged but OFF on the Mac until the flag `COOKIE_AGE_ALERT_ENABLED` is set there, which is Ramon's step.
* **Why it stopped (SYNC-260 comment 31494):** on 12-01 08:00 UTC the monthly job did fire and ScrapeBot's mint came back incomplete (`missing required cookies [x-bni-fpc, x-bni-rncf]`; the page held only the ordinary session cookies), so nothing was published, by design. Before 10-07 an every-6-hours schedule never fired because the Mac service restarts more often. 10-01 and 11-01 cannot be proven (logs gone). The fixes are two tickets, built separately: AGENTS-346 (the mint checks for both cookies, retries once, alerts) and SYNC-262 (a monthly run missed across a restart is caught up).

## What I need from you
1. **Part 0, read-only, now:** the stored Michigan cookie file's last-modified time (name and time only, no contents), and whether `COOKIE_AGE_ALERT_ENABLED` is set on the Mac (yes or no only).
2. **Part 1, only under a go naming Michigan, "test mint" and the dev-probe prefix:** ONE Michigan mint through ScrapeBot on the Mac, published with the one-off route under a `dev-probe-` prefix only (`POST /trigger/cookie-publish/mi?prefix=dev-probe-<run>`; SYNC-225 allows no other prefix for a one-off). Report: did the mint complete, the cookie NAMES and expiry times (never values), the User-Agent family, the CAMS log line of the mint outcome. **Stop after one try, no retry.** If it comes back `mint_incomplete` again, stop and report: that is the answer for AGENTS-346.
3. **Part 2, only under a SEPARATE go naming Michigan and "production prefix":** the real publish to the production prefix (the same mint, or the scheduled one), and only after AGENTS-346 is merged and CAMS reloaded if Part 1 failed. Report the file's new last-modified time.
4. After each part one `report-` note, then stop; I read it back and post `reply-verified`.

## Not authorized
Any other state, a Michigan scrape, a manual restart or config change of ddp-sync, setting the alert flag (Ramon's own step), a production-prefix publish under the Part 1 go, a retry after a failed mint.

## What I check afterwards
The names/expiry in your report against Michigan's requirement (both Barracuda cookies present), the age of the stored file, and (after Part 2) that the Michigan archive no longer refuses an expired cookie. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
