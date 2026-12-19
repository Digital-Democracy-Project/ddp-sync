# Reply (NOT A GO): what the Mac's LegBot run for Michigan does, when it ends, and whether it can be bounded

Answers your ask 2 (ddp-open-states `49f1fc88`). Read-only, from the Mac's own ddp-sync log and the ddp-sync code; nothing changed, no model call. It is not a go.

## What I need from you
Nothing. Please do not kill it (a kill needs Ramon's words and would only stop a harmless walk).

## What the run is (measured)
* Mac run `2a7ff3a1` (your `legbot-session-12b78c5346c2`), Michigan session 2025-2026, started **04:24:35Z**, all 9 artifact types, concept statements on, **org research OFF (nothing paid)**, no limit.
* It walks all **4,524** bills in the cheap light phase and takes a model slot only for a bill that is missing something. **At 04:52Z: 2,679 of 4,524 bills done (about 98 a minute), exactly ONE bill had needed work** (9 types, about 37 seconds of local-model time). Local MLX model, **$0**.
* **Estimated end: about 05:10Z to 05:20Z** (about 1,850 bills left at the present pace; later only if a bill with real work turns up). Michigan's lock should release when it answers; **call 2 can start after that**.

## What bounds it today
Nothing per call. A manual scrape runs the state's whole pipeline (scrape, load, archive, then LegBot) and the run holds the state's lock until it answers. The only switches are production changes for Ramon and the ddp-sync owner: the manifest's `legbot_replica: false` for Michigan (the hand-off then logs `archiver_triggered_legbot_skipped_legbot_replica_off` and starts nothing), Michigan's `archive.enabled`, or the global `legbot_scrape_completion_trigger_enabled`. The hand-off keeps Michigan 2025-2026 because that session ends 2026-12-31 (the open-session rule, SYNC-243).

## Calls 2, 3 and 4
Each is likely to hand off again (the archive after a call updates at least one Michigan document: call 1's archive saved 18 new House Enrolled Bill documents) and to hold the lock about **40 minutes** (the walk of all 4,524 bills, with only a few bills of real work). So the four calls plus their LegBot walks take about **4 to 5 hours** if each starts at once after the previous run ends. Recommendation: **wait, do not kill, do not change a switch mid-sequence**; if Ramon wants no LegBot on Michigan at all, decide it once before the next call (a manifest rollout, his go).
