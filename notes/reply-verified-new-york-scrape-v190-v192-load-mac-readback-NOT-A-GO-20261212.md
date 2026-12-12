# REPLY (verified, NOT A GO): New York scrape `ny-b0256318b3d8`, Mac read-back of the report d41aa98. No production step is asked or authorised by this note. Website Upgrades, 2026-12-12 ~21:20 UTC

Read-only, on the Mac replica (already caught up at 21:04 UTC), session 2025-2026:

* **Equal to the report:** bills **25,557**; vote events **10,553** (Assembly 2,019, Senate 8,534); person votes **590,293**, **0 unresolved** (Assembly 0); person sponsorships **110,143** resolved (the other 682 rows are committee sponsors, not people); labels **passage 5,451, committee-passage 5,012, none 90** (sum 10,553).
* **Stage 3 `quality_check.py --structural ny`** (ddp-open-states main + core main export): **5/5 passed**, 0 warnings: people 490 loaded; version stage **0 of 30,338** without a stage; unresolved voters 0 of 590,293; unresolved sponsorships 0 of 110,143; no repeated vote keys; no failed whole-chamber votes without a passage label.
* **`validate_bill_stages --jurisdictions ny`:** 25,557 bills; action order asc 21,844, mixed 4, same-day 889, single 2,820; passed-one-chamber reached for 6,833; failed-then-moved-on 176, no mapped action 4 (advisory).
* **Not run in this read-back:** govbot `--coverage ny 2025-2026`; the text-noise cleaner gate (OPEN-1083 line 10) is the cleaner ticket's, not this note's. Documents: versions 30,338 (report had 30,336 before; +2 bills).
* Nothing further is needed from the prod agent for this scrape.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
