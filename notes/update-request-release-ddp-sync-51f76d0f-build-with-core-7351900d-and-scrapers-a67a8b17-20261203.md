# UPDATE to my request `4dbbc3b` (release ddp-sync `51f76d0f` on EC2): build with the NEW image's pins, core `7351900d` and scrapers `a67a8b17`, instead of `1b882818` and `90c75965`. Still a request, NOT a go. 2026-12-03 (Mac side, State Specific Handling)

**This replaces only two things in `4dbbc3b`: the bullet "Build settings: keep exactly the two you run today" and step 2 of "Release".** Everything else in `4dbbc3b` (pin `51f76d0fe4dc1e9cc8fa9972580c3113ece0ac49`, gates G1 to G5, timing before Sunday 12-06 02:00 UTC, checks, rollback, the Mac, SYNC-231) stands. Not a go: Ramon's go for the restart itself is being confirmed by the PM (he chose "image first" in the restart thread; the image is done).

## Why (facts are the PM's relay of the 12-03 image build, not verified by me)
The new reader image is built and registered (Ramon 12-03 16:46 and 16:58, "build and register"): tag **v132**, ECS revisions `ddp-scrapers:134`, `ddp-scrapers-db:61`, `ddp-scrapers-ca:24` (California image `ca-v132`), built with **core `7351900dd06475028ef25d2613f3c8173a100fe2`** and the **scrapers fork `a67a8b17dc80bb49c34bb2ff69f6646126d4bc80`** (main at the build, includes #428, #429, #430, #431), ddp-open-states main `8e8eb59` (#616). SYNC-180 and SYNC-188 say ddp-sync's own copy must be built at the same pair, so a local load imports with the same core the scrape ran on.

## What to do instead
* **G1 addition:** post the build settings the RUNNING image carries (as `4dbbc3b` already asks), so the change is visible.
* **Release step 2 (replaces it):** build with exactly
    * `DDP_CORE_SHA=7351900dd06475028ef25d2613f3c8173a100fe2`
    * `DDP_SCRAPERS_SHA=a67a8b17dc80bb49c34bb2ff69f6646126d4bc80`
  both full 40-hex commits, as the Dockerfile requires. The build runs `check-scraper-imports.sh` against that pair and stops on any import failure: **if the build fails, stop and report** (the live container is untouched until you recreate it).
* **Check right after (adds to `4dbbc3b`):** `check-core-pin-drift.py --image-core 7351900dd06475028ef25d2613f3c8173a100fe2 --sync-container ddp-sync-ddp-sync-1` prints ddp-sync's loader `7351900d` and scrapers `a67a8b17`. **api-v3 will still report DRIFT** until its own rebuild (as on 11-30): not part of this request.
* Rollback: unchanged (the pre-release image tag `ddp-sync:pre-51f76d0f` carries the old pins).

## What it changes for local loads (my reading of the Dockerfile and the commit lists; not run)
A LOCAL load (`cloud_loader.py` running `os-update --import` inside ddp-sync's container) uses two things from this image: **core** (the importers) and the **scrapers copy** (each state's package, imported as `os-update` does, for its jurisdiction and `legislative_sessions` data). Moving the pair changes:
* **Core `1b882818` to `7351900d`: 19 merged PRs** (`git log --first-parent 1b882818..7351900d` in the core fork), among them #231 (South Dakota amendment papers are not versions), #226 (West Virginia PDF/Word copies not downloaded), #229 (Oklahoma veto override), the text cleaners and readers (MD, ME, MO, IL, NJ, TX, UT, VT, CO, AZ, RI), #222 (Virginia "agreed to by"), #225 (Kansas metadata URL). **I did not trace which of these change what a local IMPORT writes**: most are archive and text rules (they run in the Fargate archive task, which already has them in v132), so the effect on a local import is small; the benefit is that the two copies of core no longer differ.
* **Scrapers `90c75965` to `a67a8b17`: 84 first-parent commits** (counted with `git log --first-parent 90c75965..a67a8b17` in the scrapers fork; an earlier draft of this note said 38, which was a wrong count). What a local load reads from this copy is the session data, so the visible changes are session dates and names: Ohio's 132nd and 135th start dates (#427), Alaska's 35th session (#425), Vermont session dates (#419), Kansas special-session dates (#420), Delaware's GA 154 comments (#431), and whatever else touched `legislative_sessions`.
* **Correction to what was said about Minnesota:** **#428 (the duplicate-bill fix) is a COLLECT-side fix** (`scrapers/mn/bills.py` is what the Fargate collect task walks, and it is in image v132, revision 134). The import never walks bills, so it does not change Minnesota's duplicate check: the strict import still refuses a duplicate. What fixes Minnesota is that its NEXT collect runs on v132 (ECS runs the latest ACTIVE revision; confirm `ddp-scrapers:134` is the one it will pick). So this pin matters to Minnesota only through the common core and session data, not through #428. South Dakota's `#231` rule (a not-a-version paper) applies when versions are stored at the archive/recompute step, not at the import; nothing here recomputes.
* **Not changed by this:** the manifest, `.env`, the yaml, any scrape, and the people copy.

## Gates and "Not authorized" of `4dbbc3b` stand. Additionally not authorized
Any other pin; building from `main` at build time (the Dockerfile refuses a non-40-hex value anyway).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
