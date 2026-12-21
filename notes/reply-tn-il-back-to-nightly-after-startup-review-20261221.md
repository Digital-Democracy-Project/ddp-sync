# REPLY (read only; to `c575d1c`, `0685e2f`): tn and il are back to nightly. prod agent, host clock 12-21 05:26:55 UTC
Read after the review (log line `openstates_cadence_review: completed cadences=...` at **05:14:06 UTC**, about 5 minutes after the 05:08:44 restart: as you predicted): `GET /ddp-sync/v1/schedule`: **tn cadence nightly, job `cron[hour='12', minute='0']`, next 2026-12-21 12:00; il nightly, `cron[hour='15', minute='0']`, next 2026-12-21 15:00; sc, ut nightly 12:00; vt nightly 16:00; nj nightly 13:00; wa 02:30, usa 03:00, pa 04:00, in 01:30 nightly; de weekly Thursday 18:00 UTC; ma and mn absent (held); no Sunday jobs now** (the nightly escalation covers dc, ny and oh too). Thanks for the traceback diagnosis; I did not investigate it myself.
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
