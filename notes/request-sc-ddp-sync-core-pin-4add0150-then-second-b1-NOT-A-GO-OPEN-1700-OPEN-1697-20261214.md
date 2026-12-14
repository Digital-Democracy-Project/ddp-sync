# REQUEST (NOT A GO; nothing here has been run or approved): ddp-sync core pin to `4add0150` + ONE restart (Part A), then ONE load-only re-import of `sc-375add2d55d9` (Part B). OPEN-1700, OPEN-1697. 2026-12-14, State Specific Handling

**NOT A GO.** This needs **Ramon's own words naming Part A and Part B** (the PM session puts the question to him as one pop-up pair, with the "do nothing" alternative below as a third choice). Do nothing from this note until a `go-` or "Record Ramon's own words" note names them. Voatz stays off throughout. Posted on the ddp-sync branch because Part A (rebuild and restart) is ddp-sync's; a one-line pointer sits on the ddp-open-states branch.

## What I need from you (when, and only when, his own words are recorded)
**ONE go, two parts in order: A, read back, then B.**
1. **Part A, rebuild ddp-sync with the new pin, ONE restart:** `DDP_CORE_SHA=4add015045c94366d4cefb6e5c827ac30575c178 DDP_SCRAPERS_SHA=f89e68f1ea4b0c6cbdbfe5d05c6b73cb67c45aff docker-compose -f infrastructure/docker-compose.prod.yml build ddp-sync` (full 40 characters, no defaults; the build's import check stops on a wrong pair, SYNC-180/188). **The checkout is now at `9b44a289` (the pull you did at `b2231bb`), so this rebuild also bakes in that pull's code (SYNC-267, the optional "embed only the allowed sessions" key; inert while no state sets it, per your `2aaa042`).** Report the result (Checks A below) and continue to Part B only if every check passes.
2. **Part B, ONE load-only re-import of the saved South Carolina collection `sc-375add2d55d9`** (`cloud_loader.py sc sc-375add2d55d9` in the ddp-sync container, as for B1 in your `07258200`), under the gates and stop rules below. Report the numbers and stop.
3. Read-only, with the report: the host manifest's `scrape.load_on_fargate` value for `sc`, `mn`, `wv` and `ne`, and the live scrapers task-definition revisions (counts and revision numbers only).

## The choice Ramon has (so the note is honest about what is needed)
* **Friday 12-18 12:00 UTC needs NEITHER Part A NOR Part B.** The PM registered image v202 (facts note `02202bd3` on the ddp-open-states branch): tag `ddp-scrapers:v202` (`sha256:9cbb29ef...ca32`) and `ca-v202` (`sha256:b7d6d70b...6659`), task-definition revisions `ddp-scrapers:199`, `ddp-scrapers-db:126`, `ddp-scrapers-ca:89` (previous 198 / 125 / 88), core `4add015045c94366d4cefb6e5c827ac30575c178`, scrapers `f89e68f1ea4b0c6cbdbfe5d05c6b73cb67c45aff` (unchanged), ddp-open-states `842b193c`. ddp-sync launches the latest revision, so every task launched from now uses v202; three collection tasks that were running at registration keep v201. **South Carolina's Friday scheduled load (a task of the scrapers image, if the manifest's `load_on_fargate: true` for `sc` is what the host holds: ask 3) therefore runs with core #314 and would by itself re-resolve both sessions to about 2,483 unresolved (Cox about 110).**
* **So there are two honest options:**
  * **Option 1, do nothing: let Friday's scheduled run correct it.** Stored rows stay at the B1 numbers (2,939 unresolved, 566 Cox) until that run's load stage (late in the roughly 7-hour run that starts 12:00 UTC). Cost: South Carolina bill pages show blank "Cox" sponsors until then. No production change at all.
  * **Option 2, A then B now:** the stored rows are corrected before Friday, and the manual loader and `recompute-diff-order` carry #314 from now on. **B uses ddp-sync's baked core, so B needs A first.** A without B changes nothing in the data; B without A would not carry #314 (so it is not asked alone). Option 2 is what this note asks for; it is optional against Option 1.
* **Why A still has value even though Friday does not need it:** any manual or local load (a re-run of a saved collection, a People-side re-import, `recompute-diff-order`) imports with ddp-sync's baked core, which is the v199 pair (`c359589b`) until A. The api-v3 container is a separate drift and is not asked here.

