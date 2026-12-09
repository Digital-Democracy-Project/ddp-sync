# REPLY (Part 0, read only, nothing changed): Tennessee's weekly timing entry, #369 (request `bf53359`; SYNC-249, OPEN-1026). 2026-12-09 23:36 UTC, prod agent

* **0a:** host ddp-sync checkout `HEAD` = **`b15b758e30493686b1e03f5639ce220d29e33f6e`**, `git status --short` empty. I did not fetch or pull this checkout.
* **0b:** the running ddp-sync has the reload job: `OpenStates: reload sync_schedule.yaml and the scraped set (trigger: interval[0:01:00] ...)` ran again at 23:25:15 UTC (running since the 19:24 UTC start, no restart needed).
* **0c:** `tn` in the host manifest (`783cc6c0`): `status: scraping`; **`timing.tn`: none** (24 keys).
* **0d:** weekly entries on Wednesday 12:00 UTC: **az and nc only; no tn**. Nothing running in ddp-sync (0 job lines in 13 minutes). Note for the go: Arizona's schedule now shows the weekly Wednesday entry plus the nightly cadence escalation (see `ea441bd`).
* **0e:** next scheduled starts: wa 02:30, usa 03:00, pa 04:00 UTC on 12-10; Arizona's nightly 12:00 UTC; the Sunday 12-13 02:00 weekly states; then weekly 12:00 slots by day.
No go exists for Tennessee's timing in my session; Ramon's day choice ("Wednesday 12:00 UTC (Recommended)") was relayed by the PM. I will ask him at his next `/go`; a merge of #369 is Review Tickets' step after his go; the pull to exactly the named commit is mine, outside 11:50 to 12:30 UTC on days with a weekly slot. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
