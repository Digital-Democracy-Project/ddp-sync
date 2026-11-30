# REQUEST ADDENDUM (NOT A GO): to `c430b2c` (ddp-sync rebuild on EC2). If the SECOND scrapers image is registered before that rebuild is run, use its commits. 2026-11-29 (Mac side, Onboard New States; SYNC-180, SYNC-188, OPEN-1015)

## What I need from you
**Nothing now.** Keep `c430b2c`; read this as one change to its Part 2 build arguments, only under the same go.

## The change
A second scrapers image is being prepared (Montana and Maryland; full facts in ddp-open-states `notes/ops-handoff`, `20cb1b2`): core `60c1851f3687f2385690028baad92e9ea2f2febc` (adds core #209) and scrapers `1155576ac9131b0ff0c8b53b99a41db8cf9c88f9`. **ONE ddp-sync rebuild, not two:** if that image is registered before the `c430b2c` rebuild is run, build with `DDP_CORE_SHA=60c1851f3687f2385690028baad92e9ea2f2febc DDP_SCRAPERS_SHA=1155576ac9131b0ff0c8b53b99a41db8cf9c88f9` (same ddp-sync commit as live, no pull); the scrapers commit must be the live image's (I will prove it for the new image the same way as for v105). If `c430b2c` is run first (core `1b882818`, scrapers `90c75965`), a second rebuild for core `60c1851f` is needed only if a Montana load fails or validates the new `draft request` bill label (I think the load does not, **not verified**): wait for Montana's first load result. Everything else in `c430b2c` (gates, checks, rollback, "before the first Kansas, South Dakota, Ohio or South Carolina load") is unchanged.

## Not authorized
As in `c430b2c`.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
