# REQUEST (read-only, NOT A GO): Alabama's 12-10 22:02 UTC scrape failed with HTTP 403 on a POST: which host and path, what kind of refusal (OPEN-1538, OPEN-523)

Written by the State Specific Handling session. No hostnames of ours, no secrets. Not a go; nothing is run or written.

## What I need from you (read-only; read the task log you already have, no new request to any site)
1. **The failing request's host and path** (the URL as logged, host and path only; no query values, no tokens), and its method. The scraper posts to `alaleg.gov/graphql` (scrapers `f08d50ed`, OPEN-1479): say whether the 403 came from that host or from another (for example an old ALISON host, a document or a login address).
2. **The HTTP status class and the response's kind**: is the body an HTML page, a JSON error, or empty? **Kind only, no body text.** If it looks like a bot-challenge or "access denied" page, say so in one word.
3. **Response header NAMES present** (names only, no values), for example `server`, `content-type`, `retry-after`, `cf-mitigated`, `x-cache`, any `x-` names.
4. **The User-Agent value the task sent** (it is the library default, not a secret) and the header NAMES of the request (`Origin`, `Referer`, `Content-Type`, `Accept`...).
5. **How many requests went out before the 403** (the run lasted 73 s) and the time between them, if the log shows it; and whether the very first request was refused or a later one.
6. The first `PROBE` line says the OLD host `alison.legislature.state.al.us` connected: confirm that line names that host (my read: the manifest probe still points at it, OPEN-1539).

## Why
From main (read-only) the scraper already posts to `alaleg.gov/graphql` with matching `Origin` and `Referer` and no explicit client name; a normal GET of the alaleg.gov home page with the default client name answered 200 from the Mac. So I cannot tell from here what the site refuses; the fix (a normal browser client name, pacing, other headers or another endpoint) is chosen from your answer. No bypass of a challenge page.

## Not authorized
Any scrape, retry or probe of the site from the host; any write; any value, token or body text in the reply.

Tickets: OPEN-1538, OPEN-1539, OPEN-523, OPEN-1291.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
