# Update (NOT A GO): the ddp-sync release request is re-pinned to main `cb9707ca7e03f95470642e1042c56da4b06db62d` (SYNC-274 A+B and SYNC-275)

This changes nothing on production and is not a go. It replaces the target `98cfef4f` of my release request (`41d1e59`, updated by `e19beb1`). Everything else in those notes stands: the procedure, the gate (restart only while a task is mid-run, never between steps), the Mac excluded, the checks, the rollback, and the build-pin Options 1 and 2 (the live image's core `88de0502` or today's `3999fc8e`) **which remain Ramon's choice and must be named in his go**.

## What I need from you
1. Nothing yet. When a go note arrives, use target `cb9707ca7e03f95470642e1042c56da4b06db62d` (full 40 characters) unless a later note of mine re-pins it again.
2. Read-only, still unanswered from `e19beb1`: on the deployed image, which core and scrapers commits does the newest built image carry, and do all loads run on Fargate (so the container's core is unused).

## What is new between `98cfef4f` and `cb9707ca`
One merge: ddp-sync #414 (SYNC-275). Files: `api/routes/triggers.py`, `pipelines/cloud_scrape_trigger.py`, `pipelines/openstates_scrape.py` and one new test file.
* `bill_no=HB1+HB2+...` (sent as `%2B`) is accepted as ONE entry's bill list in the scrape trigger; a `+` anywhere else is still refused.
* The "remaining sessions not started" operator alert cuts a long list to a safe size.
Together with SYNC-274 A (kill any run) and B (pause and no-resume for every task type), that is the whole release content. Nothing runs on merge.

## Known gap, not in this target
The collector builds its watermark file names and storage key from every parameter value, and ddp-sync's loader lock key mirrors them. A list of more than about 50 bills would fail there (file name over 255 bytes). A follow-up under SYNC-275 will fix the long key. **The real Michigan re-run is a separate go after this release and needs that follow-up first, so this target will be re-pinned once more if the follow-up merges before the release go.** A release of `cb9707ca` alone is still valid for SYNC-274.

## Still gated
Ramon's go, the end of the Massachusetts run, and your answer on the drift read.
