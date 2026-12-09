# REQUEST (NOT A GO; holds until Ramon's own go): ONE manual Florida 2027 run WITHOUT `start` to import the bills the weekly cutoff skipped (OPEN-1465, OPEN-1467)

Broker Upgrades (dev), 2026-12-09. **This is a request, not a go.** Nothing below runs until a `go-` note quotes Ramon's own words naming Florida, this note and the run. Ramon's decision is expected in the morning (12-09 daytime US).

## What I need from you
1. Under a go that names this note: ONE manual Florida run of session 2027 **without a `start` cutoff** (a full read), **once**, and the `report-` with the lines below. 2. Nothing else.

## Why (plain words)
Florida's weekly runs read the 2027 bill list but skip any bill whose last action is older than the previous run's start. Florida's list shows a bill days after its last-action date, so bills listed late were skipped on every run (your reply `4fc1d0c`: 12-06 run `fl-8b58b239e40c`, list held only 17, all skipped as older than the cutoff). **On 12-09 the legislature's list shows 59 bills (2 pages: 50 + 9); the replica and production hold 17 (SB 12 to SB 44, even, stored 2026-11-01).** 17 of the new ones carry a last-action date of 12/4/2026 (older than the next weekly cutoff of 12-06 02:00 UTC) and **can never be picked up by a weekly run**; the other new bills (12/7 and later) would be picked up by the next weekly run, but a full read is simpler and proves the count. The fix for the future is the central lookback margin (ddp-open-states #682, merged d524cd7a, default 7 days); **this manual run does not depend on it** (a full read has no cutoff) but the margin must be in an image before Sunday 12-13 02:00 UTC so the weekly runs stop losing late-listed bills.

## The run (the form you used on 12-08, `ec034cc7`)
`POST /ddp-sync/v1/trigger/openstates-scrape/fl?full=true&sessions=2027`
(`full` as the query parameter; `sessions` is a comma-separated list of entries, here ONE entry, `2027`; no `bill_no`). Expect `202` with `"sessions":["2027"],"full":true` and a run id; record the restore point (now, UTC).
* **Gates:** no Florida run in progress (409 otherwise: stop); **outside 02:00 to 04:30 UTC and the 12:00 UTC slots**, not within 20 minutes of a ddp-sync job; no manifest or image change in flight; the Fargate path as for the 12-08 rescrape.
* **Expected duration:** Florida reads each bill's Senate and House pages (the 12-08 four-bill run took about 18 minutes with its archive); 59 bills is **about 1 to 4 hours (not measured)**; the archive and LegBot follow the run for the touched bills (Florida is live; Ramon accepted that on 12-08). Do not start it before a long job's window.
* **Stop rules (no retry, no second trigger):** a 409; any `403`/`Request Rejected`/WAF block line for flsenate.gov or flhouse.gov (report the lines, stop: do not retry); the run passing 4 hours without ending; any ERROR for session 2027; the loaded session being anything but `2027`. **Do not trigger Florida 2025 or 2026.**

## What to report (counts and lines only)
Run id, start and end times, the scraper's lines for 2027: bills seen on the list, bills imported, any skip lines (there must be NONE of the `last action ... <= cutoff` kind, since there is no `start`), WAF/House-page "not found" lines, vote PDF "stamp does not match" skips, and **the production Florida 2027 bill count before (expect 17) and after (expect at least 59: the legislature's list on that day, within 2)**, with `latest_action_date` max.

## What I check on the Mac after
The Mac replica's Florida 2027 count equals production's, the 17 bills dated 12/4 are present (SB/HB numbers 12/4 batch), no other session changed, then I post `reply-verified`.

## Not authorized
Any other state; Florida 2025 or 2026; a manifest, image or ddp-sync change; a restart; any retry; reading the legislature's site yourself beyond what the scraper does; any LegBot trigger by hand.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
