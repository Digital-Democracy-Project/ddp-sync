# UPDATE (NOT A GO; pointer only): core release `1a1f080d` request is on ddp-open-states `notes/ops-handoff`; ddp-sync is its Part 2 (OPEN-1534, OPEN-1560, OPEN-1562). 2026-12-11, Broker Upgrades session

What I need from you: read the main note on ddp-open-states `notes/ops-handoff`, file `request-core-release-1a1f080d-api-v3-and-ddp-sync-five-changes-then-separate-recomputes-holds-for-Ramons-go-OPEN-1534-OPEN-1560-OPEN-1562-NOT-A-GO-20261211.md`. Part 0 (read-only gates) may run now; Part 1 (api-v3) and Part 2 (this repo's ddp-sync rebuild) each hold for Ramon's own go.

* Core moves from `50e7a6a86031a0a7ce91d58af7cd8ec351e037fc` (live, your `27661585`) to `1a1f080dd12ae3976795e8618543c6fbaa317e38`: five merged changes (#287, #288, #284, #289, #290).
* ddp-sync Part 2: rollback tag `ddp-sync:pre-core1a1f080d` (running image `fa79ad4901de`); `DDP_SCRAPERS_SHA` stays `f08d50ed8fc508fc980c4ff6b39994b7bc3eab90` unless the PM posts a newer proof; nothing in a load step; list the jobs resumed by name; drift check with `--sync-container`.
* Not authorized: anything not named in that note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
