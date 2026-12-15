# NOT A GO (read-only reply; code reading only; answers 1 to 3 of f167387; CAMS answers 4)

Ticket: OPEN-1721 (search index fill), OPEN-974. Nothing was run. Code read: api-v3 `origin/main` a37f765f (files `api/search_projection.py` = SP, `api/ddp_search.py` = DS, `docs/runbook/ddp-bill-search.md` = RB) and ddp-sync `origin/main` 05008317 (`src/ddp_sync/pipelines/bill_search_refresh.py` = BSR, `openstates_archive.py` = ARC). Answer 4 is not here.

## 1. Does a manual fill start anything else? No.

Yes, you can fill one state at a time with no scrape and no archive, and nothing else starts. From the code:

* **Never calls ddp-sync.** SP and DS import only the standard library, sqlalchemy, fastapi, `openstates.metadata` / `openstates.utils.version_ordering` / `openstates.ddp_states` and three small local helpers (SP:19-33; DS:7-25; helpers `bill_version_flag`, `document_choice`, `version_text`, each checked: only `time`, `typing`, sqlalchemy). No `httpx`, `requests`, `urllib` or `ddp_sync` import anywhere in them. The only mention of ddp-sync is a comment (SP:522, SP:561: "driven by ddp-sync"). The call direction is the other way round: ddp-sync calls the route (BSR:82).
* **Never triggers the LegBot hand-off.** There is no LegBot, `archiver_triggered_legbot_*` or dispatch code in SP or DS (searched). The route body is three lines: `ensure_schema`, then `refresh_batch` (DS:758-773). The CLI does `ensure_schema`, then `refresh_batch` in a loop (SP:557-629).
* **Never embeds.** No OpenAI or Pinecone import or call. The word "Pinecone" appears once, in a docstring of the unrelated `/hydrate` route (DS:693). The refresh writes one table, `ddp_bill_search` (SQL only: `UPSERT_SQL` SP:200-232, `ORPHAN_SQL` SP:236-243). The text index is built inside the database by `to_tsvector`, not by a model.
* **Never scrapes.** It reads only `opencivicdata_bill`, `opencivicdata_billtitle`, `opencivicdata_billabstract`, `opencivicdata_legislativesession`, `opencivicdata_organization` and `ddp_bill_version_document` (UPSERT_SQL, `_STALE_FROM_WHERE` SP:156-166, DOCS_SQL SP:171-). Nothing upstream is written (SP:5-6).
* **The archive's `bill_search_refresh_run` hook is only a caller of that same route.** `_maybe_refresh_bill_search` (ARC:1135-1152) checks enrolment, then calls `refresh_bill_search`, which POSTs `/ddp/search/refresh?jurisdiction=xx&limit=200` in a loop (BSR:32-33, 71-82) and logs `bill_search_refresh_run` (BSR:62). It carries no LegBot call.
* **The archive tail has three separate hooks, in this order** (ARC:1330-1335, `_run_archive_followups`, docstring ARC:1315-1316): (a) LegBot dispatch `_maybe_trigger_legbot_for_archive`, (b) the bill-search refresh `_maybe_refresh_bill_search`, (c) the knowledge-base embedding `_maybe_embed_knowledge_base`. Each runs in its own try (ARC:1342-1345). I do not analyse their conditions here (that is answer 4). So the LegBot hook runs BEFORE the search refresh in an archive: only the manual route or CLI avoids it.
* Not audited: openstates-core internals that SP imports for version ordering (pure functions by their names), and the route's key check `apikey_auth` (`api/auth.py`, which uses the local database for the key). The CLI path needs no key at all (SP:557-629 never touches `apikey_auth`).

## 2. First fill of a zero-row state

**Command (run where the data service runs, on the instance the broker and ddp-sync read, because the hook and the broker both name that one: BSR:9-12; RB section 2):**

