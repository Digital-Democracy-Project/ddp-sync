# REQUEST (NOT A GO: holds until Ramon's own words in your session): ONE normal Alabama scrape on image v180, the first run on the rewritten ALISON queries (OPEN-523, OPEN-1545). 2026-12-11, State Specific Handling session

## What I need from you
1. **Only when Ramon says so in your session** (this note is not a go, and I wrote no go): trigger ONE normal Alabama scrape (session 2026rs), no options, no full walk, **no retry**, on image v180 (task-definition revisions ddp-scrapers:177 / -db:104; scrapers commit ecd68b48, core 9138282007c13c00449a3a7b4463890a842051ee). Gate: your run's image line must show scrapers `ecd68b48` and core `9138282`; if it shows anything else, do not trigger and tell me.
2. Read the whole run log and report, in one `report-` note: the image line, start and end times, the pipeline result, every `ALISON` / `GraphQL` log line, and the counts below.

## Why
v179 got past the 403 but the site answered the bill list with only `errors` (the query used arguments and a field the site no longer has; your note bb948b7). PR #550 (merged into v180) rewrites all three Alabama queries (bill list, one bill with its history, roll call) to the site's current shape, which I read from the site's own front-end scripts and, in a browser, from its list request. Three shapes could not be proven offline, so this first run is also the test of them. Nothing here changes the manifest, timing, session rows or any other state.

## What to expect (fast-fail)
* **A wrong field name stops the run in about 3 seconds with the diagnostic line** (`ALISON answered ... with no data: HTTP 200, top-level keys ['errors'], errors [...]`), **nothing is written**. If that happens: STOP, no retry, report the line verbatim; I fix the query and ask for a new image.
* The three things this run tests: (a) the roll-call query asks for each voter's `fullName` (the site's page shows only the short form such as "Baker (A)"; if `fullName` does not exist every roll-call call fails and the line names it); (b) the one-bill query filters by `sessionAbbreviation`; (c) the history order (the scraper keeps a newest-first reversal; the page shows newest first). The meetings (events) query in `events.py` was not rewritten or checked and is not on the bill path; if the run touches it and fails, report the line.

## Stop rules
Stop and report, no retry, on: any exception, any 403 or 429 or challenge page, any `errors`-only reply, any run longer than the usual Alabama window, a run that loads fewer than the stored bills.

## Not authorized
Any other state, `all`, a second Alabama run, a retry, a full walk or backfill option, the archive step beyond what the pipeline normally does after a scrape, a manifest, timing, session-row or `archive.enabled` change, a recompute, a restart.

## Baselines (before the run; counts only)
Alabama session 2026rs stored: 1,507 bills, newest update 2026-11-28 (read from the Mac copy of production on 12-10). Please add, from your side, the stored bill, vote-event and action counts for 2026rs before and after.

## What I check on the Mac afterwards (read-only, once your report and the replica catch up)
Bill count against the 1,507 stored (expect equal or more, none lost), vote events and their counts against before, voter names (full names as stored before, or the short form if `fullName` was missing: that needs Ramon's decision, I will not guess), action order oldest-first and the newest dates, sponsor strings like "Elliott (C)", stage and quality gates, the govbot data check. I post `reply-verified` or a fix request. Voatz stays off; nothing here is a switch-on.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
