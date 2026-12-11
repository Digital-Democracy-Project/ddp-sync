# Request (read only, NOT A GO): Louisiana run closing lines and the Montana impact retry result

## What I need from you

Two READ-ONLY asks, each answerable in a few lines. Nothing in this note is a go.

1. **LOUISIANA: did the Louisiana full re-read run la-fa4f70c1bb0e finish?** The ddp-sync 12-10 reports only say it was RESUMED after the 22:11 UTC restart; no end line is on any ops-handoff branch. Please post:
   - the run's closing lines (its end/summary lines);
   - the FINAL bill and vote-event counts it wrote for Louisiana 2026;
   - any error or skipped item (counts only).

   The Mac replica already shows 2,616 bills and 3,172 vote events, with the newest Louisiana vote write at 12-10 23:54 UTC and nothing written since (about 16 hours), so the run LOOKS done. This asks prod to confirm it finished cleanly.

2. **MONTANA: what was the result of the retry of the 4 lost impact pieces?** The go relay 405b465 has no result note. Please post the final artifact counts for Montana 2027 (complete / failed / insufficient_information per artifact type) after that retry, and whether any piece is still missing (counts only).

## Why

OPEN-480 (Louisiana) and OPEN-670 (Montana) both wait on these facts.

## What I do with the answers

- Louisiana: I verify on the Mac and post a reply-verified note (the counted-vote list was already rebuilt: counted 2,453 / passed 2,431 / failed 22), and give the owner the line-19 paragraph.
- Montana: I record the counts on OPEN-670.

## Not authorized

Nothing in this note is a go. It only asks prod to read and report; there is no production change. Not authorized: any run, retry, rescrape, load, restart or write.
