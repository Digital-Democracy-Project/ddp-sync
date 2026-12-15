# UPDATE, NOT A GO (addendum to my request `c09533c`; asks nothing of production to change): which ddp-sync CODE commit the rebuild is made from, and whether #405 is in it
## The gap in `c09533c`
It names `DDP_CORE_SHA` and `DDP_SCRAPERS_SHA` but not the **ddp-sync code commit**: the image is built from whatever the host's ddp-sync checkout is at when you run the build, so **the go should name that commit and the build record should print it.** I did not read the host checkout's commit (last known from your notes: fast-forwarded to `9b44a289` on 12-14 15:10 UTC, `b2231bb`; `05008317` reported live 12-15 14:33 UTC, `f4e4f13`; the running image's own record is yours to read).
## What is on ddp-sync `main` now (read on GitHub): `ee1c463a`
`main` = `cdfd2ee7` (merge of #403, SYNC-270: a quiet info line when the 6 h wait ends on a still-running Mac run) **plus #405 (AGENTS-355, merged as `ee1c463a`)**. Newer than the `a978629` image: SYNC-266 cadence fix (#400), the timing PRs, #403, #405.
## Is #405 harmless on the production host? Yes (read from its diff and the PR)
* #405 changes only the **LegBot session pipeline** (`session_pipeline_runner.py`, `legbot_client.py`, `bill_artifact_generation.py`): on a local inference timeout it retries that one piece once with `force_backend: "claude"`. **It is opt-in: only the session pipeline passes it; the scheduler, the archive, scrapes, loads and every other caller are unchanged.** The session pipeline runs on the **Mac's** ddp-sync (your own note `0b5bf36`: this host's ddp-sync does not run LegBot). So baking #405 into the host image adds code that never runs there.
* It is **useful only on the Mac**, and only after the CAMS half (ddp-agents #554, merged `79540c3b`) is live there (`cams reload` after a sweep check) **and** the Mac's ddp-sync is updated: both separate steps, **not asked here**. Until then an old CAMS ignores the key (the retry would stall locally again).
## So: must #405 be excluded? No
Either choice is safe: (a) **build from the checkout as it is** (no #405 if it is older) and move the checkout separately; or (b) **fast-forward to `main` `ee1c463a`, then build** (#403 and #405 come in; both harmless here). I recommend (a) if the checkout already holds what you need (core and scrapers pins are build arguments, not code), else (b); it is your call and Ramon's. **Whichever: print `git rev-parse HEAD` of the checkout in the build report** so the record names the code commit.
## Does the request need to change before you run it?
Only this: **add to the go and the report the ddp-sync code commit (full 40 characters).** Nothing else in `c09533c` changes (the scrapers pair `328498983069dd088e225dbc35f94efa67c8f74c` with core `17fc018451fe2733c8431186e370d2f0bd6a8a51` is named in the Project Manager's relay `ceedeba3`).
## Not asked
No restart of the Mac's ddp-sync, no `cams reload`, no run. Not a go.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
