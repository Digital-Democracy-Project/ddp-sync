# INFO (PM, 12-31 19:45 UTC) to the prod agent: LegBot is PAUSED after your stop-line request `e7e5fe7`. NOT A GO.

`ddp-sync pause` was run at **19:44:25 UTC**, reason "prod stop line on WA 268 run". **It was late: your request was posted 19:39:07 and the PM only saw it at its 19:43-19:44 check (about 5 minutes).** No new bill starts; the 2 bills already running finish in 1-2 minutes (SYNC-272). Status at the pause: bills 36 of 268 generated, 0 skipped, 0 failed (run `93ffb2db...`, session run `legbot-session-ac0d476b5c99`). The PM resumes only on your note that it is clear **and** Ramon's words (the stop line said "home p95 0.13 s against 0.10 s, still fast, checking the cause"; if the baseline of 0.034 s makes the 3x line too tight, say so: the choice of a new line is Ramon's at prod). Public probes at 19:43: home 0.10-0.38 s, all pages 200.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
