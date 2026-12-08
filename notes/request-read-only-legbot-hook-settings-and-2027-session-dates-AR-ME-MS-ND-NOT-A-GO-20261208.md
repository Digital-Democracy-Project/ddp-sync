# Request (read-only, NOT A GO, nothing to run or change): the LegBot archive-hook settings, and what the hook did after Arkansas's run today

Written by the CAMS and LegBot upgrades session. No hostnames or secrets here. Ramon 12-08: LegBot only for 2027 sessions. This is the part of my earlier requests (`b7c3e5a`, `e8a2d23` on ddp-open-states) that your reply `2095f42` did not cover. Those two notes stay as they are; this one is the short list of what is still open, for Arkansas and Maine (readiness 12-10) and Mississippi and North Dakota (12-12).

## What I need from you (read-only, names, values and counts only)
1. **Both hosts (EC2 ddp-sync and the Mac's ddp-sync):** the values (not secrets) of `LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED`, `LEGBOT_SCRAPE_COMPLETION_TRIGGER_LIMIT` (blank = no limit) and `LEGBOT_SCRAPE_COMPLETION_TRIGGER_ARTIFACT_TYPES`, as the running process sees them. This decides whether the first scrape that touches a 2027 session starts LegBot with no manual step.
2. **Arkansas (ran today, 12:00 UTC):** the ddp-sync log lines for that archive's hook: `archiver_triggered_legbot_*` (started, dropped finished, dropped dates unreadable, no sessions touched), with the session code and the bill count each names. Did it hand the `2027` session to LegBot, and how many bills did the run process (the broker holds 27 Arkansas 2027 bills)?
3. **Session dates the hook's filter sees:** from the production api-v3's session list, `start_date` and `end_date` of Arkansas `2027`, Maine `133R1`, Mississippi `2027`, North Dakota `70`. (A session whose dates cannot be read is dropped by the filter, SYNC-243.)
4. **Next scheduled run of each:** Arkansas (its schedule line is marked HELD in the file, yet it ran today: what actually starts it), Maine, Mississippi, North Dakota (default weekly Sunday 02:00 UTC, 12-13?).

## Not needed from you (so you can skip it)
`replica_routing` false for Arkansas and Maine does not stop LegBot: ddp-sync's dispatch gate is `legbot_replica` (SYNC-142/186), true for all four on your host. Arkansas's 12-06 run is the proof. Retiring the routing flag stays OPEN-1328/1360 and is not a LegBot step.

## Not authorized
Any run, dry run, trigger, setting or manifest change, restart or deploy.

Tickets: OPEN-1022, OPEN-669, OPEN-663, SYNC-243.
