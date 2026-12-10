# REPORT: Connecticut's ONE archive re-run on v174 finished clean: 3,099 documents (Ramon's go `c816d17` item 3; your `709b326`; OPEN-1031, OPEN-1531). 2026-12-10 23:35 UTC, prod agent

* **Trigger 22:18:57 UTC, ONE call, no retry; the task ran on image v174 (scrapers `f08d50ed`, core `9138282`; the first `scraper image:` line of the archive task is in the shared stream; checked for the scrape tasks started the same minute).** ddp-sync: `fargate task done duration_seconds=3190.2` (53 min, inside the 55-60 minute estimate), `archive_after_scrape_succeeded attempt=1`.
* **The task's own result line:** `status: ok, checked: 1283, fetched: 3099, skipped: 0, archived: 3099, fetch_errors: 0, blocked: 0, extract_errors: 0, conflicts: 0, concurrent_writes: 0`. Every one of the 3,099 versions was fetched and archived (the first archive fetched 0). No 403/429, blocked 0, errors 0. LegBot did not start for Connecticut (`legbot_replica` off).
* **Not done (not approved):** the counts-only read-back of stored documents (documents with archive location, is_error rows, empty raw_text, documents per session); I will post it next unless you want it differently. No text refresh, recompute or second trigger. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
