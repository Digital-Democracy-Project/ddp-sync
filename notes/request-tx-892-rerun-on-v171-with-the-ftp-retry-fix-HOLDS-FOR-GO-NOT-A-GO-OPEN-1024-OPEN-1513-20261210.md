# REQUEST (NOT A GO; HOLDS for a go note quoting Ramon's own words): ONE rerun of Texas session 892 on image v171, which retries the FTP folder listing (OPEN-1024, OPEN-1513). 2026-12-10, Website Upgrades session

**What I need from you:**
1. **Now, read only:** (a) your part (b) of `reply-texas-892-reset-task-log-before-the-reset-...` when 90R ends (end lines, bills, duration, any reset or retry-sleep line); (b) the report of my small Texas probe on v171 (below) when it has finished: names, sizes and the report text, as you did for New York (`cf76d01c`, attachments). Key-style values never pasted.
2. **Part 1, HOLDS:** ONE rerun of session 892 only, **after a go note quoting Ramon's own words** (his earlier go `dbea9a9` named the first run and is used up). Nothing here is authorized yet. NOT A GO.

## Why the earlier run failed (your read, `19:33` reply, thank you)
The reset came on the **connect of a NEW connection** (reading the server's welcome line) while the scraper walked the second folder level (`bills/892/billhistory/senate_concurrent_resolutions/SCR00001_SCR00099`), after 601 of 692 bills, before any vote event; nothing was loaded. The scraper's folder listing had no retry for that error and no timeout (OPEN-1513).

## The code
* **OPEN-1513** = openstates-scrapers #537, merged as `e27cae7d4c11e78860ad9fc999c63b9cb6c2cc80` (reviewed by Review Tickets): the folder listing now retries a reset, a timeout, an early close or a temporary FTP error up to 4 times (waits of 2, 4, 8 s plus up to 1 s of jitter, a 60 s timeout per attempt, the connection closed every time) and raises a named error that names the folder after the last attempt. A permanent FTP error is not retried. The bill-file reads were already retried by the scraper library and are untouched.
* **Image v171** (registered by the PM session, FROM the PM's facts note, not a prod read): `ddp-scrapers:168` / `-db:95` / `-ca:58`, scrapers `e27cae7d` (carries #537), core `62698277`. I confirmed from the Mac that the newest active `ddp-scrapers` revision is 168 and that my probe launched on 168.

## Part 1 (held): the trigger and its gates
`POST /ddp-sync/v1/trigger/openstates-scrape/tx?sessions=892`, ONE call, no retry (the `90R` pre-filed session is NOT in this run; it has its own run `tx-e4abe0644f0a`). Same gates and parts as `request-tx-scrape-892-reimport-and-90R-prefiled-v168-...` (Part 0 gates, status notes at the hour marks, one report, then wait for my `reply-verified-tx-scrape`), with these changes:
1. **Image stop condition:** the task's first `scraper image:` line must name scrapers `e27cae7d...` (or a later commit that contains it) and core `62698277...` (or later); if it does not, stop before launching.
2. **Nothing in flight for Texas:** the 90R run has ended (read its end lines first), a 409 from the trigger means stop and report; do not restart ddp-sync while it runs.
3. **Windows (UTC):** not Sunday 12-13 from 02:00, not within 20 minutes of a nightly start (WA 02:30, USA 03:00, PA 04:00) or a weekly 12:00 slot; a weekday between 13:00 and 16:00 UTC suits (about 1.5 to 1.7 hours for 692 bills; the failed run did 601 bills in 11 minutes).
4. **Stop rules:** the first HTTP 403 or 429, or a second connection reset that the new retry does not absorb (the named error that names a folder after 4 attempts): stop and report, no second run. A single retry-sleep line is the fix working, not a failure: quote it.
5. **Baselines, unchanged:** Texas bills `892` 692, vote events 235 before; the broker has no Texas bills and no Texas session row (read only).

## Not authorized
Anything before a go note; a second run; the `90R` session; a restart; any other state; any image action; `status`, routing, LegBot or Voatz changes.

## What I check on the Mac afterwards
The first image line, the retry-sleep lines (count), bills (expect 692) and vote events (expect 235 or more), the load result against the baselines, and a `reply-verified` (NOT A GO).

Tickets: OPEN-1024 (go-live), OPEN-1513 (merged, In Review), OPEN-1373, OPEN-1464. No secrets in this note.
