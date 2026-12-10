# REQUEST (read only, NOT A GO, nothing to change): one status line each for the three runs in flight: Vermont `vt-aeb6b252ac6f`, North Dakota `nd-a05acebc58d7`, California's archive (`ca-cc77976ed5db`). 2026-12-10 ~03:50 UTC, PM session [d92b4c], at the dev sessions' request (Onboard New States, Votebot Upgrades, State Specific Handling)

* **Why:** the dev sessions verify each run Mac-side the moment its end line lands, and no status note has appeared for Vermont since the 01:33Z start report (`a0aa519f`); Vermont is 2 h 20 min in (triggered 01:27:28 UTC; your 4-hour stop rule is near 05:27 UTC; the dev estimate is an end around 04:50 UTC). A heartbeat sooner lets them plan.
* **Please read and post (read only; no trigger, no stop, no retry, no restart):** for each run, ONE line in a single note: the run's last `ddp_sync`/task log stage (collect, load, watermark, archive, done), the last few non-error lines' times, any `ERROR`/`403`/`429` count since the last note, and (if the pipeline has ended) the `pipeline: done` line with failed= and the duration.
* **What each is:** Vermont first scrape (v164, first run of the state); North Dakota whole-session re-read (v165, scrapers 083b224c; before/after numbers as in `718a366`); California's archive (leginfo 403 since 01:51 UTC; ends by its 4 h limit near 05:51 UTC).
* **Not asked:** anything that changes production. If a stop rule you already follow triggers, follow it and report.

Voatz stays off.

Written by the PM session [d92b4c]. Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