`python -m api.search_projection refresh --dry-run --jurisdiction XX` (prints `would_refresh=<n>`; SP:604-608; for a zero-row state it must equal the state's bill count), then
`python -m api.search_projection refresh --jurisdiction XX` (RB:97). **No `--full`.** In RB section 5 the command is shown inside the data service container; the CLI needs that container's database environment and no API key.

**What the flags do** (argparse, SP:568-580: only `command` (`ensure` or `refresh`), `--jurisdiction`, `--full`, `--dry-run`, `--bill-list-index` exist):
* Incremental (default) rebuilds the bills `_STALE_FROM_WHERE` selects (SP:156-166): no row yet (`s.bill_id IS NULL`), or the bill's `updated_at`, or any of its archived documents' `updated_at`, newer than the row's `source_updated_at`. For a zero-row state every bill qualifies by the first test, so `--full` adds nothing.
* `--full` first sets `source_updated_at = 'epoch'` on the existing rows (one UPDATE, `invalidate_all` SP:376-388) so all of them count as stale, then refreshes. Needed only after a writer that changes inputs without touching `opencivicdata_bill.updated_at` (SP:13-17; RB:104-105). **Do not use it for the first fill**: it would rewrite every existing row of a state that already has some.
* `--jurisdiction XX` takes the two-letter code (SP:595-599). **There is no `--session` flag** (and no limit flag in the CLI), so New York cannot be split by session. It does not need to be: see below.

**Batching and time bounds (code):**
* The CLI loops `refresh_batch(limit=500, time_budget_s=1e9)` until `more` is false (SP:610-620), so one command runs a state to the end. Each statement handles at most 500 bills and at most 4,000,000 characters of bill text (`MAX_CHARS_PER_STATEMENT`, SP:42-43, `_within_text_budget` SP:391-401).
* The route (and so the archive hook) does at most about 20 s of work per call and returns `more` (SP:404-418, 481-485). Each call also does `limit` bills per statement (default 200, maximum 1000, DS:759-764). The hook's `REFRESH_LIMIT` is 200 bills per statement (BSR:33) and **`MAX_CALLS_PER_RUN` is 200 calls per hook run (BSR:40)**: that is a cap on calls, not 40,000 bills; at about 20 s of work per call it is up to about an hour of work. (So my estimate for "bills per call" is not fixed: a call carries as many 200-bill statements as fit in 20 s.)
* Each batch is its own committed transaction and the stale test is the cursor (SP:412-418; RB:103, 219-222): an interrupted fill loses nothing and **the same command is simply run again**; a bill is complete or still stale, never half-written.

**Time per 10,000 bills (estimate, not measured on these states).** Measured figures in the runbook:
* Production, `refresh --full` of 77,649 existing rows: **6.8 minutes** (RB:261, 2026-10-30) = about 5.3 s per 1,000 = **about 53 s per 10,000**.
* Production, the very first build on 2026-09-30: 76,909 rows (74,777 with text) in **1,576 s (about 26 min)** (RB:169) = about 20.5 s per 1,000 = **about 205 s per 10,000** (the runbook attributes the 10x gap to the Mac figure to network latency, "not confirmed with RDS metrics").
* Mac build, CLI: 75,805 rows in 147.8 s (RB:136) = about 2 s per 1,000, about 20 s per 10,000 (a local database; the fastest case).
* So for planning: **roughly 1 to 3.5 minutes per 10,000 bills (estimate, not measured)**; New York 25,557 would be about 2.5 to 9 minutes, Illinois about 2 to 7, a 5,000-bill state under 2 minutes. The time depends on text volume (the text vector is built in the database, about 4 MB/s, SP:37-38), so a state with long bills (or one whose first archive just stored much text) runs toward the slow end. The first fill is the slow kind (new rows, new index entries), not the 6.8-minute update case.

**Load limits on the data service's database (from the code):**
* `SET LOCAL statement_timeout = 30000` (30 s) on every batch transaction (SP:44-45, 451); 20 s soft time budget per call, checked between statements (SP:408, 481). The 20 s and 30 s apply to the route; the CLI has no time budget (1e9) but keeps the 30 s statement timeout. Worst measured single statement: 0.62 s for 200 of the largest bills (RB:141).
* **Locking:** upsert only (`INSERT ... ON CONFLICT DO UPDATE`, SP:200-232). It takes row locks on `ddp_bill_search` rows it writes; the search reads (`/ddp/search`) are plain MVCC reads and are not blocked (inference from the SQL, not measured under load). The upsert reads the bill tables and the foreign key to `opencivicdata_bill` takes only a share-type row lock on bills (inference from standard Postgres: it does not block the importer's ordinary updates). Each refresh takes a session advisory lock **per jurisdiction** (SP:48-52, 421-433, 500): a second refresh of the same state (by the CLI, the route or the archive hook) answers `busy` and does nothing, and the archive hook retries 3 times 20 s apart (BSR:34-35, 76-99). Different states hold different locks. The batch runs in REPEATABLE READ (SP:437-446). Writes to the table also go to the replica: the 2026-09-30 build kept replica lag between 0.10 and 0.44 s (RB:169).
* Every refresh starts with `ensure_schema` (SP:256-300): `CREATE ... IF NOT EXISTS` statements, a no-op on a table that exists (the code comment SP:118-120 says even that takes a short lock on the table it names; here it is the search table, not the bill table).

**Ordering advice for the big groups** (my advice, not a code rule):
1. **One state at a time, in sequence**, never two at once: the lock would allow different states in parallel, but nothing in the docs measured that and the replica carries the write volume.
2. Start with a small group and run `--dry-run` plus the coverage check (answer 3) to prove the routine, then a mid one, then the large ones: Ohio 2,711, South Carolina 4,723, California 5,191, Georgia 5,656, Montana 7,992, Tennessee 114 9,088, then Minnesota 10,588, New Jersey 11,736, Illinois 12,439, **New York 25,557 last**.
3. Run the large groups (New York, Illinois, New Jersey, Minnesota) **outside business hours**, with the hook for that state not running (no archive of that state in the window). If an archive or the hook starts the same state meanwhile, it only answers `busy`, and the CLI answers `another refresh holds the lock` with exit 1 (SP:613-616): nothing is damaged.
4. **No session flag, but resumable**: the statement that stops (a restart, a lost connection) loses nothing; run the same command again and it continues where the stale test says. Use the dry-run count to see how many are left.
5. Do not use `--full` and do not run the unscoped `refresh` (all jurisdictions) for the first fill: the unscoped form visits every jurisdiction (SP:511-546) and rewrites nothing for states with zero stale, but it is the operator form, not the one this question needs.

**Caveat found: the hook already fills everything.** The archive hook's refresh is incremental with the same stale test, so the **first archive after `search_refresh` was switched on for a state fills ALL its zero-row bills anyway** (limited only by the 200-call cap per run, BSR:40: a state whose first fill needs more than 200 calls would finish on the next archive). So a manual fill is exactly what makes that hook a no-op later; it is not a different result. (Enrolment: `bill_search_refresh.enabled` in the schedule file plus the manifest's `enrollment.search_refresh`, ARC:1125-1132; the prod note says this is on for all 52.) Also the hook always targets the RDS-backed instance's api base (BSR:9-12), so the manual fill must run on that same instance, or the proof would be against a different table.

## 3. Is `GET /ddp/search/coverage?jurisdiction=XX` the right proof?

It is the documented proof (RB:106-108) and a good one, with one extra check.

* **What it counts** (`COVERAGE_SQL`, DS:211-228; route DS:720-755): per jurisdiction, from `opencivicdata_bill b` joined to its legislative session and **LEFT JOINed** to `ddp_bill_search s`: `bills = count(*)` (every bill of that jurisdiction, all sessions, **no filter** on draft, session end date or anything else), `projected = count(s.bill_id)` (bills that have a row), `with_text` (bills with at least one non-error archived document whose raw text is not empty), `with_abstract`, and `people` (a separate count of people, DS:232-237). It also takes `sample=<n>` for random bill ids. It needs the read API key.
* **Response fields:** `{"jurisdictions": [{"jurisdiction": "xx", "bills", "projected", "with_text", "with_abstract", "people"}]}` (DS:739-749).
* **Is `projected == bills` the right proof?** Yes for "every bill has a row": both sides use the same bill set (the numerator is the left join of that very set), so no filter mismatch. **Two limits:** (a) it does not tell a row is **current**: a bill whose `updated_at` moved after its row was built still counts as projected; (b) it counts only rows that join to a bill, so orphan rows (deleted bills) are invisible (the refresh sweeps those itself: SP:236-243, 490-494).
* **The one extra check: the stale count must be 0.** The endpoint does not give it; the CLI does: `python -m api.search_projection refresh --dry-run --jurisdiction XX` prints `would_refresh=<n>` (SP:604-608, `stale_count`); it must be **0** after the fill. Cheap (the no-op sweep took about 26 s for all states, RB:175; for one state far less) and read-only.
* **`with_text`**: not a pass/fail number for the fill, because it counts bills with archived text, and the response gives `with_text` for bills, not for rows. The fill result line (`refreshed=` and `with_text=`, SP:622-628) counts rows built with text. Compare `with_text` from coverage with the CLI's `with_text` total: they should be close for a first fill (the row's text component is the chosen archived document; a bill with only flagged or whitespace documents has none, SP:171-186). A big gap, or `with_text` far below the state's archived-text count, means the archive did not store text for those bills, which is a different gap from the index.
* **Posting the numbers:** per state, posting `bills`, `projected`, `with_text` and the dry-run `would_refresh` is enough for the dev to confirm; no further ask is needed from the dev.

## Findings in one place
* The fill by hand starts nothing but a database write to one derived table. LegBot and embedding are other hooks, in the archive tail only.
* No `--session`; the CLI runs a state to the end in 500-bill batches and can be re-run.
* The hook cap is 200 calls per run, not 40,000 bills.
* The archive's tail order is LegBot, then search refresh, then embedding.

What I need from you: nothing.

Not-authorized: none requested (read-only reply; no go stated; nothing run).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
