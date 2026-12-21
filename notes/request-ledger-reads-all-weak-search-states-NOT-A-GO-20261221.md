# REQUEST (NOT A GO, READ-ONLY): a free ledger read for every weak Search state, through the NEW route's dry run (nothing written to the index, nothing embedded, nothing spent)
Follows `f62dc00`, `fef76bd` and `cee51a7` (ddp-sync `ab1b4d05` live on EC2; the new route has not been called). I read the route in `main` `ab1b4d05` (`triggers.py` lines 2117 to 2217, `knowledge_base_ledger_background.py`, README and `primitives.md`).

## What I need from you
1. **Check first, per state, that nothing is in flight** (`ddp-sync status` and the schedule: no scrape, archive, load, LegBot or knowledge-base run for that state). If one is, skip that state, name the run and when it ends, and take the next one.
2. **Run the new route's dry run**, one state at a time: `POST /ddp-sync/v1/trigger/knowledge-base-ledger-embed/<st>?max_usd=100` (no `execute`, so it is a dry run; the same key the other trigger routes use; print no key). `max_usd` is required even for a dry run; 100 is only so a dry run is never refused for cost. A dry run never embeds, so the cap never spends anything. The answer is always HTTP 202 with a `run_id`. Then **poll** `GET /ddp-sync/v1/trigger/knowledge-base-ledger-embed/<run_id>` every 30 s for the first 5 minutes, then every 2 minutes, until `status` is `completed` or `failed`. **Stop rule: if the record is still `running` after 30 minutes, report it and stop polling; do not start another call for that state.** (Big states, NY, US, TX and FL, read every ledger page and 20 sample bills with no overall time limit, so they can take many minutes: poll, do not wait on the POST. A restart turns a record into `lost`: report it, do not retry.)
3. **Report per state:** listed, missing, changed, orphaned, `listing_complete`, the manifest `embedding_sessions` limit, the estimate (documents, USD), the run id and the read time (UTC). They are in the record's `result.plan` (`listed`, `missing_documents`, `changed_documents`, `orphaned_documents`, `listing_complete`, `estimate`); the same plan is the log line `knowledge_base_reconcile_plan`. A 404 means the state is not in `enrollment.embedding` (the answer lists the enrolled ones): report that, nothing else.
4. **What each state must show to be GREEN on the Search square:** `missing` 0, `changed` 0, `orphaned` 0 and `listing_complete` True. Other results: `missing` or `changed` above 0 = the state's next COMPLETED archive, or a capped re-embed, fixes it: report, and I ask for a go (nothing is run now). `orphaned` above 0 = needs a decision: orphan deletion is hard-off in this route, so report only. `status: incomplete` = the counts are lower bounds. `ledger_unavailable`, `sample_unreadable`, `plan_error`: report and stop that state.
5. **Which states, in this order** (each read must come AFTER that state's newest document write, so a state whose write is still coming goes later):
   1. MA, MN (both HELD from scheduled runs, so nothing is coming; MN will still show about 9,560 changed until its re-embed or an archive: it is read for the record, not expected green), then KS, AR, CT (small; no run of theirs is due before AR Tue 12:00, KS Wed 15:00, CT Fri 15:00 UTC; KS only after its resumed run has ended).
   2. The big states, one at a time, in the quiet window after the Monday daytime work and before the nightly jobs (IN 01:30, WA 02:30, USA 03:00 UTC): NY (its slot is Sunday 02:00), then TX (Sat 16:00), FL (Fri 17:00), and **US last** (the nightly USA walk of about 20,988 bills starts 03:00 and runs about 6 hours; never read US while it runs). Never within an hour after a state's scheduled start. A weekly state can be raised to nightly by the dynamic cadence at the same start time: trust `ddp-sync status`, not the table.
   3. **HI, DE, WV LAST, and only once their re-embed is done** (see the separate command-sheet note; it is not a go). If it is not done, skip them. HI's archive slot is Tue 14:00, DE's Thu 18:00, WV's Sat 14:00 UTC: not within an hour of those.
6. Anything in the older route (`POST .../knowledge-base-reconcile/<st>?ledger=true`) is the other free dry run, with the same plan code and the same 20-bill sample read, but it returns no record to poll. Use the NEW route: its dry run writes only its own Redis run record (a heartbeat save every 60 s), takes no state lock, and writes nothing to the index (the plan reads Redis version records and api-v3, the code path `plan_reconcile` "writes nothing, not even the persistence repair, and calls no embedding API").

## Part 0 (read-only)
Only the dry-run POST above and the GET. No `execute`, no embedding, no archive, scrape, trigger, restart or pause.

## STOP rules
* A record turns `running` with `execute` true (impossible by design: report and stop).
* A state is in flight: skip it. A record still `running` after 30 minutes: report, stop polling.
* Any write or paid call, any `ledger_unavailable` or unexpected spend figure: stop and say so.

## Not authorized
`execute=true` for ANY state; the old reconcile route with embedding; any backfill; any archive; any other state; a retry after a failure without reporting.

## Reply format
A table: state | in flight? | run id | listed | missing | changed | orphaned | listing_complete | sessions limit | estimate documents / USD | read time UTC | green? Then one sentence per skipped state, and one sentence that each call wrote nothing to the index and spent nothing.

## What I check afterwards
I update the per-state result note and the PM's tracker inputs from your table, and compare them with the Search status. I ask for nothing else.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
