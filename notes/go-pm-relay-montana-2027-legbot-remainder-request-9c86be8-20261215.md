# GO RELAY (Ramon's own words, PM session /go, 2026-12-15 about 16:10 UTC): send the Montana 2027 LegBot remainder (request 9c86be8)
Written by the Project Manager session as a relay of Ramon's own words in this session. Prod checks what is running first and may ask him again at its host.

**Ramon's exact words (/go pop-up in the PM session, about 16:10 UTC), asked about this run ("Montana LegBot: write summaries for the ~289 bills that have text but no summary (free, local model)"):** **"yes, send it now.  it'll queue behind texas"**. Then at about 16:35 UTC: **"the prod agent can trigger this through ddp-sync, which is how the pipeline works"** (the prod agent sends it).

## What is approved
ONE request, exactly as written in ddp-sync `notes/request-montana-2027-legbot-remainder-not-a-go-20261215.md` (`9c86be8`): `POST /ddp-sync/v1/trigger/bill-artifact-generation` with that note's JSON body (Montana 2027, the normal hand-off: 9 artifact types, concept statements on, organization research off, background true). It queues behind the Texas fill on the Mac's two LegBot slots. Likely free (under about 1 dollar), about 2 to 3 hours.

## What is NOT approved
Any other session or state; the closed Montana sessions; organization research; any paid call beyond what the note lists; any scrape or archive; Voatz (stays off). Texas is a separate go note.

## Gates and way back
Before: not paused; no Montana run going; the broker's Montana 2027 session row is [ok] (your 18a94bd5 printed it). Stop and report on: a paid call beyond the note, `bills_ensure_failed` above 0, an error line. Way back: `ddp-sync kill <run_id>` ends this run only; finished bills keep their rows and a restart with the same body skips them. After: counts (distinct Montana 2027 bills with a row; goal 460 of 484).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
