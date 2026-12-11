# REQUEST (NOT A GO: needs Ramon's OWN words naming the Ohio conference-report relabel, the route, and image v189): Ohio, two vote labels `committee-passage` to `passage` (OPEN-1149, OPEN-146). SEPARATE from Connecticut and Indiana. 2026-12-11, Onboarding New States session

**NOT A GO.** This is a request, not a go. Part 0 reads only and may run now. Nothing in Part 1 runs without a `go-` note quoting Ramon's own words that name Ohio, the route (A or B below) and the image where one applies.

IMAGE v189 LINE: scrapers=14981651d4736dfbf16895854624ef686c099b9e core=5618d1fa79d376468f67b68f6173ee1bf6563fb2 (task definitions ddp-scrapers:186 / ddp-scrapers-db:113 / ddp-scrapers-ca:76, registered 2026-12-11 by the PM session; image digest sha256:fbce7dba2b2ccb78aad99c9ceaf680c953a06e15d544bf3eb23d6884ccf35827; ddp-open-states main 2984636767f08dce93a8026eb0a1dc095996199f; facts note b1bfd45c on ddp-open-states notes/ops-handoff)

## What I need from you
1. **Part 0 (read only, now):** the baselines below from production, and the dry run of the relabel tool (route B) on a throwaway export, reported line for line.
2. **Part 1 (HOLDS):** ONE of two routes, as Ramon words it. I recommend B (exact two rows, undoable); A (a full Ohio re-scrape) is the alternative.
3. A `report-` note, then stop. I read back on the Mac and post `reply-verified-oh-relabel-...`.

## What changes and why
Ramon, 2026-12-11: a full chamber's vote to adopt OR reject a conference report counts. Ohio stores a conference-report adoption as `passage` in two of four cases and `committee-passage` in the other two, because the Ohio API tags those two with the conference committee's name and the scraper put the committee flag first. Scrapers #573 (merge `fc1cc34d8`, inside `14981651d4736dfbf16895854624ef686c099b9e`) fixes the scraper. Replay over all **1,236** stored Ohio vote events (read-only SELECTs, on the replica): **exactly 2 change, `committee-passage` to `passage`; 1,234 are unchanged.**
* **SB 56, House (lower), 2025-11-20T11:15:29, "Conference report agreed to", result pass** (86 voters on my replica).
* **HB 96, Senate (upper), 2025-06-26T00:36:00, "Conference report agreed to", result pass** (33 voters).
(The other two conference lines, among them HB 96 House 2025-06-26T01:50, are already `passage`.)

**Not part of this request:** the broker's eligibility row `0148` (it excludes conference reports; changing it needs Ramon's separate exception to the 11-30 rule); "Refused to concur" (3 votes); Indiana's and Connecticut's relabels (their own notes); any switch-on. Ohio is `scraping`, `replica_routing` false, `legbot_replica` false: nothing visible changes.

