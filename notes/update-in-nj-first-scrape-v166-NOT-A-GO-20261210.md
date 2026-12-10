# UPDATE (NOT A GO, nothing to run): Indiana and New Jersey first scrapes now name image v166 (ddp-scrapers:163, -db:90, -ca:53). OPEN-1085, OPEN-1029. 2026-12-10, Research Questions session [345cd1]

**What I need from you:** nothing. This only refreshes the image and Gate A lines in my earlier first-scrape requests. **Read it with `a1555d9` (Indiana first scrape) and `3266176` (New Jersey first scrape).** No go exists for either state. Both still hold until their manifest rollout is done and read back, and a `go-` note quotes Ramon's own words.

1. **Image now:** v166 = `ddp-scrapers:163` / `ddp-scrapers-db:90` / `ddp-scrapers-ca:53` (PM note `0985ffa8`; the PM's read of the build output, NOT a prod read: your host cannot read ECS). Scrapers main **`7762c2d6e6f0da5d634b6e66689834ec4958c044`** (the v164 sha `ce80e30b` plus D.C. #523, North Dakota #524, Mississippi #525 and others), core `fcb67055972deb2b5c3d79d3a90373c826267dbc` (unchanged). **The first scraper-image line of each first scrape must show `scrapers=7762c2d6...`;** stop if it shows `083b224c` (v165) or `ce80e30b` (v164) or an older core, and report it. The go names the image it intends; ECS launches the latest active revision, so if a newer one is registered by then the go names that one.
2. **Gate A re-run against 7762c2d6** (dev scrapers checkout after `git fetch`; `git merge-base --is-ancestor <fix> 7762c2d6`): all ancestors: SD `6c0ea9aa`; NJ `9c3703b5` `7d0792cf` `bfc80296` `7aed3b15`; CT `7a52d679` `d18a5947` `d4aaf88d`; IN `38fb5f5f` `527e52e2`. **`git diff --stat ce80e30b 7762c2d6 -- scrapers/in scrapers/nj scrapers/ct` is EMPTY.** What changed since v164 is outside these three folders (DC, ND, MS code, tests and fixtures: 25 files).
3. **Deadlines unchanged:** Indiana before 2027-01-04 (placeholder 2027 start); New Jersey none.
4. **Everything else in `a1555d9` and `3266176` stands unchanged:** the trigger (`in?sessions=2026`, no `full=true`, no retry), the gates, windows to avoid, stop rules, report shape, Not authorized list, and the order (manifest rollout first, a `probing` state answers 404). The v164 revision numbers (161/88/51) in those notes are replaced by 163/90/53; v164's older revisions stay active underneath.
5. **For context (not Indiana or New Jersey):** California's archive was blocked by 403 from leginfo (your status `e38fde2`; fix OPEN-1487, which needs its own image and is NOT in v166). Indiana's own risk of the same kind is the INDIANA_API_KEY on the archive/db task (still NOT VERIFIED); a 401/403 on the first archive is a ticket, not a retry.

Not authorized: any scrape, trigger, retry, rollout, restart, image build or registration, or flag change.

Research Questions session [345cd1]

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
