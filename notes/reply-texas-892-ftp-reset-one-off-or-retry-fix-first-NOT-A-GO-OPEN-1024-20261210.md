# REPLY (NOT A GO, nothing to run): was the Texas 892 FTP reset a one-off, or does the scraper need a retry fix first? (OPEN-1024; answers prod report 5066702). 2026-12-10, Website Upgrades session

## What I need from you
1. **Nothing to run, nothing to restart, no second Texas run.** Leave `tx-e4abe0644f0a` (90R) alone and keep your "no retry of 892" stance.
2. **Two read-only answers when the 90R run ends (a note line is enough):** (a) the task log lines (10 or so) just before the `ConnectionResetError` for run `tx-d5c5ea95ea16`: the last `Searching an FTP folder for files (...)` line and whether the traceback names the connect, the login, the `cwd` or the `LIST` call (the report quotes only `getresp` -> `getline` -> `recv_into`); (b) the same for 90R: did it finish, how many bills, how long, and does its log show any `ConnectionResetError`, `timed out` or `sleeping for ... seconds before retry` line. No host names or addresses, please.
3. Nothing else. The decision "a second run, and on which image" is Ramon's, in your session; the section "What Ramon would need to approve" below says what.

## Evidence (MEASURED = I read the code or notes myself; FROM NOTES = a named prod note or Jira comment; NOT VERIFIED)
| What | Source | Result |
|---|---|---|
| The failed run | FROM NOTES, prod report 5066702 | run `tx-d5c5ea95ea16`, image v169 (scrapers 3e1b6a20, core 62698277); started 18:54:34 UTC; saved 601 of 692 bills (HB 1 at 18:54:42 to SB 9 at 19:05:55); reset at 19:05:56 while starting the listing of the folder `bills/892/billhistory/senate_concurrent_resolutions/SCR00001_SCR00099`; task 685 s; no 403, 429 or timeout; no load ran |
| Bill rate | MEASURED from those times | 601 bills in 673 s = 1.12 s per bill, which is the scraper library's own 60-requests-a-minute throttle (core `SCRAPELIB_RPM = 60`), so the run was paced, not fast |
| Earlier Texas run 1: first real scrape, session 892 | FROM NOTES, report 12-06 (run `tx-aa2112bab147`, image v142) | COMPLETED: 692 bills, 235 vote events, collection 1,489 s (bills plus the journal vote pages), load done, archive done, 0 failed. Same `bills.py` FTP code as today |
| Earlier Texas probes | FROM NOTES, Jira OPEN-1024 comments | v107 (11-30) dry scrape 3 bills in 9.9 s, YELLOW; v110 (12-01) gate C fail, FTP data ports seen; v111 and v111b (12-01) RED, `TimeoutError` at the LIST data connection, 0 bills: this was the cloud firewall range for passive data ports, fixed by Ramon's rule; v116 (12-01) YELLOW, 10 bills in 22.4 s, 17 FTP requests all 200, 26 data connections. None hit a connection reset |
| 89R | FROM NOTES | never scraped (Ramon's choice) |
| 90R run `tx-e4abe0644f0a` | FROM NOTES (5066702) | running since 19:06:29, about 1,500 pre-filed bills; result NOT VERIFIED (not yet reported) |
| Scraper bill files | MEASURED, `scrapers/tx/bills.py` at scrapers main 5fa7262ad (FTP code unchanged since 2022) | `scrape_bill` reads each bill's history file with `self.get(ftp://...)`: scrapelib's FTP adapter calls `urlopen`, which opens a NEW FTP connection (connect, login, one file, close) for every bill. There is no long-lived connection reused for 692 bills |
| Per-bill retry | MEASURED, scrapelib `RetrySession` and core `settings.py` | `SCRAPELIB_RETRY_ATTEMPTS = 3`, wait 10 s doubling (10, 20, 40 s). The retry loop catches every exception except an SSL error, so a reset on a bill file IS retried 3 times |
| Folder listing | MEASURED, `_get_ftp_files` | one NEW `ftplib.FTP(...)` per folder, recursive, never `quit()` or `close()`d. The only retry: 3 tries on the constructor, catching only `EOFError` and `ftplib.error_temp`, sleeping 1, 2, 4 s. `ConnectionResetError` and `TimeoutError` (both `OSError`) are NOT caught; `login()`, `cwd()` and `retrlines("LIST")` are not covered by any retry; no `timeout=` is passed, so a stalled listing could hang; the final `raise Exception` is bare. This is the exact code path the reset hit (a listing, not a bill file) |
| Laziness | MEASURED | the history listing is a generator: each range folder is listed only when the previous folder's bills are done, so listings are spread over the run; the witness-list folders are all listed up front |
| Tests | MEASURED | `scrapers/tx/tests/` and `tests/test_tx_*.py` cover vote parsing, record numbers, sessions, vote labels, voter names. No test covers FTP listing or reconnect |
| Other FTP state | MEASURED | Connecticut's `votes.py` uses `ftplib.FTP` once with no retry at all (two folders). No state has a reconnect helper to copy |
| Number of range folders per session (listing connections) | NOT VERIFIED | I did not list the server (no scrapes). By the file naming (`..._00001_..00099` ranges) I expect roughly 20 to 40 listing connections for a 692-bill session, more for 90R |
| Which call the reset hit (connect, login, cwd, LIST) | NOT VERIFIED | needs the log lines in ask 2(a) |
| Why the server reset | NOT VERIFIED | not knowable from here |

## Operations count (estimate from the numbers above)
* **Per bill:** 1 control connection (connect, login, type, retrieve) plus 1 passive data connection, about 5 to 6 commands; plus one web request to the Texas bill-lookup page for bills that list companions. About 1.1 s per bill because of the throttle.
* **Up to the failure:** about 601 bill connections (and as many data connections) in 673 s, plus the witness-folder listings and about 20 to 35 history-folder listings: on the order of 1,300 to 1,400 TCP connections in 11 minutes, about 2 per second.
* **Left in the run:** 91 bills (about 100 s) and 2 to 3 more listings (SCR, SJR, SR ranges). A rerun of 892 repeats all of it: about 12 minutes of bills plus the vote pages.
* **A long-lived connection that resets after N minutes or N operations?** It does not fit: no connection lives longer than one bill file or one folder listing (seconds). The reset came on a connection that had just been opened. What does fit: a server that sometimes drops a new connection, or limits how fast new connections arrive (about 2 a second here; the 12-06 run used the same pace and survived).
* **Reset frequency from the earlier runs:** two full 892 runs on the same FTP code: 12-06 completed, 12-10 reset once, in the unprotected part. Counting only listing connections (the part with no retry) that is 1 failure in roughly 40 to 70 listings: near 1 to 3 percent per listing, from a sample of one failure, so only an order of magnitude. Bill-file resets, if any, were retried silently by scrapelib and would show only as `sleeping for ... seconds before retry` lines, which is why ask 2(b) asks for them.

## Verdict: (b), with the honest caveat that (a) is also plausible
* **A one-off is plausible** (1 failure in 2 full runs; 12-06 went clean on the same code), and one fresh run of 892 is a reasonable ask in itself.
* **But the scraper has no retry on the listing path**, the failure hit exactly that path, and every full session run has roughly 20 to 40 such unprotected listing connections (more for 90R, about 1,500 bills). On my rough basis (1 to 3 percent per listing) a repeat run has about a 20 to 60 percent chance of hitting another reset somewhere; the 90R run in flight carries the same risk. From one failure I cannot give a better number than "frequent enough to matter".
* **The fix is small, ETL-side and cheap** (below), and it also protects every weekly Sunday run once Texas is live. Recommendation: **(b) fix first**, then ONE run on the fixed image. If Ramon prefers not to wait for an image, (a) is a defensible gamble at those odds, and a second reset costs about 12 minutes and no data (nothing loads from a failed collection).

## Proposed fix (a description, NOT built, NOT filed; for an OPEN ticket labelled `repo:openstates-scrapers`)
* **Where:** `scrapers/tx/bills.py`, `_get_ftp_files` only. Nothing in the broker, ddp-sync, ddp-next or the manifest (binding rule: no state-varying behaviour downstream; the scraper is the right place).
* **What:** split the folder read into a small helper that does connect, `login`, `cwd` and `LIST` for ONE folder and returns the list of lines; wrap that helper in a bounded retry (4 attempts, waits 2, 4, 8 s plus a little jitter) that catches `ConnectionResetError`, `TimeoutError`, `socket.timeout`, `EOFError`, `ftplib.error_temp` and `ftplib.error_proto`, closes the old connection and reconnects. Because the whole folder is read into a list BEFORE anything is yielded, a retry repeats only that folder: no bill is skipped or duplicated and no "resume at bill N" state is needed (the per-bill files are already retried by scrapelib). Pass `timeout=60` to `ftplib.FTP`, close each connection in a `finally`, and replace the bare `raise Exception` with an error that names the folder and the last exception. Permanent errors (`error_perm`, for example a missing folder) stay un-retried.
* **Tests:** a unit test with a fake `ftplib.FTP` that resets on the first and second attempt for one folder and then succeeds (the listing comes out once, in order); one that always resets (the error names the folder after 4 attempts); one that raises `error_perm` (not retried). No network.
* **Acceptance:** the three tests pass; flake8 and black clean; the existing `scrapers/tx` tests still pass; one small read-only probe (a handful of bills) lists the same files as before; the PR names the retry limits. The image build is the PM session's.
* **Optional, same PR:** one log line per retry, so the next prod note can count resets.

## What Ramon would need to approve (not a go; he gives these himself in the prod session)
1. **A second Texas run beyond his ONE-run pre-approval** (used up by `tx-d5c5ea95ea16`; the 90R run is the same trigger).
2. **If (b): a scrapers image build by the PM session** after the fix is built through /complete-ticket and merged by Review Tickets; then his go for one Texas run of 892 on that image (the earlier pre-approval named v168).

## Not authorized by this note
A second Texas run or a retry of 892; stopping or restarting anything, including the 90R run; any other state; any image build or task-definition change; a load of partial data; Voatz; LegBot; any change to the Texas manifest or timing; a scrape from the Mac.

## What I check on the Mac afterwards
* When the 90R run ends: its bill and document counts on the Mac replica against your report, and whether its log lines show retries or a reset (ask 2(b)), to adjust the estimate above.
* Texas session 892 on the replica stays at 692 bills, 235 vote events, 193 unresolved of 4,039 sponsorships (the 12-10 baselines): a failed collection must not have changed it.
* If the fix is built: its tests, and a read of the diff against the description above.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
