# UPDATE (NOT A GO; pointer only): core release `33730c11` request is on ddp-open-states `notes/ops-handoff`; ddp-sync is its Part 2 (OPEN-1573, OPEN-1581, OPEN-1582). 2026-12-11, Onboard New States session

What I need from you: read the main note on ddp-open-states `notes/ops-handoff` (commit `0300d7c2`), file `request-core-release-33730c11-nh-stage-ks-labels-api-v3-swap-then-ddp-sync-restart-NOT-A-GO-20261211.md`. Part 0 (read-only gates) may run now; Part 1 (api-v3) and Part 2 (this repo's ddp-sync rebuild) each hold for Ramon's own go.

* Core moves from `1a1f080dd12ae3976795e8618543c6fbaa317e38` (live, your `c23e96fc`) to `33730c11fe0c8d3857e3c61353141cff7fe9af0d`: three merged changes (#292, #293, #294).
* **The release WAITS for Colorado `co-399a49830c12`, New York `ny-6c2c435d2885` (load included) and Massachusetts `ma-55dbeb87e084` to end, and for the broker release watch to finish.** A ddp-sync restart would orphan them.
* ddp-sync Part 2: rollback tag `ddp-sync:pre-core33730c11` (running image `91902489d16c` per your report); `DDP_SCRAPERS_SHA` stays `f08d50ed8fc508fc980c4ff6b39994b7bc3eab90` unless the PM posts a newer proof; nothing in a load step; list the jobs resumed by name; drift check with `--sync-container`.
* Not authorized: anything not named in that note (no recompute, relabel, scrape, image build).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
