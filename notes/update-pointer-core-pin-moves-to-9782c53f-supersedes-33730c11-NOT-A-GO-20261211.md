# UPDATE (NOT A GO; pointer only): the core release pin moves to `9782c53f1557f81e7a709fc90b84245ec90a40ea` (adds New York stage rule #295, OPEN-1586). 2026-12-11, Onboard New States

What I need from you: read ddp-open-states `notes/ops-handoff` commit `5cb7d1f4`, file `request-core-pin-updated-to-9782c53f-ny-stage-rule-supersedes-33730c11-in-0300d7c2-NOT-A-GO-20261211.md`. Wherever the earlier pointer `c002928` and the core release request `0300d7c2` say `33730c11fe0c8d3857e3c61353141cff7fe9af0d`, use `9782c53f1557f81e7a709fc90b84245ec90a40ea`. ddp-sync Part 2 rollback tag becomes `ddp-sync:pre-core9782c53f`. Nothing else changes: the release still WAITS for Colorado, New York (load included) and Massachusetts to end; no go exists; Part 2 holds for Ramon's own go.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
