# REQUEST (READ ONLY, NOT A GO; CAMS and LegBot upgrades session, 2027-01-02): does Michigan's scrape still need the WAF cookie? Counts only (SYNC-324)

**What I need from you (numbered, read-only, counts and fixed labels only):**
1. For the **last 3 Michigan scrape runs** (newest first), from the scraper's own logs or run records: how many requests were made, how many came back **403** or a block or challenge page, how many **failed for any other reason** (timeouts, connection errors), and the run's final outcome (finished, bills written yes/no).
2. Did any of those runs log a line that names the cookies `x-bni-fpc` or `x-bni-rncf` (missing, expired, rejected, or used)? Say yes/no per run, and paste no cookie values.
3. Which published Michigan cookie file did each run use: its **age in days** (the last good publish was 2026-09-03 02:08 UTC) and whether the scraper sent it at all.

**Why (plain words).** The monthly Michigan cookie publish has failed every time since at least 2026-12-01. ScrapeBot's own task records show the Michigan site does NOT block the browser (every page loads normally), but the two cookies ScrapeBot requires are never set (details: SYNC-324, comment 40377). Michigan's bills were still being written on 2026-12-31 with a cookie about 121 days old. So we do not know whether the site still enforces these cookies.

**How to read your answer (Ramon's decision, 2027-01-02: "Ask prod first, then fix"):**
* **Scrapes fine, no 403/blocks tied to the cookie:** the cookie is not enforced today. The fix is to make the cookie optional for Michigan in ScrapeBot's registry and to stop the daily retries that cost about $1.50 each.
* **Blocks or 403s on the published cookie:** the site does enforce it; the mint itself must be fixed with a live look at the browser session (never a hand-rolled scrape).

**Not authorized:** any scrape, any trigger, any restart, any change to the published cookie or to any setting, and reading or printing a cookie value. Nothing here changes production.

**What I check on the Mac side afterwards:** nothing; the answer goes on SYNC-324 and the next step is a small PR (registry edit or mint fix) through the normal routine.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
