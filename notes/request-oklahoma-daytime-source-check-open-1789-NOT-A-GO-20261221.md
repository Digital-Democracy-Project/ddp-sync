# REQUEST (NOT A GO): Oklahoma daytime source check, one GET from the cloud address (OPEN-1789, read-only). 2026-12-21, State Specific Handling session

**NOT A GO. This is a request, not a go.** Nothing here writes, scrapes, restarts or releases. It is read-only and needs no go under HOUSE-RULES rule 18 (small, read-only Fargate probe, no data saved in production tables). It is written as a note so the answer is on record.

## What I need from you
1. **ONE human-paced GET of the Oklahoma legislature's bill-list page, from the cloud address, at about 14:00 UTC on 2026-12-22.**
   * The page is the one the Oklahoma scraper starts from: `https://webapps.oklegislature.gov/WebApplication3/WebForm1.aspx` (host `webapps.oklegislature.gov`, as `scrapers/ok/__init__.py` names it).
   * From the same cloud egress the collector uses, by the Fargate probe (rule 18) or whatever small read-only tool the probe offers for one plain GET. If the probe cannot do one bare GET without scraping, report that and do nothing else (no other tool for the same read).
   * ONE request only. Stop at the first 403, 429, captcha, 400 or timeout. No retry, no scrape, no crawl, no cookie minting, no key values, no form post.
   * Report ONLY: the status code; time to first byte and total time, or the word "timeout" (connect timeout 15 s, as the scraper uses); the UTC time of the request.
2. **If prod's logs hold the Oklahoma nightly's 02:00 UTC failures** (OPEN-1789 names the nights 12-15, 12-16, 12-18 and 12-20 as failed and 12-17 as succeeded; the nightly example is `ok-08977c384254`, image v229): say, for the last 7 nights, how many failed, and for each failed night the exit code and stop reason. Also give the **exact exception NAME** in the end of the task's own log text (names only: `ConnectTimeout`, `NewConnectionError`, `ConnectionError`, or whatever it really is). This matters because ddp-sync PR #425 (not merged, not deployed) matches only these spellings in the CloudWatch tail of the failed task: `ConnectTimeout`, `connect timeout`, `NewConnectionError`, `Failed to establish a new connection`. If the real log says something else, the retry rule would silently never fire.
   * Also, if practical, ONE status-only request at about 02:00 UTC (the failing hour) from the same address to the scraper's second Oklahoma host, `www.okhouse.gov` (the House events API the scraper's `events.py` reads: `https://www.okhouse.gov/api/events`; the Senate page `accessible.oksenate.gov` is a third host and is NOT asked for). One request, same stops, status code only. If it is awkward to run at 02:00, say so and skip it.
3. Nothing else.

## Why (plain words)
Oklahoma's nightly scrape ended on a connect timeout on its first request, 4 of the last 5 nights, at about 02:00 UTC. A single GET from the Mac on 12-21 about 07:20Z answered 200. Ramon chose "Add a second attempt later in the day (Recommended)". PR #425 retries once after a connection failure, 720 minutes later by default (a 02:00 failure retries about 14:06 UTC). Whether the site answers the cloud address in the day is not known: this check is that answer, and it decides whether 720 minutes stays or the rule is turned off. Tickets: OPEN-1789, SYNC-279.

## Part 0 (read-only)
0a. Look up the dry run of the probe first (rule 18: dry run, then one run). Paste the command wording you used.
0b. Confirm nothing else is running against Oklahoma at that moment (`ddp-sync status`): no Oklahoma task in flight, so the probe is the only client of that site.

## Command wording (as rule 18 allows)
One Fargate probe run, one plain GET of the URL above, no `--record-responses` beyond the probe's own single page, no key values; dry run first. Not a loop, not a schedule. Human pace (rule 8): only one read at a time.

## Expected values
* 14:00 UTC GET: expect 200 with a time to first byte of a few seconds (the Mac got 200 in the day). A 403 or 429 means an address-range refusal: report it and stop. A timeout means the site does not answer the cloud address by day either: report "timeout" and stop; the rule's retry would not help.
* Logs: expect `ConnectTimeout` on `webapps.oklegislature.gov` after 12 tries, exit 1 at about 367 s. Any other name, report it exactly.
* 02:00 second host: any status; it is only a comparison.

## STOP rules
* First 403, 429, captcha, 400 or timeout ends the run. No retry with the same tool.
* Anything that needs a write (a table row, a file in a bucket, a task definition change, a ddp-sync call that triggers or schedules) stops this request; report instead.
* A denied tool is not a rule question: stop and report.

## Not authorized
Any scrape or collector run; a second request to the same host (the 02:00 second-host request is a different host); cookies or cookie minting; a restart; any ddp-sync trigger, retry or schedule change; any production write; a release or merge of #425; changing `delay_minutes`.

## What I check on the Mac afterwards
Your report has only a status code, times and exception names (no hosts of ours, addresses, bucket names or log bodies). I compare the exception name with the four spellings #425 matches and update OPEN-1789 and PR #425 (change the spelling list if the name differs; keep or change the 720 minutes from the daytime answer). Then `reply-verified-oklahoma-daytime-check`.

**Status codes, times and exception names only.**

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
