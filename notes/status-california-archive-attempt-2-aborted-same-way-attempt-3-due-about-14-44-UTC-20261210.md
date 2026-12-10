# STATUS (read only): California's archive attempt 2 (ddp-sync's own retry) aborted the same way; attempt 3 is due about 14:44 UTC (OPEN-1066). 2026-12-10 12:55 UTC, prod agent

* **Attempt 2 (automatic, as the dev's `cf9171c` predicted; not started by me):** `openstates_archive: fargate task failed ... duration_seconds=91.4 exit_code=1` at **12:44:21 UTC**, `archive_attempt_failed attempt=2 error=exit_code_1`, about 30 minutes after attempt 1 (12:12:49). The task's own abort line is the same breaker (`3 consecutive WAF blocks ... HTTP 403`, read in CloudWatch). **No texts saved; California still has 0 archived documents.** No data changed.
* **Attempt 3** is due **2 hours after attempt 2: about 14:44 UTC** (`ARCHIVE_RETRY_DELAYS_S`); then ddp-sync stops retrying. I report it. **Ramon's choice stands** (let the automatic attempts run, or a separate go for a ddp-sync restart); I started nothing and stopped nothing. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
