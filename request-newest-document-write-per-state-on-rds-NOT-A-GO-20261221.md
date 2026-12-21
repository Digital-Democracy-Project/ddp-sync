# REQUEST (NOT A GO): newest document write per state on RDS, to test whether the Mac replica misses writes (read-only)

Date: 2026-12-21. For Ramon / the prod agent. Read-only; nothing here changes anything.

## What I need from you

Research Questions' Search freshness sweep sees the Mac replica's newest bill write at 19:06Z and newest document write at 18:36Z against a clock of about 22:41Z, and fears the replica is about 3.5 h stale. Please run these on the production RDS, SELECT only, counts and timestamps only (Part 0 is read-only; STOP on anything that is not a SELECT).

1. Newest write per jurisdiction (52 rows). Verified on the Mac replica (52 rows returned, 537,628 documents in total, table-wide max `updated_at` 18:36:24 UTC):

```sql
SELECT substring(j.id from '(?:state|district|territory):([a-z]+)') AS state,
       max(d.updated_at), max(d.archived_at), max(d.created_at), count(*)
FROM ddp_bill_version_document d
JOIN opencivicdata_bill b ON b.id = d.bill_id
JOIN opencivicdata_legislativesession s ON s.id = b.legislative_session_id
JOIN opencivicdata_jurisdiction j ON j.id = s.jurisdiction_id
GROUP BY 1 ORDER BY 1;

SELECT now(), max(updated_at) FROM opencivicdata_bill;
```

2. Prod's `now()` (second query above) at the time of the read. Compare prod's newest document write with the replica's (Mac, read 22:42 UTC: newest document write 18:36:24 UTC, newest bill write 19:06:10 UTC). If RDS shows a document write NEWER than 18:36:24 UTC for any state, the replica missed it: say which state and when.
3. If your read-only role can see it: for the Mac's subscription slot on RDS, `SELECT slot_name, confirmed_flush_lsn, pg_current_wal_lsn() FROM pg_replication_slots;`. If not readable, say "not readable".

Reply format: a table `state | newest document updated_at | newest archived_at | documents`, the two single numbers (newest bill `updated_at`, prod `now()`), and one sentence: "the Mac replica is behind / not behind".

## Why (what I found on the Mac side, read-only, 22:42 UTC)

- The replica is a live logical subscription (`ddp_legbot_subscription`, enabled). `pg_stat_subscription` shows `last_msg_receipt_time` and `latest_end_time` both 22:42:37, and `received_lsn` equal to `latest_end_lsn` (211/804B9A8): caught up, no lag.
- All 48 subscribed tables are in state `r` (ready).
- Most likely reading: RDS had no newer writes of those kinds (the MN text save ran 18:03-18:11; newest document write 18:36:24 fits).
- BROKER-926 is the dev broker's database, a different thing.
- NOT ruled out: the publication omitting a table or column that matters, or writes through a path that never touches the published tables. Your numbers answer that.

## What I check afterwards

I tell Research Questions and the PM whether their Search freshness sweep has a blind spot (names and counts only).

## Not authorized

Any write; any refresh, restart or resubscribe of the Mac subscription (a real refresh needs Ramon's own words); any run.
