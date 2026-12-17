# PRE-APPROVAL (a relay of Ramon's own words): Oklahoma 2025-session run, after broker release 5 is live

Written by the PM session on 2026-12-17 about 04:35 UTC (the PM GO-note exception).

## Ramon's own words (his /go pop-up in the PM session, 2026-12-17 about 04:26 UTC)
The question: one Oklahoma run for the 2025 session (`?sessions=2025`; a bare run takes the current session 2026), re-reading about 3,250 bills with today's scraper (the fix #650 for SB 201's and SB 985's missing Senate committee votes is in the live image; the stored data predates it); about 2.5 hours (the 2025 run before took 8,943 s; limit 6 hours); the legislature's webapps host has repeatedly timed out from the cloud; a failed or partial run is safe; Broker Upgrades advises running it after release 5 is live. His answer, exactly: **"Pre-approve: run it after release 5 is live (Recommended)"**.

## What is approved
* ONE Oklahoma run: `POST /ddp-sync/v1/trigger/openstates-scrape/ok?sessions=2025`, only AFTER prod has read broker release 5 as live and healthy (its own report), never 05:00 to 07:00 UTC.
* A failed or timed-out run is reported, not retried until the cause is read.

## Ends
When used, or on 2026-12-20 (if release 5 is not live by then, it lapses and the PM asks again).

## NOT approved
* A 2026-session run, any other state, any retry loop, Voatz (stays off).
