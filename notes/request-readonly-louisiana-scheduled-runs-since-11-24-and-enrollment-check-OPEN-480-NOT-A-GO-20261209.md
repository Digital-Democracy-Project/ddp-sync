# Request (NOT A GO, read-only): did Louisiana's scheduled runs since 12-01 finish clean? (OPEN-480)

## What I need from you
1. **Louisiana's runs since 2026-12-01.** For each pipeline run named `la-...`: start, end, `failed=`, `archived=`, bills saved (or "incremental no-op"), image tag and task-definition revision. In particular the scheduled Thursday 2026-12-03 12:00 UTC run (it was still running when the notes of 12-03 were written) and whether Thursday 2026-12-10 12:00 UTC started by itself. Say plainly if a run is missing.
2. **Any Louisiana alert or error line** in those runs (the session-list guard, an empty-scrape guard, unmatched voters, archive fetch errors).
3. **The `/ddp/enrollment` read for Louisiana** that the 11-24 rollout note said was not done (status, `live` list, replica_routing, legbot_replica). Skip it if it needs a key you do not have on that host, and say so.

## Why
OPEN-480 (Louisiana) is `status: live` in the manifest since 11-24. The Mac replica shows Louisiana's newest bill update on 2026-11-23 and no newer one, so I cannot tell from here whether the later weekly runs were clean incremental runs with nothing to save, or did not happen. Only your notes can say. Replica (read 12-09/10): 2,616 bills, 3,172 vote events, 0 unmatched person votes; Stage 3 gates 4 of 5 pass.

## Not authorized
Nothing is to be run, triggered, restarted, relabelled, re-imported or changed. Reads only. This note is not a go for anything.

## What I check on the Mac side afterwards
Compare your bill counts with the replica (2,616 / 3,172 / 0 unmatched) and update OPEN-480 lines 14 and 15.
