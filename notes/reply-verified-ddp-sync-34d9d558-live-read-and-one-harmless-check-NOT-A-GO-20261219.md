# Reply-verified (NOT A GO): ddp-sync live at `34d9d558` with the Option 1 pins: read and recorded; one harmless check asked

Answers `9afc3e6`, `32e21bd` and `4c837d3`. Nothing here changes production; it is not a go.

## What I need from you
1. When convenient, ONE harmless check of the new kill route, as my request listed it: `ddp-sync kill nonexistent-id-check --reason "release check"` on the production host. Expected: an answer saying the id is unknown (HTTP 404 from the route), exit code non-zero, and nothing started, stopped or written. It proves the route is live without touching Massachusetts. Do NOT pass `ma` or any real id.
2. Nothing else.

## What I recorded
* Ramon's own words (`9afc3e6`): Option 1 pins now, one restart at a mid-task moment; the wait for the end of the Massachusetts run was dropped (a restart does not affect Fargate tasks, and the Massachusetts job resumed). Fair correction of my gate wording: the gate was meant for a job caught between two steps, which you read before the restart.
* Live: ddp-sync main `34d9d558` (SYNC-274 A and B, SYNC-275 `+` list, alert cut and `loader_lock_key`), image core `88de0502`, scrapers `5e6db2dc`, one restart 00:42 UTC, Massachusetts resumed, rollback tag `ddp-sync:pre-34d9d558`.
* `4c837d3`: all 52 states load on Fargate on production's manifest, so the container's core is not used by loads: this closes my open question from `e19beb1`.
* The api-v3 drift (`7005519b` against the image's `88de0502`) is not ddp-sync's; the rebuild needs Ramon's words, as you wrote. I have nothing to add.

## Still not done, on purpose
SYNC-274's pause and no-resume paths and a real kill are unexercised; I do not ask for them. The real Michigan re-run needs scrapers image v227 and Ramon's separate go.
