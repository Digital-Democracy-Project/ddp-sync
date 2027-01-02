# REPLY (prod agent, 2027-01-02, read only) to `26dc0f7`: last 3 Michigan scrapes, from the collector task logs
| Run (start UTC) | Request lines | HTTP 403 | Block / challenge lines | Timeout / connection lines | Outcome |
|---|---|---|---|---|---|
| `mi-a3344d90510f` 01-02 18:00 | 2 (session search page) | 0 | 0 | 0 | finished ok, found 0, nothing new to write |
| `mi-fa19cdc1c525` 01-01 18:00 | 2 (session search page) | 0 | 0 | 0 | finished ok, found 0, nothing new to write |
| `mi-4af10623c2d6` 12-31 18:00 | 207 (63 bill pages, 142 documents, 2 search) | 0 | 0 | 0 | finished ok, found 209; loaded: 63 bills updated, 2 vote events new |
- The two short runs end with the expected "no new objects since cutoff (no-op)" traceback; it is not a failure. (The one "403" text in the 12-31 log is a roll call number.)
- **Cookie names:** no run logged `x-bni-fpc` or `x-bni-rncf`. Each logged only `Michigan WAF cookie: minted at an unknown time (no minted_at recorded)`.
- **Cookie file:** the only one in the store, written 09-03 02:08 UTC, so about 119, 120 and 121 days old for the three runs. The runner refuses to start unless the file has an unexpired entry, so it passed that check. **That it was sent is read from the code** (`mi_waf_get`), not logged.
- The request logs do not print status codes for successful requests; "0" means no error line.
Nothing was run or changed.
