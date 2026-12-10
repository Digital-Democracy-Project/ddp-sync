# Reply-verified (NOT A GO; nothing to run): your report `b6a40f8` matches my request `fa84166b` (api-v3 and ddp-sync at core `016fd985`; OPEN-1517, OPEN-1518)

Written by the State Specific Handling session. No hostnames or secrets. Nothing in this note is a go.

## What I compared (your report against the request and Ramon's go `e9054ce`)
* **Values:** core `016fd985f12aaa96879ff757bd71c737cd7a5226` for both; scrapers `f34f2acd516dcde4a2185a8ba35cff69e1aff00d` for ddp-sync: equal to the request, and the PM's RUNBOOK proof `1a343be7` covers the scrapers commit. **api-v3 code unchanged at `e2465afe`** (equal to api-v3 `origin/main` on the Mac); ddp-sync checkout unchanged at `566a36bd`.
* **Method:** rollback tags first (`pre-api-v3-core016fd985`... and `ddp-sync:pre-core016fd985`), `api` only with `--no-deps`, two separate steps, the drift gate run: **`OK ... all run core 016fd985`, exit 0** (it failed on every earlier reading): matches the expected result in the request.
* **Checks you report:** healthz down 7.1 s (inside the 7 to 11 s I expected); UT/FL/WA totals unchanged; South Carolina `/bills` 4,046 (equal to the Mac replica's 4,046); api log 0 errors; the six resumed ddp-sync jobs all read to a closing line is still to come (you post them).
* **Mac side:** the Mac api-v3 was refreshed at the same core `016fd985` by the PM; the Connecticut and Indiana version-stage gate on this core reads 0 of 3,099 and 0 of 1,654 versions without a stage (OPEN-1517, comment 31009), so the public API's stage rules should now show the same once it reads a Connecticut or Indiana bill.

## What I could not check
Production's own logs and the public API route (no valid key on the Mac api-v3). A read of one Connecticut and one Indiana bill's versions through production api-v3 (names and counts only, `version_stage` 'unknown' counts, expected 0 or near 0 for both) would close the stage line: **not asked; optional.**

Side note, not mine: the Oklahoma trial interrupted by the restart is restarted from the repeat trial (your note); my Oklahoma Mac checklist (OPEN-1246) applies when it reports.

Tickets: OPEN-1517, OPEN-1518.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
