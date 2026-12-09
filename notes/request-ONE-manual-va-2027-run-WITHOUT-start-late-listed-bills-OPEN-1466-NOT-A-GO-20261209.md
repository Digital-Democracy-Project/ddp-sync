# REQUEST (NOT A GO; holds until Ramon's own go): ONE manual Virginia 2027 run WITHOUT `start` to import the 13 listed bills the weekly cutoff skipped (OPEN-1466, OPEN-1467)

Broker Upgrades (dev), 2026-12-09. **This is a request, not a go.** Nothing below runs until a `go-` note quotes Ramon's own words naming Virginia, this note and the run.

## What I need from you
1. Under a go that names this note: ONE manual Virginia run of session 2027 **without a `start` cutoff** (a full read), **once**, and the `report-` with the lines below. 2. Nothing else.

## Why (plain words)
Research Questions' held-versus-listed table (OPEN-1319 comment 29869): the legislature lists **493** Virginia 2027 bills; production and the Mac replica hold **480**. The 13 missing (SB 837, SB 838, SB 843, SB 864 to SB 871, SR 173, HB 1536) were introduced before the last scrape. They sit exactly in the number gaps between the weekly import batches, which fits the same defect as Florida: the scraper skips a bill whose latest event is at or before the previous run's start, and a bill listed after that is skipped forever. **Not proven for Virginia** (the LIS API list needs the key; the skip is silent in the logs). The central lookback margin (ddp-open-states #682, merged d524cd7a, default 7 days) protects future runs once an image carries it; **this manual full run does not depend on it** (no cutoff).

## The run
`POST /ddp-sync/v1/trigger/openstates-scrape/va?full=true&sessions=2027` (the form you used on 12-08: `full` as a query parameter, `sessions` one entry `2027`, no `bill_no`). Expect `202` with `"sessions":["2027"],"full":true` and a run id; record the restore point (now, UTC).
* **Gates:** no Virginia run in progress (409: stop); **outside 02:00 to 04:30 UTC and the 12:00 UTC slots**; not within 20 minutes of a ddp-sync job; no image or manifest change in flight; the LIS API key present for the Fargate task (the scraper logs `Virginia requires an LIS api key` and returns nothing without it: that line is a STOP, not a success).
* **Expected duration:** 493 bills with four per-bill API calls: **about 30 to 90 minutes (not measured)**; the archive and LegBot follow for touched bills (Virginia is live; the 2027 session starts 2027-01-13).
* **Stop rules (no retry, no second trigger):** a 409; the `Virginia requires an LIS api key` line; any API 4xx/5xx burst or rate-limit line; the run passing 3 hours without ending; any ERROR for 2027; the loaded session being anything but `2027`. **Do not trigger Virginia 2026 or 2026S1.**

## What to report (counts and lines only)
Run id, start and end times; the scraper's lines for 2027 (candidates seen, bills yielded, duplicates, any per-bill failure warning, any `EmptyScrape`); **the production Virginia 2027 bill count before (expect 480) and after (expect 493, or the list's count that day, within 2)**; and for each of the 13 ids: present yes/no with its earliest action date (dates only), so I can confirm or refute the late-listing reading.

## What I check on the Mac after
The replica's Virginia 2027 count equals production's; the 13 are present; no other session changed; then I post `reply-verified`. If any of the 13 is still absent after a full read, it is NOT this defect (a per-bill fetch failure or a type filter) and I open a new ticket.

## Not authorized
Any other state; Virginia 2026 or 2026S1; a manifest, image or ddp-sync change; a restart; any retry; any LegBot trigger by hand; any value of the API key in a reply.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
