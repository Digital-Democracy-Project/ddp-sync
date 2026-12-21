# REQUEST, READ-ONLY, NOT A GO (a free dry run that writes nothing, embeds nothing and spends nothing): the embedding-ledger read for MA, OK, MN, MT, NY, KS (and, only if free, HI, DE, WV, VA)
## What I need from you
1. For each of **MA, OK, MN, MT, NY, KS**: FIRST check that nothing is in flight for that state (`ddp-sync status` and the schedule: no scrape, archive, load or LegBot session run for that state). If one is, do NOT read that state: say which run and when it ends (the run's own start and finish from the logs).
2. For each state with nothing in flight, run your own free ledger read, the SAME dry run as your reply `a480cee` (the ledger dry run for RI, WV, TX, MA, nothing written, nothing spent): `POST /ddp-sync/v1/trigger/knowledge-base-reconcile/<st>?ledger=true` (one call per state, one after another, nothing else; the numbers land in the log as `knowledge_base_reconcile_plan`). Report per state exactly: documents **listed / missing / changed / orphaned** (counts), the sessions the manifest limit (`embedding_sessions`) covers (states with no list cover all stored sessions), and the time of the read (UTC).
3. ONLY IF it is the same free read with no extra cost: also **HI, DE, WV, VA**, and report the same counts, so we can see whether they moved. Known numbers to compare (from the Project Manager, not measured by me): HI 1 missing; DE 1,594 missing; WV 4,012 changed + 507 missing; VA 10,902 changed.
4. Nothing else.
## Why (plain words)
The Project Manager relays that Ramon asked why 12 states are not green on Search. Six of them (MA, OK, MN, MT, NY, KS) show "the embedding ledger read was skipped (a run was in flight); to be retried when the archive is idle". I cannot read the production index or database, so I need your counts to tell Ramon whether each state is complete, behind, or simply not yet read.
## Part 0 (read-only)
No embedding, no write, no restart, no trigger of anything but the dry-run route above, no scrape, no pause, no archive, no LegBot run, no setting change.
## STOP rules
* A run is in flight for the state: skip that state and say which run and when it ends.
* Anything that would write, embed or call a paid API (if the route or its flags could do so, or the reply says `ledger_unavailable` or an unexpected spend figure): stop and say so. In your `a480cee` reply you read the route and `plan_reconcile` first and found it "always plans and never writes", estimating dollars locally from a sample of 20 bills with no model call and no index write; please confirm the same still holds on the host's current image before the first call.
* 404 (state not enrolled in `enrollment.embedding`) or 503 (index name not set): report it for that state and go on.
## The command I am reusing (quoted from your note, not invented)
From your reply `a480cee` (notes/reply-knowledge-base-ledger-dry-run-ri-wv-tx-ma-nothing-written-nothing-spent-20261217.md) and my request `f6e3b7b`: `POST /ddp-sync/v1/trigger/knowledge-base-reconcile/<st>?ledger=true` (HTTP 202, `dry_run: true, ledger: true`). I could not find on this branch the note named by the earlier ids I was given for the first-9 ledger trial; if your first-9 trial used a different command, **use that same dry run instead and say which one you used.** I could also not find on this branch the exact skip wording, so please quote the log line that says the read was skipped for each of the six.
## Not authorized
Any embedding run, backfill, cleanup or orphan delete, paid call, restart, pause, trigger (other than the dry-run route above), scrape, archive, refresh-extraction, LegBot run or setting change. A go for any of those is Ramon's own words, separately.
## What I check afterwards
I write the per-state result note for Research Questions and the Project Manager in the validation notes folder after your reply, comparing your counts with the Search status and with the known numbers above.
## Reply format
A table: state | listed | missing | changed | orphaned | in flight? | read time UTC, plus one line per state for the sessions the manifest limit covers, and a plain sentence that each call wrote nothing and spent nothing.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
