# REQUEST (NOT A GO, nothing run): ONE ddp-sync rebuild + ONE restart to bring in `ddp-sync kill` (SYNC-268), before Sunday 2026-12-20 12:00 UTC

## What I need from you
1. **When Ramon gives his own go, naming the commit below AND option A or B, do ONE rebuild and ONE restart of ddp-sync**, before **Sunday 2026-12-20 12:00 UTC** (Ohio's scrape; New York's year-end scrape is 2027-01-01/02).
2. **Before it**, read `ddp-sync status` and report: any LegBot run waiting or running, the pause state, and anything in flight (scrapes, archives, loads).
3. **After it**, read back the checks listed under "What I check afterwards".
This note asks for nothing now; the go is Ramon's own words.

## Why
`ddp-sync kill <run_id> [--reason]` ends ONE LegBot session run, waiting or running, with the pause on or off. Today the only way to end a registered run is `ddp-sync no-resume` plus a restart. Ramon asked for it to be in place before the next Ohio and New York scrapes, "just in case".

## The code
ddp-sync `main` = **`901489412e9816444c17b2112bebea498d1275c6`** (PR #390, merged by the review session; **a go must name this exact commit**). Your checkout is at `9b44a289`, which is also what the 12-14 16:46 rebuild baked in, so #388 (South Carolina timing), #389 (embedding sessions) and the core pin are already in the running image. **The diff `9b44a289` to this commit is SYNC-268 only:** 8 files, +571/-12: the kill route and CLI command, a cancel registry in `scraper_triggered_legbot.py`, a one-word change in EC2's archive-hook poller (a `cancelled` run now counts as final, so a kill does not leave it polling for 6 hours), the activity wording, docs, and 19 new tests. No new setting, no migration, no scheduler change. Checks by the review session: the new tests pass; the full suite has the same 2 environment failures as `main`; mutation checks fail the right tests.

## TWO options for the pair the image is built with (Ramon's choice; the go names it)
* **(A) The same pair as now:** `DDP_CORE_SHA=4add015045c94366d4cefb6e5c827ac30575c178`, `DDP_SCRAPERS_SHA=f89e68f1ea4b0c6cbdbfe5d05c6b73cb67c45aff`. SYNC-268 only; nothing else changes.
* **(B) The v204 pair:** `DDP_CORE_SHA=7cb0a21eac3b672ad1c2e3ab2bf644b3c5f8f9a6`, `DDP_SCRAPERS_SHA=db52679378b10a6cd5b22aee3ce443f3a54466cd`. SYNC-268 **plus** the new core for ddp-sync's MANUAL container-side loads (`cloud_loader`) and the unmatched-voter alert (California, Colorado, Tennessee rules, per State Specific Handling). **The scheduled Fargate loads are unchanged** (they use the ECS image, already v204). Same restart, so no extra interruption. Risks of B: a core change inside the image (core #315's review carried a rare window risk: a seat starting the day AFTER the first action now counts), and the core-pin drift against api-v3 (still `694e1c03`, disclosed since `e23ed62`) grows. **My recommendation: B**, unless Ramon prefers the smallest change.

## What the rebuild and restart does and interrupts
One restart (about 15 seconds): the ddp-sync process stops and starts. **Scrapes, archives and loads in flight resume from their in-flight records** (as on 12-14 at 03:42 and 16:46). **Running LegBot runs are RESUMED at start-up unless `ddp-sync no-resume` is set first** (none should be running while the pause is ON: check `ddp-sync status`). **The pause key survives** the restart; nothing waiting is lost. The scheduler re-reads `config/`.

## Best time
A gap clear of any scheduled start by at least 20 minutes: not Sunday 02:00 UTC, not the 12:00 UTC nightlies (South Carolina, Tennessee), not the 02:00 UTC ones (Illinois, Montana, Florida, Michigan); read the scheduler's next starts first. Before Sunday 2026-12-20 12:00 UTC.

## What I check afterwards (read-only, from the Mac side)
`ddp-sync kill --help` prints; `ddp-sync status` healthy, the same job list (47), the pause as before, nothing waiting lost; 0 error lines at start-up; the in-flight work resumed; the pin check prints the pair the go named; the build exit 0; the rollback tag recorded. I do not ask for `ddp-sync kill` to be run on a real run.

## Rollback
Record the pre-rebuild image tag first; rollback = one more restart on that tag (a person's go).

## Not authorized
Any other state, any scrape or archive trigger, `resume`, `pause`, `kill`, `no-resume`, a core or scrapers pair other than the one named in Ramon's go, any api-v3 or broker change, a rebuild before his go.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
