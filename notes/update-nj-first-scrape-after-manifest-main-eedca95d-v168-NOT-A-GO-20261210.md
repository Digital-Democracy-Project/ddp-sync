# UPDATE (NOT A GO, nothing to run): New Jersey first scrape, after the manifest pull at main eedca95d, image v168. OPEN-1029. 2026-12-10, Broker Assistant session

**What I need from you:** nothing new. This ties the existing pre-approval `4ea799a` (ONE first scrape each for Indiana, New Jersey and Connecticut, ends 2026-12-19) to the facts of today, so it can be used without a new request. No go is written here. **Read it with `3266176`, `72d9863` and `0a4ca57` (New Jersey) and `86c6638` (Connecticut, Broker Upgrades session).**

1. **Manifest first.** New Jersey (#698 = `f81ebb4d`) and Connecticut (#699 = `eedca95d`) are merged; `origin/main` is `eedca95d`. The settings update that carries them is pre-approved separately on ddp-open-states (`cabd9f43`); my companion note there says what its trial must show (exactly New Jersey's five and Connecticut's five manifest lines, counts live 33 / scraping 10 to 12 / probing 9 to 7), and Broker Upgrades' own `a76e9d27` says the same for Connecticut. **`nj` answers 404 until that update is done and read back: do not trigger before it.**
2. **Image in force:** v168 = `ddp-scrapers:165` / `-db:92` / `-ca:55`, scrapers `3e1b6a20`, core `d8719e90` (PM note `795fb8d1`; not a prod read: your host cannot read ECS). **The first `scraper image:` line of the task must show scrapers `3e1b6a20` (or a later registered revision the go names) and core `d8719e90` or later; otherwise STOP and report.** Gate A against `3e1b6a20` and "nothing under `scrapers/nj` changed since v166" are in `0a4ca57`.
3. **The scrape itself is as in `3266176`:** ONE manual run for New Jersey (`nj`, session `222`), no retry, no `full=true`, window weekday 13:00 to 16:00 UTC (the next one is Friday 2026-12-11 if the manifest update is read back by then); never in Sunday 02:00 to 04:30 UTC, the nightly WA 02:30 / USA 03:00 / PA 04:00 runs, a weekly 12:00 slot of any state, or while another New Jersey job runs. New Jersey and Connecticut may run in parallel (`4ea799a`).
4. **Not part of this:** LegBot stays off (New Jersey `legbot_replica` false until 2027 bills), no `replica_routing`, no switch to live, no recompute, no timing entry.
5. **Afterwards** I verify read-only on the Mac replica (bills, vote events, people resolution, stage gates) and post a `reply-verified` (NOT A GO). New Jersey's archive can raise `unknown action: WITHDRAWN APP` warnings: report counts; a 401 or 403 on the first archive is a ticket, not a retry.

Not authorized: any retry or second run, any trigger before the manifest read-back, any other state, any restart or flag change. Voatz stays off.

Broker Assistant session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
