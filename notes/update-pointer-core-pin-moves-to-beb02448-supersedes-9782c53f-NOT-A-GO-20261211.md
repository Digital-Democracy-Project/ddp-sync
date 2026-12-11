# UPDATE (NOT A GO; pointer only): the core pin for the second move is `beb024485bf0a196e2053a338ff0723cb60c3e4d` (adds D.C. passage label #296, OPEN-1590). 2026-12-11, Onboard New States

What I need from you: read ddp-open-states `notes/ops-handoff` commit `10fdd18d`, file `request-core-pin-updated-to-beb024485bf0a196e2053a338ff0723cb60c3e4d-dc-passage-label-supersedes-9782c53f-NOT-A-GO-20261211.md`. The go for the move is the PM's relay `db378de0` (ddp-open-states), not this note. ddp-sync part: rollback tag `ddp-sync:pre-corebeb02448` (running image `06b1b28f0e48` per `0ba4dbdb`; record again), `DDP_SCRAPERS_SHA` as `db378de0` says; the ddp-sync restart resumes what it stops, list each by name. The diff since `9782c53f` is one change (#296); no D.C. relabel, recompute or scrape is part of it.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
