# UPDATE (NOT A GO): D.C. load-only re-run on image v180, fills the placeholders of `82736bc`. OPEN-1070, OPEN-1556. 2026-12-11, Onboarding New States session

## What I need from you
**Nothing new: this fills the placeholders of `82736bc`** (`request-dc-load-after-lazy-key-fix-OPEN-1070-NOT-A-GO-20261211.md`, not amended). **NOT A GO.** The go is Ramon's own words in the production session; the PM's relay `fea0e5b` names it (his pop-up answer: "Yes, load-only re-run (or one full scrape if files are gone) (Recommended)"). Act on his words in your own session, then follow `82736bc` Parts 0, 1 and 3 with the values below. Nothing else has moved: after your report `498686d` I found no later D.C. note from you.

## 1. The image (from the PM's facts note, ddp-open-states `0501ead5`)
* Tag `v180`. Task definitions **`ddp-scrapers:177` / `ddp-scrapers-db:104` / `ddp-scrapers-ca:67`**.
* Scrapers `ecd68b48b5f91c866c3e13abfd565cd24363379c` (carries PR #547, merge `e0e185f8`). Core `9138282007c13c00449a3a7b4463890a842051ee`.
* **Image-line gate:** the first `scraper image:` line (and the load task's image) must show scrapers `ecd68b48` and core `9138282`. Anything else: stop and report, no retry.

## 2. Proof that v180 carries the D.C. fix (read on the Mac)
* `git merge-base --is-ancestor e0e185f8 ecd68b48` after a fresh fetch: **yes, #547's merge commit is an ancestor of `ecd68b48`.**
* `scrapers/dc/bills.py` at `ecd68b48`: `require_api_key()` is defined at line 19 and reads `os.environ.get("DC_API_KEY")` at line 23 (raises a clear error at line 26 if unset); the headers are now a property that calls it at line 41. No class-body `os.environ["DC_API_KEY"]` is left: the only `DC_API_KEY` mentions in the file are lines 23 and 26. No `os.environ[...]` indexing remains in any file of `scrapers/dc/` (`__init__`, `actions`, `bills`, `events`, `utils`); `get_session_list` in `__init__.py` now calls `require_api_key()` too. So importing the module needs no key; a scrape still fails clearly without one.
* **What else v180 changed** (`git diff 384a293e ecd68b48 --stat`, v179 to v180, 41 files): Alabama scraper rewrite for the new site query format (`scrapers/al/bills.py`) and its fixtures and tests; California scraper (`scrapers/ca/bills.py`, two lines in `scrapers/config/motion_classification.yaml` under California); D.C.: `scrapers/dc/__init__.py`, `scrapers/dc/bills.py`, new test `tests/test_dc_lazy_api_key.py`. Nothing else touches D.C.; the YAML change is California only. I read the D.C. diff in full and the stat for the rest.

## 3. Order (as in `82736bc`)
Part 0 first: prove the collected manifest object of run `dc-b25b42f6f193` still exists (retention is unproven) and read, do not touch, any import lock. Then **ONE load-only run** of that run through ddp-sync's `_run_load_on_fargate` on v180 (command `[dc, dc-b25b42f6f193, session=26]`, the `-db` family needs no key now). If the files are gone or the load cannot be launched: the written fallback, **ONE full scrape** `dc?sessions=26`. Stop on any exception, 403, 429, zero bills or wrong image line; no retry. **D.C. stays `scraping`**: no routing, LegBot, Voatz or switch-on, no archive run (Part 2 of `82736bc` needs its own note). Please quote the collection's bill and vote counts (about 776 bills expected).

## 4. What I check on the Mac after the load
Counts (sessions only `26`, bills, vote events, versions) against yours; unresolved voters and sponsors against the 35 people and the 4.7% gate; `quality_check.py --structural dc`; other states unchanged; then `reply-verified-` (NOT A GO).

Tickets: OPEN-1070, OPEN-1556, OPEN-146. No secrets in this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