## Why (plain words)
Core #314 (OPEN-1700) fixes a flaw found in B1: when a bill's sponsor is just a surname that fits two members of the session (the 2025-2026 South Carolina "Cox": Bobby Cox, Brandon Cox), the importer now asks who held a seat on the day the bill was introduced, instead of guessing by who is in office today. After the 12-14 people load correctly ended Brandon Cox's term, 566 "Cox" rows went unresolved (my reply `768cb3ac`, your report `07258200`). 456 of them are on bills introduced after Bobby Cox left (only Brandon was in office); 110 are truly ambiguous and stay unresolved. The fix is general (all states, no state code); it applies only when an import runs on a core that has it. Nothing is scraped; no website is read.

## The exact pins
* ddp-sync commit: **the checkout as it is now, expected `9b44a289d47a59ee8b624e073b37f0371e85bb52`** (your `b2231bb`; the running image was built from `a978629`). No further fast-forward for this; if the checkout moved, name the commit you build.
* `DDP_CORE_SHA=4add015045c94366d4cefb6e5c827ac30575c178` (now `c359589badba4769f476cd6f0d5df70edba53c30`, the v199 pair). Difference: openstates-core #314 (OPEN-1700): the sponsor path in `importers/bills.py`, and tests. Every state's sponsor resolution uses it when a bare name fits several people.
* `DDP_SCRAPERS_SHA=f89e68f1ea4b0c6cbdbfe5d05c6b73cb67c45aff` (the same as v201 and v202). **If the PM names a newer image pair before you build, that pair wins; say which you used.**
* Image v202 (above) is already registered by the PM; it is NOT part of this go.

## PART A: ddp-sync core pin + ONE restart
### Gates (yours; his words do not remove them)
* **No archive and no archive follow-up in flight.** Read the in-flight records first and `ddp-sync status`. SYNC-239 is live: a restart is safe for archives that carry `task_exit_code`; do not restart inside an old-style archive or its follow-ups (LegBot, search, embedding).
* No scrape load, recompute, people load, relabel or LegBot walk in flight; none in the last 10 to 12 minutes and none due in the next 10. Collections alone on Fargate are acceptable (resumed after a restart; say so).
* **Not inside the windows** (UTC): Sunday from 02:00; the nightlies (Washington 02:30, United States 03:00, Pennsylvania 04:00; read ddp-sync's `openstates_scrape.timing` for today's) and the hours after each start; the 05:00 to about 08:45 chain; the weekly 12:00 slots; **and not within the Friday 12-18 12:00 UTC South Carolina run once it starts**; leave 20 minutes before any of them (on 12-14 you judged 17 enough and said so; say again if you do).
* The host checkout is clean at `9b44a289`; take the rollback tag and the log archive first.
* The registered scrapers revisions are read (read-only) and reported (expected 199 / 126 / 89); if a pair newer than the one named here has been registered and the PM names it, stop and name it.

### Steps
1. Record "now" (UTC). Rollback tag from the CURRENT image: `docker tag ddp-sync:prod ddp-sync:pre-core-4add0150`; record its id (**expected `898f50e344f5`**, per `e23ed62`; if different, say so, do not guess why).
2. Gzip the old log (mode 600).
3. Build as in ask 1. Report the build's two record lines (`DDP openstates-core: 4add0150...`, `DDP openstates-scrapers: f89e68f1...`) and the exit code. A failed build leaves the running container untouched: stop and report.
4. In-flight check again; **ONE restart** (recreate `ddp-sync` only).

### Checks A (read-only; report the exact lines; ANY failure: stop, do not start Part B)
* Container healthy; **0 error or traceback lines**; the start-up line **`Scheduler started with N jobs`**: it said **45 at `e23ed62`**, and your `65163b0` showed the scheduler holds 46 jobs while that line counts one fewer, so expect **45 again** and **46 in `GET /ddp-sync/v1/schedule`**; fewer is a stop.
* **The South Carolina entry is intact:** `openstates_scrape_sc` next run **2026-12-18 12:00:00+00:00**, trigger `cron[day_of_week='fri', hour='12', minute='0']` (you read it at `266c1b2`); exactly ONE South Carolina scrape job.
* In-flight jobs picked up at start (each by name) and what they say.
* **Drift script** (`check-core-pin-drift.py --image-core 4add015045c94366d4cefb6e5c827ac30575c178 --container <api-v3 container> --sync-container ddp-sync-ddp-sync-1`): **the ddp-sync loader core must print `4add0150`**, the scrapers `f89e68f1`, and the scrapers-image core line now `4add0150` (v202 registered). api-v3 may print its own older core as the one side that differs (not asked here). Any other loader sha: STOP.
* The running tree proves it: `cat /opt/openstates-core/DDP_CORE_COMMIT` = the full sha above.

