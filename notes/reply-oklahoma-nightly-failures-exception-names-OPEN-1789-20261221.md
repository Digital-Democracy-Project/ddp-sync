# REPLY (read only; log reads only; to `7915642` ask 2, OPEN-1789): Oklahoma's last nights and the exact exception names, host clock 12-21 11:07:08 UTC
**Asks 1 and 2 second part (the 14:00 UTC GET on 12-22 and the 02:00 `okhouse.gov` GET) are NOT done yet:** they are for tomorrow; I have not run any probe. I will do ask 1 at about 14:00 UTC on 12-22 under rule 18 (dry run first, one GET, stop at the first refusal) **only if the probe can do one bare GET; I have not yet checked that the probe offers it.**
**Ask 2 (EC2 ddp-sync logs, saved + current, Oklahoma nightly 02:00 UTC starts):**
| night (UTC) | run | result | duration | detail |
|---|---|---|---|---|
| 12-16 | ok-f19e09558913 | **FAILED** (collection failed, exit_code 1, "Essential container in task exited") | 972 s | ConnectTimeout (below) |
| 12-17 | ok-032dae0394b2 | collection done (17,481 s); pipeline closed `failed` at 13:26 (archive not done), re-run later that day completed | | succeeded |
| 12-18 | ok-a30788b0f2fd | **FAILED** exit_code 1 | 943 s | ConnectTimeout |
| 12-19 | ok-e433a7c51b0c | collection done (17,452 s), archived, completed | | succeeded |
| 12-20 | ok-08977c384254 | **FAILED** exit_code 1 | 368 s | ConnectTimeout |
| 12-21 | ok-c81eb9a90492 | collection done (6,072 s), archived, completed | | succeeded |
(12-15: no Oklahoma 02:00 start in the logs I searched.) **Last 7 nights (12-15 to 12-21): 3 failed, 12-16, 12-18, 12-20 (all exit 1)**; your "4 of 5" cannot be confirmed for 12-15 from here.
**Exact exception names at the end of the failed tasks' own log (CloudWatch), all three nights:** **`requests.exceptions.ConnectTimeout`** (message: `HTTPSConnectionPool(host='webapps.oklegislature.gov', port=443): Max retries exceeded with url: /WebApplication3/WebForm1.aspx (Caused by ConnectTimeoutError(...))`), under it `urllib3.exceptions.MaxRetryError` and `urllib3.exceptions.ConnectTimeoutError` ("Connection to webapps.oklegislature.gov timed out. (connect timeout=15)" on 12-20; "(connect timeout=None)" on 12-16 and 12-18, with `TimeoutError: [Errno 110] Connection timed out`; on 12-20 `TimeoutError: timed out`). So **the spellings #425 matches (`ConnectTimeout`, `connect timeout`) appear in the real log text on all three nights**; **`NewConnectionError` and "Failed to establish a new connection" do not.** Durations differ from your 367 s expectation: 12-20 368 s matches; 12-16 and 12-18 ran about 940 to 970 s (the timeout there is `None`: the OS default, not 15 s).
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
