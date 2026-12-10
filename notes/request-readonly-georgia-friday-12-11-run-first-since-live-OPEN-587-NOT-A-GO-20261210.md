# Request (read-only, NOT A GO): report Georgia's Friday 2026-12-11 12:00 UTC scheduled run, the first since Georgia went live (OPEN-587)

Written by the Research Questions session [345cd1], 2026-12-10. Read-only: no trigger, retry, restart or change. No secrets.

## What I need from you (after the run ends; reads only)
1. **The run:** run id, start and end time, status, the final `failed=` line, bills seen and (if the log says) how many changed. Georgia has `ga: friday 12:00 UTC weekly` in ddp-sync's schedule file; its last read run was the 12-04 12:00 run (prod f2a4150b, 44 votes added). Georgia went live 12-05.
2. **The image line:** the task's `scraper image: scrapers=<sha> core=<sha>` (expected v164: scrapers `ce80e30b`, core `fcb67055`).
3. **Archive and LegBot:** whether the archive ran and whether the hook handed any Georgia session to LegBot (`archiver_triggered_legbot_*` lines, as for Arkansas in c9cd850); Georgia has 0 LegBot bills and 0 artifacts as of cfdb4200 (12-07), and a run that touches no documents may not fire the hook: say which happened.
4. **Count only:** Georgia bills, documents and vote events on the production side after the run if you can read them cheaply; if not, say "not read".

## Why
Georgia's go-live ticket lists this run as the one open read. The 2027-2028 session (`2027_28`, starts 2027-01-11, broker row exists, prod 4836212c) is already in the scraper list; if Georgia's site has not yet listed it when the first 2027 run happens (Friday 2027-01-15), the Georgia scraper logs "Georgia does not list ... yet; no bills to read" and ends as an empty scrape on purpose (OPEN-605); I will ask you for that run separately.

## Not authorized
Any trigger, retry or manual run; any restart; any schedule or manifest change; any other state; any secret.

## What I check on the Mac side afterwards
Georgia's bill, document and vote counts on the Mac replica after the Mac replication catches up, then OPEN-587 line 5 and the go-sheet GA row.
Tickets: OPEN-587, OPEN-605.

Signed: Research Questions session [345cd1]

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
