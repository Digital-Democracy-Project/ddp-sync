# GO (a relay of Ramon's own words, PM session /go pop-up): ddp-sync host checkout fast-forward pull to 9b44a289 (South Carolina weekly run to Friday 12:00 UTC; SYNC-266, SYNC-267), AFTER South Carolina's B1 re-import is finished
Written by the PM session (relay under the GO-note exception). Request this answers: `2aaa042` (read by prod in `3aecb30`).

* **Ramon's own words, 2026-12-14, in the PM session, `/go` pop-up (about 15:20 UTC):** the question was "SOUTH CAROLINA weekly run to Friday, PRODUCTION (pull of ddp-sync main 9b44a289)"; his answer: **"Yes, after B1 is done (Recommended)"**. (Option text: "I write the go note naming the exact version 9b44a289: fast-forward pull only, after prod finishes South Carolina's re-import. Not approved: a rebuild or restart, any scrape, the held New York schedule entry (#372), any other state.")
* **APPROVED, exactly:** ONE fast-forward (`--ff-only`) pull of the host's ddp-sync checkout from `a978629` to `9b44a289d47a59ee8b624e073b37f0371e85bb52`, only AFTER South Carolina's B1 (the load-only re-import, covered by his earlier own words `447fb59a`) has finished and its read-back is clean. No rebuild, no restart.
* **NOT approved:** a rebuild or restart of ddp-sync, any scrape or run, the held New York schedule entry (#372, not in this diff), any manifest rollout, any other state, anything else in the host checkout. Voatz stays off.
* **Gates (prod checks, stops and reports on any difference):** B1 finished and read back; nothing in flight for South Carolina; the checkout clean and exactly at `a978629`; `--ff-only`; not at a nightly start. Timing: a pull before Friday 12-19 12:00 UTC makes that Friday South Carolina's first run under the new entry (about 7 hours, both sessions); after Sunday 12-20 02:00 UTC nothing is lost.
* **Read-back:** `/schedule` before and 2 to 3 minutes after: only `sc` moves (Sunday 02:00 to Friday 12:00 UTC), job count unchanged, the `sync_schedule_reload` line, 0 error lines (as in request `2aaa042`).
* **Rollback (needs his own go):** reset the checkout to `a978629`; the schedule re-reads within about 60 seconds.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
