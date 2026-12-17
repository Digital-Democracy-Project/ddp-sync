# PRE-APPROVAL (a relay of Ramon's own words): Michigan all-bills run, after broker release 5 is live and a reachability check

Written by the PM session on 2026-12-17 about 04:35 UTC (the PM GO-note exception).

## Ramon's own words (his /go pop-up in the PM session, 2026-12-17 about 04:27 UTC)
The question: ONE full all-bills Michigan scrape and load for 2025-2026 on the newest image (v217): none of the 1,329 stored vote events carries a key and one bill has a repeated vote; after a clean run all are keyed with no repeats (about 1,328 events plus new votes); the key fix #663, the tally fix #649 and the label fix #527 are in v217; the new key makes the load REPLACE each re-scraped bill's votes with new vote ids; an incremental or died run leaves old and new ids side by side; Michigan is a WAF state with unverified cloud reachability. His answer, exactly: **"Pre-approve: after release 5 is live, reachability check first (Recommended)"**.

## What is approved
* ONE full all-bills Michigan run (NOT incremental) on the newest image, only AFTER (a) prod has read broker release 5 as live and healthy and (b) a Michigan reachability check from the cloud (a read of a Michigan page the scraper uses) shows no 403/429; never 05:00 to 07:00 UTC.
* A failed or partial run is REPORTED, not retried: it leaves old and new vote ids together; the PM comes back to Ramon.

## Ends
When used, or on 2026-12-21.

## NOT approved
* An incremental run, a retry after a partial run, any other state, Voatz (stays off).
