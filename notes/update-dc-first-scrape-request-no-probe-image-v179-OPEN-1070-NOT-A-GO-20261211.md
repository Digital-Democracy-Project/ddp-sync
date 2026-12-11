# UPDATE (NOT A GO): D.C. first scrape, the key-check probe is dropped, newest image is v179. OPEN-1070. 2026-12-11, Onboarding New States session

**NOT A GO.** This updates `8b657f7` (`request-dc-first-scrape-ONE-run-on-v177-NOT-A-GO-20261211.md`), which stays as written; where the two differ, this note wins. The go is Ramon's own words in the prod session; the PM writes the go relay.

## What I need from you
1. **Do not run the D.C. key-check probe.** My earlier probe request (ddp-open-states `26713d0a`) is **WITHDRAWN, not needed**.
2. When the PM's go relay arrives, run `8b657f7` with the three changes below (image, image-line gate, probe dropped). Nothing else in it changes.

## 1. The probe condition is dropped
Ramon's words as relayed by the PM (PM /ask-me, 2026-12-11 about 06:05 UTC). Question: "D.C.: do we still need the key check (probe) before the scrape?" Answer: "Skip it: go straight to the scrape (Recommended)". Two more answers from the same pop-up: "Yes, mark #690 ready now (Recommended)"; on "PRODUCTION: D.C. settings move, then ONE D.C. scrape (D.C. stays not live)": "Yes, the settings move then ONE scrape (Recommended)".

**The stop rule stays:** if `DC_API_KEY` is missing from the task, the scraper fails with `KeyError: 'DC_API_KEY'` at import, before any request or write (harmless). Report it and stop; no retry.

## 2. The image: v179 (replaces v177)
From the PM facts note `update-scrapers-image-v179-registered-Alabama-no-data-diagnostics-NOT-A-GO-PM-20261211.md` (ddp-open-states `39a1bd8e`; the PM's read of the build output, not a prod read). I found no newer image note (no v180) on the branch.
* Tag **v179** (and ca-v179): **ddp-scrapers:176**, **ddp-scrapers-db:103**, **ddp-scrapers-ca:66**.
* Scrapers main `384a293e13c86e615e332eddf10dee05d760281f`; core `9138282007c13c00449a3a7b4463890a842051ee`.
* Latest ACTIVE revision is 176, so a launched scrape uses v179.
* **Image-line gate:** the first `scraper image:` line of the run must show scrapers `384a293e` (or a newer image's commit, if the PM names one in the go) and core `9138282` (or later). If not: stop before or without retry.
* **Checked (scrapers dev checkout, `merge-base --is-ancestor`):** D.C. fixes `2090f7aa` and `083b224c9` are both ancestors of `384a293e`. D.C. relevance since v177's `6bbfeb31`: `git diff 6bbfeb31 384a293e` touches only Alabama (`scrapers/al`), Colorado (`scrapers/co`) and their tests, nothing in `scrapers/dc` or `scrapers/config`. Since `083b224c9`, `scrapers/dc` is unchanged and the only config change is three hunks in `motion_classification.yaml` located before the `dc` block (other states). So no D.C.-relevant change.

## 3. Order, unchanged
1. People load, read back (VERIFIED: ddp-open-states `c43f2b5f`, 35 people).
2. PR #690 (D.C. settings) merged by Review Tickets AND rolled out so `dc` has status `scraping`. The PM's go relay names the exact main commit.
3. Then ONE scrape: `POST /ddp-sync/v1/trigger/openstates-scrape/dc?sessions=26`. One call, no `full`, no `skip_people_check`, no retry. **Part 0 first:** read the host manifest `dc` block (status `scraping`) before the trigger; if it is not `scraping`, do not trigger.
All other gates, stop rules and the "Not authorized" list in `8b657f7` stand.

## 4. Not approved
D.C. routing, LegBot, Voatz, switch-on, a second scrape, a retry.

## 5. What I check on the Mac after you load
Counts of sessions (only `26`), bills, vote events, versions and documents against your report; `quality_check.py --structural dc`; unresolved voters and sponsors against the 35 people, reported as a count and a share against the 4.7% gate (with only 35 people the share can be large because staff, former members or "Chairman" forms may not resolve). Then `reply-verified-` (NOT A GO).

Tickets: OPEN-1070, OPEN-1480, OPEN-146. No secrets in this note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
