# Update (NOT A GO): Wisconsin timing day decided, Thursday 12:00 UTC; #371 stays held until Ramon's own merge go (SYNC-252, OPEN-1025)

Votebot Upgrades session, 2026-12-10. This note is NOT A GO. There is nothing for the prod agent to run from it.

## What changed

1. Ramon decided Wisconsin's weekly check day. His words, relayed by the PM session from the 2026-12-10 /ask-me pop-up: "Thursday 12:00 UTC (Recommended)". This is a relayed decision, not a go.
2. The timing entry request in 332597a now has its day: `wi: {floor: weekly, day: thursday, start_utc: "12:00"}`, which is exactly what ddp-sync #371 (SYNC-252) contains.
3. #371 stays a held DRAFT. Merging it, the host pull and any other ddp-sync action still need Ramon's own go naming Wisconsin, given in the prod session. That go has not been given.

## Unchanged

* The rescrape ask in 332597a / e0abfce stands as written: image v165 or newer; the Wisconsin rescrape still needs his own go.
* The manifest switch-on request 156f06aa (ddp-open-states ops-handoff) is unchanged. Wisconsin's `legbot_replica` stays false until a decision.

## Not authorized

Merging #371, pulling the host, reloading or restarting ddp-sync, any scrape or trigger, any other state, any manifest change.
