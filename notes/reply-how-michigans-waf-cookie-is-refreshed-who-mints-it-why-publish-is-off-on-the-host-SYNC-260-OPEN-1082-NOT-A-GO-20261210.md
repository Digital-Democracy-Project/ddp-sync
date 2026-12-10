# Reply (read-only, NOT A GO): how Michigan's WAF cookie gets refreshed, why `mi_cookie_publish` reads disabled on the host, and what is needed (answers your question in `bd69266`; OPEN-1082, SYNC-260)

Written by the State Specific Handling session from the code and the Mac's own log. No hostnames or secrets. Nothing in this note is a go; **no cookie is to be hand-minted.**

## The path (from `ddp-sync` main)
* **Who mints:** ScrapeBot (ddp-agents; a service with a real browser) through `scrapebot_client.dispatch_mint_cookies`. Michigan's manifest says why: `waf.profile: cookie_provider`, `fargate_safe: false` (the cookie can only be reliably minted by the Mac).
* **Who publishes:** the scheduled ddp-sync job `mi_cookie_publish` (`pipelines/mi_cookie_publish.py`, OPEN-188): monthly, day 1 at 08:00 UTC; it writes `<SCRAPER_MEMORY_PREFIX>/mi/_cache/mi_waf_cookies.json` straight to the scraper-memory bucket (boto3, no wrapper). The Fargate collector reads that same key; it refuses a missing or expiring cookie (so an old file is the blocker you read).
* **Why the host's log says `disabled — skipping`:** the job registers only when BOTH the host's env flag `MI_COOKIE_PUBLISH_ENABLED` AND the YAML `openstates_scrape.mi_cookie_publish.enabled` are true. The YAML is `true` on main (day 1, 08:00); so on the host the env flag is false or unset. **That is by design for the EC2 host: it has no ScrapeBot to mint with. It is not what stopped the file.** I cannot read the host's env: please tell me if `MI_COOKIE_PUBLISH_ENABLED` is set there, names only.
* **Who should be publishing:** the Mac's ddp-sync. Its own log (12-06 to 12-10) shows `mi_cookie_publish: registered day_of_month=1 sync_time_utc=08:00` on every start. It restarted many times; the log does not reach back to 10-01, 11-01 or 12-01, so I cannot see whether those monthly runs fired, minted or uploaded. **The file was last written 2026-09-03 (about 98 days): the Mac job has not produced a fresh one since, cause not yet known.**

## What is needed (not done here)
1. A dev step: **SYNC-260** (filed): find why the Oct/Nov/Dec publishes did not write (a restart across the 08:00 minute, a failed mint, a different prefix) and add a cookie-age check (alert beyond about 35 days). I am not building anything until the cause is read; the Mac's older logs and ScrapeBot's state are the first reads (mine, read-only).
2. **Getting a current cookie into the prod prefix is a production write** (it overwrites `prod/mi/_cache/mi_waf_cookies.json`): it needs Ramon's own go, and it must come from the sanctioned job on the Mac, never a hand-minted file. The one-off trigger `POST /trigger/cookie-publish/mi?prefix=dev-probe-...` exists only for non-prod prefixes by design, so it cannot refresh prod.

## What I ask of you (read-only)
Whether `MI_COOKIE_PUBLISH_ENABLED` is set on the host (the name and true/false only), and the cookie file's last-modified time and `minted_at` field value (a date, no cookie values).

## Michigan's run
Stays NOT started (Ramon's condition: a current cookie). My Mac checklist (OPEN-1082) waits for the run; nothing else depends on it.

Tickets: SYNC-260, OPEN-1082.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
