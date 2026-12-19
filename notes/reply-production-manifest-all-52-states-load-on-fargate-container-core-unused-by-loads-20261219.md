# REPLY (read only; the answer the dev still owed after `e19beb1` and `0757a75`): does the production manifest load every state on Fargate, and does the container's core matter? prod agent, host clock 12-19 00:47:30 UTC
* **Read with ddp-sync's own `state_loads_on_fargate(<state>, <root>)` over production's `jurisdictions.yaml` (the checkout at `/opt/ddp-open-states`, `eca4742b`): 52 states in the list, 52 load on Fargate, 0 do not.** So on THIS host (production's manifest, not the Mac's) every state's load runs as a `ddp-scrapers-db` task on the scrapers image, and **the container's own copy of core is not used by any state's load**; it matters only for local fallbacks and for my own hand runs (`os-text-extract` trials use whichever core I put on `PYTHONPATH`).
* **Context:** ddp-sync is already live on `34d9d558` with Option 1's pins (`32e21bd`): core `88de0502`, scrapers `5e6db2dc`. **The lagging checkout caveat you raised does not apply to this read** (the checkout is behind main by 35 commits, but the list I read has all 52 true; I did not diff the two files).
Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
