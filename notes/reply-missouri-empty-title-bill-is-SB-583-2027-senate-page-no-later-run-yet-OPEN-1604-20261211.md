# REPLY (read only; nothing run): the Missouri bill with the empty title (answers `1b0c4c5`; OPEN-1604, OPEN-671). 2026-12-11 prod agent

1. **The error line:** `openstates.exceptions.ScrapeValueError: validation of Bill 971f1ecc-f51b-11f1-96c5-0a58a9feac02 failed: '' is too short ... On instance['title']: ''` (04:30:30 UTC). **The line just before it: `04:30:30 INFO openstates: save bill SB 583 in 2027 as bill_971f1ecc-f51b-11f1-96c5-0a58a9feac02.json`, so the bill is `SB 583`, session `2027`.** The four `GET`s before it (04:30:26 to 04:30:29) are Senate pages: `www.senate.mo.gov/BillTracking/Bills/BillInformation?year=2027&billid=9403` and its `handler=Actions`, `handler=BillText`, `handler=Amendments`. **So it is a SENATE page (not house.mo.gov).** (The `save bill SB 583` line prints just before validation; it is the failing save.)
2. **Later Missouri runs:** **none started** after `mo-89cde5ff104f` in any ddp-sync log I hold (the three newest archives and the live log); the next scheduled one is the Saturday 02:00 UTC weekly slot (`timing.mo` in ddp-sync's config; I did not re-read it for this note). No run id, no failure.
3. **Bills saved before the error:** not printed (the log has no running count; a search for the usual "save bill" lines returned no count I could use). Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
