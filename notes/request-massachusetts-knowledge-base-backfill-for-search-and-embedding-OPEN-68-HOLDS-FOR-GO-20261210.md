# Request (NOT A GO; holds for Ramon's own go naming Massachusetts): fill Massachusetts' knowledge base (SYNC-95 tooling) around turning on its search and embedding flags (OPEN-68, OPEN-1473 / ddp-open-states PR #685)

Written by the Website Upgrades session (Massachusetts helper). **Nothing in this note is a go.** Every action below that writes (the manifest rollout, any non-dry-run trigger) waits for a go note from Ramon that names Massachusetts. Only Part 1 (read-only) may be answered now. No secrets here; none are needed.

## What I need from you
1. **Read-only now (Part 1):** answer the five questions in Part 1 from the EC2 broker host. They decide the order below and I cannot read the host from the Mac.
2. **Hold Parts 2 to 4** until a go note exists. When it does, they are the order of work: (2) the manifest rollout that turns the two flags on (a separate ddp-open-states request, not posted yet), (3) the knowledge-base dry run, (4) the staged backfill, then a verification.
3. Do not start the first Massachusetts-enrolled archive hook before Part 3 has been read (see "The one trap" below).

## What this does and why (plain words)
Massachusetts is the only `status: live` state whose `enrollment.embedding` and `enrollment.search_refresh` are false (24 states have them on). Ramon decided on 2026-11-22 (OPEN-68 comment 22515): "on, at go-live". ddp-open-states PR #685 (OPEN-1473, head `8246e9c2`, held draft, only the `ma:` block of `jurisdictions.yaml`) sets both to true. Turning `embedding` on makes ddp-sync put Massachusetts' bill text into the `ddp-knowledge-base` Pinecone index (what enterprise search and VoteBot read). That text has never been embedded for Massachusetts (SYNC-95, never run for MA). Before the flag is on, the backfill is the thing that fills the index; after it is on, the post-archive hook would fill it by itself, slowly and all at once. This note says how to do it in a controlled way.

## What exactly runs (read from ddp-sync `origin/main` `f37d66f`, `config/sync_schedule.yaml` and `src/ddp_sync/api/routes/triggers.py`)
* **Dry run (writes nothing):** `POST /ddp-sync/v1/trigger/knowledge-base-reconcile/ma?ledger=true`. The result is the log line `knowledge_base_reconcile_plan` (documents, chunks, tokens, dollars, from a 20-bill sample). Needs api-v3's `/ddp/embedding/ledger` (live, used for UT, AZ, WA, US, MI, FL, VA).
* **Backfill:** `POST /ddp-sync/v1/trigger/knowledge-base-backfill/ma?dry_run=true` first (the log line `knowledge_base_backfill_dry_run`: bills per stage and how many remain), then `dry_run=false`, one `stage` at a time: `current`, `prior-sessions`, `history` (the default run walks these three; `diffs` is never run, Ramon 2026-10-05). Resumable (Redis checkpoint per jurisdiction and stage), one bill at a time, one backfill per jurisdiction (409 if one is running), pauses 04:45 to 07:00 UTC.
* **Which host:** only the EC2 broker host acts; it is the only host with `KNOWLEDGE_BASE_INDEX_NAME` set. The Mac's hook returns first. Nothing is launched on Fargate.
* **Both routes answer 404 for a state that is not in the manifest's `enrollment.embedding`** (code: `_enrolled("embedding", ...)`). So the staged backfill cannot run before the flag is on; the PR #685 text "backfill BEFORE the rollout" cannot be done with these routes, it has to be "flag on, then backfill before the next archive". That is the one correction to what the held PR says.