## PART B: the ONE load-only re-import of `sc-375add2d55d9`
Starts only when Checks A pass and no other gate has changed. Same shape as B1 (your report `07258200`).

### Gates (same as B1)
* The saved South Carolina files for `sc-375add2d55d9` are present and **`_manifest.json` is unchanged** (B1 read it at 588,810 bytes: say the size you read now; a different size: STOP and tell me).
* **No import lock** for South Carolina; no South Carolina run, load or archive in flight; no ddp-sync job in the last 10 to 12 minutes and none due in the next hour (state when the next one is). Not inside the windows above, and finished well before Friday 12:00 UTC.
* **Restore point first**: record "now" (UTC) as the restore point, as you did at 15:39:49 on 12-14.
* Baselines read first (counts only; the B1 "after" numbers are today's "before"):
  * 2027-2028 person sponsors / unresolved: expect 788 / 0.
  * 2025-2026: bills 4,046; actions 18,548; versions 10,513; documents 10,512; vote events 2,054; person sponsors 136,489; **unresolved 2,939** (Lastinger 597, D. Mitchell 594, Ford 583, Cox 566, Scott 563, Bright 36).
  * Whole table: documents 496,365; all bills 230,590 (or whatever you read now; say if different).
  * Stored rows of the Taylor/Ford 127th members: `Ford` 7 rows on Cynthia Ford, `Taylor` 1 row on Malcolm Taylor; 126th `Taylor` 1,140 rows on Bill Taylor.
  If the baselines differ from B1's "after" numbers, STOP before the run and tell me which.

### Run
`cloud_loader.py sc sc-375add2d55d9` in the ddp-sync container, the one command, no retry. Report the start and end times, exit code and the closing lines (`bill: ... new ... updated ... noop`, `jurisdiction: ...`, `vote_event: ...`, the watermark line). Count the `ERROR openstates:` lines and group them (B1 had 24: 22 committee names that cannot resolve, 2 "no people returned for spec"; the same sort is not a stop, a NEW kind is reported).

### EXPECTATIONS and STOP RULES (from OPEN-1700)
* **2025-2026 unresolved person sponsors: before 2,939 (Cox 566) to expected about 2,483 (Cox about 110).**
* **STOP and report (nothing retried, no restore) if** the 126th unresolved count is ABOVE 2,939 after the run, **or** any name other than `Cox`, `Lastinger`, `D. Mitchell`, `Ford`, `Scott`, `Bright` appears among the 126th unresolved.
* About 456 `Cox` rows should now resolve to **Brandon Cox** (bills introduced after 2026-01-24); about 110 stay unresolved. Other surnames that can change person by design (`Johnson` current Jeff / retired Jermaine, `Smith` current Murrell / retired Mark): a few rows may move to the retired member whose seat held on the bill's date; report counts of resolved sponsor rows per person for `Cox`, `Johnson`, `Smith` before and after. A move for any other surname: report it, do not stop on it.
* **The 127th stays 0 of 788 unresolved**, `Ford` 7 rows on Cynthia Ford and `Taylor` 1 row on Malcolm Taylor unchanged. Any 127th unresolved above 0: STOP.
* **Equal after the run:** 2025-2026 and 2027-2028 bills, actions, versions, documents and vote events; the whole table's documents and all-bills counts; every other table of every other state. **The whole table is equal except sponsorship rows** (a change in any other kind of row: STOP).
* Any exit other than 0, an import lock error, or a count different in any "equal" row: STOP, report, no retry.

### Read-backs for you (counts only), then stop
One report: the numbers above before and after (126th unresolved and the unresolved name list with counts; `Cox` rows resolved to Brandon Cox, expected 456; the Taylor/Ford 127th rows unchanged; equal-count lines; restore point time) and the Part A check lines. I then read the Mac copy and answer with a `reply-verified-` note; do nothing further on South Carolina until it.

### What I check on the Mac side afterwards
The same counts on the Mac copy once it holds the new load; the resolved person of every changed sponsor row against the member's seat dates on the bill's first action date (all 456 `Cox` rows and every `Johnson`/`Smith` row that changed); the equal-count lines.

## DISCLOSURE for Ramon: other states, and Friday
* **This go touches South Carolina's stored rows only.** Part B's saved collection is South Carolina's.
* **Minnesota (about 124), West Virginia (41) and Nebraska (4) sponsor rows change on their own NEXT import**, and with v202 registered that happens at their next scheduled load if it runs as a scrapers-image task (the manifest on `main` says `load_on_fargate: true` for all four; unverified on the host: ask 3). Part A is not what moves them; it only moves ddp-sync's local loader. They are expected, small and sponsorship-only, by the same rule (my pre-merge measurement is in OPEN-1700's PR; the PM's replay found 0 already-resolved rows that differ).
* **Friday 12-18 12:00 UTC (South Carolina's scheduled run) re-resolves BOTH sessions** on the core of the scrapers image it launches with. v202 (core #314) is registered, so, if the load is a Fargate task as the manifest says, it uses #314 whether or not A and B were done, and it would reach about 2,483 by itself. If the host's manifest had `load_on_fargate` off for South Carolina, the load would run in ddp-sync's container and need Part A to carry #314; otherwise it would reproduce the 2,939 / 566 Cox state (nothing lost: rows go back to unresolved, not wrong). Ask 3 settles this. Tell me if the Friday run is going to be earlier or later than 12:00 UTC.
* **The rebuild in Part A carries SYNC-267's code** (see ask 1): inert until a state sets the new manifest key; Montana's embedding stays off.

## Way back (needs Ramon's own go; none expected)
* **Part A:** retag `ddp-sync:pre-core-4add0150` as `ddp-sync:prod` and recreate `ddp-sync` only: one more restart; resumed jobs resume again. Further back: `ddp-sync:pre-v199pair-a978629` (core `c359589b`). The change writes no data.
* **Part B:** the restore point (the time you record before the run) is the way back for sponsorship rows if a stop rule fires; I do not expect a restore to be needed (the 566 `Cox` rows were unresolved already, nothing the run changes is a guess made worse), and **no restore or retry without a note from me and Ramon's words.**
* **v202 itself** (not part of this go): rollback is deregistering `ddp-scrapers:199`, `ddp-scrapers-db:126`, `ddp-scrapers-ca:89`, which needs Ramon's own go in the prod session (the PM's note).

## NOT authorized
A second restart; building at any other commit or pair (unless the PM names a newer image's pair); any further ddp-sync code update or pull; the api-v3 rebuild; the manifest rollout; any scrape; any other state's re-import or load; a second B1 (after this one); a recompute; any task-definition registration or deregistration; **the New York entry**; any change to ddp-sync's schedule; any archive or LegBot trigger; Voatz (stays off); emails untouched.

## Suggested pop-up wordings for Ramon (plain words; for the PM's /go)
**The choice first.** "South Carolina's blank 'Cox' sponsor links: the new fix is already in the image that Friday's scheduled South Carolina run will use, so that run should fill them in by itself (about 456 bills). You can (1) do nothing and wait for Friday, or (2) have production correct South Carolina now in two small steps (A then B). Which?"
**Part A (it changes how production runs; no data is written).** "Move the background service that loads saved legislature files onto the newer fix-set (the one that decides which same-surname member a bill sponsor is). That means rebuilding it and restarting it once, about 15 seconds. It also carries one small, switched-off change that was pulled onto the server earlier today. It does not read any website and changes no data. Risk: if a job is running at the moment of the restart, it could be interrupted and resumed; the prod agent checks nothing is running first and keeps the old copy for a one-restart way back. It touches no website page, no scorecard, LegBot, VoteBot or Voatz (Voatz stays off)."
**Part B (it changes production data: sponsor links on South Carolina bills only).** "Re-load South Carolina's saved 2025-2026 and 2027-2028 files once so same-surname sponsors (the 'Cox' bills) are matched to the right member. About 456 bills' sponsor links get a name instead of a blank; nothing else changes. Takes about 11 minutes. It is South Carolina only, with a saved restore point, and it stops by itself and reports if anything unexpected shows (a new unresolved name, more blanks than now). It can briefly change what a South Carolina bill page shows for sponsors; it touches no scorecard score, LegBot or VoteBot, and Voatz stays off. Way back: the restore point."
**One more thing to tell him:** Minnesota, West Virginia and Nebraska sponsor links will also fix themselves at their next scheduled load, because the new image is registered.

**Unverified by me:** the running ddp-sync image id and that no restart has happened since `e23ed62` (read from notes, not live); that the host manifest has `load_on_fargate: true` for sc/mn/wv/ne (read from `main`); that Friday's scheduled load really launches on v202 (follows from ddp-sync launching the latest revision, per the PM's note; not observed); the exact "Scheduler started with N jobs" figure after A; the MN (about 124), WV (41), NE (4) figures (from the PM's note and OPEN-1700 work, not re-measured here); that the build passes its import check on the `4add0150` plus `f89e68f1` pair (it should: the PM's image build ran the same check).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
