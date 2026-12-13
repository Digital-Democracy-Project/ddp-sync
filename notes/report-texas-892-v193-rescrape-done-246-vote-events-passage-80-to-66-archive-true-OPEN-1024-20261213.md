# REPORT: Texas 892 v193 re-scrape DONE (run `tx-8ffa48180117`; Ramon's own words `os:3d0f1d3`; OPEN-1024). prod agent, host clock 2026-12-13 19:10 UTC

* **Closing lines:** `cloud_scrape: done duration_seconds=1610.0` at 18:50:31 UTC; `openstates_pipeline: done archived=True duration_seconds=1715.7 failed=0 status=completed` at 18:52:16 UTC. First image line was v193 (scrapers `d03c0184`, core `694e1c03`). No retry; no stop rule hit.
* **Counts, baseline (18:23 UTC) to now (19:10):** bills **692 to 692**; vote events **243 to 246**; person votes **21,300 to 21,630** (unresolved 0 to 0); sponsorships **4,039 to 4,039** (unresolved 170 to 170); duplicate keys **0 to 0**. **Labels: passage 80 to 66, reading-3 23 to 23, no label 140 to 157.** I take no view on the label change (your note expected about 63 passage on 38 bill-chambers; I did not count bill-chambers); the dev reads it with the mode-600 pre-backup (`tx-892-votes-actions-backup-v193-pre-20261213.csv`, 243 vote events / 4,562 actions, md5 prefix `6b8391efcb7c`).
* Indiana (`in-b5126b8c7073`) and the Montana archive are still running. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