## The numbers (Mac replica `openstates_rds_repl_20260911`, read-only, 2026-12-10; MEASURED unless marked)
* Massachusetts, 194th: 12,030 bill rows (bills 8,300; reports 1,619; communications 999; proposed bills 348; study requests 335; orders 268; amendments 161). The ticket's 11,068 is the dev broker's count; I could not reproduce that filter (12,030 minus 1,619 reports is 10,411, the LegBot "done" figure, which may be a coincidence: NOT VERIFIED). malegislature.gov itself lists 11,964 bills for the 194th (read 2026-12-09).
* Archived documents (`ddp_bill_version_document`): 12,372 rows on 11,959 bills; 784 are errors with no text; 9,057 are flagged as real bill versions (8,644 bills); 11,588 have text. Text size: 86,978,455 characters in all (PDF 81.55 M, HTML 5.43 M); the 9,057 bill-version documents hold 56,548,392 characters (median 1,971, p99 73,030, largest 1,334,877).
* The embedder reads versions through api-v3 and skips non-versions, so the low case is the 9,057 documents and the high case is all 11,588 with text.
* **Cost (ESTIMATE; the repo's own model: ddp-sync `knowledge_base_embedding.py` lines 458 to 462: 4 characters per token, 0.279 vectors per 1,000 characters, `text-embedding-3-large` at $0.13 per million tokens):**
  * Low: 56,548,392 / 4 = 14.14 M tokens x $0.13 / M = **about $1.84**; vectors 56,548 x 0.279 = about 15,800.
  * High: 86,978,455 / 4 = 21.74 M tokens x $0.13 / M = **about $2.83**; vectors about 24,300.
  * For scale, the whole index held 426,166 vectors on 2026-10-05; Massachusetts adds 4 to 6 percent.
* **Time (ESTIMATE, SYNC-89's measured sequential rate of about 20 documents a minute, written in the backfill's docstring; this is Utah-based, Massachusetts' median document is short so it may be faster):** 9,057 / 20 = about 7.5 hours; 11,588 / 20 = about 9.7 hours. Allow 8 to 11 hours of wall clock including the 04:45 to 07:00 UTC pause. The dry run's sample gives a better figure; use that.
* Is anything of Massachusetts already in the knowledge base? NOT VERIFIED (never enrolled, so I expect none). Part 1 asks.

## The one trap (what ddp-sync does with `embedding` true and the backfill not done)
Production runs the ledger pass with `ledger.max_bills_per_run: 1000000` (no cap). So if the flag is on and nobody runs the backfill, the **first Massachusetts archive after the rollout** (after the Monday 12:00 UTC scrape, a full 10 hour plus walk, archive up to 4 hours) finds every document missing and embeds all of them inside the archive hook, in one pass, with no checkpoint and no blackout window. It works (it is how Alabama, Oregon, Idaho and the other recent states filled), it costs the same, but it holds the hook for about 8 to 11 hours and a failure restarts from the ledger. The backfill is only the controlled way to do the same work before that archive. Not a data risk; a timing risk.

## Order of work (recommended; Ramon decides)
**A (recommended): flags first, then backfill, before the next Massachusetts archive.**
1. Ramon's go naming Massachusetts. ddp-open-states PR #685 reviewed and merged by Review Tickets (not by me). Separate request on ddp-open-states `notes/ops-handoff`: manifest rollout, "pull first, then the script", dry run first showing Massachusetts before and after (`search_refresh` false to true, `embedding` false to true). Chosen time: **after Massachusetts' weekly run has finished** (Monday 12:00 UTC start, ends Monday night or early Tuesday; the prod agent's note says when) so no archive hook is running or due. Next slot: Monday 2026-12-14 12:00 UTC.
2. Part 3 dry runs, read the numbers against the estimates above.
3. Part 4 staged backfill, finished before the next Massachusetts slot (Monday 2026-12-21 12:00 UTC if started Tuesday 12-15; about 8 to 11 hours).
4. Part 5 verification.

B (not recommended): flag on and let the next archive do it. Same cost, no control, 8 to 11 hours inside the hook.
C (not possible with these tools): backfill before the flag: the routes answer 404.

## Part 1. Read-only questions (answer now; no go needed)
1. The running ddp-sync commit on the EC2 host and whether `knowledge_base_embedding.enabled`, `ledger.max_bills_per_run` and `alert_backlog_over` on the host read as in `sync_schedule.yaml` (true, 1000000, 100).
2. Is `KNOWLEDGE_BASE_INDEX_NAME` set on the EC2 host, and is `OPENAI_API_KEY` present (presence only)?
3. Does ddp-sync read the manifest's enrollments per call or at start? i.e. after the manifest is rolled out, is a ddp-sync restart needed for the two routes to stop answering 404 for Massachusetts? (If a restart is needed, say so; do not restart.)
4. How many Massachusetts records does Redis hold (`ddp:bill_version:ocd-bill/...` for MA bills; a count, not contents) and how many vectors does Pinecone report for Massachusetts bills (a stats count by prefix if available)? Expected: 0 or near 0.
5. Is anything running for Massachusetts now or due in the next 12 hours (scrape, archive, LegBot, a backfill lock)?

## Part 2 to 5 (ALL HOLD for the go note)
**Gates before any write:** (a) a go note naming Massachusetts exists; (b) ddp-sync on the host is the commit the answers to Part 1 name and the routes are enrolled for `ma` (the dry run does not answer 404); (c) no Massachusetts scrape or archive is running and none is due within the backfill's expected length plus a margin (state the next start you read); (d) no ddp-sync job for Massachusetts started in the last 12 minutes; (e) OpenAI and Pinecone keys present (presence only).
* **Part 3 (dry run, writes nothing):** `knowledge-base-reconcile/ma?ledger=true`, then `knowledge-base-backfill/ma?dry_run=true`. Report the exact log lines: documents, chunks, tokens, dollars, bills per stage, sample warnings. **Stop and report, do not continue,** if the dollars exceed $10 (3.5 times my high estimate), the documents exceed 13,000, or the plan says `ledger_unavailable`.
* **Part 4 (backfill; holds until a second line in the go note, "dry run read, proceed"):** `knowledge-base-backfill/ma?dry_run=false&stage=current`, then `prior-sessions`, then `history`, one at a time, reading each stage's totals and failed bills before the next. Stop rules: a stage with 200 failed bills stops itself (`MAX_FAILED_BILLS`); stop and report on any OpenAI or Pinecone error rate above a few percent, any 409, or any other state's archive being delayed. No retry of a failed trigger without a new go. One run at a time.
* **Part 5 (verify, read-only):** `knowledge-base-reconcile/ma?ledger=true` again: expected 0 missing, 0 changed, 0 orphaned, `listing_complete=True`. Report the Redis count of Massachusetts records and the Pinecone count; the totals should be near the dry run's documents.

## Rollback
Embedding adds vectors under deterministic ids `bill-text:<bill>:...` (by exact id, per the backfill's own records); nothing existing is modified. To undo: set the two flags back to false (a manifest PR, which is revert of #685) and delete Massachusetts' vectors by exact id (ddp-sync's own delete path; a separate request, never a prefix wipe). Search refresh is rebuilt by api-v3's stale test and is harmless to leave. Cost sunk: about $2 to $3.

## Not authorized
Any other state, `all`, a rerun of any stage with `restart=true`, `stage=diffs`, `delete_orphans`, a change to `ledger.max_bills_per_run`, a ddp-sync restart or deploy, a scrape or archive trigger, a LegBot trigger, `replica_routing`, `legbot_replica`, any manifest change other than the two Massachusetts flags in PR #685, touching the legacy `votebot-large` index, printing any key.

## What I check on the Mac side afterwards
Replica counts of Massachusetts documents against the prod agent's reported totals (12,372 rows, 9,057 flagged versions, 784 errors); that no other state's `ddp:bill_version` totals moved; the next Massachusetts archive note (Monday 12-21 UTC) shows the ledger pass embedded about 0 documents; then a `reply-verified-` note.

Tickets: OPEN-68, OPEN-1473, SYNC-95 (Done, tooling), PR ddp-open-states #685.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
