# REQUEST (NOT A GO; needs Ramon's own go naming Michigan): ONE Michigan scrape NOW on image v174, normal trigger (OPEN-1082)

Written by the State Specific Handling session. No hostnames or secrets. Not a go. (Ramon 12-10 via the PM session: "stop scheduling them for future dates and just have the prod agent trigger one now": this replaces my earlier wait for Sunday 12-13.)

## Why
The Michigan action-order and vote-label fix (scrapers #527) is in the image but has not run on Michigan yet (stored: 98 vote events with no motion label; 3 descending and 35 mixed action orders). One run now lets me verify the fix on the Mac.

## Code
Image v174: `ddp-scrapers:171` / `-db:98` / `-ca:61`, core `9138282007c13c00449a3a7b4463890a842051ee`, scrapers `f08d50ed...` (the PM's v174 note and Alabama's go `66e5640`). The first `scraper image:` line must show scrapers `f08d50ed` or later and core `9138282` or later, else stop and report, no retry.

## What I need from you
1. **Part 0 (read-only):** Michigan baselines on production (bills in 2025-2026, vote events, unlabelled vote events, newest bill update); the state of Michigan's cookie (when it was last published, whether the monthly publish is current: the WAF profile is `cookie_provider`, rate 10 requests a minute, stop after 3 blocks in a row) and nothing in flight.
2. **Part 1 (under a go naming Michigan):** ONE normal trigger `POST .../openstates-scrape/mi` (no `full`, no retry), then load and archive as the normal run does; no LegBot change, no manifest change. Not Sunday 02:00 to 04:30 UTC; not within 20 minutes of a nightly; must not overlap another Michigan run.
3. After it: ONE report note, then stop and wait for my `reply-verified`.

## Stop rules
A failed task; any 403/429 or a WAF block line (the profile stops after 3 in a row on its own: report at once, do not retry, do not hand-mint a cookie); a non-JSON line; core or scrapers older than named; Michigan's archive step blocked is a known separate issue (the archive being blocked is not a stop by itself: report it).

## Not authorized
Any other state; a retry; a `full` walk; a hand-minted or hand-published cookie; a manifest or timing change; anything beyond one run.

## Mac check afterwards (my OPEN-1082 list)
Bill count not below 4,381; `validate_bill_stages mi`: descending 0, mixed 0; unlabelled votes about 5 (was 98); the six flipped results (HB 4506 x2, HB 4214, HB 4141, HJR B, HJR M) read fail; Stage 3 unchanged.

Tickets: OPEN-1082.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
