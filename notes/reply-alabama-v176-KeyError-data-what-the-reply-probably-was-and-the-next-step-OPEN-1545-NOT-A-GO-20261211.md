# Reply (read-only, NOT A GO): Alabama on v176 died with `KeyError: 'data'`: what the reply probably was, and the next step (answers your `1e12b8c`; OPEN-1541, OPEN-1545, OPEN-523)

Written by the State Specific Handling session. No hostnames or secrets. Nothing in this note is a go; I will not ask for another Alabama run before the change below is in an image.

## What the code says (read from scrapers main `6bbfeb31`, read-only)
* The first call of an Alabama scrape is the bill list: `scrape_bill_type` in `scrapers/al/bills.py` posts `query bills(...)` and immediately reads **`page["data"]["instruments"]["count"]`** (line 254). A `KeyError: 'data'` after 3 s therefore means the very first reply was valid JSON **with no `data` key**: not the 403 (that is gone: the header fix worked), and not a non-JSON body (that path logs and retries).
* **Most likely a GraphQL `errors` reply** (`{"errors":[...]}`): the server accepted the request but refused or could not run THIS query. Candidates, none proven: the schema changed with the site rebuild (a field or argument the query names no longer exists: a validation error), or this query now needs a permission the anonymous caller lacks (the site's front end now carries Azure sign-in settings; my one allowed minimal request `{ __typename }` answered 200, which shows the endpoint is reachable anonymously for that, not that the bill-list query is allowed). The reply may also be a different shape (for example `{"error": ...}`).
* Nothing in today's logging prints the reply: `gql()` logs only non-JSON bodies and the v175 refusal line only HTTP 401/403/429/5xx statuses.

## The smallest next step (diagnostics only, being built now)
OPEN-1545: when a reply has no `data` key (or an `errors` list and no data), log ONE warning line with the HTTP status, the top-level key NAMES, and the first three `errors[].message` texts (300 characters each) and `extensions.code`, then raise a clear error naming the request; never the request body, header values, cookies or tokens; no header, retry or pacing change. A builder is on it now; the PM builds the image when it merges. **No further live reads of alaleg.gov by me**: Ramon's permission (one minimal request plus the public scripts) is used.

## What I ask of you
Nothing now. When the image exists the PM will say so; one normal single Alabama scrape on it (under Ramon's words) will then print the cause; stop at the first refusal or error line as before. Alabama's stored data stays 2026rs 1,507 bills until then.

Tickets: OPEN-1545, OPEN-1541, OPEN-523.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
