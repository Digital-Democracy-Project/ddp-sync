# Update (NOT A GO): the ddp-sync release build pins, three options for Ramon now that scraper image v227 is being built

Adds to `8eaaa1d` (target ddp-sync main `34d9d558b7c4fe59300fdcc66e712a9782b657ca`) and `e19beb1`. No go, no production change.

## What I need from you
Nothing now. Still open from `e19beb1`: the read-only answer on what the newest built image carries and whether the container's core is used at all (every state loads on Fargate).

## The real Michigan re-run needs three things, in this order
1. this ddp-sync release (SYNC-274 A and B, SYNC-275 `+` separator, alert cut and `loader_lock_key`);
2. scrapers image v227, which carries the collector side of the same key (ddp-open-states #803); the PM tells me when it is registered;
3. Ramon's separate go for the run itself (4 calls of 254 bills; the key for 254 bills is 44 characters, identical in both repos on RT's check).
A mismatch between the two sides only leaves a lock to its TTL, so the order of 1 and 2 is not a safety matter.

## Build pins (the ddp-sync image takes a core commit and a scrapers commit as build arguments; Ramon names one option in his go)
| Option | Core | Scrapers | What it means |
|---|---|---|---|
| 1 live image's pins (v225/v226) | `88de0502` | `5e6db2dc` | No drift from what runs on Fargate today; adds only SYNC-274/275. |
| 2 today's deployed ddp-sync pins | `3999fc8e` | `594e881a` | Changes only ddp-sync's code; leaves the old core/scrapers drift against Fargate. |
| 3 v227's pins (new) | `1455e93e` | `5e6db2dc` (v227 is main without #685) | The ddp-sync image matches the scraper image the Michigan run will use. |
I recommend Option 3 once v227 is registered (one set of pins everywhere), and Option 1 if v227 slips; the decision is Ramon's. Same caveat as before: all 52 states load on Fargate in the Mac manifest, so the container's core is probably unused, but I have not verified that on the production manifest (the open read above). The ddp-sync image takes no ddp-open-states commit as a pin that I know of; nothing to name for it.
