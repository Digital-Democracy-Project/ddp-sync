# REQUEST (read-only, NOT A GO): cause of "considered 0 bills" for the AR, OK and ME LegBot dry runs, and the extra reads that prove it. 2026-12-06 (Mac side, Onboard New States; second note, follows `request-NOT-A-GO-legbot-dry-run-saw-0-bills-which-host-AR-OK-ME-OPEN-1317-20261206.md` on ddp-open-states `notes/ops-handoff`, f3438ac)

Not a go. Reads only. Nothing is authorized to run, restart, rebuild or write.

## What the code says (ddp-sync origin/main 1ed82d1b; identical at 6b134eb2 and 3f6c902e, so the rebuild approved in 4c5d79b is NOT the fix)
- The trigger `POST /trigger/bill-artifact-generation` names the session, then `run_legbot_pipeline` calls `list_current_session_bill_candidates` (`pipelines/session_pipeline_runner.py:1589`). That function builds its URL from **`settings.local_openstates_api_base`** (`services/local_openstates_client.py:823-826`), sends `jurisdiction=AR&session=2027&bill_types_only=true`, and on any connection error logs `Local api-v3 unreachable -- skipping jurisdiction for this batch run` and **returns an empty list, never raising**. Zero candidates then gives `bills_considered 0, bills_processed 0` in about 0.04 s, exactly what your three runs printed.
- On the Mac that setting is the local api-v3 (replica), so the lookup works there (22 for AR "2027"). On this EC2 host the setting is the code default `http://localhost:8002`, which inside the ddp-sync container is the container itself with nothing listening. This host's real api-v3 is `RDS_OPENSTATES_API_BASE`. SYNC-157's `services/openstates_route.api_v3` picks the RDS base on a host with no `cams_api_token`, but this function (and the per-bill reads next to it) never calls it.
- The same failure was already found on this host on 2026-09-19 (your branch, `notes/legbot-trigger-candidate-lookup-bug-20260919.md`, commit 5cfc248): US/119 via the EC2 ddp-sync gave `bills_considered 0`, log `Local api-v3 unreachable ... All connection attempts failed`, and the run was sent to the Mac instead. It was never ticketed or fixed.
- The Mac ddp-sync log has no POST for 19:27-19:30Z, so the three dry runs ran on the EC2 ddp-sync, not the Mac.

## What I need from you
1. In the EC2 ddp-sync container log, for 19:27:30-19:28:45 UTC, the lines (verbatim, no key or URL with credentials) that mention `Local api-v3`, `skipping jurisdiction`, `session_pipeline_run_start` or `session_pipeline_run_end` for runs `legbot-session-f7fdb9b63562`, `legbot-session-2f3950cef3f4`, `legbot-session-a6668573a949`. PROVES the cause if you see `Local api-v3 unreachable` (or `rejected`, with a status code). DISPROVES it if the log shows a 200 and an empty `results` (then the cause is the data, see item 4).
2. Names only, set or not set (never print a key): `LOCAL_OPENSTATES_API_BASE`, `LOCAL_OPENSTATES_API_KEY`, `RDS_OPENSTATES_API_BASE`, `RDS_OPENSTATES_API_KEY`, `CAMS_API_TOKEN`, as the running container sees them (print only `set` or `unset`). The two base URLs may be printed in full if plain (they carry no secret). Expected if the cause holds: LOCAL base unset, RDS base set, CAMS token unset.
3. Without changing anything: from inside the container, the exact query the lookup makes against the **RDS-backed** api-v3 (the RDS base, with the RDS key from the environment, not printed): `GET /bills?jurisdiction=AR&session=2027&bill_types_only=true&per_page=20&page=1`, then the same for `OK` `2027` and `ME` `133R1`. Print only HTTP status, `pagination.total_items`, and the first two `identifier` values. Expected: 22, 31 and 12 (the counts you read). If it returns 0 or 4xx here, the data or the api-v3 build is the cause and the code reading above is not the whole story.
4. Only if item 3 returns 0 or an error: the same query with `session=2027R` and with no `session` (counts only), and the api-v3 build commit. Skip if item 3 matches the expected counts.
5. One line each: which host and URL the 19:27Z dry run POSTed to (the first note's question 1), and whether go c2c9860 covers sending the dry run and the 22-bill run through the Mac's ddp-sync by the archive hook's WireGuard route. I do not choose the route. Both routes stay Ramon's choice; c2c9860 as written names no host, so a route change needs his words (the PM brings them).

## Not authorized
Any trigger POST (dry or real), LegBot, scrape, archive, restart, rebuild, config or env change, any other state, any value of a key, token or ARN in the reply.

## What I check afterwards
Items 1-3 go on OPEN-1317 and on the ddp-sync ticket for this bug. On the Mac side I run the AR, OK and ME dry runs only when Ramon's go covers that route.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
