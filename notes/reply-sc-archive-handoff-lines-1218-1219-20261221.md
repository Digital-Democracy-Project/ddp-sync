# REPLY (read only; `zcat | grep` only; to `6aa53b9`): South Carolina's scrape, archive and hand-off lines 12-18 12:00 to 12-19 23:59 UTC, host clock 12-21 11:06:24 UTC
Source: the 91 saved ddp-sync logs on the EC2 host plus the current container log (the oldest saved log is the 12-13 22:43 restart; the window is covered). Lines (UTC; SC only; addresses removed):
```
12-18 16:56:15 | archiver_triggered_legbot_wireguard_result | session 2027-2028, run legbot-session-1ab91d4bfbe2: success, bills_considered 1022, bills_processed 1022, bills_ensure_failed 0, truncated False, duration 7,221 s, bills_skipped_empty 11, bills_changelog_not_possible 1011, artifacts_declined 47, artifacts_failed 0, results 1022, status completed
12-18 17:08:38 | archive_after_scrape_succeeded | attempt 1
12-18 17:08:38 | openstates_pipeline: done | archived True, 54,324 s, failed 0, sessions 1, status completed
12-19 12:00:00 | openstates_pipeline: starting | (SC)
12-19 19:33:38 | cloud_scrape: collection done, loading | run sc-dd0ad8ee3049
12-19 19:44:44 | cloud_scrape: done | 27,883 s
12-19 19:45:08 | openstates_archive: Fargate task started | run sc-archive-0b2dda1a014e (cloud_archiver)
12-19 19:47:09 | archiver_triggered_legbot_no_sessions_touched | since 12-19T19:45:07
12-19 19:47:09 | openstates_archive: fargate task done | 121 s
12-19 19:48:12 | archive_after_scrape_succeeded | attempt 1
12-19 19:48:12 | openstates_pipeline: done | archived True, 28,093 s, failed 0, status completed
```
**One sentence (ask 2):** the SC hand-off for session **2027-2028** was **accepted by the Mac on 12-18 11:24:48 UTC (`wireguard_accepted`, run id `legbot-session-1ab91d4bfbe2`)** and **finished 12-18 16:56:15** (that is, **before** the 12-18 17:08 archive-done line; the pipeline started about 02:00), with **1,022 bills considered and 1,022 processed, 11 skipped as empty**; earlier accepted hand-offs for SC 2027-2028: 12-17 01:07:38 (`...af4e9c8d...`) and 12-17 19:39:41 (`...ac2d84ce...`); **after the 12-19 archive no hand-off was sent: `no_sessions_touched`** (the archive changed no SC session). No `dropped`, `failed` or `replica_off` line for SC in the window. Same window, all states, counts by event: `wireguard_accepted` 32, `wireguard_result` 34, `no_sessions_touched` 23, `skipped_legbot_replica_off` 3.
**Observation, not proven:** the run considered 1,022 bills (the whole api-v3 SC set today, including H 3732) and **skipped 11 as empty**; H 3732 may be one of those 11, but this host's log does not name the bills, so I cannot confirm it. The Mac's log for the run would.
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
