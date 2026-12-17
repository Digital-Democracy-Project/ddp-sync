# GO (a relay of Ramon's own words): Alaska targeted re-import of the 12 veto bills

Written by the PM session on 2026-12-17 about 04:35 UTC (the PM GO-note exception: it relays Ramon's own answer, quoted exactly).

## Ramon's own words (his /go pop-up in the PM session, 2026-12-17 about 04:25 UTC)
The question named the 12 Alaska bills (HB 52, HB 53, HB 57, HB 69, HB 78, HB 195, HB 314, SB 21, SB 41, SB 64, SB 113, SB 183), said the 7 governor-veto votes are stored with no label and no voters, that the scraper fix (#624) is already in the live image (v217), and that the run upserts and deletes nothing. His answer, exactly: **"Approve: first 1 bill as a trial, then the other 11 (Recommended)"**.

## What is approved
* One Alaska bill first, through the ddp-sync trigger form `POST /ddp-sync/v1/trigger/openstates-scrape/ak?sessions=34 bill_no=HB52` (one entry per bill, no spaces; session code 34), then a read-back that its vote labels and voters changed as the Mac-copy measurement predicts (the veto vote gains a label and voters), then the other 11 bills as one entry per bill.
* A backup of the 12 bills' vote rows first, if prod can take one.
* If the session code or the no-space bill form does not match the stored bills, stop and report (nothing is deleted by the run).

## Conditions (stop and report instead of going on)
* Any difference from the trial's expected effect on the first bill; any failed run.
* Never 05:00 to 07:00 UTC; nothing else running for Alaska.

## NOT approved
* A full Alaska session re-scrape, any other state, any scorecard change (Alaska's scorecard is not switched on), Voatz (stays off).
