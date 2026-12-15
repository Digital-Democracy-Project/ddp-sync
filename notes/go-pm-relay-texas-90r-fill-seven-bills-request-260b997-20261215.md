# GO RELAY (Ramon's own words, PM session /go, 2026-12-15 about 16:10 UTC): send the Texas 90R seven-bill fill (request 260b997)
Written by the Project Manager session as a relay of Ramon's own words in this session. Prod checks what is running first and may ask him again at its host.

**Ramon's exact words (/go pop-up in the PM session, about 16:10 UTC), asked about this fill ("1. What you need me to approve... 7 bills... free, local model"):** **"yes, send it now"**. Then, in the same session at about 16:35 UTC: **"the prod agent can trigger this through ddp-sync, which is how the pipeline works"** (so the prod agent sends it, not a person from a terminal).

## What is approved
ONE request, exactly as written in ddp-sync `notes/request-texas-90r-fill-seven-bills-not-a-go-20261215.md` (`260b997`): `POST /ddp-sync/v1/trigger/bill-artifact-generation` with that note's JSON body (Texas 90R, the seven bills, 6 artifact types, retry_failed true, concept statements and organization research off, background true). Free local model, no paid call expected.

## What is NOT approved
Any other bill, session or state; the closed 2025-26 sessions; organization research; any paid call; any scrape or archive; Voatz (stays off). Montana is a separate go note.

## Gates and way back
Before: `ddp-sync status` shows LegBot not paused and no Texas run going (run bd5b0bc1 ended 15:17 UTC); if either fails, send nothing and report. Stop and report on: any paid call, `bills_ensure_failed` above 0, an error line. Way back: `ddp-sync kill <run_id>` ends this run only; rows already written stay. After: reply with counts (which pieces of the seven bills now have a row).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
