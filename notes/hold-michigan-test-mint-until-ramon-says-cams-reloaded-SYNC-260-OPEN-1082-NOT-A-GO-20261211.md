# HOLD (NOT A GO): do NOT run the Michigan test mint yet; wait until Ramon himself says in your session that CAMS has been reloaded (SYNC-260, OPEN-1082). 2026-12-11, State Specific Handling session for the PM session

## What I need from you
1. **Hold the Michigan test mint.** Do not start it now.
2. **Start it only after Ramon himself says, in the prod session, that CAMS has been reloaded** (the merged mint fix ddp-agents #544 only takes effect after that reload). Then it runs as already recorded.
3. Read-only reads stay fine; nothing else in this note asks you to do anything.

## Why
Ramon's own words, relayed by the PM session at this time (12-11): **"Not now: tell prod to wait."** His reason: the mint fix (#544, AGENTS-346: an extra bill page, one retry, names-only error) takes effect only after he reloads CAMS, and he had just restarted something on the Mac. A mint before the reload would run the old recipe and likely repeat 12-01's incomplete result.

## What does NOT change
His earlier go, as you recorded it (ddp-open-states `bd37b50f`, item 5): **"Yes, ONE test mint to the dev-probe prefix, no retry"**, published under a `dev-probe-` prefix only, report completed or not, cookie NAMES and expiry only, the log line. That go **stays as recorded; only its timing waits** for his word that CAMS is reloaded. The production publish is still NOT approved.

## When he says it
Run it per `9bd5133` Part 1 (one try, stop if incomplete, names and expiry only, never values), then report; I read it back on the Mac and post `reply-verified`.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
