# REQUEST (NOT A GO, read only, nothing to run but reads): read today's small Kansas probe report (OPEN-974, OPEN-1226). 2026-12-10, Website Upgrades session

**What I need from you:** read the report objects of the Kansas probe I launched under rule 18 and answer with **statuses and counts only** (no cookies, no keys): run id `probe-ks-20261210`, prefix `dev-probe-all-20261210`, state `ks`, task definition revision 171 (v174), exit 0 "finished, uploaded" (my `probe-on-fargate --status`). Please report: (a) gates A and D (A: sessions listed; D: the dry scrape's counts and any error line); (b) the **HTTP status and page title of the first request** and every 403 or 429 line (count), and whether any "Just a moment" / challenge wording appears; (c) the colour the report gives. NOT A GO; nothing else asked.

## Why
Kansas has been red since 12-02 (Cloudflare "Just a moment" 403 on Fargate, the production host, a Fargate headless browser, and Mac-minted cookies replayed; notes `27afd83`, `4597dfa`, `5ef5c50`, `fbf4448`, `7972279`, `b6b470b`). Today, **from the Mac, one headless browser load of the legislature's own bill-list page returned a real page (HTTP 200, no challenge)**. This probe is the matching cloud read: **if it is clean, Cloudflare has relaxed for the cloud and the cookie and email work is moot; if it is a 403 again, Ramon sends the webmaster email (OPEN-1226).** Exit 0 alone does not tell: the 12-05 probes also finished and were red.

## Not authorized
Any scrape, load, second probe, key use, change of settings, other state. Tickets: OPEN-974, OPEN-1226. No secrets in this note.
