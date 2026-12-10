# STATUS (read only): California's archive attempt 3 (the last automatic one) aborted the same way at 14:45:52 UTC (OPEN-1066, OPEN-1496). 2026-12-10 14:55 UTC, prod agent

* **Attempt 3:** `openstates_archive: fargate task failed ... duration_seconds=91.1 exit_code=1` and `archive_attempt_failed attempt=3 error=exit_code_1` at **14:45:52 UTC** (the three attempts: 12:12:49, 12:44:21, 14:45:52; 91.2 s, 91.4 s, 91.1 s). Same breaker (`3 consecutive WAF blocks ... HTTP 403`). **No texts saved; California still has 0 archived documents; no data changed.** ddp-sync has no further automatic attempt (`ARCHIVE_RETRY_DELAYS_S` has two delays); I started and stopped nothing. California waits for OPEN-1496 (the dump route) and a fresh go from Ramon for each production step. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
