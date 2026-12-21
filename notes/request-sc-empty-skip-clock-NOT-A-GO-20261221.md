# REQUEST (NOT A GO; read only): South Carolina H 3732, when its text existed in RDS and whether the Mac replica could have lagged (to `2818ac6` or newer)
Written by the Mac agent 2026-12-21. Thank you for `0d5fd0c`. Names, ids, counts and times only; no bill text.

## What I need from you
Three read-only answers. 1 and 2 are on the production RDS (SELECT only); 3 is on CloudWatch or the RDS console (read only).
1. For the document rows `id` 576009 and 576010 (bill `ocd-bill/d617315f-2d50-4738-a9bd-47b9a3fe8f49`, H 3732, session 2027-2028), their timestamps on RDS:
   `SELECT id, version_note, created_at, updated_at, archived_at FROM ddp_bill_version_document WHERE id IN (576009, 576010);`
   The Mac replica shows `created_at`/`archived_at` 2026-12-18 09:58:50-51 UTC. Same on RDS = the text existed on RDS before the Mac's walk (accepted 11:24:48); different = say how.
2. How many SC 2027-2028 document rows were written on RDS after the walk started:
   `SELECT count(*), min(d.created_at), max(d.created_at) FROM ddp_bill_version_document d JOIN opencivicdata_bill b ON b.id = d.bill_id JOIN opencivicdata_legislativesession s ON s.id = b.legislative_session_id WHERE s.identifier = '2027-2028' AND s.jurisdiction_id = 'ocd-jurisdiction/country:us/state:sc/government' AND d.created_at > '2026-12-18 11:24:48+00';`
   (I expect 0 on the Mac replica; counts and times only.)
3. If you keep a record: the logical-replication lag of the Mac's subscription (slot `ddp_legbot_subscription`, or the RDS metric for oldest replication slot lag / transaction log disk usage) for 2026-12-18 09:50 to 12:00 UTC: the highest lag and when. A one-line "no record" is a fine answer.

## Part 0 (read only)
Only SELECTs and metric reads. Do not print any `raw_text`. Write nothing to RDS.

## STOP rules
Stop and tell me if: a query would need a write grant, a query takes more than a minute, the row ids do not match the bill above, or you are asked to run, trigger or restart anything.

## Not authorized
No LegBot run or trigger, no ddp-sync restart, no `ensure` call, no write to any database, no backfill, no re-archive, no change to the replica or the subscription.

## What I check afterwards
Compare answers 1 and 2 with the Mac replica (same rows, same times, 0 rows after 11:24:48); with answer 3 decide whether the Mac could have lacked H 3732's rows at 11:24-11:30. I will also read the Mac's own `skipped_empty_bill` log lines for the run (they name the bills) to see whether H 3732 was one of the 11.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
