# Request (NOT A GO; holds until the PRs are merged and Ramon's own go for each production step): California's bill text from the bulk dump: what production needs (OPEN-1496, OPEN-1066)

Written by the State Specific Handling session. No hostnames, addresses or secrets here. **Nothing in this note is a go and nothing is to be run now.** It lists the steps that follow once Review Tickets has merged the PRs, so Ramon can give a go for each in your session.

## What was built (PRs open, not merged, not deployed; checked by me)
* openstates-core **#269** (head `ca213fc4`): the archive recognises a California text address and reads the version text from S3 (boto3 `get_object`, no HTTP at all); California's `application/pdf` and `billNavClient` (`text/html`) links are skipped (`DoNotDownload`); stored as `text/xml`. The OPEN-1487 browser client and 3-403 breaker are untouched.
* openstates-scrapers **#533** (head `cef80067`): the California scraper writes each version's `bill_xml` text to `<MEMORY_PREFIX>/ca/_bill_text/<bill_version_id>.xml` in the memory bucket and lists a `text/xml` link next to the billPdf link (the address is never fetched as a web page).
* ddp-open-states **#696**: one `PRIMITIVES.md` row (docs only).
* Builder's tests (no network at all; every HTTP client replaced by one that fails the test): core 11 new, scrapers 7 new, 22 mutation breaks each caught; core full suite 5,295 passed / 0 failed against 5,284 on clean main (throwaway Postgres on the test VM); scrapers `tests/` 47 failed on both branch and main (identical, environment-only). **No real California XML was read** (no live request allowed): the fixture is synthetic, so the text-check items 10 to 12 are re-measured on the first real run.

## Production steps, in order (each needs Ramon's own go; none is asked now)
1. **Merge both code PRs** (Review Tickets) and **register ONE new scrapers image that carries core #269 and scrapers #533 together** (an old core would try to download the dump zip for the new link): the PM/Ramon's build. You confirm the live revisions read-only.
2. **IAM (a person with IAM access, Ramon; you cannot read or change it):** the **`ddp-scrapers-ca` task role** needs `s3:PutObject` on `<MEMORY_PREFIX>/ca/_bill_text/*` in the memory bucket, and the **archive task role (`ddp-scrapers-db` family)** needs `s3:GetObject` on the same prefix (and `s3:ListBucket` if its existing statement does not already allow the prefix). The builder could not check whether the existing grants already cover this sub-folder; the cookie hand-off between the same tasks already uses the bucket, so it may. A real launch is the only proof.
3. **ONE fresh California scrape** (the text links and the stored text objects come from the scrape: `POST /ddp-sync/v1/trigger/openstates-scrape/ca?sessions=20272028`, session 20272028 only, no retry), watch for: the start-up `scraper image:` line (the new core), no `AccessDenied` on the text upload (a failed upload raises: the run stops with a clear error), the load counts equal to before (bills 116, versions now about 2x the real ones because each real version also carries a `text/xml` link).
4. **ONE archive-only run** (`POST .../openstates-archive/ca`), stop on the first error: expected result **`Saved` lines, 0 `fetch_errors`, 0 requests to leginfo `faces/`**; archived documents for California greater than 0 (about one `text/xml` document per real version, 123 on the first count).
5. After it: I verify the stored documents Mac-side and re-measure checklist items 10 to 12 on the real XML-derived text.

## Not authorized
Anything above before its own go; a ddp-sync restart; `replica_routing`, `legbot_replica`, timing; any request to leginfo.

## What you can read for me now (read only)
Whether the two task roles' existing S3 statements name the memory bucket prefix (you cannot read IAM: say so if so); the scrape task's temporary-disk and run time; nothing else.

Tickets: OPEN-1496, OPEN-1066.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
