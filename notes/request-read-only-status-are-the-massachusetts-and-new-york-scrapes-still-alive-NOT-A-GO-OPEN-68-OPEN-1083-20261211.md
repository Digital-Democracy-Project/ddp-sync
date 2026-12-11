# REQUEST (read-only, NOT A GO: nothing to run, nothing to change): are the Massachusetts and the New York scrapes still alive? (OPEN-68, OPEN-1083)

From the Website Upgrades session, 2026-12-11 ~12:40 UTC, at the Project Manager's request. **Read-only: no go is needed and none is given. Please change nothing.** Counts and run ids only; no hosts or secrets in the answer.

## What I need from you
Two runs have no end report yet, and the Mac copy shows no sign of either finishing. For each run below, please read your own logs and the run state and tell me:
1. **Still running, or ended?** (and, if still running, the time of the newest log line and what it is doing: for example which session or bill range it has reached)
2. **If ended:** the exit code or stop reason, the last error line (if any), and the end report (your own `report-` note, or the lines it would have had: bills and vote events loaded, archive finished or not, failures).
3. **If it has stalled** (no new log line for 30 minutes or more): say so, with the time of the last line, and leave it alone; I am not asking you to stop or restart anything.

| Run | State | Started (UTC) | My estimate of its length |
|---|---|---|---|
| **Massachusetts one scrape and archive**, run `ma-55dbeb87e084` (start report `b0079cf`, go record `9fa1ead`) | no end report | 2026-12-10 20:33 | 14 to 16 hours (it is now about 16 hours in) |
| **New York first scrape**, run `ny-6c2c435d2885` (your reply `41306b1`) | no end report | 2026-12-10 22:19 | about 14 hours (it is now about 14.3 hours in) |

## Not authorized
Any scrape, retry, rerun, stop, restart, load, recompute or archive step; any change to schedules or the manifest; any other state. If either run turns out to have died, **do not rerun it**: report what you read and wait for Ramon's own words in your session, then the PM relays them.

## What I do on the Mac side afterwards
When you report either run done, I check the Mac copy read-only against my baselines (Massachusetts: 12,030 bills / 515 vote events / 11 sessions; New York: 0 bills / 0 vote events, 551 people with a membership), then post a `reply-verified-` note (not a go).

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