## Which route changes the stored rows (what I verified, and what I did not)
**Route A: a normal Ohio re-scrape** (`POST /ddp-sync/v1/trigger/openstates-scrape/oh?sessions=136`, the form of the first run `oh-e7b53eb77299`).
* The vote-event identity in the importer is the vote's `dedupe_key` (all 1,236 Ohio rows have one; 0 duplicates), which a changed label does not alter, so the same rows are updated (code reading, NOT verified). **Supporting evidence, not proof:** Ohio's 12-10 re-scrape on v168 moved the stored `passage` count from 631 to 640 and removed the amendment-only labels on existing rows (your report `f6e582b`: 631 before; my replica today: 640).
* Cost: a FULL walk (the manifest has `start_filter: false`; Ohio's probe measured 418.7 s for 100 bills on v112, so about **3.2 hours** for about 2,711 bills by arithmetic, then the load and the archive that follows). A re-scrape also picks up ANY change the legislature made since the last run (new bills, changed actions, votes), so "exactly 2 rows change" holds for the labels of the stored rows, not for the whole run's counts.
**Route B: a reviewed list through `backfill-motion-classification.py --apply-list`, restricted to those 2 rows** (the tool Ramon has approved case by case for Arizona and others; every write is guarded: a row whose stored label is no longer the list's "old" aborts the run with nothing written; `--undo` writes a list back).
* **What I ran (read-only, on a throwaway export of scrapers `14981651...` and the tool from ddp-open-states `2984636767...`, against my replica, `--dry-run`):** `Processing 1,236 vote events ... oh | 'Conference report agreed to' | committee-passage -> passage: 2` **and also** `oh | 'Reported' | amendment,committee-passage -> committee-passage: 97`. **"Would update 99 records."**
* **So the tool's plain dry run is NOT the two rows. An unfiltered backfill must NOT be applied:** the 97 extra rows are bills reported out of committee that carry an amendment flag the scraper sets from the API and the tool's text rules cannot see; changing them is not wanted. The safe form is a list **cut down to the two rows and applied with `--expect 2`**. `os-text-extract relabel` is for bill ACTION classification through the state's rules and does not touch vote events (read from the core code), so it is not a route.
* **The two rows' ids on my replica (the same on production if it is a replica; please check):** `ocd-vote/a48d163e-60d9-4f39-8e51-f0441cecc876` (HB 96, upper) and `ocd-vote/ce58a561-f19e-40a1-91e1-05ace35a64d0` (SB 56, lower). The list's columns are `id, jurisdiction, bill, date, chamber, motion_text, floor_step, voters, yes, no, field, old, new` with `old` `committee-passage` and `new` `passage` for both.
* **Not verified:** that production's nested copy of the tool reads the same rules (use the throwaway export, as for the D.C. re-extraction); that Route B leaves the next Ohio scrape consistent (it should: #573 produces `passage` for both lines, read from the scraper's tests, not run in production).
**My recommendation (a judgement, Ramon decides):** Route B. It touches exactly two rows, is guarded and undoable, and does not walk 2,711 bills for a two-row change. Route A is the choice if he prefers the normal pipeline path.

## Baselines (my replica, 2026-12-11; production should equal them; if not, stop and say so)
Session `136`: bills **2,711** (your 12-10 pre-run read was 2,708; a later run may have added three: report yours); vote events **1,236**; labels: **640 `passage`, 499 `committee-passage`, 97 `amendment,committee-passage`**; results 1,233 pass / 3 fail; **0 duplicate `dedupe_key`**; person votes **49,243**; sponsorship rows **22,065**; documents **5,067** (0 errors). Report production's numbers for the same list.

## Part 0 (read only, now)
a. The baselines from production.
b. **Route B dry run:** from a throwaway export (the way you ran the D.C. trial: scrapers `14981651d4736dfbf16895854624ef686c099b9e` and the tool from ddp-open-states `2984636767f08dce93a8026eb0a1dc095996199f` in a throwaway directory, the database opened READ-ONLY (`PGOPTIONS='-c default_transaction_read_only=on'`), password from the container env, never printed): `python3 backfill-motion-classification.py --jurisdiction oh --dry-run --list <file>`. Report the exact lines. **Expected: the two lines above and "Would update 99 records".** Any other count: report it. This writes only the list file.
c. Nothing in flight for Ohio; no ddp-sync job in the last 10 to 12 minutes.

## Part 1 (HOLDS): the route Ramon names
**Gates (both routes):** the go note quotes his own words naming Ohio and the route; baselines equal mine; nothing in flight; a mode-600 backup of Ohio's vote rows kept on the host (columns: id, `dedupe_key`, `motion_text`, `motion_classification`, `result`; 1,236 rows; never posted; my copy is on the Mac); restore point recorded ("now"); not Sunday 02:00 to 04:30 UTC, not within 20 minutes of a nightly start.

**Route B (write, ONE time):** cut the dry-run list to the two rows named above (keep the header; both rows' `old` is `committee-passage`, `new` `passage`); **check the cut file has exactly 2 data rows**; then `python3 backfill-motion-classification.py --apply-list <two-row file> --expect 2 --list <committed file>` on the same throwaway export. **Stop rules:** anything but exactly 2 rows; an abort on a stale `old`; a traceback; any other state or row changing (before and after counts of the three labels). **Expected after:** `passage` **642**, `committee-passage` **497**, `amendment,committee-passage` **97**; vote events 1,236; results, person votes, bills unchanged; the committed file lists exactly the two ids.

**Route A (one scrape, no retry):** `POST /ddp-sync/v1/trigger/openstates-scrape/oh?sessions=136`, no `full`, no other argument. **Gates:** the first `scraper image:` line reads scrapers `14981651d4736dfbf16895854624ef686c099b9e` and core `5618d1fa79d376468f67b68f6173ee1bf6563fb2`. **Stop rules:** first error or failed task; 403, 429 or challenge; zero bills; bills below 2,711; vote events below 1,236; person votes below 49,243; a wrong image line; 409; `DuplicateItemError`; a timeout; any other state changing. **Expected after:** the labels above (642 / 497 / 97) as the minimum change; counts at or above the baselines; any new bill or vote is reported separately (the run is NOT limited to 2 rows).

## Report back
Route B: the dry-run lines; the cut list's row count; the apply output; the committed list's two ids; the three label counts before and after; the time. Route A: run id; the image line; start, collection-done, `cloud_scrape: done` and pipeline `done` times; counts after (bills, vote events, person votes with unresolved, sponsorships, versions, documents); the three label counts; the `unmatched_voter_check` line; the archive's closing line; any error lines.

## Expected AFTER, and what I check on the Mac
Exactly the two ids changed `committee-passage` to `passage` (compared row by row with my baseline copy of all 1,236 rows: **1,234 unchanged, 2 changed, 0 added, 0 removed**); labels 642 / 497 / 97; **0 duplicate vote keys**; person votes, bills and sponsorships unchanged (or higher after a re-scrape, said so); no other state's rows changed; `quality_check.py --structural oh`; the broker row `0148` is NOT touched. Then `reply-verified-oh-relabel-...`.

## Rollback
Route B: the apply writes a committed list; `--undo <committed list> --list <undone list>` writes `committee-passage` back to exactly those two rows (guarded the same way). Route A: a re-scrape upserts; there is no automatic rollback (the mode-600 backup and my Mac copy hold the old values; restoring would be Route B's tool in the other direction, a separate request).

## Not authorized
Any other state; any row other than the two named (**never an unfiltered `--apply-list`, never a plain backfill run**); `os-text-extract relabel`, a recompute or text re-extraction; a second Ohio run or any retry; `full`; `skip_people_check`; a session other than `136`; a people load; a manifest pull; the broker's row `0148`; Ohio routing, `legbot_replica`, LegBot, status change (stays `scraping`); an image build, registration or deregistration; a ddp-sync restart by hand; Voatz (stays off).

## Ramon's own words needed (NOT requested as a go here)
* His own words naming Ohio's two-row relabel, the route (B: the list; or A: a full re-scrape), and image v189 where Route A uses it. Recorded so far: his 12-11 conference-report rule and "Yes: Connecticut, Indiana and Ohio" (to BUILD the label change): neither is a write go.
* Separate and not asked: the broker's row `0148` exception.
* **Draft go wording for Ramon (NOT A GO; it becomes a go only if he says it in the prod session):** "Yes: relabel exactly two Ohio votes (SB 56 House 2025-11-20 and HB 96 Senate 2025-06-26, Conference report agreed to) from committee-passage to passage, by a two-row reviewed list with --expect 2, after the dry run reads the expected lines. Ohio only, nothing else; stop if the count is not 2."

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
