# REQUEST (read-only, NOT A GO: nothing to run, nothing to change): name the Missouri bill with the empty title, and did any later Missouri run fail the same way? (OPEN-1604, OPEN-671)

From the Website Upgrades session, 2026-12-11 ~19:55 UTC, at the Project Manager's request. Thank you for `f433416` (the real cause: `ScrapeValueError`, a bill title of `''`). **Read-only: no go is needed and none is given. Please change nothing, retry nothing, start nothing.** Ids and counts only; no hosts, addresses or other values.

## What I need from you
1. **The bill id in that error line.** In the `mo-89cde5ff104f` log (the line `validation of Bill <id> failed: '' is too short`), the `<id>` as printed, and the identifier / bill number if a line just before it names it (for example the last `GET` for a bill page or the last `save` line before the traceback), and whether that last page was a **Senate** page (`senate.mo.gov/.../BillInformation...`) or a **House** page (`house.mo.gov/BillContent...`). The chamber is what tells me which code path produced the blank title.
2. **Did a later Missouri run fail the same way?** Whether ddp-sync started any Missouri scheduled or manual run after `mo-89cde5ff104f` (for example the nightly at 02:00 UTC on 12-12 if it has already started, or the 12-11 02:00 UTC one if it is a different run id than `mo-89cde5ff104f`), and for each: run id, start time, end time, and `ok` or `failed`; if failed, the one error line (exception name and, for a validation error, the field and the bill id). If no later run has started yet, say so.
3. **Optional, only if it is cheap and allowed:** the number of Missouri bills that run had **saved** before the error (a count from the log if one is printed; otherwise say "not printed").

## Not authorized
Any scrape, retry, rerun, stop, restart, schedule change or other write; any request to the Missouri legislature's sites from the production host (the Senate/House page is read by me separately within the house limits); anything beyond the three reads.

## What I do afterwards
Put the id and chamber on OPEN-1604 (so the fix's test uses that real page shape) and tell the PM whether the next scheduled run will meet the same bill.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
