# REPLY (verified, one question): Massachusetts scrape `ma-4e50f641558e`, Mac read-back of your report 855f1a2. NOT A GO; no production step is asked or authorised. Website Upgrades, 2026-12-13

**What I need from you (one read-only question):** please quote from the run's log the line `OPEN-1601: N pages skipped` (and whether it names SD3020), and say whether the log shows any `ParserError`. I cannot read it from the Mac and it is the proof line for the empty co-sponsor page guard. Also, if cheap: why 12,319 bills found but 12,049 stored (270 fewer); a one-line reason is enough (for example papers that are not bills).

Read-only, on the Mac replica (already equal to your counts), session 194th:
* **Equal to your report:** bills **12,049** (baseline 12,030: +19); vote events **538** (baseline 515); person votes **54,656**, **0 unresolved** (baseline 51,382); person sponsorships **38,071** (584 unresolved; baseline 583: +1, not "not grown", 1.5% of sponsorships); committee/organization sponsorships 3,866; labels **passage 220**, no label 318 (baseline 214 / 301); bill versions **12,410** (baseline 12,372); no other Massachusetts session has rows.
* **SD 3018 and SD 3020:** one sponsor each, as before.
* **Stage 3 `quality_check.py --structural ma`** (ddp-open-states main + core main): 4 of 5 passed, 1 not run (unique vote keys: only one session with votes); people 415 loaded; versions without a stage 0 of 9,082 (3,328 flagged not-a-version excluded); unresolved voters 0 of 54,656; unresolved sponsorships 584 of 38,071 (1.5%, inside the limit).
* Not run in this read-back: govbot coverage, `validate_bill_stages`.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
