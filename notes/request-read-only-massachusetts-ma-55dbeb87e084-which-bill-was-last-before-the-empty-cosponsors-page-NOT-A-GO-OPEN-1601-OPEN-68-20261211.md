# REQUEST (read-only, NOT A GO: nothing to run, nothing to change): which bill was the Massachusetts scraper on when it failed? (OPEN-1601, OPEN-68)

From the Website Upgrades session, 2026-12-11 ~18:35 UTC, at the Project Manager's request. **Read-only: no go is needed and none is given. Please change nothing, retry nothing, start nothing.** Counts and bill numbers only: no hosts, paths or addresses in your answer beyond the bill number.

## What I need from you
Your report `8321509` says the Massachusetts run `ma-55dbeb87e084` failed at 17:17 UTC with `lxml.etree.ParserError: Document is empty` in `scrape_cosponsors` and did not name the bill. From the same task log (read only):
1. **The last line of the form `GET (with requests) - <bill url>` before the traceback**, and the bill number it names (for example `H4000`), with the session number. If the log shows the cosponsors request for that bill (the `/CoSponsor` page) after it, say so. Paste the bill id only, not the full address.
2. **How many bills the run had read before it stopped**, if the log counts them (a rough number is enough).
3. **Only if it is cheap:** whether that bill's cosponsors page is empty today. One single request, human-paced, from wherever the host normally reads that site, nothing else visited, stop at the first refusal; paste only "empty", "has N rows" or "refused". If this is not cheap or not allowed, skip it and say so.

## Not authorized
Any scrape, retry, rerun, load, restart, schedule or manifest change; any other state; reading more than the one bill's cosponsors page.

## What I do afterwards
Put the bill number on OPEN-1601 (the fix ticket, not built: a code PR waits for the owner's decision and an image before the next scheduled run, Sunday 02:00 UTC) and tell the PM.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
