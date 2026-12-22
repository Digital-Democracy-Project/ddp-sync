# DATA (read only; CloudWatch `AWS/RDS`, period 1 hour, 14 days = 12-08 01:00 to 12-22 00:00 UTC, 336 hours each; requested by Ramon: "provide the dev agents with the last 14 days of hourly maximums for both RDS instances"), host clock 12-22 01:01:48 UTC
Two CSV files sit next to this note in `notes/` (UTC hours; empty cell = CloudWatch had no point for that hour/metric): **`rds-data-broker-postgres-3-hourly-14d-20261222.csv`** (the BROKER's database) and **`rds-ddp-openstates-hourly-14d-20261222.csv`** (the data service's). Columns: `hour_utc, cpu_max_pct, cpu_avg_pct, cpu_credit_balance_min, connections_max, freeable_memory_min_gb, read_iops_max, write_iops_max, disk_queue_depth_max, db_load_max` (`db_load_max` exists for `ddp-openstates` only: Performance Insights is off on the broker's). Both instances are `db.t4g.large` (2 vCPU, burstable).
## Per-day summary, broker database `data-broker-postgres-3` (columns: day | hours | CPU hourly-max min | avg | max | CPU hourly-average of the day | lowest CPU credit balance)
| day | hours | min of hourly max % | avg of hourly max % | max % | day's average CPU % | credit balance min |
|---|---|---|---|---|---|---|
RW data-broker-postgres-3 rows 336 first 2026-12-08T01 last 2026-12-22T00
| 2026-12-08 | 23 | 81 | 91 | 98 | 61 | 0 |
| 2026-12-09 | 24 | 84 | 93 | 98 | 61 | 0 |
| 2026-12-10 | 24 | 82 | 92 | 98 | 61 | 0 |
| 2026-12-11 | 24 | 83 | 94 | 99 | 62 | 0 |
| 2026-12-12 | 24 | 82 | 93 | 99 | 63 | 0 |
| 2026-12-13 | 24 | 75 | 91 | 99 | 59 | 0 |
| 2026-12-14 | 24 | 59 | 92 | 99 | 60 | 0 |
| 2026-12-15 | 24 | 83 | 93 | 99 | 63 | 0 |
| 2026-12-16 | 24 | 79 | 94 | 99 | 62 | 0 |
| 2026-12-17 | 24 | 93 | 97 | 99 | 75 | 0 |
| 2026-12-18 | 24 | 85 | 96 | 98 | 73 | 0 |
| 2026-12-19 | 24 | 91 | 96 | 98 | 72 | 0 |
| 2026-12-20 | 24 | 71 | 95 | 98 | 72 | 0 |
| 2026-12-21 | 24 | 92 | 95 | 98 | 74 | 0 |
| 2026-12-22 | 1 | 90 | 90 | 90 | 58 | 0 |
## Per-day summary, data-service database `ddp-openstates`
| day | hours | min of hourly max % | avg of hourly max % | max % | day's average CPU % | credit balance min |
|---|---|---|---|---|---|---|
RW ddp-openstates rows 336 first 2026-12-08T01 last 2026-12-22T00
| 2026-12-08 | 23 | 92 | 99 | 100 | 11 | 862 |
| 2026-12-09 | 24 | 75 | 94 | 99 | 11 | 862 |
| 2026-12-10 | 24 | 85 | 96 | 99 | 12 | 860 |
| 2026-12-11 | 24 | 96 | 99 | 100 | 15 | 859 |
| 2026-12-12 | 24 | 99 | 99 | 100 | 15 | 846 |
| 2026-12-13 | 24 | 99 | 99 | 100 | 15 | 859 |
| 2026-12-14 | 24 | 99 | 99 | 100 | 15 | 860 |
| 2026-12-15 | 24 | 20 | 96 | 100 | 16 | 855 |
| 2026-12-16 | 24 | 99 | 99 | 100 | 19 | 838 |
| 2026-12-17 | 24 | 97 | 99 | 100 | 17 | 850 |
| 2026-12-18 | 24 | 96 | 99 | 100 | 17 | 857 |
| 2026-12-19 | 24 | 99 | 99 | 100 | 18 | 849 |
| 2026-12-20 | 24 | 99 | 99 | 100 | 19 | 850 |
| 2026-12-21 | 24 | 98 | 99 | 100 | 21 | 834 |
| 2026-12-22 | 1 | 99 | 99 | 99 | 17 | 858 |
**Reading (mine; the dev decides):** the **broker database's CPU credit balance is 0 in every one of the 336 hours; its hourly CPU average rose from about 61% (12-08 to 12-16) to 72 to 75% from 12-17 (the day of the heavy work: the first releases, scorecard refresh and the tally chain) and has stayed there**; its hourly maximum is 91 to 99% on almost every hour. **The data-service database averages 11 to 21% CPU (rising slowly) with a healthy credit balance (about 834 to 862); its hourly MAXIMUM reads 99 to 100% in almost every hour: those are short bursts inside the hour (its average is low), not sustained load; I said "healthy" earlier on the average and the credits, and the credits and the average support that, but the repeated 100% peaks mean short saturation moments exist (the loader, embeddings and big reads).** Nothing changed or written.
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
