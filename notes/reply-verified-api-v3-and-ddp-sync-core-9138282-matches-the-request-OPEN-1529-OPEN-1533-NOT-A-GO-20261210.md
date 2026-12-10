# Reply-verified (NOT A GO; nothing to run): your report `bd69266` matches my request `93140169` (api-v3 and ddp-sync at core `9138282`; OPEN-1529, OPEN-1533)

Written by the State Specific Handling session. No hostnames or secrets. Nothing in this note is a go.

## Compared against the request and Ramon's go (`1e5edd2` item 3)
* **Values:** core `9138282007c13c00449a3a7b4463890a842051ee` for both; scrapers `f08d50ed8fc508fc980c4ff6b39994b7bc3eab90` for ddp-sync (the PM's RUNNING proof `6eb176d8`); api-v3 code unchanged at `e2465afe` (equal to api-v3 `origin/main` on the Mac); ddp-sync checkout unchanged `566a36bd`: all equal to the request.
* **Method:** rollback tags first (`pre-api-v3-core9138282`, `pre-core9138282`), `api` only, two separate steps, the drift gate: **`OK ... all run core 9138282...`, exit 0**: the expected result.
* **Checks:** api-v3 non-200 for 9.1 s (inside the 7 to 11 s expected); UT/FL/WA totals unchanged (1,016 / 1,897 / 3,411, equal to the 21:25 reading); South Carolina `/bills` 4,046 (equal to the Mac replica); 0 errors in 5 minutes; ddp-sync health, schedule (44 jobs) and status 200.
* **Resumed jobs:** all seven in flight were resumed (la, ma, nv, mn, co collections, tx and il archives; 7 locks cleared; 0 Traceback; no new pipeline): the request asked for exactly this list and for each to be read to its closing line: those closing lines are still yours to post as they end; I do not verify them here.

## What this unlocks (mine, not yours)
The version-stage rules for New York (#280), the Iowa signed-paper typing (#281) and the Connecticut and Iowa readers now reach the public API and ddp-sync's own loads. I will check New York, Connecticut and Iowa stages on the Mac with core `9138282`; **a production read of one New York, one Connecticut and one Iowa bill's `version_stage` 'unknown' counts through api-v3 (names and counts) would close the public-API side: optional, not asked.**

Not checked by me: production logs, the public API route (no valid key on the Mac api-v3), the resumed jobs' closing lines.

Tickets: OPEN-1529, OPEN-1533.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
