---
name: ddp-sync primitives & building blocks inventory
description: Catalog of every service, pipeline, dataclass, helper, and convention in the codebase. Read at the start of every PLAN session before designing new shapes.
type: reference
---

# READ THIS FIRST — BEFORE DESIGNING NEW PRIMITIVES

Before sketching new dataclasses, services, or helpers in any PLAN session, scan this file and grep the relevant module. The pattern to avoid: drafting a "new primitive" that duplicates something already at a known path.

```bash
grep -rn "class <Name>\|def <name>" src/ddp_sync/
```

**BINDING RULE (Ramon, 2026-11-30; [PLAN-state-specific-handling.md](https://github.com/Digital-Democracy-Project/ddp-infra/blob/main/PLAN-state-specific-handling.md)): Do not add behaviour that varies by state here (code, per-state table, manifest key read only for one state, prompt text, database rows, a flag that is only true for some states). State-specific handling lives in ONE place: the ETL (openstates-core `ddp_states` / `motion_classification.yaml` / `classify_motion`) or a manifest value that the ETL reads. A manifest value is allowed only if the ETL reads it; no downstream repo (agents, sync, broker, ddp-next, votebot) may read a manifest key to branch its own behaviour by state. Our own product decisions are keyed on standard fields, never on a state code. If a ticket seems to need a state-varying change here, stop and ask Ramon (owner of PLAN-state-specific-handling.md, epic OPEN-536).** A review that finds state-varying behaviour added here sends the change back.

**State rules (OPEN-537): no new per-state rule here; fix it in the ETL.** A state's data quirk (action order, labels, vote names, version stages, text) is fixed in openstates-scrapers or openstates-core, and a per-state value goes in the manifest (ddp-infra `PLAN-state-specific-handling.md` §4.1 and §4.2; what may stay downstream is in its §4.3). `tests/test_sync_157_no_state_lists.py` (SYNC-157) fails on a new state list or table.

---

## A state's own load time limit (`cloud_scrape_trigger.state_load_timeout_s`, SYNC-228)
The load of one run is bounded by the manifest's optional `scrape.load_timeout_s` (a positive whole number of seconds; null/absent = the shared `cloud_path.fargate.load_timeout_seconds`, 7200). It is a **kill limit for the local `cloud_loader.py` child** and, since SYNC-238, only the **"still running" alert age** of the Fargate load task's wait (see "The cloud load as a Fargate task"), and is read **when the load starts** (`_load_timeout_s`), from the manifest the file's mtime keeps current, not from the fargate_cfg a resumed run persisted at launch: a value set while a collect is running therefore reaches that run's load. A value that is not a positive whole number is ignored with a warning (the ddp-open-states validator refuses it). It needs one ddp-sync restart onto this code, which must not happen during a local load (a restart kills the child; the resume releases its lock and re-runs the load). Do not add a per-state yaml map. (Since SYNC-232 `sync_schedule.yaml`'s `openstates_scrape` and `openstates_archive` blocks ARE re-read while running, see Registration below; every other block is still read once at start.)

## Safe restart script (`scripts/ddp-sync-safe-restart`, SYNC-277)
ONE standalone stdlib file (a root-owned copy is installed by a person; it must never import `ddp_sync`, a test checks). `run(io, dry_run, yes)` is the whole sequence; `IO` holds every outside effect (API, git as `agentsmith`, launchctl, key file) so tests fake it; `check_restartable(status, yes)` is the one refusal rule. It reads `GET /ddp-sync/v1/status`, which now carries each background run's `resume_count` / `resume_refused` and `session_resume_max` (`status_report._resume_max`): **do not** copy the limit into the script or add a second status reader. No state code anywhere. Sudoers rule: `infrastructure/ddp-sync-safe-restart.sudoers`. README "Restarting ddp-sync safely (SYNC-277)". Guard: `tests/test_sync_277_safe_restart.py`. **`ddp-sync restart`** (`cli.restart`) is the only wrapper of it: it runs `/usr/bin/sudo /usr/local/libexec/ddp-sync-safe-restart` (module constants `SUDO`, `SAFE_RESTART_SCRIPT`, patched in tests, never an env var) and adds `--yes` only for the real user `ramonperez` on a terminal (`_real_user()` reads the OS user database, `_on_terminal()` checks stdin and stdout); `--dry-run` is open only as the exact list `["--dry-run"]` and never gets `--yes` (any other shape containing it is refused, exit 2). **Do not** add a second wrapper, copy the script's checks into the CLI, make the account or path configurable, or let any other path add `--yes`. Guard: `tests/test_sync_277_restart_command.py`.

## Pinecone layer (`services/vector_store.py`)

- **`VectorStoreService`** — Pinecone client. Lazy-initialized. Methods:
  - `upsert_documents(documents: list[Document], batch_size=100) -> int`
  - `query(query, top_k, filter, include_metadata) -> list[SearchResult]`
  - `query_with_filter(query, document_type, bill_id, legislator_id, jurisdiction, top_k) -> list[SearchResult]`
  - `delete(ids=None, filter=None, delete_all=False) -> None` — delete by ID list, metadata filter, or full namespace wipe
  - `health_check() -> bool`
- **`Document`** — `id, content, metadata, embedding`
- **`SearchResult`** — `id, content, score, metadata`
- **`VectorStoreServiceFactory.get_instance()`** — singleton accessor
- **Two indexes, two settings (SYNC-89, `PLAN-enterprise-search.md` §5.6).** `pinecone_index_name` (`votebot-large`) is the legacy path and is never changed by the new work. `knowledge_base_index_name` (env `KNOWLEDGE_BASE_INDEX_NAME`, default unset = new path disabled) names the NEW index `ddp-knowledge-base`. `config.knowledge_base_settings(settings)` returns a copy whose `pinecone_index_name` is the new index — hand *that* to `IngestionPipeline`/`VectorStoreService` for the new path; it raises if the setting is unset or equals the legacy index. `scripts/measure_kb_embedding_throughput.py` embeds N real archived documents into the new index only and deletes exactly what it wrote.

## Ingestion pipeline (`ingestion/pipeline.py`)

- **`IngestionPipeline`** — chunk → embed → upsert. Methods:
  - `ingest_document(content, metadata: DocumentMetadata, skip_duplicates=True) -> IngestionResult`
  - `ingest_batch(sources: list[DocumentSource], batch_size=10) -> IngestionResult`
  - `delete_document(document_id) -> bool` — calls `VectorStoreService.delete(filter={"document_id": ...})`
  - `reset_hash_cache()` — clears in-session duplicate detection
- **`IngestionResult`** — `documents_processed, chunks_created, chunks_upserted, errors, skipped`
- **`DocumentSource`** — `content: str, metadata: DocumentMetadata, content_hash`

## Document metadata (`ingestion/metadata.py`)

- **`DocumentMetadata`** — the universal metadata shape passed to every ingest call:
  - `document_id: str` — unique, deterministic (e.g. `bill-pdf-{webflow_id}`, `bill-text-history-{webflow_id}-{version_date}`)
  - `document_type: str` — controlled vocab, see Pinecone document types below
  - `source: str`, `title`, `jurisdiction`, `bill_id`, `legislator_id`, `url`
  - `extra: dict` — Pinecone metadata overflow (flattened via `to_dict()`)
  - `to_dict() -> dict` — converts to Pinecone-compatible flat dict; lists → comma-joined strings, nested dicts skipped
- **`MetadataExtractor`** — helper with `extract_bill_metadata()`, `extract_legislator_metadata()`, `extract_organization_metadata()`, `extract_web_content_metadata()`

## Pinecone document types (controlled vocabulary)

| `document_type` | `document_id` pattern | Created by |
|---|---|---|
| `bill` | `bill-webflow-{webflow_id}` | `WebflowSource._process_bill_item()` |
| `bill-text` | `bill-pdf-{webflow_id}` | `BillVersionSyncService._ingest_bill_text()` — overwritten each version |
| `bill-text-history` | `bill-text-history-{webflow_id}-{version_date}` | `BillVersionSyncService._ingest_bill_history()` — permanent |
| `bill-changelog` | `bill-changelog-{webflow_id}-{version_date}` | `BillVersionSyncService._generate_and_ingest_changelog()` — permanent |
| `bill-votes` | `bill-votes-{webflow_id}` | `BillSyncService.sync_bill()` |
| `legislator` | `legislator-{openstates_id}` | `WebflowSource._process_legislator_item()` |
| `legislator-votes` | `legislator-votes-{person_uuid}` | `LegislatorVotesBuilder` |
| `organization` | `organization-{webflow_id}` | `WebflowSource._process_organization_item()` |
| `training` | `training-{filename_stem}` | `IngestionPipeline._ingest_training_docs()` |
| `bill-text` (new index only) | `bill-text:{ocd_bill_id}:{archived_document_id}` — one per version | `KnowledgeBaseEmbedder.embed_bill()` (SYNC-83) |
| `bill-version-diff` (new index only; **not written** — Ramon decided 2026-10-05 diffs are out; reachable only via an explicit `EmbedScope(diffs=True)`) | `bill-version-diff:{ocd_bill_id}:{archived_document_id}` | `KnowledgeBaseEmbedder.embed_bill()` — api-v3's `diff_from_previous_version`, verbatim |
| `organization` (new index only) | `organization:{broker_org_id}` | `knowledge_base_entities.embed_organizations()` (SYNC-91) — ddp-broker-py `/api/organizations/`, never Webflow |

**Retrieval isolation**: `bill-text-history` and `bill-changelog` are structurally invisible to VoteBot's normal retrieval phases (which filter by explicit `document_type`). Do not add unfiltered fallback queries.

**LegBot's `BillArtifact` generation does NOT use this pipeline** (`pipelines/bill_artifact_generation.py` — `generate_and_store_bill_artifact`/`generate_and_store_bill_changelog`, ddp-infra's `PLAN-bill-document-provenance.md` Phase 8). Decided 2026-08-10 (Ramon): LegBot's output already lands in queryable `BillArtifact` rows VoteBot can read directly, so re-embedding LegBot's own summary into Pinecone would duplicate the original "embed the full bill document" design intent for a different purpose (deep full-text query, not structured artifact lookup) without serving either well. These two functions used to call `IngestionPipeline`/`DocumentMetadata` directly (document types `bill-artifact-{artifact_type}` / `bill-artifact-bill_changelog`, never added to the table above) — removed, not just made optional. If VoteBot needs full-bill-text Pinecone search over archived bill text, that belongs in a new task or an extension of `ddp-open-states`' bill archiver (which already owns the full archived text), reusing `IngestionPipeline`/`DocumentMetadata` below — not revived inside LegBot's artifact-generation path.

## Knowledge-base embedding hook (`pipelines/knowledge_base_embedding.py`, SYNC-83)

Post-archive hook, independent of the LegBot one: `openstates_archive._maybe_embed_knowledge_base` (gated by `openstates_archive.knowledge_base_embedding` in `sync_schedule.yaml`, default `enabled: false`, **and** `knowledge_base_index_name` being set) → `embed_archived_bills(jurisdiction, archive_started_at, ...)` → `KnowledgeBaseEmbedder.embed_bill(ocd_bill_id, jurisdiction, bill)`. Writes ONLY the new index (its settings come from `knowledge_base_settings`). Reads api-v3 (`local_openstates_client.list_touched_bill_ids` / `fetch_bill_for_embedding`), never a live URL, and never classifies, sorts or diffs — it carries api-v3's `version_stage`, `version_ordinal`, array order and `diff_from_previous_version`. Needs an api-v3 that exposes `archived_document_id` (companion change; without it the hook logs `knowledge_base_embedding_work_left_undone` and embeds nothing for that version).

- Cache `ddp:bill_version:{ocd_bill_id}` (`schema` 2: per-document `text_hash`/`chunks`/`diff_hash`/`diff_chunks`; an older entry may still carry an ignored `votes` field, SYNC-94 did not bump the schema so nothing already embedded is redone) — same prefix as the legacy webflow-keyed entries, disjoint keys. Written only after every Pinecone write for the bill succeeded (`RedisStore.set_bill_version` now returns a bool).
- Per-jurisdiction watermark `ddp:kb_embed:since:{jur}` (`RedisStore.get/set_kb_embed_watermark`): advanced only by a run that left nothing undone, so the next run rescans from it -- the repair path for bills that were *touched*.
- **New-law markers never reach a vector (SYNC-214, OPEN-896).** A state's reader may wrap the words a bill adds to the law in `**double asterisks**` in the stored `raw_text` (Oregon and Colorado, built in openstates-core, OPEN-1045/OPEN-1046). `knowledge_base_embedding.version_text()` (the ONE place the embedding reads archived text) removes them through `strip_new_law_markers()` before the hash, the chunks and the vectors, so a re-extract that adds markers to an embedded version changes no `text_hash` and re-embeds nothing. The rule keys on the marker, not on a state: an opening `**` is followed by a non-space and not by another `*`; the closing `**` follows a non-space; a marker never crosses a blank line; a lone `**`, a `**` beside a space, one `*` and three or more in a row are left alone; text with no marker comes back as the same string (a bill with none embeds byte for byte as before). A stored diff is NOT touched (core strips markers before it diffs). **Do not add a second strip** in the broker, VoteBot or ddp-sync's LegBot path: LegBot is meant to SEE the markers (AGENTS-287, a proposal), and the public page strips or renders them itself (NEXT-325). The other readers of `raw_text` and what a marker does to each are listed on SYNC-214.
- **Reconcile (SYNC-95): the repair path for bills nobody touched.** `embed_archived_bills(..., reconcile_max_bills=N)` (from `openstates_archive.knowledge_base_embedding.reconcile.max_bills_per_run`, default `0` = off) also lists every bill api-v3 has an archived document for (`list_touched_bill_ids(since=epoch)`), drops the ones this run already handled, asks Redis which have **no** `ddp:bill_version:<ocd_bill_id>` entry (`RedisStore.find_unrecorded_bill_versions`, which returns `None`, never "all missing", when Redis cannot answer), and embeds up to N of them (bills *attempted*; a random slice when more are missing, so a bill that always fails cannot hold a slot) through the same `embed_bill`; the listing and Redis check are not capped. It is the LegBot pattern (read what is already covered, dispatch only what is missing): the record is the cursor, so the next run takes the next slice and a new state fills itself. A bill with nothing embeddable yet gets an empty record so it is not re-read every night; a bill that fails keeps none and is found again. Its result is `totals["reconcile"]`; it never affects `complete` or the watermark. **The version cache is therefore the record of what is embedded**: the knowledge-base path writes its bill entries with `set_bill_version(..., persistent=True)` (no expiry; the legacy webflow-keyed entries keep their 90 days) and `find_unrecorded_bill_versions` makes still-expiring entries persistent as it goes. **Orphans (SYNC-95, `knowledge_base_embedding.delete_orphans`, default off, literal `true` only):** `embed_bill(..., max_orphans=N)` (N is a budget; `None` = off) deletes, by exact id (`<document key>-chunk-<n>`, from the chunk counts it recorded, never a prefix or metadata scan), the vectors of up to N recorded documents whose archived id api-v3 no longer returns for any version of the bill (the picker re-chose a row, a version was removed, or its row has no usable text), and drops them from the record. api-v3 returns every version of a bill in one detail response, each with the id its picker chose, so an id missing from a non-empty response is really gone; a response with no archived ids removes nothing; a version returned with an id but no text is not an orphan. Each deletion re-reads the record first and skips a document another writer changed (`raced`), and the final merge only drops an entry that still equals what was deleted; this narrows the race, it does not close it. A Pinecone failure keeps the record so the next run retries (deleting an absent id is a no-op). `embed_archived_bills` gives each bill only what is left of `MAX_ORPHAN_DOCUMENTS_PER_RUN` (200): the run never deletes more, the rest stay recorded, `totals["orphans_over_budget"]` counts them and `knowledge_base_orphan_removal_paused` is logged. It only sees bills the run touches. Not `delete_surplus_chunks`, whose guard refuses a delete down to zero chunks. **Dry run:** `plan_reconcile(jurisdiction, ...)` (route `POST /trigger/knowledge-base-reconcile/{jurisdiction}`) lists, counts the unrecorded bills (`find_unrecorded_bill_versions(..., persist_expiring=False)`, so it only reads), reads a random sample of 20 of them and extrapolates documents, chunks, tokens and dollars (4 characters per token, 0.279 vectors per 1,000 characters, $0.13 per million tokens: the SYNC-89 measurements and list price; an order of magnitude, since bill sizes vary a hundredfold). Limits, on purpose: it works per bill (a bill with a record is never re-checked for missing *documents*), and a Redis flush makes every bill look unembedded (bounded by the cap; a durable record such as an RDS table or Pinecone's own id list is the open alternative).
- **Introduced drafts are not embedded (SYNC-190, OPEN-861/OPEN-870).** `list_touched_bill_ids` and `list_embedding_ledger` send api-v3's `exclude_introduced_drafts=true`, so a draft record that a bill has replaced (Montana's "LC nnnn") drops out of both reads and a draft not yet replaced is embedded as before (Ramon, 2026-11-24: covered while a draft, left out once introduced). LegBot's own artifact scan already sends `bill_types_only`, which implies the same rule: **do not add the option there, and do not replace `bill_types_only` with it (that brings the MA papers back).** An api-v3 without the option ignores it. Vectors written before this stay until SYNC-191's clean-up removes them.
- **Clean-up of introduced drafts' vectors (SYNC-191, `pipelines/knowledge_base_draft_cleanup.py`, `POST /trigger/knowledge-base-draft-cleanup/{jurisdiction}?dry_run=true`).** SYNC-95's orphan delete cannot remove these (it only acts on a bill still on the ledger). The drafts are the bills on api-v3's ledger without `exclude_introduced_drafts` but not with it (both lists complete, else nothing happens); the vectors are what the Redis record lists (exact ids, the embedder's `_delete_document_vectors`); the record is then emptied, not dropped. Dry run by default, logs `knowledge_base_draft_cleanup`; refuses more than `MAX_ORPHAN_DOCUMENTS_PER_RUN` documents. Never touches bill data or LegBot's `BillArtifact` rows. Run by the prod agent on Ramon's go (dry run first). **Do not write a second vector-removal path; reuse this one for any other class of bill that stops being embedded.**
- **Ledger reconcile (SYNC-95 / OPEN-319): one loop instead of the watermark.** `embed_archived_bills(..., ledger_max_bills=N)`
  (from `knowledge_base_embedding.ledger.max_bills_per_run`; 0 = off) calls `_reconcile_from_ledger`: `local_openstates_client.list_embedding_ledger`
  pages `GET /ddp/embedding/ledger` into `{ocd_bill_id: {archived_id: updated_at}}`, `RedisStore.get_bill_versions` reads the records in
  a pipelined multi-get, `ledger_findings` lists the bills with a `missing`, `changed` (stamp differs or is absent) or `orphaned` document, and a random
  slice of at most N is read and given to `embed_bill`, which now also stamps `source_updated_at` on each in-sync document. No
  watermark key is read or written, `complete` means the whole ledger was read and nothing disagreeing was left, and an unreadable ledger falls
  back to the watermark path. `plan_reconcile(use_ledger=True)` / `?ledger=true` is its dry run.
- **Only the allowed sessions of a state are embedded (SYNC-267, manifest `enrollment.embedding_sessions`, optional).** `session_scope(jurisdiction, root)` reads it; `embed_archived_bills(..., allowed_sessions=[...])` and `plan_reconcile(..., allowed_sessions=[...])` then keep EVERY pass (ledger, touched, reconcile) to the bills api-v3 lists for those sessions (`bills_in_sessions`: `list_touched_bill_ids(session=...)`, the same listing the staged backfill uses; the ledger endpoint has no session parameter, so its answer is filtered by id). **Absent or null = every stored session, exactly as before** (differential-tested against origin/main). A value that is not a non-empty list of strings embeds nothing and logs `knowledge_base_session_scope_invalid`; an unknown session lists no bills, embeds nothing and logs `knowledge_base_session_scope_empty` / `..._session_has_no_bills`; allowed sessions that cannot be listed in full embed nothing this run (`..._unreadable`). `ledger_max_bills` still caps bills inside the scope. Other sessions' vectors are neither written nor deleted (no delete route was added). Applies to the archive hook and the dry run; the staged backfill (`knowledge_base_backfill.py`) ignores it on purpose, so prior sessions are embedded only when the owner runs those stages. **Do not embed old sessions by accident: a state that turns `embedding` on with finished sessions on file (Montana 2025, about 165,000 vectors) sets this in the same manifest change, and ddp-sync must already run this code first.** The list is the only per-state value, read from the manifest like `embedding`; ddp-sync names no state and keeps no table (SYNC-157 guards). Read per run (the manifest is re-read when its file changes): no restart for a value change; code needs the usual ddp-sync restart.
- Surplus chunks: `bill_version.delete_surplus_chunks(settings, document_id, old, new)` (module-level; `BillVersionSyncService._delete_surplus_chunks` delegates to it).
- Always `skip_duplicates=False`: a content-hash skip would leave a version with no vectors while the cache says it is embedded.
- Not embedded: any LegBot/`BillArtifact` output, `bill-changelog`, and **votes** (SYNC-94: structured data that changes regularly; Votebot reads it from the vote records, and the legacy `bill-votes-{webflow_id}` documents are unchanged). Not yet written: `is_ddp_curated` / `ddp_url` (needs a ddp-broker-py read).


## Knowledge-base backfill (`pipelines/knowledge_base_backfill.py`, SYNC-90)

Walks a jurisdiction's whole archived corpus into the new index through the SAME `KnowledgeBaseEmbedder.embed_bill` the live hook uses, narrowed by `knowledge_base_embedding.EmbedScope(text="all"|"current"|None, diffs)` (default = text for every version, no diffs, no votes). **Do not write a second embedding path**: add a stage as a new `STAGE_SCOPES` entry. Default stages (`DEFAULT_STAGES`) are `current`, `prior-sessions`, `history`; `STAGES` also lists `diffs`, which no default run includes and must not be run. In order (`STAGES`): `current` (current-session bills' current version), `diffs`, `prior-sessions` (prior-session bills' current version), `history` (every older version). Bills are listed with `local_openstates_client.list_touched_bill_ids(since=epoch, session=...)`, the current sessions come from `OpenStatesSource.get_current_session_identifiers` (a list: more than one while a special session runs; empty = unknown, the stage fails rather than guesses). Resumable via a Redis checkpoint per jurisdiction and stage (`redis_store.get/set/delete_kb_backfill_checkpoint`: last bill id, failed ids retried first, cumulative totals, `done`); a done stage is a no-op unless `restart`; one run per jurisdiction via a renewed lease (`scraper_triggered_legbot._lock_heartbeat_loop`); sequential; pauses through the UTC blackout window `openstates_archive.knowledge_base_embedding.backfill` (default 04:45-07:00); aborts a stage after 200 failed bills. `embed_bill` re-reads a document's cache entry right before writing it and skips (`raced`) one another writer changed, and merges its cache write onto a fresh read, so a backfill never overwrites a live write. Manual entry: `POST /trigger/knowledge-base-backfill/{jurisdiction}?stage=&dry_run=true&restart=false` (202, results in the log: `knowledge_base_backfill_dry_run` / `_progress` / `_stage_complete` / `_stage_incomplete` / `_aborted`). Needs `KNOWLEDGE_BASE_INDEX_NAME`, an api-v3 exposing the OPEN-311 fields, and the jurisdiction in `knowledge_base_embedding.jurisdictions` (the `enabled` flag only gates the live hook).

## Bill-search refresh hook (`pipelines/bill_search_refresh.py`, SYNC-87)

Post-archive hook, independent of the LegBot and embedding hooks: `openstates_archive._maybe_refresh_bill_search` (gated by `openstates_archive.bill_search_refresh` in `sync_schedule.yaml`, default `enabled: false`) → `refresh_bill_search(jurisdiction, api_base=, api_key=)`, which loops `POST /ddp/search/refresh?jurisdiction=&limit=200` on api-v3 (header `x-api-key`) while the response says `more`, retries `busy` 3 times 20 s apart, and logs `bill_search_refresh_incomplete` (WARNING, never raises) whenever the run was not drained. **Always the RDS-backed api-v3** (`settings.rds_openstates_api_base`/`rds_openstates_api_key`), never `local_openstates_api_base`: the `ddp_bill_search` table exists only there. It runs before the embedding hook so search does not wait for a long embed. A refresh only rebuilds changed rows, so a partial run is repaired by the next archive run.

**The Mac's LegBot line (SYNC-185, `session_pipeline_runner.get_legbot_line()` / `LegBotLine`).** The ONE gate on how many bills
`run_legbot_pipeline` runs at once across every run (`session_pipeline_concurrency`, 2):
- **Order:** polled bills first (`PRIORITY_POLLED`; `broker_client.list_polled_bill_ids(iso2)`, the broker's own `has_poll=true` rule,
  read once per run, none on a broker error), then the run served longest ago, each run's bills in order.
- **Staff single-bill runs** (`run_single_bill_full`) bypass it, which is what puts them first.
- The `session_pipeline_semaphore_acquired` / `_releasing` log lines keep their names.
- **Who takes a slot (SYNC-209):** a bill takes a LegBot slot only when it reaches model work, not before its coverage check. `_process_bill_bounded` gives every bill a `_BillSlot`; the bill first stands in the **check line** (`get_check_line()`, the SAME class, a separate small instance sized by `session_pipeline_check_concurrency`, env `SESSION_PIPELINE_CHECK_CONCURRENCY`, default 4: it keeps the broker and api-v3 from being hit by thousands of bills at once) for its light reads, and `_BillSlot.hold()` (called inside `_process_bill_inner` right before each real LegBot call: an artifact, org research after its status check, concept statements after theirs, a non-dry policy_statement) hands the check place back and takes a LegBot slot, once, kept until the bill ends. A bill that is already covered, and **every bill of a dry run**, never takes one. Polled-first and turns between runs apply in both lines; SYNC-79's `session_pipeline_semaphore_acquired` / `_releasing` log lines and holder count now mean the LegBot slot; `activity.bill_started` is called when the slot is taken (so "in flight" and the no-progress alert mean "holding a slot"), and every bill still gets `bill_finished` with its outcome. SYNC-196: `hold` reads the run's stop again when the slot comes (`_RunStopped`, the bill is reported `not_started`). A test fake of `_process_bill` that stands in for model work calls `await kwargs["bill_slot"].hold()`.
- **A bill that cannot have a changelog never takes a slot (SYNC-273, Ramon 2026-12-17):** the light phase makes ONE api-v3 read per bill (`local_openstates_client.get_bill_light_read`, which replaced `get_empty_bill_reason` in the runner and still answers the SYNC-241 empty-shell question) and also learns `changelog_possible` from it (`archived_version_transitions`, the pure half of `get_archived_version_transitions`: false for a single-version bill or one with no transition that has a computed diff and readable text on both sides). When it is False, `bill_changelog` is left out of the bill's dispatch list, counted in `artifacts_not_applicable` and in the run's `bills_changelog_not_possible`, nothing is written (as before) and, if it was the bill's only missing piece, the bill also skips the version-identity, archived-text and `ensure_bill_exists` calls. `None` (api-v3 could not answer) changes nothing from before. Why: on 12-16, 4,047 of US 119's 6,102 walked bills each waited a median 1.8 h for one of the two LegBot slots only to hear LegBot answer "not applicable" in 0.024 s. Do not take a slot before asking whether a piece of work exists.
- **Do not add a second gate, a per-state queue, or a second reader of "has a poll"** (the check line is the one allowed small second line, by Ramon's approval of SYNC-209; do not add a third).

**The LegBot hook after an archive on EC2 (SYNC-162).** EC2 has no CAMS, so `_maybe_trigger_legbot_for_archive` reaches the Mac's `POST /trigger/bill-artifact-generation` over WireGuard (`_trigger_legbot_session_via_mac_wireguard`) with `"background": true`: the Mac answers 202 and a `run_id`, runs `trigger_scraper_session_pipeline` afterwards (`scraper_triggered_legbot.run_session_pipeline_in_background`: same lock, record in Redis `ddp:legbot_session:run:<id>` via `RedisStore.set/get_legbot_session_run`, heartbeat every 60 s, `session_run_as_read` reports a stalled record `lost` after 10 min), and EC2 reads `GET /trigger/bill-artifact-generation/{run_id}` every 60 s for up to 6 h. A real failure (10 failed checks in a row, a `failed`/`lost` run, or 6 h) logs `archiver_triggered_legbot_wireguard_trigger_failed` and sends one `post_alert` (deduplicated per state and session); `already_running` and `trigger_disabled` are warnings. The search refresh and embedding hooks run after it whatever it did; they skip a state the manifest does not enroll (`enrollment.search_refresh` / `embedding`). **Do not hold a request open for a long run again, and do not add a second run-status store:** a new background trigger copies this shape (or SYNC-106's `/trigger/verify-org-citations`).

## Pinned bill artifacts and the "redo older versions" run (`pipelines/bill_artifact_redo.py`, SYNC-206)

Part 3 of SYNC-205 (broker: BROKER-649; LegBot: AGENTS-282). Design and Ramon's decisions: SYNC-205 comments 24669, 24671, 24787.

- **Every artifact write that has a LegBot answer passes the pin**: `_pin_fields(answer)` (`bill_artifact_generation.py`) gives `model_version`, `prompt_version`, `prompt_hash` from the answer (None for an answer from a LegBot that predates AGENTS-282; the row then reads as "legacy"; empty means legacy, there is **no backfill**). A test fails when a `write_bill_artifact` call with an answer lacks it. Pending placeholders and the stale-dispatch failure writes have no answer and send None.
- **The old rule is retired**: "ddp-sync leaves model_version/prompt_version/prompt_hash unset because the broker's row key holds them and `retry_failed` needs the row found" (SYNC-42/AC7, `session_pipeline_runner.py`) is gone. After BROKER-649 (migration 0144) a row is found by (bill version, artifact type) only, so a retry replaces a failed row in place with or without pins. **Release order: the broker's migration 0144 first, then this ddp-sync.** This ddp-sync against an older broker would make a parallel row on every retry (the thing the rule guarded against).
- **Redo run** (`run_bill_artifact_redo`, `POST /trigger/bill-artifact-redo`, result at `GET /trigger/bill-artifact-redo/{run_id}`): one state (optionally one session or bill) and one artifact type per run. It reads the current `prompt_version` from CAMS (`legbot_client.get_prompt_pins`, `GET /api/v1/legbot/prompt-pins`), pages the broker's stale list (`broker_client.list_stale_bill_artifacts`, `GET /api/bill-artifacts/stale/`), asks LegBot again for each row and writes over that row (`target_artifact_id`, SYNC-62). A changelog row finds its transition by version note and date (`get_archived_version_transitions`) and goes through `_dispatch_and_write_changelog`. `dry_run` is a required field (true lists and counts and calls LegBot for nothing). Registered with `services.activity` (kind `LegBot redo older versions`, shown by `ddp-sync status`); LegBot's slots come from the same `LegBotLine` as the session pipeline; one redo at a time (409); stops after 3 errors in a row.
- **Never automatic**: no schedule, no post-archive hook, no sweep, and only the trigger route imports the run (a test checks). Each state is Ramon's separate go.
- **A redo never replaces a good row with a failed one**: `write_failed_row=False` (on `generate_and_store_bill_artifact`, `_dispatch_and_write_changelog`, `_write_changelog_answer`, and remembered in the SYNC-61 recovery record) leaves the old row when LegBot cannot answer now. A live (approved) row's new text becomes a queued revision in the broker (BROKER-105), not an overwrite; the broker never lists rows staff edited, a person approved or rejected.
- **Do not add**: a second way to find stale rows (the broker's list is the one), a copy of LegBot's current prompt version, a schedule for the redo, or a failed-row write inside a redo.

## An unchanged-text comparison is a hop, not a gap (`services/local_openstates_client.py` `get_archived_version_transitions`, SYNC-240)

ddp-open-states stores a comparison of identical text as `""` (present) and "not computed" as None or no key. `get_archived_version_transitions` now keeps a `""` hop (`diff_source == ""` is handed to LegBot; None or absent is still skipped; the baseline rules are unchanged), where SYNC-110 had dropped it as "nothing to say". It applies to every caller: the normal trigger, the on-demand endpoint and the redo route (`_redo_one` now finds the transition, so a stale row of an unchanged-text bill is overwritten in place, e.g. Maine LD 917 and LD 345). **LegBot must answer it**: until AGENTS-311 gives it a "no change to the law text" answer for an empty diff, it declines `diff_unavailable`, and `_dispatch_and_write_changelog` then writes **nothing** and returns `not_applicable` (a failed row would count as present under never-regenerate and block the real row). The normal trigger still never replaces an existing row of any status; only the redo route does. `get_archived_changelog_inputs` (the older single-pair read used by `bill_version.py`'s Webflow-era path) is deliberately unchanged. **Do not add** a second "no change" writer in ddp-sync (the wording belongs to LegBot), or a flag for this. Guard: `tests/test_sync_240_empty_comparison.py`.

**An empty bill shell never goes to LegBot: one readable-text rule (SYNC-241, Ramon 2026-12-06; PR A of two, the ddp-agents INGEST layer is AGENTS-314).** `local_openstates_client.bill_text_is_readable(text)` is the ONE rule: at least `MIN_BILL_TEXT_CHARS` (25) non-whitespace characters once lines that are only a page marker (`N of M`, or the `of M` Massachusetts leaves) are removed. No state, no label, no wording list; it is a constant, not a setting. Measured on all 97,948 bills of 32 states (2026-12-05): 25 stops 3 shells (MA S 3254, HD 4307, HD 4308) and 0 real bills (the smallest real text is 48 characters; 50 would stop 5 real one-sentence repeal bills). The three readers (`_latest_raw_text`, `_text_link`, `get_bill_version_document_text`) use it instead of Python truthiness, so every path (session run, single bill, redo, concept/policy/org research) already reads "no text". `get_archived_version_transitions` also skips a hop whose NEW side is unreadable. `empty_bill_reason` / `get_empty_bill_reason` (`no_version`, `no_text`, `text_too_short`; None also when api-v3 cannot answer) feed: `_process_bill_inner` (skip BEFORE the broker read: log `skipped_empty_bill`, result key `skipped_empty_bill`, run summary `bills_skipped_empty`, `ddp-sync status` counts it as skipped, never a failed bill); `POST /trigger/legbot-analyze-bill` (409 `empty_bill` BEFORE it writes its `pending` placeholder: a pending row counts as present and was never regenerated); `legbot_client.dispatch_bill_question` / `dispatch_bill_changelog` (raise `EmptyBillTextError`, a `LegBotDispatchError`, before any CAMS task; log `empty_bill_reached_dispatch` as a bug; they test `bill_source` / `old_bill_source` only, **never `diff_source`**). **Nothing is ever written for a shell** (no failed row, no placeholder), so BROKER-130 never-regenerate is not triggered and a bill whose text arrives later is picked up by the next walk. **SYNC-240 order:** first ask whether BOTH texts are readable; only then does `diff_source == ""` mean "no change" and get its row. A `bill_text_empty` decline from LegBot (AGENTS-314, later) is `not_applicable`, written nowhere, a different reason from `diff_unavailable`. The type rule (`bill_types_only`, SYNC-165) stays: it is a label rule that fails open, this is the content floor under it; Montana's 215 drafts with text stay under SYNC-165 and OPEN-870. Maine's 82 "concept draft" placeholders pass on purpose (only a state wording list could catch them). **Do not** add a second readable-text test, a per-state or per-label skip, a setting for the limit, or a check of the diff. Guard: `tests/test_sync_241_empty_bill_catch.py` (the shared fixture table, copied into AGENTS-314).

**A LegBot decline is counted apart from a failure (SYNC-248, Ramon 2026-12-08 "Yes, count separately"; reads AGENTS-315's `decline_kind`).** LegBot labels every `insufficient_information` answer `model_decline` (the model read the text and said it cannot answer) or `error` (no model answer existed). `bill_artifact_generation.is_model_decline(result)` / `_decline_fields(answer)` are the ONE reading of it: only the exact value `model_decline` counts, so an `error`, an unknown value and an older LegBot with no label all stay failures. The failed row is written exactly as before (same `failure_stage`/`failure_reason`, never-regenerate BROKER-130 untouched, no new row status, nothing stored changes); the label only rides back on the return of `generate_and_store_bill_artifact` and `_write_changelog_answer`. In `session_pipeline_runner._process_bill` a labelled piece goes to the bill result's `artifacts_declined`, not `artifacts_failed`; the run summary and the `session_pipeline_run_end` line carry piece totals `artifacts_declined` and `artifacts_failed`; `_bill_outcome` gives "declined" for a bill whose only result was declines (a bill with any real failed piece is still "failed", any generated piece makes it "generated"), and `ddp-sync status` shows "N declined" beside "N failed". In a bill_changelog with several hops, a later hop's real failure is reported rather than hidden behind an earlier hop's decline. **Not changed:** the "redo older versions" run (`bill_artifact_redo`) still counts a kept-old-row decline as `failed` in its own `redone/failed/skipped` counters (a separate run type; its result already carries the label if wanted). **Do not** add a second reading of `decline_kind`, a broker status for declines, or a decline test on `failure_reason`. Guard: `tests/test_sync_248_decline_counted_apart.py`.

**One Claude retry when the local model's inference times out (AGENTS-355; pairs with ddp-agents' `force_backend`).** `legbot_client._dispatch_and_await` raises `LegBotInferenceTimeout` (a subclass of `LegBotDispatchError`, same message, carries `task_id`) ONLY in the branch where CAMS had set `mlx_generation_started_at` and the 1,800 s inference window ran out; a queue-wait timeout, the legacy no-marker timeout, a poll failure, a failed task and a decline stay plain errors. `legbot_client.dispatch_with_claude_fallback(call, events=..., ...)` is the ONE place that retries: on that error only, once, it calls again with `force_backend="claude"` (LegBot's optional `analyze_bill` payload key; `dispatch_bill_question` and `dispatch_bill_changelog` take `force_backend=`) and a NEW `request_id` (`<id>.claude-fallback`; CAMS keeps one task per bot and request_id and answers a repeat with the task it already made, so reusing the stalled id would hand back the stalled task; no id sent = nothing to collapse). It is opt-in: `generate_and_store_bill_artifact` and `generate_and_store_bill_changelog` (so `_dispatch_and_write_changelog`, once per version hop) take `fallback_events=[]`, and only `session_pipeline_runner._dispatch_artifact` passes one; on-demand, redo and every other caller are unchanged. The retried answer is stored by the same code as any answer (a Claude decline writes its failed row like any decline). If the Claude try also fails (any error, another timeout) it is re-raised: no third try, NO row (a failed row would mean "declined, do not retry"), counted in `artifacts_failed`, so a later plain run retries the piece. Each fallback is one event (`artifact_type`, `outcome` succeeded|failed, stalled and retry task ids, `estimated_cost_usd`) kept on the bill result as `claude_fallbacks`, logged as `legbot_claude_fallback_started` / `legbot_claude_fallback_outcome`, and summed into the run summary and `session_pipeline_run_end` as `claude_fallbacks_attempted` / `_succeeded` / `_failed`, `claude_fallback_estimated_cost_usd` and `claude_fallback_cost_basis: "estimated"` (CAMS's answer has no token usage: prompt characters / 4 at $2 per million input plus 2,000 output tokens at $10 per million, Sonnet 5.5; the keys are absent when no fallback happened, so a normal summary is unchanged). `dry_run` makes no call so never falls back. **Not covered:** org research, concept statements, policy_statement (own dispatchers), the chunked changelog batches inside CAMS (CAMS's own path). **Do not add** a second retry loop, a fallback on any other error, or a change to the size rule or the 1,800 s timeout. Guard: `tests/test_agents_355_claude_fallback.py`.

## The policy_statement step (`pipelines/policy_statement_dispatch.py`, `services/jev_client.py`, SYNC-183)

A per-bill step of the existing LegBot session pipeline, copied from `include_concept_statements`: `include_policy_statement` on `POST /trigger/bill-artifact-generation` (default false, so the post-archive hook, which does not send it, is unchanged), `run_legbot_pipeline` and `run_single_bill_full` → `_process_bill_inner` → `dispatch_and_store_policy_statements`, right after concept_statements. **Opening it to every bill is a later flag change in the hook by Ramon; until then only a run he triggers with `bill_candidates` does it.** **SYNC-193: with `include_policy_statement` on, `artifact_types` may be `[]` (the step alone, no artifact generated, no bill version or `ensure_bill_exists` call); with it off an empty list is still a 400.** Plan: ddp-infra PLAN-bill-concept-polling §5.4.11.
- **Per bill:** the broker's own work list (`broker_client.list_policy_statement_work`, `GET /api/policy-matching/work/?jurisdiction=&gov_id=&session=&rubric_version=policy_statement:v1` (a concept statement set has no Open States id, so a bill is that triple; the rows are checked against it)) names the statements of the bill's current published set with no current match row (so a re-run never duplicates a row and `retry_failed` has nothing to add: a failed bill wrote no row and is simply offered again); LegBot's `policy_statement` question writes one draft Policy per statement (`dispatch_bill_question(..., statements=[...])`, 40 per call at most); the broker's CURRENT Policy list (`list_policy_matching_policies`, read again for each bill, so a Policy created for the previous bill is a candidate; with `session_pipeline_concurrency` 2, two bills in flight at the same moment do not see each other's new Policy, and the shared LegBot line is the only gate, so none is added for this) is compared with each draft by Jev; the result is written with `write_policy_statement_match` (`POST /api/policy-matching/drafts/`: matched, created or excluded, with the writer's `judge_id` as `prompt_hash`, Jev's model name, the scores, the cutoff and the list size).
- **Match:** `best_of` asks Jev 200 Policies per call, then the chunk winners against each other (one chunk = one call); best score >= `policy_statement_match_cutoff` (`POLICY_STATEMENT_MATCH_CUTOFF`, default 0.7, AGENTS-261's measurement) is a match; a draft flagged `not_a_position` is excluded without a Jev call; under the cutoff the draft becomes a new Policy under the Concept Jev picks from the broker's Concept list (`list_policy_matching_concepts`, the same `best_of`). The Concept pick is untested for accuracy: its score is logged (`policy_statement_decided`) and stored, and SYNC-184's rounds measure it. The broker creates a new Policy cleared, so the existing 3-bill rule is the only thing that keeps it off the site.
- **Texts Jev reads** (moved from ddp-agents `scripts/policy_walk_whole_list.py`, variant `exclusions`; a test hashes them against that script's own output): Policy = `label: canonical_statement: definition` + ` Does not cover: <exclusions>`; Concept = `label: definition` + the same suffix; draft = `label: statement definition` + ` (subject: <subject>)`.
- **Jev client** (`services/jev_client.py` `JevScorer`, async, moved from the same bench `JevScorer`, not a second design): `POST https://api.typesafe.ai/v1/systemone`, key `TYPESAFE_API_KEY` (or CAMS's name `LEGBOT_TYPESAFE_API_KEY`) in the Authorization header only, `TYPESAFE_JEV_MODEL` (`jev-latest`), $0.042 per million input tokens (logged per bill as `policy_statement_bill_done`), a 429 waits as told. A missing key fails the bill's step, never writes.
- **Result fields** per bill: `policy_statement_dispatched`, `_skipped_reason` (`nothing_to_do`, `no_archived_text`, `insufficient_information`, `dispatch_failed: ...`), `_failed` (an isolated failure, like `concept_statements_failed`), `_statements`, `_matched`, `_created`, `_excluded`, `_duration_seconds`. `dry_run` reads the work list and reports its size; no LegBot, Jev or write.
- **An outage is survived and reported (SYNC-196):** two outages on 2026-11-25 (the dev broker down about 25 minutes; TypeSafe answering `400 Unknown model: jev-latest` for about 12) made runs write almost nothing while ending `completed`. Now: (1) **`JevScorer.score` retries** a 5xx, a connection error and that one 400 up to 3 times, after 2 s, 8 s and 30 s (`_RETRY_DELAYS`; a 429 still waits as told; any other 4xx fails at once; no model-name fallback). (2) **`_RunBreaker`** (`session_pipeline_runner.py`) stops a run: every bill result carries `dependency_failure` (`jev`, `broker` for a failed coverage read or `ensure`, `legbot`, `other`), and `POLICY_STATEMENT_STOP_AFTER_FAILURES` (default 3, 0 = off; blank, garbage or negative falls back to 3 with a warning, never crashes settings load) bills in a row from the same source stop new bills from starting (`_process_or_skip` returns a `not_started` result; bills already running finish, and the breaker trips, and alerts, only once). A good bill or a different source resets the streak. (3) **The run's own status:** only a run with `include_policy_statement` gets `status` (`completed` with zero failures, `partial`, or `failed` when the run stopped and no started bill got through) and `bills_failed`, `bills_not_started`, `stopped_early`, `first_failure` in its summary; every other run's summary and `completed` are unchanged. `run_session_pipeline_in_background` stores that status and `error` (the stop reason, else the first failure) in the record, `partial` is in `SESSION_RUN_FINAL` (so it is never later read as `lost`, and EC2's poller `_wait_for_mac_run` stops waiting on it), `GET /trigger/bill-artifact-generation/{run_id}` returns it, and `ddp-sync status` shows `partial` and "N failed". (4) **One alert** per stopped run, `post_alert(source="policy_statement.run_stopped", dedupe_key="policy_statement_run_stopped:<STATE>:<SESSION>")`: CAMS posts a repeat of that key once a day. A re-run is exact because the broker's work list offers only statements with no match row. **Do not add** a retry scheduler or queue (revisit when the step is switched on in the post-archive hook), a model-name fallback, or a second run store. **A bill the broker will not ensure is not processed (SYNC-245, BROKER-718):** `_ensure_bill_exists_retrying` asks `ensure_bill_exists` again, after 2 s, 5 s and 10 s (`_ENSURE_RETRY_DELAYS`, tests replace `_ensure_retry_sleep`), only when the broker answered `(400)` `No LegislativeSession found` (concurrent first callers racing the session row's creation); every other error, and that 400 after the last retry, ends the bill as before (`error: ensure_failed: ...`, `dependency_failure: broker`). Such a bill is no longer in `bills_processed`: the run summary and the `session_pipeline_run_end` line carry `bills_ensure_failed` beside it (every run kind, not only policy_statement). Run `status` and `success` are not changed by it. **Do not add** a second retry helper for this. **An unreachable text source is a failure, not "no archived text" (SYNC-259):** `local_openstates_client.get_archived_bill_text` and `get_archived_version_transitions` take `raise_if_unreachable=True` and then raise `TextSourceUnreachable` for a connection error, a timeout or a 5xx (any answer, including 404, still returns None = "answered, no text"); the default stays never-raise for every other caller. `generate_and_store_bill_artifact` (via `_resolve_bill_source(strict=True)`) and `generate_and_store_bill_changelog` use it, so the session run counts that artifact as failed (`text_source_unreachable` on the bill, outcome `failed`), the on-demand route and the redo run record/count it like a LegBot or broker error. The run also flags a bill whose text was readable at the start but whose every type came back `not_applicable` (`all_not_applicable_with_text`, outcome `failed`; a refused unreadable text, SYNC-241, is not flagged). The summary then carries `bills_text_source_unreachable`, `bills_all_not_applicable_with_text` and a `status` (`partial`, or `failed` when every bill); a run without such bills keeps its summary unchanged. **Do not add** a third "unreachable" signal or change the default readers.
- **The writer's model rides in the draft:** its compact `judge_id` (`policy_statement:p1r1:<16 hex>`, at most 64) is the write's `prompt_hash` and holds no model name, so the write's `draft` JSON carries `writer: {model_name, prompt_version}` (the broker stores `draft` as it comes).
- **Checks before any write (the broker would cut or refuse them):** the writer's `judge_id` is stamped as `prompt_hash` and the broker keeps 64 characters; a longer one fails the bill (its digest is the tail, so a cut would hide a prompt change). Likewise a draft label over 200 characters. LegBot fails the whole task on a malformed answer, a backend error, or a bill too big for Claude; that surfaces as a `LegBotDispatchError`, the bill's `policy_statement_failed`, nothing written, offered again by the next run. `insufficient_information` writes nothing.
- **The duplicate judge (SYNC-199; PLAN-bill-concept-polling §5.4.12; Ramon 2026-11-26: LegBot writes the draft, Jev matches, Haiku judges, the broker merges):** a draft that is not a match (under the cutoff) but has Policies at or over `POLICY_STATEMENT_JUDGE_FLOOR` (0.30, AGENTS-269's flag threshold) goes to LegBot's `resolve_policy` (`legbot_client.dispatch_resolve_policy`, AGENTS-272) with the top `POLICY_STATEMENT_JUDGE_SHORTLIST` of them (**default 0 = judge OFF, the step is exactly as before, and that setting is the off switch, not a new flag; a value from 1 to 5, the most the question takes, turns it on. It is set in the production `.env` at the SYNC-184 rollout, after AGENTS-272 and BROKER-610 are deployed: with it on and either missing, every draft that has candidates fails its bill**). The shortlist is read from the scores `best_of` already had (`rank_items` returns them; `match_draft_ranked`): **no second Jev call, no second scorer**. Answer `existing` writes `matched` to the chosen Policy; `draft` writes `created` plus `replaces: <old Policy id>`; null (or `unusable`) writes `created` as before; the judge's answer rides in the write's `judge` object (BROKER-610 stores it) and in the `policy_statement_decided` log line. A failed or timed-out judge call raises `LegBotDispatchError` (source `legbot` for SYNC-196's breaker): nothing is written for that draft and the bill is offered again; it is never read as "none". An answer naming a Policy it was not shown fails the same way. With the judge on, a `created` write's new Policy (`created_policy_id`, or BROKER-598's `created.policy_id`) is added to the bill's in-memory list, so a later near-identical draft of the same bill is judged against it; a Policy the broker merged away (`merged_policy_id`, act mode only) leaves the list; an answer with no id is logged (`policy_statement_created_id_missing`) and leaves the list alone, the broker catching that duplicate. Result keys (judge on only; the broker's `judge` / `replaces` / `created_policy_id` / `merged_policy_id` shapes were checked against merged BROKER-610 and AGENTS-272 on 2026-11-26): `judged`, `judge_filed`, `judge_replaced`, `judge_none`, per bill `policy_statement_judged` etc. **The judge-off path never grows the in-bill list.** Rollout: SYNC-184's rounds sample the judged cases against Ramon's bar of no more than 1 false merge in 20; no shadow mode here.
- **The Concept shortlist (SYNC-218; AGENTS-299, PLAN-bill-concept-polling §5.4.13; Ramon 2026-12-01: replace "Jev over every Policy"):** `POLICY_STATEMENT_CONCEPT_SHORTLIST` (**default 0 = OFF, the step is exactly as before: no `policy_concepts` call, the whole Policy list read once per bill; 1 to 8 turns it on and is how many of LegBot's ranked Concepts Jev is limited to. That setting is the off switch, not a new flag.**) With it on, each draft that is a position first asks LegBot's `policy_concepts` (`legbot_client.dispatch_policy_concepts`: the statement, the writer's whole draft, the bill's `bill_title` / `bill_topics` from the broker's work row (BROKER-674), and the broker's Concept list with topic NAMES (`list_policy_matching_topics`); never a jurisdiction, session or bill number). `_shortlist_ids` keeps distinct ids that are in the list, best first, at most N; none usable raises. Then `list_policy_matching_policies(concept_ids=...)` (BROKER-674) gives the Policies under those Concepts, Jev scores only them (the same `best_of`, the cutoff and the judge unchanged), and **a new Policy's Concept is picked among the same Concepts**. The whole Policy list is read only when a draft falls back. **Any LegBot or broker failure, an unusable answer, or a broker that ignores `concept_ids` (it lists Policies under other Concepts) falls back to the whole lists for THAT draft**, logged (`policy_statement_concept_shortlist_fallback`) and counted; a Jev error or a coding error still raises, as before. Result keys (shortlist on only): `shortlisted`, `shortlist_fallback`; per bill `policy_statement_shortlisted`, `policy_statement_shortlist_fallback`; `policy_statement_decided` gains `shortlist_concepts` and its `list_size` is the Policies actually scored. **The call is bounded:** `POLICY_CONCEPTS_TIMEOUT_SECONDS` (120 s, not LegBot's 1,200 s default: the call is about 1 s of work, 35 to 46 s when a worker must read the Concept list first), and a failed or timed-out LegBot CALL (not a bad answer, not the broker) stops the shortlist for the REST OF THAT BILL (each later draft falls back without a call; the next bill asks again), so a stuck LegBot costs one wait per bill, not one per draft. `policy_statement_decided` logs `shortlist_seconds` (the call's wall time) beside `list_size` (the Policies Jev actually scored), for cost per statement. **Accepted trade (AGENTS-298, Ramon's decision to replace the whole-list match):** a Policy outside the shortlisted Concepts is invisible to Jev and to the Haiku judge (the judge sees only candidates from the same narrowed list), so a draft can become a near-duplicate new Policy instead of matching (measured 52 of 62 matches found, 3.1% wrong, against 54 of 62, 4.1% wrong for the whole list). **Not here:** LegBot's serving design and `cams reload` (AGENTS-299), turning the setting on (Ramon, with SYNC-184's rounds), a shadow mode, a second scorer. Release order: BROKER-674 live first (else every draft falls back), `cams reload` for the question, then the setting.
- **The bill id is compared normalized (SYNC-220; BROKER-675):** the broker stores a bill's concept-statement set under the normalized id (`Bill.normalize_gov_id`: spaces and hyphens removed, upper case: "SB119") and its work list filters the same way, so a request sent as "SB 119" (the OpenStates identifier; the 12-01 LegBot trial sent it that way and every bill answered `nothing_to_do` because the old broker matched the raw string) gets rows whose `gov_id` is "SB119". The guard that refuses a work list holding another bill's rows compares with `policy_statement_dispatch.normalize_gov_id` on both sides (the same rule as the broker's; the session still compares exactly). **ddp-sync also ASKS for the normalized id**, so the fix works against a broker that still matches the raw string (BROKER-675 is then defence in depth for other callers); the log and the result keep the id as given. Order if both are released: ddp-sync first (an old ddp-sync with the new broker would refuse a spaced request's "SB119" rows as another bill's: a failed bill instead of `nothing_to_do`). **Do not add a second normalization here or compare the raw strings.**
- **Do not add:** a new job, schedule, lease, cap, trigger endpoint, queue or run record (the run is the session pipeline's own, polled and shown by `ddp-sync status` as before); a shadow mode; a duplicate backstop of ddp-sync's own (`policy:` or `concept:` documents, `embed_entity`, duplicate checks, retries; the judge step above is the one allowed duplicate check, SYNC-199); a merge step (ddp-sync never merges: the broker does, BROKER-610); a second scorer, a second judge call or per-bill batching of judgments; any write to the broker except through its policy-matching service routes. The work list is sent without `prompt_hash` (the writer's judge id is known only after it has answered), so a re-walk because the prompt moved is not asked for here.

## Bill version pipeline (`pipelines/bill_version.py`)

The daily bill sync entry point. **Do not reinvent these methods.**

- **`BillVersionSyncService`** — detects new bill versions and runs two independent write paths.
  - `sync_bill_versions(bills, heartbeat_callback) -> VersionSyncBatchResult` — batch entry point (Flow 1 + Flow 2)
  - `sync_bill_statuses(bills, all_sessions, jurisdiction, heartbeat_callback) -> VersionSyncBatchResult` — Flow 1 only (Webflow CMS status, no Pinecone)
  - `check_and_update_bill(webflow_id, bill_title, jurisdiction_code, openstates_url, bill_slug, fields) -> VersionCheckResult` — single-bill entry point
  - `update_bill_status(webflow_id, ...) -> dict` — Flow 1 write: PATCH Webflow CMS status/status-date/status-chamber/gov-url
  - `check_and_reingest_version(webflow_id, ...) -> dict` — Flow 2 write: version cache check → ingest → history → changelog
  - `_ingest_bill_text(...) -> tuple[int, str]` — returns `(chunks_created, extracted_content)`. Note return type — callers reuse `extracted_content` to avoid re-downloading
  - `_delete_surplus_chunks(document_id, old_chunk_count, new_chunk_count) -> int` — upsert-then-delete; guards against `old_chunk_count > new_chunk_count * 4`
  - `_ingest_bill_history(..., content: str) -> int` — ingests already-extracted text as `bill-text-history`
  - `_generate_and_ingest_changelog(...) -> tuple[int, bool, str]` — `(chunks_created, skipped, skip_reason)`; fails gracefully on stale URL / OpenAI error
  - `_is_newer_version(latest_version, cached) -> bool` — compares date, note, URL against Redis cache
  - `_get_latest_version(versions) -> dict | None`
  - `_get_best_text_url(version) -> tuple[str, str] | None` — returns `(url, media_type)`, prefers PDF over HTML
  - **A link with a space is made valid at the write (SYNC-247).** `broker_client.broker_valid_url(url)` percent-encodes unsafe characters (a space, as in Oklahoma `.../2025-26 ENGR/SB/SB998 ENGR.PDF` and West Virginia `.../sb149 intr.docx`), keeps reserved characters and any `%XX`, and is idempotent; `write_bill_version` applies it to `text_url` and `_is_newer_version` compares the same form against the stored link. The broker's `URLField` rejects a space, which made the changelog's older-version row (its `compare_version`, resolved by a strict `get`) fail and left the newest version's stored link empty (so it looked new every run). `_get_best_text_url` still returns the raw link, which the downloader and Webflow `gov-url` use. **Do not** skip such versions by note text or state, and **do not** add a second encoder: any new writer of a broker `text_url` goes through `write_bill_version`.
  - `_dates_match(cms_date, openstates_date) -> bool` — normalises to YYYY-MM-DD before comparing

- **`VersionCheckResult`** — single-bill outcome: `webflow_id, bill_title, jurisdiction, status, version_note, version_date, text_url, chunks_created, history_chunks_created, changelog_chunks_created, changelog_skipped, changelog_skip_reason, surplus_chunks_deleted, webflow_updated, status_updated, webflow_patch_skipped, error`
- **`VersionSyncBatchResult`** — batch outcome: `total_bills, checked, updated, unchanged, no_versions, skipped, failed, chunks_created, history_chunks_created, changelog_chunks_created, changelogs_skipped, surplus_chunks_deleted, webflow_updates, status_updates, webflow_skipped, webflow_patch_failures, skipped_no_url, skipped_not_current, skipped_jurisdiction, errors`

## Bill sync service (`pipelines/bill_sync.py`)

- **`BillSyncService`** — OpenStates fetch + vote ingestion. Used by `BillVersionSyncService` internally; also called directly for backloads.
  - `sync_current_session_bills(bills, heartbeat_callback) -> SyncBatchResult`
  - `backload_all_bills(bills) -> SyncBatchResult` — ignores session filter
  - `sync_bill(openstates_url, webflow_bill_id, bill_title, jurisdiction_name, bill_slug) -> BillSyncResult`
  - `fetch_bill_from_openstates(jurisdiction, session, bill_id) -> dict | None` — rate-limited, retried; includes all `?include=` params. Always this host's own api-v3 (`services/openstates_route.api_v3`, SYNC-157); a state the manifest does not serve raises `NoOpenStatesRoute`.
  - `parse_openstates_url(url) -> OpenStatesUrl | None`
  - `resolve_jurisdiction_code(jurisdiction_id, openstates_url) -> str` — JURISDICTION_MAP first, OpenStates URL fallback
  - `is_current_session_async(session_year, session_code, jurisdiction) -> bool` — True when the bill's session matches a session api-v3 flags `is_current` (SYNC-139). No date fallback: api-v3 unreachable or not publishing the flag answers False and logs a warning
  - `should_sync_jurisdiction(jurisdiction_code) -> bool` — always True for US; checks legislative calendar for states; Monday fallback for out-of-session
  - `format_bill_votes_chunk(bill_data, ddp_url) -> tuple[str, dict] | None`
  - `get_jurisdiction_info(jurisdiction) -> JurisdictionInfo | None` — cached
  - `_apply_rate_limit()` — alias for `self.rate_limiter.apply()`
- **`BillSyncResult`** — `bill_id, jurisdiction, success, chunks_created, error`
- **`SyncBatchResult`** ⚠️ — `total_bills, successful, failed, chunks_created, errors`. **Name collision**: `pipelines/legislator_sync.py` also defines a class called `SyncBatchResult` with different fields. Always import from the correct module. Don't add a third `SyncBatchResult` — rename any new one to something specific (e.g. `OrgSyncBatchResult`).
- **`OpenStatesUrl`** — `jurisdiction, session, bill_id, original_url`

## Legislator sync service (`pipelines/legislator_sync.py`)

- **`LegislatorSyncService`** — legislator sponsored-bills + voting-record sync (`legislator-bills`/`legislator-votes` documents). Key methods: `fetch_sponsored_bills(person_id, jurisdiction, ...)`, `fetch_legislator_votes(person_id, jurisdiction, session, ...)`, `sync_legislator(legislator, ...)`, `sync_all_legislators(legislators, ...)`. `_get_sponsor_name(person_id, jurisdiction=None)` (SYNC-78) passes the jurisdiction through for the manifest check. Every call goes to this host's own api-v3 (SYNC-157).

## Bill-topics list (live from the broker, SYNC-134)

`bill_topics` answers are checked against the broker's live list: `broker_client.get_bill_topics_taxonomy()` reads
ddp-broker-py's `GET /api/bill-topics/taxonomy/` (BROKER-314, service token; `{version, max_topics, topics}` built from
its `Topic` table on every call, the cap from its "Bill topic settings" row, which staff edit in the broker admin, BROKER-315). `bill_artifact_generation._bill_topics_taxonomy`
keeps it per broker base for `_BILL_TOPICS_CACHE_SECONDS` (300), so a topic staff add in the broker admin is accepted
within five minutes with no release (Ramon, 2026-10-26: the Topic table is the one list). The dev-broker header
(`X-DDP-Environment: dev`) therefore checks against the dev broker's list. Rules:
- **No fallback list.** A failed refresh uses the last list that broker gave (`bill_topics_list_refresh_failed_using_cached`);
  with none, `BrokerClientError` is raised **before** the LegBot call, so nothing is dispatched or written and the
  session pipeline counts the artifact failed and retries the bill next run. Do not add a built-in or file copy back.
- **The version is recorded on every bill_topics row** as `generation_config = {"bill_topics_list_version": ...}`.
  That field is not part of the broker's row identity; do not move it into `model_version`/`prompt_version`/`prompt_hash`
  (see CLAUDE.md, "Writing BillArtifacts").
- `_filter_bill_topics(answer, bill_openstates_id=, taxonomy=)` takes the list as an argument; names are display
  strings matched trimmed and case-insensitively.
- **Deploy the broker first.** A broker without BROKER-314 answers 404, and every bill_topics generation then fails
  clearly (no rows written) until it is deployed.
- **The same list goes to LegBot.** For bill_topics, `dispatch_bill_question(..., topic_list=taxonomy)` adds `topics`,
  `max_topics` and `topics_version` to the payload; LegBot (AGENTS-181, ddp-agents #389) builds its prompt from them and
  fails a bill_topics request without them, so the answer is checked against exactly the list it was asked from. Other
  question types send no list. An answer echoing a different `topics_version` logs `bill_topics_list_version_mismatch`.
  **Deploy order:** broker (BROKER-314), then ddp-sync, then LegBot. An older LegBot ignores the extra keys.

## Organization position research (`pipelines/bill_organization_position_research.py`)

`generate_and_store_bill_organization_positions(...)` researches ONE bill: `find_bill_positions` (live web search) names organizations, then each finding goes through `verify_and_store_position(...)` (verify_bill_position, then one broker write; failures isolated per organization). **`verify_and_store_position` is the shared tail**: `verify_org_citations` (SYNC-100) calls it too, so anything added there reaches both. It returns, besides the verdicts, the broker's `organization_id` and `organization_needs_content` (BROKER-204: the organization the finding resolved to, and whether its description is still blank).

**After the write: `resolve_and_describe_organizations(results, citations=...)` (SYNC-127).** The resolve step and the About step below live in this one function, called by both `generate_and_store_bill_organization_positions` (once per bill, after the loop) and `verify_org_citations` (after each item's write), so a stub created from a cited position (Slack #legislation, a form) is matched and described exactly like one research created, under the same two settings. `citations` maps a written position id to the (url, excerpt) the matcher is shown; the citation path has no excerpt.

**Organization "About" content (SYNC-107, with AGENTS-104 and BROKER-204).** After the per-finding loop, `generate_and_store_bill_organization_positions` asks LegBot for each organization that has a *confirmed* position here and still `organization_needs_content`, once per organization, through `generate_and_store_organization_content(organization_id, org_name)`: `legbot_client.dispatch_describe_organization` (question type `describe_organization`, AGENTS-104) then `broker_client.write_organization_content` -> `POST /api/organizations/<pk>/content/`. The broker fills only empty fields and never replaces existing text. LegBot answers in the broker's own field names (`description`, `org_type`, `policy_focus_areas`, `funding`, `affiliates`, `website`, `email`, `contact_page_url`), listed in `_ABOUT_FIELDS`; its `sources` is ignored and list answers are joined. Gated by `LEGBOT_ORGANIZATION_CONTENT_ENABLED` (default **off**: needs the broker write deployed and CAMS reloaded onto AGENTS-104 first). It runs from `resolve_and_describe_organizations` (above), not inside `verify_and_store_position`. Eligibility is any organization with a confirmed position here whose description is still blank (stub or not), as reported by the broker's position write; against an older broker that omits `organization_id` nothing is asked. One `organization_about_summary` log line per bill gives the outcome counts. The outcome is on the first confirmed result for the organization as `about_content` (`written` / `nothing_written` / `dispatch_failed` / `broker_write_failed`); a failure never fails the position write or the bill. **Do not write a second content path or a second Organization write**; the Webflow descriptions were imported once by the broker (BROKER-144).

**Organization logo step (SYNC-161, with BROKER-502 and AGENTS-240; `pipelines/organization_logo.py`).** Step 3 of `resolve_and_describe_organizations`, after the About step (which may have just filled in a new stub's `website`): each organization with a *confirmed* position here that the broker's position write reports as `organization_needs_logo` (BROKER-502's one rule: never checked, website changed, stale, or no logo of its own; never a logo staff hid) gets `find_and_store_organization_logo(organization_id, org_name)` once. It never raises and returns `{organization_id, outcome, source, rejected, skipped}` (`commons` / `website` / `parent` / `none` / `not_needed` / `state_failed` / `write_failed` / `failed`), set on the result as `logo`; one `organization_logo_summary` line per bill. It re-reads the broker's state first (`broker_client.get_organization_logo_state`, `GET /api/organizations/<pk>/logo/`), then searches in order: Wikidata/Commons (an item whose P856 website has the SAME host as the broker's `website`, never a name-only match; its P154 file via Commons' PNG rendering, `license`, and a `credit` when Commons says attribution is required; no judge), then the site's own candidates (`website_candidates`: a labelled `<img>`, the JSON-LD `logo`, the `apple-touch-icon`, the `og:image`, in that order), each prepared by `prepare_picture` (skip under 128 px; see-through parts drawn on mid-grey for the judge; a format the broker does not store sent as PNG; **a website SVG (SYNC-163) is drawn once, only for the judge, by `svg_drawing.draw_for_judge` (resvg-py, the optional extra `svg-logos`, Mac only: `svg_drawing.for_drawing` first removes every reference that is not a `#fragment` (**embedded `data:` pictures too, SYNC-168: the judge must see exactly what the broker's `content.svg.clean` will store, which keeps only fragments; an SVG that only wraps a picture draws nothing, is not judged and counts as `unreadable`**), every link on an `<image>` (resvg reads even `#name` there as a file path), `xml:base`, any value holding a CSS escape or comment, a style holding an escape, comment or at-rule, CSS `@import` and outside `url()` (a `<style>` keeps only its text), and refuses entities, an internal DOCTYPE, over 20,000 elements or 100 levels; then it draws in its own isolated process (`python -I` on the file, an empty temporary folder, a minimal environment), killed after 20 s or when the caller is cancelled (SYNC-169), at 512 px on the longest side, on the mid-grey backdrop; a file it cannot read or draw is `unreadable`), and when accepted the ORIGINAL SVG is sent (`image/svg+xml`), never the drawing: the broker cleans it (BROKER-503). Where `resvg-py` is not installed (EC2) website SVGs are still skipped and counted as `svg`. Do not draw SVGs anywhere else**; the judge's copy is at most 768 px a side) and judged by LegBot `judge_logo` (`legbot_client.dispatch_judge_logo`: `image_b64` (a PNG at most 768 px a side), `source_url`, `org_name`, `parent_name`, `candidate_kind`; answer facts `{is_logo, text_seen, shows_org, shows_parent, names_other_org, reason}`, AGENTS-240's contract). **`accept_logo` is the one acceptance rule** (Ramon, 2026-11-15): never a non-logo or one naming another organization; the organization's own when it shows it; the parent's (`is_parents`) when a parent is set and it shows the parent; **a symbol-only image is never accepted** (Ramon, 2026-11-15: "Strict: need the name"; enforced on the judge's `text_seen`: no words read is refused even when the judge says `shows_org`, which also counts an emblem). `judge_logo` is sent the candidate's `source_url` too, so LegBot's task record says what was judged. Nothing accepted: the parent's logo when it has one (`action=parent`), else `none` (the current logo stays). **When LegBot cannot judge at all (SYNC-166)**: a failed `judge_logo` task whose record carries `logo_judge_unavailable` (`memory_full` / `server_busy`, AGENTS-240) raises `legbot_client.LegBotUnavailable` (a `LegBotDispatchError` subclass; any other failure, or an unreadable record, stays a plain one and is counted `judge_failed`); the search stops at once and **nothing is written** (outcome `deferred`, `deferred_reason`), so the organization stays on the broker's logo list, which is the pause. Bill research never waits (counted in `organization_logo_summary`); the catch-up run waits `DEFERRED_WAIT_SECONDS` (300) and asks about the same organization again, and stops after `DEFERRED_LIMIT_SECONDS` (4 h) of waiting in one run (`stopped: judge_unavailable`; run it again). Written through `broker_client.write_organization_logo` (`POST /api/organizations/<pk>/logo/`). Downloads capped at 3 MB (declared or streamed; a malformed size header is ignored), **15 s for the whole download** (`asyncio.timeout`, not only per read), one request per site at a time; **every address, and every redirect hop, must resolve only to public internet addresses (`_check_public`: no loopback, private, link-local/metadata or reserved; this runs on the Mac, which reaches private services over WireGuard), and the request connects to the address that was checked (`_pinned`: the IP in the URL, the real name in `Host` and `sni_hostname`, so a name that answers differently the second time cannot get through)**; a picture over 25 million pixels is refused before decoding; at most `MAX_JUDGED` = 8 candidates are tried per organization (a sponsor wall); a lazy-loaded `<img>` is read from `data-src`. What the broker stores is the picture drawn again as PNG, at most 1024 px (never the site's own bytes). Setting `LEGBOT_ORGANIZATION_LOGO_ENABLED` (default **off**; a rollout switch, not an approval step: there is none). **Organizations already in the broker:** `scripts/backfill_organization_logos.py [--limit N] [--older-than DAYS] [--dry-run] [--pause S]` calls `backfill_organization_logos`, which walks the broker's list (`GET /api/organizations/logo-queue/`, `list_organizations_needing_logo`) through the SAME function: resumable (the list is the progress), rate-limited, a failing organization seen once per run; `--older-than` is the refresh (`force`, never for a hidden logo). It prints the counts the first full run reports on SYNC-161. **Manual catch-up (SYNC-171):** `POST /trigger/organization-logo-backfill` (202 + `run_id`; `limit`, `older_than_days`, `dry_run`, `organization_ids` + `force`) runs the SAME `run_organization_logo_catch_up_job` as the weekly job, under one renewed Redis lease (`CATCH_UP_LOCK_KEY`; `acquire_catch_up_lease` SET NX EX; renewal and release only by the owner and atomic, with the per-state lock's own `redis_store._EXTEND_SCRIPT` / `_RELEASE_SCRIPT`; the trigger takes the lease itself to answer 409, the job takes it when scheduled): **production runs go through the trigger, not the script.** **Never a verdict the judge did not give:** when judging failed for any candidate and none was accepted, the outcome is `judge_failed` and nothing is written (no `none`, no `parent`: the parent fallback needs the organization's own candidates judged); `JUDGE_FAILURE_STOP` (10) such organizations in a row stop the backfill (`stopped: judge_failing`) with ONE alert from the backfill (the job adds none for that stop). Wikidata/Commons 429s are waited out in `_json` (`Retry-After`, at most `WIKIMEDIA_MAX_WAIT_SECONDS`, `WIKIMEDIA_RETRIES` times). **Do not add a second catch-up entry, lock or retry loop.** **Weekly catch-up (SYNC-170):** the Mac's scheduler runs `run_organization_logo_catch_up_job` (same module) on `organization_logo_catch_up` in `sync_schedule.yaml` (Saturday 16:00 UTC, `max_organizations_per_run` 1,500), which calls `backfill_organization_logos` with that cap and nothing else (the broker's list already holds the new, the deferred, the 14-day retries and the 90-day re-checks, so no `--older-than`); one run at a time per process (`_catch_up_lock`), one summary line (`organization_logo_catch_up_done`, `catch_up_counts`), one `post_alert` if it fails or stops early. Host setting `ORGANIZATION_LOGO_CATCH_UP_ENABLED` (default **off**, Mac only). **Do not write a second search, a second judge call or a second acceptance rule.**

**Organization resolve step (SYNC-97, `PLAN-notifications-alert-engine.md` 6.7.4; broker side BROKER-191, LegBot side AGENTS-112, neither built yet).** After the write and before the About step, `resolve_and_describe_organizations` calls `resolve_organization_for_position(...)` for each *newly created, confirmed* position (`outcome == "written"`, `result == "created"`, verdict `confirmed`). It asks the broker for a shortlist (`broker_client.get_organization_resolution_shortlist`, which opens the attempt and decides eligibility: a pipeline-created stub, not resolved before), asks LegBot `resolve_organization` to choose among the candidates or answer null (`legbot_client.dispatch_resolve_organization`), reports the answer to the attempt once (`report_organization_resolution_answer`), and only in `act` mode with a non-null answer asks the broker to apply it by attempt id (`request_organization_resolution_act`; the broker may refuse). A choice outside the shortlist is reported as null. Every failure leaves the stub and the position exactly as it was and never raises; the per-position result gets `resolution` (`outcome`: `not_eligible` / `no_candidates` / `null_answer` / `suggested` / `acted` / `act_refused` / `shortlist_failed` / `dispatch_failed` / `report_failed` / `act_failed` / `failed`), logged as `organization_resolution_attempt`, plus one `organization_resolution_summary` per call. Setting: `LEGBOT_ORGANIZATION_RESOLUTION_MODE` = `off` (default for now) / `suggest` / `act`; it only says what ddp-sync *asks* for, the broker's own act setting permits a change. The broker routes it expects are under `/api/organization-resolution/` (`shortlist/`, `attempts/<id>/answer/`, `attempts/<id>/act/`). **Do not add a second organization-matching path here**; exact and alias matching stay in the broker's `Organization.resolve_name`.

**Research alone, and a redo's request id (SYNC-140, merged 2026-11-02; with AGENTS-201, ddp-agents #411).** `POST /trigger/legbot-analyze-bill-full` (`api/routes/triggers.py`) calls `run_single_bill_full` (`pipelines/session_pipeline_runner.py`). `artifact_types=[]` is accepted **only** when `include_org_research` is true: that runs organization research and regenerates no artifact. `request_id` (1 to 120 of `A-Za-z0-9:._-`) and `redo {reason, note}` are validated there (a redo needs an id; an id needs exactly one artifact type and not `bill_changelog`) and passed through `generate_and_store_bill_artifact` to `legbot_client.dispatch_bill_question`, which sends them to LegBot, logs `reused_existing_task` on a 200, raises on a 409, and ignores a result whose echoed `request_id` is missing or different. The result and the log carry `org_research_version_date` and `org_research_version_note` (no stored copy). **Do not** derive ids from the bill or type (LegBot's contract: one id means one request, not one piece of content), add a second trigger, or add a second research path. **`already_researched` is per bill, not per bill version:** a re-run after an amendment is skipped unless the staff request sets `force_org_research` (SYNC-204; `LegBotAnalyzeBillFullRequest`, default false, needs `include_org_research`): it skips the gate and the broker's status read for that one bill, the result carries `org_research_forced`, and the broker's upsert on (bill version, organization, position, citation) means a repeat adds new organizations and updates re-checked ones. The session pipeline never sets it, so a big batch still skips bills an earlier batch researched. It costs money each time (about $0.43 a bill); there is no cap yet. **Do not** add the override to a session trigger or a second research path.

**A background mode for the one-bill run (SYNC-280; `pipelines/single_bill_background.py`).** `POST /trigger/legbot-analyze-bill-full` with `background: true` answers **202** with a `run_id` at once and runs `run_single_bill_full` afterwards (the default is unchanged: it answers with the full result when the run ends). The caller's own `run_id` (8 to 120 of `A-Za-z0-9:._-`; made here when omitted) is the key: **a repeat of the same id is ONE run** (202 with `already_known`), which is what the broker's retry of a request that was "not sent" relies on; it is NOT the LegBot `request_id` (that one is only for a redo). The record is written BEFORE the 202, kept in Redis by the SYNC-162 store methods under `legbot-bill-<run_id>` (7 days; kept apart from `legbot-session-...` runs), with the same heartbeat and the same `lost` reading (`session_run_as_read`); read it with `GET /trigger/legbot-analyze-bill-full/{run_id}`: `status` queued / running / completed / failed / lost, `error` (`invalid_request`: the run refused it, the 400 the synchronous route answers; `pipeline_error`), `detail`, `result` (what the synchronous route returns). No Redis is a 503 and runs nothing. **Do not add a second run store, queue or limiter:** the shared LegBot line inside `run_single_bill_full` still meters the work; **nothing resumes a run after a restart** (SYNC-211 resumes session runs only): it reads `lost` and the caller sends a NEW run id.

**Person step (SYNC-150; broker BROKER-441, LegBot AGENTS-220).** Inside `resolve_and_describe_organizations`, before the organization resolve step: a newly created, confirmed stub (same filter as SYNC-97) is offered to `resolve_person_for_organization(organization_id=, mode=)`. The broker's person shortlist route (`broker_client.get_person_resolution_shortlist`, `POST /api/person-resolution/shortlist/`) **is** the candidate check (one sign: a title opening the name or a person-like type; never copy its rules here) and opens the attempt; LegBot `resolve_person` (`legbot_client.dispatch_resolve_person`, the broker's `input` and `candidates` passed through) chooses a candidate's string id (`rep:<id>` / `os:<uuid>`) or null; the answer (with LegBot's `model` and `prompt_version`) is reported once (`report_person_resolution_answer`); only in `act` mode and for a non-null answer the broker is asked to link (`request_person_resolution_act`; it re-checks every rule and its own `PERSON_RESOLUTION_ACT_ENABLED`). This side never writes a link. A record the broker takes as a person is **not** sent to the organization resolver; one it does not take (`not_eligible`), or whose person shortlist failed, continues to the organization step as before. A record the model named a legislator gets no About text (`organization_needs_content` set false). Every failure leaves the stub; outcomes (`person_resolution` on the result, logged `person_resolution_attempt` / `person_resolution_summary`): `not_eligible` (with the broker's `reason`), `no_candidates`, `null_answer`, `suggested`, `acted`, `act_refused`, `shortlist_failed`, `dispatch_failed` (LegBot fails the task for an id it was not given), `report_failed`, `act_failed`, `failed`. Setting `LEGBOT_PERSON_RESOLUTION_MODE` = `off` (default) / `suggest` / `act`, separate from the organization mode. **Do not add a second person matcher**, here or anywhere: the broker's shortlist and checks and LegBot's choice are the only path.

**Person gate (`pipelines/person_resolution_gate.py`, `scripts/person_resolution_gate.py`, SYNC-150).** Before `act` for people. Offline: `tests/fixtures/person_resolution_cases.json` is a frozen fixture of the broker's own shortlists for the 12 records the candidate rule offers on the dev copy (2026-11-13, read without opening attempts), the same records with the search result for a hand-cleaned name (`shortlist_source: search`), and made-up negatives around real search results (`synthetic`: a caucus, a bare surname, a same-surname state senator, a member who left office); `run_offline` asks LegBot through `dispatch_resolve_person` (writes nothing to a broker; an empty shortlist is null with no call) and scores with `org_resolution_gates.evaluate_offline_gate` (reused: zero wrong links, recall >= `MIN_RECALL`; each candidate id is its own group; `verdicts_source` not `reviewed` = PROVISIONAL). Shadow: `evaluate_shadow_gate` with `PERSON_MIN_ELIGIBLE` 10 / `PERSON_MIN_NON_NULL` 5 (proposed; the table offers about a dozen records, so 200/30 cannot apply). Commands: `.venv/bin/python scripts/person_resolution_gate.py offline` (real model calls through CAMS) and `... shadow ATTEMPTS.jsonl REVIEWS.json`. **Known state (2026-11-14):** the broker's shortlist is no longer empty for `FL State Representative Rita Harris` (11115) and the three `Office of ...` records: BROKER-497 drops the office words before a title and keeps the named state's members of Congress (`US`) in a state-hinted search, and the fixture's `broker` shortlists were refreshed from it (right person first in each). A perfect model now misses no positive case and the scored gate passes; the run is still PROVISIONAL until Ramon reviews the labels (2026-11-13: the gate could not pass with any model, because those four shortlists were empty). Do not add a second scoring path.

## Organization resolution release gates (`pipelines/org_resolution_gates.py`, SYNC-98)

Pure scoring for the two gates that must pass before the broker's act mode is switched on (`PLAN-notifications-alert-engine.md` 6.7.6): `evaluate_offline_gate(results: list[CaseResult], min_recall=0.80, meta=None)` (zero wrong matches over every case AND at least 80% of the positive spellings resolved correctly; a null counts only against recall; `exact` cases are reported, not counted in recall). **Scoring is by GROUP (SYNC-109, `SCORING_VERSION` 2):** a case is correct when the answered record is in the expected group, i.e. ANY record of the same real organization (the duplicate-record problem is the canonical-list cleanup's, not the model's); a chapter and its parent are different groups, so choosing the parent is still wrong. `Groups.from_loaded(loaded)` reads the group labels from the version 2 `loaded.json` (`org_groups`, each case's `expected_group_id`, `verdicts_source`) and REFUSES a version 1 file; `Groups.result(case, answered_org_id=, tier=)` is the one way a case becomes a `CaseResult`. The report also counts, never as errors, correct answers that chose another record than the key's and how many of those were stubs. A fixture whose `verdicts_source` is not `reviewed` is PROVISIONAL: reported, exit 1, never a gate result. Both CLIs take `--report-out` (JSON with seed sha256, seed_version, verdicts_source, scoring_version) and `evaluate_shadow_gate(attempts, reviews)` (200 eligible invocations, 30 non-null suggestions, every non-null one reviewed, none wrong). Command: `.venv/bin/python scripts/org_resolution_gates.py offline RESULTS.jsonl --loaded LOADED.json` or `... shadow ATTEMPTS.jsonl REVIEWS.json` (formats in the script docstring); exit 0 = pass. Re-run both after any change to the prompt, model, shortlist logic, cleaned-name key, candidate filters or broker checks. **This module only scores.** The labeled set is BROKER-192's evaluation seed, loaded into a throwaway broker by `manage.py load_resolution_eval_fixture`; `pipelines/org_resolution_harness.py` + `scripts/org_resolution_harness.py loaded.json --broker-base URL --broker-is-throwaway` runs each case through the pipeline's own resolve step (`resolve_organization_for_position`, SYNC-97; the answers it records on the broker's attempt rows carry the model and prompt version), reads the exact/alias-tier answers the loader already recorded, and scores with the gate above. A case the resolver could not finish is an error and the run cannot pass. **Do not add a second scoring path or a second way to run the resolver.**

## Knowledge-base organizations (`pipelines/knowledge_base_entities.py`, SYNC-91)

One standalone document per organization into the new index, through the same `KnowledgeBaseEmbedder` as the bills via `embed_entity(key, content, metadata, dry_run=)` (content-hash skip, surplus-chunk cleanup, refuses the legacy index; the cache is `ddp:bill_version:<document id>` with `schema: 2`, `hash`, `chunks`, advanced only after the write). `embed_organizations(...)` reads ddp-broker-py `broker_client.list_organizations` / `get_organization` (BROKER-144's public `/api/organizations/`), key `organization:<broker id>`, **never Webflow** (do not add a Webflow path); an organization with no description and no focus areas is skipped. Organizations are not per jurisdiction, so they only run from `POST /trigger/knowledge-base-entities/organizations?dry_run=true` (202, totals in the log: `knowledge_base_entities_run` / `_incomplete`, per-entity `knowledge_base_entity_undone`); any other entity name is a 404. **Legislators are not embedded (SYNC-94, Ramon 2026-10-02)**: their structured facts come from api-v3 directly and DDP has no narrative biography to embed; the legacy `legislator-bills`/`legislator-votes` documents (`LegislatorSyncService`) stay on `votebot-large` and are unrelated.

## Rate limiter (`services/rate_limiter.py`)

- **`RateLimiter`** — `asyncio.Lock`-guarded token-bucket. Method: `apply() -> None` (sleeps if needed). `enforced_sleeps` counter for observability.
- **`RateLimitConfig`** — `requests_per_minute, delay_between_requests, max_retry_attempts, retry_backoff_seconds`. Factory: `RateLimitConfig.from_yaml(config_path)` — reads `rate_limit:` block from `sync_schedule.yaml`. **Never construct inline** — use `from_yaml`.

## Redis store (`services/redis_store.py`)

Singleton: `get_redis_store() -> RedisStore`. All methods no-op gracefully when Redis is down.

- **Reconnect when Redis was not up at startup (SYNC-160): `reconnect_until_available()`**, started as a background task in `app.py`'s lifespan right after `connect()`.
  * **Why:** on 2026-11-13 the Mac's ddp-sync came up 49 s before its Redis container, stayed without Redis for 1.5 days and refused every scraper-triggered LegBot run (503, `redis_unavailable`), with no alert.
  * **What it does:** while `_client` is `None` it retries `connect()` every `RECONNECT_INTERVAL_SECONDS` (30). If Redis is still missing after `RECONNECT_ALERT_AFTER_SECONDS` (300) it sends **one** `post_alert` (`source="redis_store.unavailable"`). On connecting it runs `clear_state_locks()` as startup would have, and logs `redis_reconnected`. It returns at once if the startup connect worked.
  * `connect()` publishes `_client` only after its `ping` succeeds, and closes a failed attempt.
  * A Redis that drops *after* connecting is not this loop's job: `redis.asyncio` reconnects an existing client on the next command.
  * **Do not add a second reconnect** in a caller; callers keep checking `_client` (or `is_available`) and refusing as before.

- **`set_bill_version(webflow_id, data)` / `get_bill_version(webflow_id)`** — 90-day TTL. Data shape: `{version_date, version_note, text_url, media_type, chunk_count, last_checked, bill_slug}`. `chunk_count` added 2026-06-06 for surplus chunk deletion.
- **`set_bill_status(webflow_id, data)` / `get_bill_status(webflow_id)`** — 90-day TTL. Data shape: `{status, status_date, status_chamber, gov_url, last_synced}`.
- **`set_flow_status(flow_name, data)` / `get_flow_status(flow_name)`** — 7-day TTL. Records run outcomes for `/health` endpoint.
- **`add_active_jurisdiction(code)` / `get_active_jurisdictions()`** — set at `ddp:active_jurisdictions`.
- **`publish(channel, message) -> int`** — fire-and-forget pub/sub. Returns subscriber count.
- **`add_sync_checkpoint(task_id, item_id)` / `get_sync_checkpoints(task_id)` / `copy_sync_checkpoints(from, to)`** — crash-resume support.
- **`get_processed_slack_citations(ts_list) -> set | None` / `mark_slack_citations_processed(ts_list)`** — SYNC-127: the Slack #legislation messages whose citation is settled, one set at `ddp:slack_citations:processed`, no expiry. The read returns `None` (never an empty set) when Redis cannot answer, and the nightly pull then stops instead of resending everything.

Redis key constants (import, don't hardcode):
- `BILL_VERSION_PREFIX = "ddp:bill_version:"`
- `BILL_STATUS_PREFIX = "ddp:bill_status:"`
- `FLOW_STATUS_PREFIX = "ddp:flow:"`
- `ACTIVE_JURISDICTIONS_KEY = "ddp:active_jurisdictions"`

Pub/sub channels (hardcoded strings in callers):
- `"votebot:cache:invalidate"` — published after successful bill text re-ingestion; payload `{slug, reason, version_note}`
- `"votebot:eval:running"` — votebot eval concurrency lock

## Webflow write service (`services/webflow_lookup.py`)

- **`WebflowLookupService`** ⚠️ — **Mixed read/write despite "Lookup" name.** Primary purpose is CMS PATCHes, but also exposes `get_legislator_details()` as a read path. Don't let the name mislead you into thinking reads need to go elsewhere — this class handles both. VoteBot has its own `WebflowLookupService` that is read-only; the two share a name but have entirely different method sets.
  - `update_bill_fields(webflow_id, field_data, api_key=None) -> bool`
  - `update_legislator_fields(webflow_id, field_data, api_key=None) -> bool`
  - `create_legislator_draft(field_data, api_key=None) -> WebflowCreateResult`
  - `get_legislator_details(slug) -> LegislatorDetails` — read path used by VoteBot for slug→ID resolution
  - Has rate limiter + 429/Retry-After handling via `WebflowRateLimitError`
- **`WebflowError`** / **`WebflowRateLimitError`** — exception hierarchy
- **`WebflowPatchResult`** — `success, status_code, response_body`
- **`WebflowCreateResult`** — `success, item_id, error`

## Webflow assets service (`services/webflow_assets.py`)

- **`WebflowAssetService`** — two-step Webflow Assets v2 API. Requires `webflow_assets_read_write_key` (separate from the CMS token — do not use `webflow_api_token`).
  - `upload_image(image_url, filename, webflow_item_id, ...) -> AssetReference`
- **`AssetReference`** — `asset_id, url, file_name`
- **`WebflowAssetError`** — raised on upload failure

**Token split rule**: `webflow_api_token` has `cms:*` scope only. `webflow_assets_read_write_key` has `assets:*` scope only. They are not interchangeable.

## Webflow CMS client (`webflow_cms/client.py`)

- **`WebflowClient`** — low-level paginated fetcher for the CMS. Used by the `webflow_cms/` services subpackage.
- **`webflow_cms/models.py`** — shared result shapes: `UpdateResult, DeleteResult, FillResult, SyncResult, DuplicateGroup`
- **`webflow_cms/exceptions.py`** — `WebflowCMSError, WebflowAPIError, WebflowConflictError, ConfigurationError, ParseError`

## Webflow CMS batch services (`webflow_cms/services/`)

- **`BillOrgSyncService`** — syncs organization references on bill items
- **`DuplicateBillsService`** — detects and reports duplicate bills
- **`SessionCodeService`** — fills `session-code` field from OpenStates URL
- **`MapUrlService`** — fills `map-url` field
- **`GovUrlService`** — fills `gov-url` field
- **`DeleteItemService`** — deletes CMS items by ID

## Ingestion sources (`ingestion/sources/`)

- **`WebflowSource`** — fetches from Webflow CMS. Key methods:
  - `_process_bill_pdf(pdf_url, fields, item_id) -> DocumentSource | None`
  - `_process_bill_html(html_url, fields, item_id) -> DocumentSource | None`
  - `_get_url_content_type(url) -> str | None` — returns `"pdf"`, `"html"`, or `None`
  - `fetch_item_by_id(collection_id, item_id) -> dict | None`
  - `_process_bill_item(item, include_pdfs) -> AsyncIterator[DocumentSource]`
  - `_process_legislator_item(item) -> DocumentSource | None`
  - `_process_organization_item(item) -> DocumentSource | None`
- **`OpenStatesSource`** — general ingestion pipeline (jurisdiction/session fetch, bill fetch, legislator fetch/batch-fetch). Key methods:
  - `fetch_jurisdiction(jurisdiction) -> JurisdictionInfo | None`
  - `fetch(jurisdiction, session, limit) -> AsyncIterator[DocumentSource]` — bill search + detail
  - `fetch_legislators(jurisdiction, limit) -> AsyncIterator[DocumentSource]`
  - `fetch_bill(bill_id) -> DocumentSource | None` / `fetch_legislator_by_id(person_id) -> DocumentSource | None` — single opaque-ID lookups, on this host's own api-v3 (SYNC-157; never the public API)
  - `fetch_legislators_batch(person_ids) -> AsyncIterator[DocumentSource]`
  - `_get_api_base_and_key(jurisdiction) -> tuple[str, str, bool]` — delegates to `services/openstates_route.api_v3` (SYNC-157), like every other caller's.
- **`JurisdictionInfo`** — `jurisdiction_id, name, sessions: list[LegislativeSession], latest_bill_update`. Methods: `current_sessions() -> list[LegislativeSession]` (the sessions api-v3 flags `is_current`; two while a special session runs), `flags_published() -> bool`. **The "current / previous session" rule lives in api-v3 (`api/current_session.py`, OPEN-467); ddp-sync only reads the flag. Do not add a second rule or a date comparison here.**
- **`LegislativeSession`** — `identifier, name, classification, start_date, end_date, is_current, is_previous` (the last two are api-v3's flags; `None` = not sent)
- **`PDFSource`** — `process_url(url, max_pages) -> DocumentSource | None`
- **`ChunkingService`** — `chunk_text(content, metadata_dict) -> list[Chunk]`. `Chunk`: `content, index, metadata`
  **Chunking is linear and off the loop (SYNC-263).** `_chunk_by_tokens` reads `start_char`/`end_char` from `_char_offsets(tokens)` (one pass, equal to `len(decode(tokens[:n]))` for every n, including a prefix that cuts a multi-byte character: it counts UTF-8 lead bytes); never decode a token prefix per chunk (that was quadratic: a 9-million-character paragraph froze the loop about 65 s). `IngestionPipeline.ingest_document` calls `await chunking.chunk_text_async(...)`, which runs `chunk_text` on the chunking module's own 2-thread pool (`_CHUNKING_POOL`), not the event loop and not the default pool. **A caller on the loop uses `chunk_text_async`; do not call `chunk_text` directly from an `async def` and do not add another pool for chunking.**

## Embeddings service (`services/embeddings.py`)

- **`EmbeddingService`** — OpenAI `text-embedding-3-large` (3072-dim). Methods:
  - `embed_documents(texts) -> list[list[float]]`
  - `embed_query(text) -> list[float]`
  - `EmbeddingService.get_dimension() -> int` — returns 3072; use this, don't hardcode
- **`EmbeddingResult`** — `embedding, tokens_used, model`

## Legislative calendar (`services/legislative_calendar.py`)

- **`StateLegislativeCalendar`** — `is_in_session(state_code) -> bool` (raises `ValueError` for unknown states); `warm_cache(jurisdiction_data: dict[str, JurisdictionInfo])` — pre-loads live OpenStates session data into the calendar before batch processing.

## OpenStates People client (`services/openstates_people.py`)

- **`OpenStatesPeopleClient(settings, rate_limiter=None, ...)`** — person lookups for bio sync. Methods: `fetch_by_id(openstates_id) -> OpenStatesPerson | None`, `iter_jurisdiction(jurisdiction) -> AsyncIterator[OpenStatesPerson]`. Takes the host's settings since SYNC-157: every call goes to this host's own api-v3 (`openstates_route.api_v3`), never the public API.
- **`OpenStatesPerson`** — bio data shape
- **`OpenStatesError`** / **`OpenStatesRateLimitError`** — exception hierarchy

## Broker after-scrape signals (`pipelines/openstates_scrape.py`, SYNC-128, BROKER-537)

- **`_maybe_signal_broker_bill_events(jurisdiction, config)`** — called once per run by `run_state_pipeline` when at least one session succeeded, before the archive (SYNC-152; it used to run inside `_run_scrape`, once per session). Gated by `openstates_scrape.broker_bill_event_signal` (`enabled`, `jurisdictions`; default off), maps `usa` to `us` with `openstates_archive._archive_jurisdiction_code`, debounces 15 minutes per jurisdiction (`ddp:broker_bill_event_signal:<code>`, SET NX EX, fails open). Never raises, never retries.
- **`broker_client.request_bill_event_check(jurisdiction)`** — `POST {DDP_BROKER_API_BASE}/api/openstates-bill-events/check/` `{"jurisdiction": ...}` with the service token (BROKER-300; 202 queued). Raises `BrokerClientError` on an unset base/token, unreachable broker, or any 4xx/5xx (400 unknown jurisdiction, 401 token, 503 queue down).
- **`_send_broker_signal(name, code, send)`** — how every after-scrape signal to the broker is sent: skipped with a `<name>_not_configured` WARNING when the broker base or token is unset, debounced 15 minutes per jurisdiction (`ddp:<name>:<code>`, SET NX EX, fails open), then `send(code)` and `<name>_sent`. **A new after-scrape signal uses this; do not copy the debounce or the settings check.**
- **`_maybe_signal_broker_scorecard_refresh(jurisdiction, config)`** (BROKER-537) — called by `run_state_pipeline` right after the bill-event signal, before the archive (a cloud scrape's RDS load is part of the scrape step, so the bills and votes are readable then; the archive adds texts, which scorecards do not use). Gated only by `openstates_scrape.broker_scorecard_signal.enabled` (default off): **no per-state list**, every scraped state is sent and the broker decides which it tracks (200 `queued: false` for the others). Its own switch and debounce key, independent of the bill-event signal (that one drives the alert engine). Maps `usa` to `us`. Never raises, never retries: the broker's next run reads everything changed since its last clean run, so a lost signal costs time only.
- **`_maybe_signal_broker_scorecard_refresh_after_people(config, states=None)`** (BROKER-541) — called by `run_people_refresh_job` only when `run-people-refresh.sh` exited 0 (it exits 1 if any state failed, without naming which). **OPEN-882: on the Fargate path `states` is the list the task reported `done`, and only those are signalled** (see the next entry). Sends the same broker scorecard signal once for each state in the manifest's `enrollment.people_refresh` (the field the script imports; feature `people_refresh` in `jurisdiction_enrollment._FEATURES`, spelled "us"), so a roster change reaches scorecards without waiting for the state's next scrape. Same switch as above (`broker_scorecard_signal.enabled`, default off) and `_send_broker_signal`, under its **own** debounce name `broker_scorecard_signal_people` (a scrape signal minutes earlier may have read the roster before the import). One state's failure does not stop the others; never raises, never changes the job's result.
- **`broker_client.request_scorecard_refresh(jurisdiction)`** — `POST {DDP_BROKER_API_BASE}/api/scorecards/refresh-after-scrape/` `{"jurisdiction": ...}` with the service token (BROKER-537; 202 queued, 200 not tracked). Raises `BrokerClientError` like the call above (both go through `_post_jurisdiction_signal`).

## After-load unmatched-voter alert (`pipelines/unmatched_voter_alert.py`, OPEN-855)

- **`maybe_alert_unmatched_voters(jurisdiction, config)`** — called by `run_state_pipeline` once per run, after the two
  broker signals and before the archive, when at least one session succeeded (the RDS load is part of the scrape step).
  Runs ddp-open-states' **`unmatched-voters.py <code>`** (`read_unmatched`: the image's openstates venv Python
  `/opt/venv-openstates/bin/python`, `cwd` = `OPENSTATES_ROOT`, `DATABASE_URL` from `resolve_rds_database_url()`), which
  counts with Stage 3's Gate 1 rule (`qa_primitives.unresolved_voter_names`: a person-vote with `voter_id` NULL) and
  prints per-session totals and every unmatched name with its count, read-only. Alerts once through `post_alert`
  (source `openstates_scrape.unmatched_voters`) when a (session, name) is new since the last run or a session's
  unmatched share rose; the text lists up to 10 names summed over sessions, the new ones first (a small new name is never hidden). Names the manifest accepts
  (`quality.accepted_unmatched_voters` in jurisdictions.yaml, marked `accepted` by the script) never alert and are left
  out of the share. Memory: `ddp:unmatched_voters:<code>` in Redis (no expiry), written only when no alert was needed or
  it was delivered; none (first run, Redis down) means every name is new. Switch `openstates_scrape.unmatched_voter_alert.enabled`
  (code default off, `true` in `sync_schedule.yaml`); every scraped state, no per-state list. Never raises.
  **Do not add a second unmatched-voter query here** (the count is ddp-open-states'), **nor a list of accepted names in
  this repo** (the manifest holds it).
- **On Fargate (OPEN-881), `unmatched_voter_alert.on_fargate`** (code default **false**, `false` in `sync_schedule.yaml`; the local
  path above is the one-release rollback, removed with the other local paths): `read_unmatched_on_fargate(code, config, run_id)`
  launches ddp-open-states' **`cloud_unmatched_voters.py <code> <run_id>`** through `_launch_archive_fargate_task(runner=, command=)`
  on `task_definition_db` (`ddp-scrapers-db`; **no new run_task copy, no new connection-string builder**: with `rds_from_task_secret`
  the task builds its own login and none is passed), waits with `_wait_for_task_stop` (hard stop at `FARGATE_TIMEOUT_S`, 15 min),
  and reads `working-tier/<code>/<run_id>/unmatched-voters.json` from the memory bucket (`_read_result`: refuses an absent,
  unreadable or other-state result). `_compare_and_alert` (the one copy of compare, alert, remember) then runs on it, the same
  as for a local result. Any failure (launch, exit code, no result) is a `unmatched_voter_check_failed` warning with any
  connection string cut out (`redact_dsn`): no alert, no memory change, **never a change to the run's outcome**.
  **In-flight record:** the task is written to the same `ddp:inflight_fargate_jobs` hash as the scrape, load and archive
  (`record_unmatched_voters_started`, `kind: "unmatched_voters"`, no connection string; **do not add a second store or startup
  routine**). It is kept until `_compare_and_alert` has run, then cleared (also cleared on any error; a cancel, ddp-sync
  stopping, keeps it). **Startup:** `reconcile_inflight_fargate_jobs` sends it to `resume_inflight_unmatched_voters_job`: waits for
  the same task (nothing relaunched), reads the result, compares, alerts, remembers, clears. A task ECS no longer knows is read
  straight from S3 (absent: dropped quietly); a failed task or a record missing its fields is dropped. The gap: a restart between
  `run_task` and the record write loses that one check (the next load's check compares with the same memory). Guard:
  `tests/test_open_881_unmatched_voters_task.py`.

## Voatz → Brevo opt-outs (`pipelines/voatz_brevo.py`, SYNC-122)

- **`fetch_ddp_suppressed_emails()`** — DDP's suppression list from ddp-broker-py (`GET /api/email/suppressions/`, BROKER-305), lower-cased; `None` when unreadable (callers then add nobody).
- **`brevo_contact_opted_out(api_key, email, list_id)`** — `GET /v3/contacts/{email}`: True if `emailBlacklisted` or the list is in `listUnsubscribed`, False for an unknown address, `None` when Brevo cannot answer (skip for this run).
- `sync_org(..., suppressed_emails)` checks both before adding; `full_sync_org(..., suppressed_emails)` re-imports only current, non-blocklisted list members not on the suppression list.

## WAF cookie publish (`pipelines/mi_cookie_publish.py`, OPEN-188, SYNC-225)

**`run_cookie_publish_job(jurisdiction, config=None, prefix=None)`** is the one way a minted WAF cookie file reaches the scraper-memory bucket: ScrapeBot mints
(`scrapebot_client.dispatch_mint_cookies`), `write_cookie_cache` writes the core `CookieProvider` shape (every cookie as `{value, expires}` plus
`_meta.user_agent` and `minted_at`), one boto3 upload to `<prefix>/<jurisdiction>/_cache/<jurisdiction>_waf_cookies.json` (`_publish_key`, `cache_filename`). It never
raises; a failed or incomplete mint uploads nothing. `run_mi_cookie_publish_job` is the scheduled Michigan wrapper (monthly, unchanged). ddp-sync keeps **no list of
jurisdictions** for this: ScrapeBot's registry (ddp-agents) decides what can be minted. A person's one-off (Kansas's first publish) is
`POST /trigger/cookie-publish/{jurisdiction}?prefix=dev-probe-<...>` (202; the prefix is required and must start with `dev-probe-`, so a one-off never writes under the host's own prefix or `prod`; the result is in the log). **A new jurisdiction's cookie publish
is a ScrapeBot registry entry, not a copy of this module; do not add a per-state publish job.**

**Age alert, SYNC-261 (no second alert path).** `pipelines/cookie_age_alert.py` (`run_cookie_age_alert`) is the one place a published cookie's age is checked: a daily (09:00 UTC),
read-only job that, for every manifest state with `waf.profile: cookie_provider` and `waf.fargate_safe: false` (manifest feature `cookie_published`, `jurisdiction_enrollment.py`;
ddp-sync names no state), does one GET of `_publish_key(prefix, state)` and sends ONE `post_alert` per stale or missing state per day when the cookie (`_meta.minted_at`, else
LastModified) is older than `openstates_scrape.cookie_age_alert.max_age_days` (35). It never mints or publishes, never logs a cookie value, and records `flow_status cookie_age_alert`.
Own flag `COOKIE_AGE_ALERT_ENABLED` (default off) ANDed with the yaml `enabled`; **set it only on the Mac** (the host that runs the publish job); EC2 leaves it unset so nothing
alerts twice. It says the cookie is old; it does not make a cloud run work. Do not add a per-state or per-job age check.

**Monthly catch-up at start-up, SYNC-262 (`pipelines/monthly_catch_up.py`).** The scheduler's job store is in memory, so a restart across the publish's monthly fire (day-of-month cron) forgot that fire. When the publish is registered on `day_of_month`, `_schedule_monthly_catch_up` adds ONE `DateTrigger` job `mi_cookie_publish_catch_up` 60 s after start (`startup_catch_up_delay_s`, optional yaml): judged as of the process start time (so a start just before a fire leaves that fire to the cron): if the published cookie's age (the SYNC-261 `read_cookie_age`, minted_at else LastModified) puts its last run before `most_recent_fire` and that fire is at most 7 days ago (`CATCH_UP_WINDOW_DAYS`), it runs the publish once and logs one INFO line `monthly catch-up: mi_cookie_publish`; a missing/unreadable file is "no record": logged, no run (behaves as before). The fire and the catch-up share one `asyncio.Lock`, and the age is read after taking it, so they never mint together. **The Wikipedia monthly job keeps no last-run record, so it is NOT caught up** (adding one needs a store: a separate ticket). Do not add a database or a second last-run store; reuse `read_cookie_age`.

## People checkout pull (`pipelines/openstates_scrape.py`)

- **The weekly people refresh on Fargate (OPEN-882), `openstates_scrape.people_refresh.on_fargate`** (code default **false**, `false` in `sync_schedule.yaml`; the local `run-people-refresh.sh` path in `run_people_refresh_job` is the one-release rollback, removed with the other local paths): `pipelines/people_refresh_task.py` `run_on_fargate(config)` launches ddp-open-states' **`cloud_people_refresh.py <run_id> <state,state,...>`** (the states are the manifest's `enrollment.people_refresh`, as the script read them) through `_launch_archive_fargate_task(runner=, command=)` on `task_definition_db` (no new `run_task` copy, no new connection-string builder: `rds_from_task_secret` and the task builds its own login), waits with `_wait_for_task_stop` (hard stop 3,600 s, the local script's limit), and reads the **per-state** JSON `working-tier/people-refresh/<run_id>/people-refresh.json` (`read_result`: refuses an absent, unreadable or other-run result; a state it does not list is failed). Exit 0 and 1 both leave a result; any other exit leaves none and fails every state. `finish` then writes the `openstates_people_refresh` status record (`states_ok`, `states_failed`), sends **one** alert naming the failed states, and calls the signal above for the states that worked, even when others failed. The task downloads the public `people` repo when it starts, so a people change needs no image rebuild (ddp-open-states RUNBOOK). `people_pull` (the daily git pull of the bind-mounted checkout) is unchanged and stays. **In-flight record:** same hash as the others (`record_people_refresh_started`, `kind: "people_refresh"`, the requested `states`, no connection string; do not add a second store), kept until `finish` has run, cleared on any error, kept on a cancel. **Startup:** `reconcile_inflight_fargate_jobs` sends it to `resume_inflight_people_refresh_job`: waits for the same task (nothing relaunched), reads the result, does what a normal run does, clears. A task ECS forgot is read straight from S3 (absent: an alerted failure). The gap: a restart between `run_task` and the record write loses this week's result handling (the data was still imported; next Sunday covers it). Guard: `tests/test_open_882_people_refresh_task.py`.
- **`run_people_pull_job(config)`** — SYNC-102. Daily `git -C <OPENSTATES_ROOT>/people pull --ff-only` (03:00 UTC, `openstates_scrape.people_pull` in `sync_schedule.yaml`); no DB import (that is `run_people_refresh_job`, weekly). Registered only when `OPENSTATES_PEOPLE_PULL_ENABLED=true` on the host (default off). It has its own registration step (`_register_people_pull_job`), independent of `OPENSTATES_SCRAPE_ENABLED` (SYNC-108, PR 217): before that it never registered on a host with scrapes off, which is the Mac's case. Writes flow status `openstates_people_pull` (shown by `/health`) with before/after head sha + commit date, branch, git's summary line; every failure path writes `failed` and alerts via `_alert_scrape_failure`. **A checkout on a detached HEAD (pinned to a commit on purpose, SYNC-234) is skipped, not failed:** no `git pull` is run, the status is `skipped` with a `reason` (sha and how to resume), the result is `success: true, skipped: true`, and nothing is alerted. Manual: `POST /trigger/openstates-scrape/people-pull`.

## Which image a Fargate run used (`cloud_scrape_trigger.log_task_launched`, OPEN-1478)
Right after `run_task` answers, the scrape launcher (`_launch_fargate_task`), the archive/load/people-refresh launcher (`_launch_archive_fargate_task`) and the backfill launcher (`_launch_backfill_fargate_task`) each log one line (`cloud_scrape: Fargate task started`, `openstates_archive: Fargate task started`, `openstates_backfill: Fargate task started`) with `run_id`, `task_arn` and `task_definition_arn` (the response's `taskDefinitionArn`, family:revision; `unknown` if the response lacks it). The setting holds a family name, so ECS picks the latest ACTIVE revision at launch and this line is the only record of which. **Finding the image of a run:** ddp-sync's job log has that line for the run id; the container's own CloudWatch stream (`/aws/ecs/ddp-scrapers`, `scraper/scraper/<task id>`) has `scraper image: scrapers=<sha> core=<sha>` (ddp-open-states `log_scraper_image`). Nothing is stored (no Redis field, the in-flight record is unchanged and is cleared at the end of a run anyway); the helper never raises and changes no return value. **Do not write a fourth copy of this line or store the ARN in Redis.** Guard: `tests/test_open_1478_task_definition_log.py`.

## Cloud scrape slots (`cloud_scrape_trigger.run_in_cloud_scrape_slot`, SYNC-187)

Every cloud scrape's blocking launch-wait-load (`run_cloud_scrape`, from `_run_scrape_impl`) and every scrape resumed after
a restart (`reconcile_inflight_fargate_jobs`) runs on the module's own thread pool, `CLOUD_SCRAPE_SLOTS` (32, the one place
the size is set), never on Python's default pool (8 threads on EC2's 4 CPUs, shared with alerts and every other
`asyncio.to_thread`). A run that finds every slot taken waits in the pool's first-in-first-out queue and logs
`cloud_scrape_waiting_for_slot` (WARNING: `jurisdiction`, `queue_position`, `slots`, `running`), then
`cloud_scrape_slot_acquired` (`waited_seconds`). A run is counted until its thread is done (a cancelled caller does not free
a slot its scrape still holds), each by its own key (one state can be in the pool twice). Context variables (`FULL_COLLECTION`) are carried as `to_thread` does.
**A new long cloud wait for a scrape goes through this, not `asyncio.to_thread`; do not add a second scrape pool or
semaphore.** The archive's Fargate wait (`openstates_archive`) still uses the default pool.

## Cloud scrape wait: stall check, no hard limit (`pipelines/cloud_scrape_trigger.py`, OPEN-477, OPEN-476)

**OPEN-477:** the scrape wait (`_wait_for_task_stop(..., logs_client=...)`, switched on by `_finish_after_launch`, so a
fresh run and a resumed one alike) stops a task only when its CloudWatch log stream (`/aws/ecs/ddp-scrapers`,
`scraper/scraper/<task id>`, named by `openstates_backfill.task_log_stream`, the same stream `_fetch_task_output` reads)
has had no new line for `cloud_path.fargate.stall_seconds` (default `_DEFAULT_STALL_S`, 45 min; the longest healthy
gap in two full Massachusetts walks was 431 s). The quiet clock starts when the wait starts. The stop sends the usual
failure alert once (`stalled: no new log line for ...`). A failed log read never counts as quiet: it is logged, and
after `stall_seconds` without a good read one `openstates_scrape.stall_check` alert says the run cannot be watched.
**There is no hard stop for a scrape any more:** the value below is now when a run that is still logging gets one
`openstates_scrape.long_run` alert ("still running, not stopped"); a human stops it if it will never finish. The
archive and backfill jobs call `_wait_for_task_stop` without a logs client and keep their hard stop. **Do not** add a
second watchdog: extend this one. Access: `logs:GetLogEvents` on that group, already used by `_fetch_task_output`.

**SYNC-167: a stop releases the task's S3 run lock.** `ecs stop-task` kills the container before its `finally`, so the
lock it took (ddp-open-states `cloud_collector.py` `SourceLock`, `<memory_prefix>/<state>/_lock`, 24 h TTL, the same as a
nightly's cadence) used to refuse the state's next run. Whenever `_wait_for_task_stop(..., run_lock=(source, run_id,
suffix))` stops a task (stall or max wait), `_release_stopped_run_lock` writes that lock already expired, in
`SourceLock.release`'s own format and conditional on the ETag it read, **only when the lock's holder is that run_id**;
never raises. The scrape passes `_lock`, the Fargate archive `_archive_lock` (`cloud_archiver.py`), the Fargate load
`_import_lock` under `loader_lock_key(state, session_arg)` (OPEN-633: the loader keys it on ddp-open-states'
`derive_scrape_key`, e.g. `fl_2026`, not the bare state); the backfill and script jobs hold no S3 lock and pass none. **Do not add a second lock scheme or a second release path:** the lock format
lives in ddp-open-states; a stop path that holds one passes `run_lock`.
**SYNC-189: a restart during a local load.** A local load (`cloud_loader.py` as a child of ddp-sync, no
`load_on_fargate`) dies with the ddp-sync container, before its `finally`, so its `_import_lock` stayed behind and the
resumed run's own load was refused for 24 h (Oklahoma 2026, 2026-11-23). `resume_inflight_fargate_job` passes
`resumed=True` through `_finish_after_launch` to `_run_load`, which, on the local path only, releases the lock first with
the same `_release_run_lock` (holder must be this run_id; conditional on the ETag). A Fargate load task, the collection
task (`_lock`) and a Fargate archive (`_archive_lock`) outlive a restart and keep their locks; a fresh run never touches
the lock.

**SYNC-207: a resumed scrape or load holds its state's pipeline lock.** Startup's `clear_state_locks` clears every
`ddp:pipeline_lock:*`, so a resumed Florida run was unprotected from its own weekly slot (a second collection could start
beside it; found 2026-11-29). `reconcile_inflight_fargate_jobs` now starts each scrape/load record through
`_resume_scrape_holding_state_lock`, which takes the state's lock again (`redis_store.acquire_state_lock(..., owner=
f"resumed:{run_id}")`, so `ddp-sync status` shows whose it is; TTL from `pipeline_lock_ttl_s`) before the cloud-scrape slot
wait and releases it when the resumed run ends or fails. A scheduled run then raises `PipelineBusy` and a manual trigger
answers 409. A lock another run already holds is neither taken nor released (logged); Redis down: fail open, the resume
still runs. States with no orphaned job have their locks cleared as before. Same shape as the archive resume (SYNC-192);
**do not add a second lock path**. Not covered: a Redis that connects late (SYNC-160's `reconnect_until_available`) after the
resume started without a lock. Guard: `tests/test_sync_207_resumed_scrape_state_lock.py`.

**SYNC-208: a restart in a multi-session run keeps the sessions still to run.** `run_state_pipeline` runs a state's sessions
one after another, each its own Fargate collection and load. Each session's in-flight record
(`inflight_fargate_jobs.record_started`) now also holds `remaining_sessions` (the sessions after it, in the order the run was
started, spelled as `timing.<state>.sessions` spells them) and `full` (a full re-import), written **only when there are
some** (a one-session run's record, and a record from older code, are unchanged). The pipeline passes them through the
`cloud_scrape_trigger.REMAINING_SESSIONS` context variable (carried into the pool like `FULL_COLLECTION`). At start-up
`reconcile_inflight_fargate_jobs` runs `_resume_and_continue`: the usual `resume_inflight_fargate_job`, then, only if that
session loaded and the record has remaining sessions, **`run_state_pipeline(state, ..., sessions=remaining, full=...)`**, the
one pipeline (each remaining session collected and loaded in order, then the broker signals, the unmatched-voter check and ONE
archive; it chains: each new session's record holds the ones after it). A failed resumed session starts nothing and sends one
alert naming what was not run; a continuation that cannot start (e.g. `PipelineBusy`) alerts too. `ddp-sync status` prints
`then, in order: ...` under the job. **Do not** build a second session loop. Known gaps: the status record
`openstates_scrape_<state>` of a continuation lists only the continuation's sessions; a restart in the seconds between a resumed
session's record clearing and the next session's record being written still drops the rest; a continuation of a `full` run
does not renew the state's lock. **Lock (with SYNC-207):** `_resume_and_continue` calls `_resume_scrape_holding_state_lock`, so the resumed session is locked and the lock is released before the continuation; `run_state_pipeline` then takes its own for the remaining sessions (holding it through would refuse the continuation with `PipelineBusy`). The only gap is the Redis release/acquire round trips (milliseconds, no `await` in between); a trigger landing in it makes the continuation alert, not vanish. Guard: `tests/test_sync_208_remaining_sessions.py`.

**SYNC-210: a resumed scrape runs the pipeline's tail whether or not its record lists sessions.** `_resume_and_continue` used to return right after the resume when `remaining_sessions` was absent (a one-session run, the LAST session of a longer one, a record from older code), so the loaded data was never archived and LegBot never followed (prod note bde29e7, 2026-11-29: ms, mo, mt, hi, ok, md). It now always calls `run_state_pipeline(..., sessions=<remaining or []>, prior_results=[resumed result])`: `prior_results` are the already-loaded sessions' results (they count in the history and status record), and an empty `sessions` WITH `prior_results` runs no collection, only the tail (broker signals, unmatched-voter check, ONE archive, which hands off to LegBot / search refresh / embedding) under the state's own lock. A fresh run's empty `sessions` is unchanged (one run with no session argument). A failed resumed session starts nothing more (with sessions left, one alert names them; with none left the session's own failure alert stands). **Do not** write a second "tail" for resumed runs. Guard: `tests/test_sync_210_resumed_scrape_runs_the_tail.py`.

When a scrape that is still logging gets its "still running" alert (before OPEN-477: when it was stopped). One shared value,
`openstates_scrape.cloud_path.fargate.max_wait_seconds` (12 h), plus a state's own ceiling, the manifest's
`scrape.fargate_max_wait_s` (ma: 86400; SYNC-157 moved it from the yaml map `max_wait_seconds_by_jurisdiction`), read by
`cloud_scrape_trigger.state_max_wait_s` and applied by `_fargate_config(config, jurisdiction)` in `run_cloud_scrape()`. The
resolved value is the one persisted in the in-flight record, so a resumed job replays it. **Do not** use the scrape
timeout for this: that is the Mac-path ceiling (`scrape_timeout_s`) and the cloud path never used it. The archive block has
its own separate `max_wait_seconds`, still a hard stop. The SYNC-153 pipeline lock's TTL (`pipeline_lock_ttl_s`) is
still sized from these numbers (53.5 h or more), so ddp-sync never starts a second run of a state while one is going.

## Cloud load core = the scrapers image's core (`infrastructure/Dockerfile`, SYNC-180)

`cloud_scrape_trigger.py` runs `cloud_loader.py` (ddp-open-states) inside this container, and its import (`os-update`)
uses the copy of openstates-core built into **this** image, not the Fargate image's. So the build fetches core at
`DDP_CORE_SHA`, the live scrapers image's core commit (its `/opt/openstates-core/DDP_CORE_COMMIT`), with no default, and
writes the same record. On EC2: `DDP_CORE_SHA=<full sha> docker-compose -f infrastructure/docker-compose.prod.yml build
ddp-sync`, at every scrapers image release that changes core. ddp-open-states' `check-core-pin-drift.py
--sync-container <name>` compares it with the image's (do not add a second comparison here). Found 2026-11-18: the live
copy was v62's `44c3b8dc` while v65 ran, so newer state rules did not apply on load. Lasting fix: OPEN-633 (the load
moves into the Fargate task). Guard: `tests/test_sync_180_core_at_image_commit.py`.

**Scrapers too (SYNC-188).** The build fetches openstates-scrapers at `DDP_SCRAPERS_SHA` (no default, a full commit; a
branch name is refused), never "main at build time", and writes it to `/opt/openstates-scrapers/DDP_SCRAPERS_COMMIT`
(`check-core-pin-drift.py --sync-container` reports it). Pass the **same scrapers commit as the live scrapers image**: on
EC2, `DDP_CORE_SHA=<full sha> DDP_SCRAPERS_SHA=<full sha> docker-compose -f infrastructure/docker-compose.prod.yml build
ddp-sync`. ddp-open-states' RUNBOOK ("Scrapers image release") says how to find that commit. The builder stage then runs
ddp-open-states' `check-scraper-imports.sh` (OPEN-125; reached through the `openstates` build context, do not add a second
import check) on the installed pair, so a scrapers commit that needs a newer core than `DDP_CORE_SHA` fails the build
instead of every load (found 2026-11-23: scrapers main at `a121b5dd` needed `openstates.utils.tls`, core `58205e01`+,
while the pin was `9157b6b5`; 52 of 56 states failed to import). Guard: `tests/test_sync_188_scrapers_at_commit.py`.

## A state's own collection task family (SYNC-217; `cloud_scrape_trigger.state_task_family`)

**The one named exception to the BINDING RULE (Ramon, 2026-11-30, /ask-me on SYNC-217: "In the state list").** The manifest's `scrape.task_family` (optional; one generic value for any state) is the ECS task-definition family (or `family:revision`) that state's **collection** task runs on. `_fargate_config(config, jurisdiction)` reads it through `state_task_family(jurisdiction, root)` and puts it in the per-launch copy of `fargate_cfg` as `task_definition` (the in-flight record stores that copy, so a resume replays it); no value (the default for every state) leaves the shared `cloud_path.fargate.task_definition` exactly as it was. ddp-sync names no state and no family. Why it exists: California runs only on a California-only image (MariaDB inside the task, OPEN-1131/OPEN-1017), which needs its own family; the manifest names it and the image build registers it.
* **A bad value is a config error before any AWS call** (`failure_reason: config_error`, one alert): anything that is not a plain family name (`[A-Za-z0-9_-]{1,255}`, optionally `:revision`), and the database definition (`task_definition_db`): a collection task never runs on the family that may carry the login (OPEN-639). A family ECS does not know fails at `run_task` and nothing starts; there is no fallback to the shared definition.
* **Release order (the key is dormant until all three are in):** (1) ddp-sync with this change deployed (a restart, its own go); (2) the ddp-open-states manifest validator and image build accept `scrape.task_family` (OPEN-1131 side) and the California family is registered; (3) only then the manifest entry for the state names it. A family naming the database definition under any spelling (`family`, `family:revision`, an ARN) is refused.
* **Not changed:** the load and the archive (`task_definition_db`), `openstates_backfill`, `vote_person_backfill` and the people refresh (they call `_fargate_config` with no state; none of them needs MariaDB or a state's family). **Do not** add a second per-state manifest key or a yaml map for this; `manifest_value(..., optional=True)` is how an optional key is read without a "missing field" log. Guard: `tests/test_sync217_task_family.py` and `tests/test_sync_157_no_state_lists.py` (no state-keyed map).

## The cloud load as a Fargate task (`cloud_scrape_trigger._run_load_on_fargate`, OPEN-633)

A state whose manifest says `scrape.load_on_fargate: true` (read by `state_loads_on_fargate`, folded into the per-state
`fargate_cfg` copy by `_fargate_config(config, jurisdiction)`, so the in-flight record and a resume replay the launch's
choice) has its load run as a task of the scrapers image: `RUNNER_SCRIPT=cloud_loader.py`, command `[state, run_id,
session args...]`, launched through **`openstates_archive._launch_archive_fargate_task(..., runner=, command=)`**, the
one launcher for every non-collection task of that image (do not add another `run_task` copy). The task's ARN is added
to the in-flight record (`inflight_fargate_jobs.record_load_started`), and a resume with it waits for that task instead
of loading again. **SYNC-238, the silence rule:** the load is waited on in the scrape's stall mode (`_wait_for_task_stop(..., logs_client=)`, the same reader and the
same `stall_seconds`, 45 min): it is stopped only once its task log has had no new line for that long, and a stop releases the loader's
`_import_lock` (SYNC-167). A load that keeps logging is never stopped for taking long: `load_timeout_seconds` (or the state's `scrape.load_timeout_s`)
is only the age at which one "still running" alert goes out, so a state needs no long override (Minnesota's 604800 s one can go once its load runs
on Fargate; a local load is still killed at the limit). **Precondition:** the importer (`cloud_loader.py`'s `os-update --import`, ddp-open-states)
logs at the start and end of each record type and is otherwise silent while it writes, so it must emit a periodic line while it works, or any load
silent for 45 min is stopped. Do not read a database or ECS signal as "activity" here, and do not add a second wait loop. `false` or a missing field keeps the local load, unchanged.

**D2, the RDS login:** `cloud_path.fargate.rds_from_task_secret` (both the scrape and archive blocks, false until the
task definition carries the RDS secret) stops passing `DATABASE_URL` to the load and archive tasks; ddp-open-states'
`apply_rds_task_secret` builds it inside the task. Every launch-failure and load-failure message goes through
`openstates_archive.redact_dsn`, so no connection string reaches a log or an alert.

**OPEN-639, two task definitions:** the load and archive tasks launch from `cloud_path.fargate.task_definition_db`
(`ddp-scrapers-db`, set in both blocks), the only definition that may carry the RDS login; collection keeps
`task_definition` (`ddp-scrapers`). `_launch_archive_fargate_task` refuses a launch when `task_definition_db` is not
set rather than falling back. The backfill launchers (`openstates_backfill`, `vote_person_backfill`) still run on
`ddp-scrapers` with a passed `DATABASE_URL`, unchanged.

**Filing figures of a Fargate load (SYNC-213, `cloud_scrape_trigger._read_fargate_filing_figures`).** The `.imported`
marker `read_filing_counts` reads (OPEN-139) is written by `run-scrape.sh` / `import-summary.sh`, so a Fargate load never
leaves one. After a SUCCESSFUL Fargate load, `_finish_after_launch` reads the figures from the tasks' own CloudWatch logs
through `openstates_backfill._fetch_task_output` (the one best-effort log reader; no second one): the counts from the
LOAD task's `bill: N new N updated N noop` line (`parse_load_counts`: the same anchored line `import-summary.sh` reads;
`cloud_loader.py`'s own completion record carries no counts, on purpose) and the mode (`full` / `incremental`) from the
COLLECTION task's `status: ok` completion record (`parse_collection_mode`). They go on the run's result as
`filing_figures` (the shape `read_filing_counts` returns; `mode` is None when the collection's record could not be read),
or `filing_figures_unreadable` (a reason) when they could not be told, next to `load_on_fargate: true`.
`_check_sustained_blocking` records them in the history record like the marker's, and for a `load_on_fargate` result
**never falls back to the marker**: a state that moved to the Fargate load can still have an older EC2-path run's marker
on the host, which is not a measurement of this run. Its "no usable filing figures" warning now fires for a Fargate load
only when the load succeeded and its log gave no `bill:` line (or could not be read), and says why. A replayed load
(`bill: 0 new 0 updated 335 noop`) records 0 new, a measurement; a missing line is "not measured", never a zero. The log
line shapes were taken from `import-summary.sh` and the prod agent's Wyoming canary note (4db5fec); they have not been read
from a live CloudWatch stream by this code. Do not add a second reader of the task logs or a marker written from here.

## A running archive survives a ddp-sync restart (`openstates_archive`, `inflight_fargate_jobs`, SYNC-192)

The Fargate archive's task is in the **same** Redis in-flight hash as the scrape and load (`ddp:inflight_fargate_jobs`; **do
not add a second store or a second startup routine**). `_run_archive_fargate` writes it right after `run_task`
(`inflight_fargate_jobs.record_archive_started`): `kind: "archive"` (scrape records have no `kind`), `jurisdiction` (the archive
code, `us` not `usa`), `task_arn`, the `fargate_cfg` of the launch, `archive_started_at` (the LegBot hook's floor), `attempt`
(which retry, from the `_archive_attempt` context variable `_archive_with_retry` sets) and `hooks_done`. No connection string
is in it. A failed task clears it at once (the retry and per-attempt alert are the caller's, unchanged). A success **keeps**
it: `_run_archive_followups` (the one copy of LegBot dispatch, bill search refresh, embedding; a normal and a resumed run both
call it) notes each finished follow-up (`record_hook_done`) and clears the record when all three have finished. A cancel
(ddp-sync stopping) clears nothing, in the wait or in a follow-up: that is the record's purpose. A local archive
(`use_fargate` false) has no record, as before. The broker signals are **not** archive follow-ups: they run before the archive
(`run_state_pipeline`), so there is nothing of them to repeat.

**Startup:** `reconcile_inflight_fargate_jobs` sends a `kind: "archive"` record to `resume_inflight_archive_job` (no scrape slot;
the archive wait uses the default pool). It (1) takes the state's pipeline lock again (startup's `clear_state_locks` had cleared
it), so a scheduled or manual run of the state is refused (`PipelineBusy` / "busy") until the archive and its follow-ups end; the
window between the clear and this resume's first step is milliseconds, and a lock already held by another run is neither
taken nor released (logged; the second archive would meet the task's own `_archive_lock`, exit 90, and be retried); (2) waits for
the recorded task, launching nothing; (3) on success runs the follow-ups the record does not list as done, from the recorded
`archive_started_at`, then clears; on failure alerts as a normal failed attempt, clears, and continues the retry sequence from
the next attempt (`_archive_with_retry(first_attempt=)`, the same 30 min / 2 h delays and final alert). A resumed wait starts a
fresh `max_wait_seconds`. **The exit is in the record (SYNC-239, found 2026-12-05 and 2026-12-12: the task had finished, ddp-sync was rebuilt during the follow-ups, ECS had forgotten the task, and the follow-ups were lost).** When the task stops with exit 0, `inflight_fargate_jobs.record_archive_task_exited` writes `task_exit_code: 0` into the same record, in `_run_archive_fargate` before it returns, so before the first follow-up; a resumed wait that ends in exit 0 writes it too. **Do not add a second marker or store.** On resume a record with `task_exit_code == 0` skips the ECS question and the wait, runs the follow-ups not in `hooks_done`, clears the record and logs `resumed_archive_task_done` (`exit_recorded_before_restart=True`). A record with no `task_exit_code` (written by a ddp-sync older than SYNC-239, or the write failed) is treated as "result unknown" and resumes as before. **A stale record with no recorded result** (ECS answers it has no such task, which it does about an hour after a task stops):
alert, clear, nothing relaunched, nothing run; the state's next archive covers it. Since SYNC-239 the alert says "OpenStates archive outcome unknown" (`_alert_archive_failure(..., outcome_unknown=True)`), not "failed": ddp-sync does not know the archive failed, only that it cannot tell. The log line is still `resumed_archive_task_unknown`. An error before the task is known to have stopped (ECS throttling, a config read) alerts and **keeps** the record
for the next restart (clearing it would hide a task that may still run); only a record missing its fields is dropped. The lock
is released on every path. `hooks_done` is restart de-duplication, not strict exactly-once: a crash between a follow-up
finishing and its note repeats that one follow-up.

**Leaked test records (SYNC-197).** On 2026-11-24 test runs on the Mac, before SYNC-192's conftest guard existed, wrote eleven fake archive records (`mi-archive-<12 hex>`, task ids `arn:task/archive` and `arn:aws:ecs:us-east-1:1:task/ddp-scrapers/abc`) into the live Hash, and every restart then tried to resume them ("resuming an archive orphaned by a previous restart", `resumed_archive_state_lock_held_by_another_run`; `ddp-sync status` showed false in-flight archives). **To list and remove them:** `.venv/bin/python scripts/purge_leaked_inflight_records.py` (a dry run that prints EVERY record with a LEAKED or KEPT verdict and deletes nothing), then `--apply` after reading it. `inflight_fargate_jobs.is_leaked_test_archive_record` judges a record leaked only if it is `kind: "archive"`, has the archive run-id shape and its task id is exactly one of the test suites' made-up ids (a real task id has a 12-digit account, so none can match); a real in-flight archive, a scrape or load record or an unreadable one is KEPT, and `--apply` re-reads each leaked record right before deleting it and skips one that changed. Production data: run `--apply` only with Ramon's go. **The guard:** `tests/conftest.py` replaces `redis.Redis.from_url` for the whole session (the only code that opens the sync client is `_get_client`, which then returns no store), on top of the per-test in-memory `_client`, so a worker thread that outlives its test's fixtures cannot reach the real Redis; `tests/test_sync_197_leaked_inflight_records.py` fails if either is removed. **Not built:** "resume skips a task ECS cannot find" (the rules above already clear a task ECS no longer knows, and a wrong rule could drop a real in-flight archive).

**The gap:** a restart between `run_task` returning and the record write leaves a running task and no record: nothing resumes, that
run's follow-ups do not run, and the state's next archive meets the task's `_archive_lock` and is retried (the load's gap is the
same). A restart during a retry's 30 min / 2 h sleep also still loses the retries (the task before it is already cleared); that
is as before this change. `tests/conftest.py` keeps every test off the real Redis (`_no_real_inflight_redis`): a test of the
archive path reached the Mac's own Redis before it. Guard: `tests/test_sync_192_archive_inflight_record.py`.

## Jurisdiction source names (`services/jurisdiction_names.py`, OPEN-420)

`source_name(code)` is the one place that turns a jurisdiction code into the label put on ingested documents ("Florida
Legislature", "US Congress"), used by `bill_sync`, `legislator_sync` and the OpenStates source (each keeps a thin
`_get_source_name` that delegates). **SYNC-157 deleted its per-state table:** a state is "<manifest name> Legislature" from
the shared list (`jurisdiction_enrollment.manifest_name`), which gives exactly the knowledge base's existing strings for every
tracked state (pinned by `tests/test_jurisdiction_names.py`); the federal one stays "US Congress" (the manifest calls it
"United States (Congress)"). An unreadable manifest gives "<CODE> Legislature"; the embedding is gated on the same manifest,
so it writes nothing then.

## Holding one state's SCHEDULED run on purpose (`timing.<state>.scheduled_skip`, `openstates_scrape.scheduled_skip_reason`, SYNC-172 follow-up)
A person's hold, for when a scheduled run would do harm (Minnesota, 2026-12-21: a re-import deleted 199 Senate vote events, prod report 66c6a0b1, OPEN-1784). Put `scheduled_skip: "<reason>"` (a non-empty string, or `true`) on the state's `openstates_scrape.timing` entry: `_register_state_pipeline_jobs` registers no `openstates_scrape_<state>` job for it (and removes one it had), at start-up, in the SYNC-232 reload and in the cadence review's re-registration alike, because they are all the one registration; `scheduled_start_refusal` returns the reason first, which is how `_sync_state_jobs_with_manifest` and `scripts/scheduled_state_jobs.py` (a `held <state> ...skipped on purpose` line; name it in `--allow-held`) see it. Loud: one `scheduled_scrape_skipped_by_config` WARNING per state at every registration and at the cadence review; `GET /schedule` lists them under `scheduled_skipped`. A key on a state the manifest does not scrape logs `scheduled_skip_ignored_state_not_scraped` and does nothing. **Not** `status: paused` (that drops the state from the broker's hourly check, polls, the "new data" signal and the coverage list): the manifest, the drift check (the timing entry stays) and every manual trigger (`POST /trigger/openstates-scrape/<state>`, `run_state_pipeline`) never read it. It lives in `timing`, the one per-state map the SYNC-157 guard allows, and the code names no state, so it is not a new state list. **Do not** add a second skip list or a flag in the manifest. Way back: delete the key; a running service re-reads the file within a minute (SYNC-232), no restart. Adding it to a running service that has not yet been restarted onto this code does nothing: the old code ignores the key, so it ships with a ddp-sync restart.

## First scrape needs legislators (`openstates_scrape.people_check_refusal`, SYNC-147)

Runbook rule 1 (people before the first import) was text nobody checked: pilot #2's first scrapes loaded with 0 legislators in
production, so every vote and sponsor was stored with a name and no person. `_run_scrape_impl` (the one funnel every launch
goes through) now asks api-v3 for the state's legislator count (`local_openstates_client.count_current_people`, `/people`'s
`total_items`) and refuses, with a log line and a failed result (`refused: no_legislators_in_production`), when it is 0 **or cannot
be read**, but only for a state whose manifest status is `scraping`, `validating` or `archived`. Live, paused, probing and unknown
states (and an unreadable manifest) are never checked, so the live states cannot change. The manual trigger
(`POST /trigger/openstates-scrape/<state>`) answers **409** with the reason; `?skip_people_check=true` starts it anyway, on
purpose (`run_state_pipeline(..., skip_people_check=True)`, logged, not sticky). Do not write a second people count. It counts CURRENT legislators (a state still onboarding has a session in progress, and its votes need current people to resolve against); the manual trigger checks once for its answer and the funnel checks again before launching, so in the rare case the two reads differ, the refusal is logged and in the flow result, never silent.

## A `scraping` state needs a timing entry before the scheduler starts it (`openstates_scrape.scheduled_start_refusal`, SYNC-223)
The scheduler registers `openstates_scrape_<state>` for every enrolled state, and a state with no `openstates_scrape.timing` entry runs the weekly default (Sunday 02:00 UTC). For a state at manifest status `scraping` (onboarded, not live) that would start its first full run with nobody having chosen the time, so `_register_state_pipeline_jobs` skips it (and removes a job it already had) until `timing.<state>` is a non-empty entry; one warning per registration says why. **The entry is the approval.** Live states (and validating/archived) without an entry are unchanged; a manual trigger and `run_state_pipeline` never read this gate (a person choosing to run it is the approval); the SYNC-147 people check is separate and still applies. Do not add a second approval list or flag: if the approval ever moves into the manifest, change `scheduled_start_refusal` only. Deploy note: every state at `scraping` that must keep its Sunday run needs its timing entry in the same deploy (against the manifest of 2026-12-03 that is ak, ia, md, mn, mt, ok, sd: which of them already ran must be read from a prod note first). After the deploy, compare `/schedule` (or the job list) before and after: only the intentionally held states may be missing, and each must have logged "not scheduled, first run not approved". **Before/after command (SYNC-223):** `OPENSTATES_ROOT=<the ddp-open-states checkout the service reads> PYTHONPATH=src python3 scripts/scheduled_state_jobs.py [--allow-held ar de oh tx]` builds an in-memory scheduler (never started: no jobs run, nothing persists) from THIS checkout's sync_schedule.yaml and that manifest and prints `scheduled <state> <day> <time>` / `held <state> <reason>` lines; exit 1 for a held state not allowed. Run it on the deploy candidate with the manifest the service will read (the yaml and the manifest must be the revisions being deployed together), and compare its `scheduled` set with the RUNNING service's `/schedule` (`openstates_scrape_<state>` job ids) before the restart: they must be equal. On 2026-12-03's manifest: 33 scheduled, 0 held. The seven timing entries added for ak ia md mn mt ok sd must be in the same checkout as the SYNC-223 gate (they are in the same pull); ar, de, oh and tx get theirs when they go to `scraping`.

## SYNC-157: our own api-v3 only, and the manifest is the only list of states (2026-11-12)

Ramon: "one singular list that everybody follows"; "every service must read from the canonical manifest of jurisdictions".

- **One route to OpenStates data: `services/openstates_route.api_v3(settings, jurisdiction=None) -> (base, key)`.** This
  host's own api-v3: RDS-backed on EC2 (no `cams_api_token`, `rds_openstates_api_base` set), local otherwise (SYNC-93's
  split). A jurisdiction the manifest does not hold raises `NoOpenStatesRoute` and alerts once (`post_alert`, source
  `openstates_route`); an empty base, or one on the public host, raises too; an unreadable manifest still uses our api-v3
  (it can only hold our data), with a log line. Every caller's `_get_api_base_and_key` delegates to it; opaque-id lookups and
  no-state crawls call it without a state. **Deleted:** `openstates_api_base`, `openstates_api_key`,
  `ddp_openstates_jurisdictions` (env `OPENSTATES_API_BASE`, `OPENSTATES_API_KEY`, `DDP_OPENSTATES_JURISDICTIONS`).
- **The api-v3 readers in `local_openstates_client.py` use that route too (SYNC-244).** `list_current_session_bill_candidates`
  and the per-bill readers take `(base, key)` from `openstates_route.api_v3`, never `settings.local_openstates_api_base`
  (on EC2 that is the container's own localhost, so every EC2 dry run said `bills_considered: 0`). The Mac is unchanged
  (it has a `cams_api_token`, so the route gives the local base). **The candidate lookup no longer returns `[]` when it
  cannot read api-v3**: it raises `NoOpenStatesRoute` (no route; alerted once by the route) or `CandidateListError`
  (unreachable, a 4xx/5xx, non-JSON, a failure on a later page), and `run_legbot_pipeline` marks the run failed. `[]` now
  means api-v3 answered and the session has no bills (or no current session could be named). The per-bill readers stay
  never-raise (they are optimisations that fall back to the live URL). Do not add a second base setting or turn the
  raise back into `[]`. Guards: `tests/test_local_openstates_client.py` (EC2 route, Mac unchanged, unreachable / 4xx /
  non-JSON / later page) and `tests/test_session_pipeline_runner.py::test_a_dry_run_whose_api_v3_cannot_be_read_...`.
- **Every per-state list is the manifest's.** `jurisdiction_enrollment` features (each `None` = "cannot say", which every
  reader treats as not enrolled): `cloud_path` (the S3 memory backend follows it; no floor list), `embedding`,
  `search_refresh`, `legbot_replica` (no env fallback), `sweep_import`, `full_walk`, `scrape_retry`, `cadence_escalation`,
  `scrapebot_fallback` (+ `_archive`, spelled "us"), `broker_bill_event_signal`; values via `manifest_value(code, path, root)`:
  `scrape.timeout_s` (`openstates_scrape.scrape_timeout_s`), `archive.timeout_s` (`openstates_archive.archive_timeout_s`),
  `scrape.fargate_max_wait_s` (`cloud_scrape_trigger.state_max_wait_s`). `sync_schedule.yaml` keeps each block's `enabled`
  switch and its global numbers; the only per-state map is `openstates_scrape.timing`. **Deleted:** `active_jurisdictions`
  (nothing read it), `SCRAPE_TIMEOUT_S`, `ARCHIVE_TIMEOUT_S`, the display-name table, env `LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST`,
  and the yaml lists in `jurisdiction_enrollment.REMOVED_CONFIG_KEYS`.
- **Refused, not ignored:** `check_removed_keys(config)` raises `RemovedConfigKey` naming each leftover list; the scheduler
  calls it outside its load `try`, so a host file that still has one does not start. A host that still SETS a deleted env var
  gets one start-up warning naming it (`config.REMOVED_ENV`), not an error, because the release removes them only after the
  new code runs. With the cloud path on and the manifest unreadable, `_run_scrape` refuses (`cloud_path_ownership_unknown`)
  instead of running the Mac path. The daily drift check reports every new feature as "unverifiable" when the host's
  manifest predates SYNC-157.
- **Guards:** `tests/test_sync_157_no_public_openstates.py` (no code names the public host; every caller routes through the
  one function); `tests/test_sync_157_no_state_lists.py` (the real yaml has no state-keyed list or map outside `timing`; no
  module-level table of two or more states in src, except `voatz_brevo.STATE_CODES` (all states' names) and
  `BillSyncService.JURISDICTION_MAP` (Webflow ids, goes with Webflow)). Test helper: `tests/sync157_manifest.py`.
- `JURISDICTION_MANIFEST_MODE` no longer changes any answer (no yaml list is left to prefer); the variable can stay.

## Jurisdiction manifest dual-read (`services/jurisdiction_enrollment.py`, OPEN-318 / OPEN-328)

ddp-open-states' `jurisdictions.yaml` says which jurisdictions are enrolled in which feature; ddp-sync's own
lists in `sync_schedule.yaml` are still the authority. `enrolled(feature, yaml_codes, root)` is the one call a
consumer makes (`root` = `openstates_scrape._get_root(config)`, which honours `OPENSTATES_ROOT`): in **shadow
mode (default)** it returns the yaml's list and logs a `jurisdiction_manifest_disagrees` WARNING (once per
distinct difference, with the manifest file's mtime so a stale checkout is not mistaken for drift); with
`JURISDICTION_MANIFEST_MODE=authoritative` in a host's env it returns the manifest's. A yaml with no list falls
back to the manifest, then to the caller's last-resort constant (`None` means "neither could answer"). Never
raises: a missing, invalid or incomplete manifest degrades to the yaml's answer with one log line.
`log_config_disagreements(config, root)` compares every list at once; the scheduler calls it at start-up, and
the OPEN-330 daily check reuses it. Features: `archive` (SYNC-153: the manifest's `archive.enabled`, no yaml list; before it, `archive.scheduled`, the recurring list, OPEN-418; a manifest from before that split reads as "cannot say" and logs `jurisdiction_manifest_unusable error="missing field 'scheduled'"` at start-up. On 2026-10-27 both the Mac and the EC2-broker host logged it because their ddp-open-states checkouts did not contain OPEN-418's commit `1c69cb57d5` (no `scheduled:` lines; main has 10); both were pulled by 2026-10-28 and the EC2 warning cleared at its restart that night, the Mac's should clear at its next restart (not yet seen); check that first, then the manifest itself), `embedding`, `search_refresh` (spelled `us`) and
`cloud_path`, `scrape` (spelled `usa`; SYNC-152 replaced `scrape_primary`/`scrape_secondary`, and it has no yaml list), mirroring `check-jurisdiction-drift.py`'s
`project()` in ddp-open-states. Wired so far: the embedding and search-refresh hook gates, the manual archive
trigger and the knowledge-base 404 gates, the manual single-state scrape targets, and the two in-code
fallbacks. **Not wired (still yaml only, deliberately):** scheduler registration of the scrape/archive jobs,
`_cloud_path_owns`, `_memory_backend_enabled`, and the per-feature
opt-in lists (`sweep_import`, `scrape_retry`, `full_walk`, `scrapebot_fallback`), because a wrong answer there
changes what production scrapes. The manifest is read from the ddp-open-states checkout on each host (a bind
mount on the EC2 broker host that nothing here pulls).

**Cutover checklist (per host, before setting `JURISDICTION_MANIFEST_MODE=authoritative`):** (1) the host has
logged `jurisdiction_manifest_agrees` at start-up and from the OPEN-330 daily check for a full weekly cycle,
with no unexplained `jurisdiction_manifest_disagrees`; (2) `git -C <openstates_root> log -1` shows the host's
ddp-open-states checkout is current on `main` (pull it first on the EC2 broker host: nothing does it
automatically); (3) the deployed `sync_schedule.yaml` on that host has all six lists; (4) rollback is removing
the env var and restarting. Do the Mac first, the EC2 broker host second. **Where the setting lives (OPEN-318,
cut over 2026-11-02 UTC on both hosts):** the Mac's `.env`; the EC2 broker host's `infrastructure/docker-compose.prod.yml`
(committed there, next to `JURISDICTION_DRIFT_CHECK_ENABLED`, so a pull does not collide with a hand edit). Still
wired only for the features listed above; the per-feature opt-in lists stay yaml-only on purpose.

**SYNC-215: no summary-to-LegBot sender.** SYNC-200's sender of the legislature's own summary (manifest key `enrollment.legbot_send_abstract`, `legislature_summary` payload key) was removed unreleased: the route was dropped (OPEN-896, 2026-11-30) and a per-state manifest flag branching here breaks the binding rule. `dispatch_bill_question` sends exactly `bill_source`, `question_type`, `caller` plus the optional keys it had before. The manifest may still carry the key (Oregon); `jurisdiction_enrollment` simply ignores it. **Do not** re-add a summary input or a per-state flag read here.

**SYNC-142: the LegBot gate reads the shared list.** `session_pipeline_runner._legbot_allowed_codes` answers from each state's `enrollment.legbot_replica` (`enrolled("legbot_replica", None, default_root())`). `legbot_replica` is the one switch a human flips. SYNC-157 deleted the env list `LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST` and its fallback: an unreadable shared list dispatches nothing and alerts once (`_alert_legbot_list_unreadable`). **SYNC-186: three gates read it, each with this one reader** (no second list): the archive hook `openstates_archive._maybe_trigger_legbot_for_archive` hands nothing off for a state that is off (one `archiver_triggered_legbot_skipped_legbot_replica_off` line, before session resolution, Mac and EC2 alike); `scraper_triggered_legbot.trigger_scraper_session_pipeline` refuses it for every caller before the lock (`{"error": "legbot_replica_off"}`, HTTP 409 on `POST /trigger/bill-artifact-generation`); and the per-bill check in `_process_bill_inner` runs whether or not `replica_freshness_check_enabled` is on (before SYNC-186 it sat inside that flag, so turning the flag off sent every state to LegBot). Tests of these paths read the stand-in manifest through the `legbot_stand_in_manifest` fixture (tests/conftest.py).

**SYNC-146: a new state needs no ddp-sync edit.** In `authoritative` mode three more readers take their answer from the shared
list through `enrolled(...)`: the scheduler's secondary batch (since SYNC-152: every scraped state, see "One pipeline per state"), the cloud-run ownership gate (`openstates_scrape._cloud_path_owns`, via
`_cloud_path_jurisdictions`, `cloud_path`: `enrollment.cloud_path`) and the S3 memory floor (`_memory_backend_enabled`: a state
the cloud owns is covered automatically). `cloud_path.enabled` stays the global switch. `shadow` mode and an unreadable shared
list give the yaml's answer exactly as before. **Rolling a state back off the cloud path:** the yaml
`memory_backend_jurisdictions` list was what remembered it afterwards (deleted by SYNC-157: the S3 memory now follows the manifest's `cloud_path` only, so a state taken off the cloud path walks in full on its first Mac run); before SYNC-157 one added the state to it BEFORE setting `cloud_path` false in
the shared list (nothing can remember it once the manifest says false). Embedding and search-refresh registrations are
unchanged by this ticket.

**SYNC-146, second part (2026-11-09): the archive after a scrape follows `archive.enabled`.** Superseded by SYNC-153: the
manifest's `archive.enabled` is now the ONE archive list (feature `archive`), with no yaml list, no `archive.scheduled`, and no
weekly cron (see "Archive only after a state's scrape").

## A manifest key is opaque (`jurisdiction_enrollment.is_valid_key`, SYNC-258)

PLAN-municipal-pilot-dc.md (ddp-infra), Phase 1(d), decision Q2 of 2026-12-08: a city's key will be lowercase state-plus-place (the exact
form is the manifest's), and `dc` and every state key stay as they are. **ddp-sync reads a key from the manifest and passes it on; it
never assumes two letters** (and names no state or city in logic). The one shape check is `is_valid_key(code)`: lowercase letters,
digits and single hyphens, starting with a letter, at most 64 characters (any case in, no spaces). It is shape only: which keys exist,
and what each is enrolled in, is still the manifest's answer. It is used where a key arrives from a caller and is not already looked up
in a manifest list: the `bill-artifact-redo` body, `POST /trigger/cookie-publish/{jurisdiction}` and `POST /trigger/openstates-backfill/{jurisdiction}`
(whose key goes into a Fargate command line as given; 422 on a malformed one). Every other path (manifest readers, scrape jobs `openstates_scrape_<key>`, `openstates_scrape.timing.<key>`,
the manual scrape and archive routes, the LegBot allow list, the pipeline lock `ddp:pipeline_lock:<key>`) already took the key whole;
`tests/test_sync_258_place_keys.py` pins that with a placeholder place key (`zz-placeville`, not a real city). **Do not** add a
`[a-z]{2}` or `len(code) == 2` check on a manifest key, or a per-city table or branch. What is NOT changed (display or upstream-URL
code that cannot see a city yet): the `openstates.org/<xx>/bills` URL parsers, the `(R-FL)` voter-name suffix, and the Webflow-era
jurisdiction references; the audit table is in the SYNC-258 PR.

## Archive only after a state's scrape (`pipelines/openstates_archive.py`, `services/redis_store.py`, SYNC-153)

- **`archive_with_retry(state, archive_config)`** — the only scheduled archive: called once by `run_state_pipeline` after all of
  a state's sessions. None when `openstates_archive.enabled` is false or the manifest's `archive.enabled` is false/unreadable
  (`enrolled("archive", None, root)`; no yaml list, no fallback); True on success; False after `1 + len(ARCHIVE_RETRY_DELAYS_S)`
  failed attempts (`(1800, 7200)`; an exception is a failed attempt) and one `post_alert(source="openstates_archive.archive_failure")`.
  Never raises. Only the archive is retried: its hooks (LegBot, search refresh, embedding) run inside `_run_archive_with_hook`
  only after a success, each in its own try. Each attempt may also send the existing per-attempt `_alert_archive_failure`.
- **`run_archive_only(state, archive_config, *, lock_token)`** — the manual archive trigger's run: same retry, under the state's
  lock, writes `openstates_archive_<state>` (`completed`/`failed`/`skipped`, `attempts`), never the scrape record.
- **The per-state pipeline lock** (`redis_store`): `acquire_state_lock(state, ttl)` (SET NX EX; token, None when held, `NO_LOCK`
  "" when Redis cannot answer: fail open), `release_state_lock` (compare-and-delete, never raises), `state_lock(...)` (async
  context manager; with a token it only releases), `clear_state_locks()` (called in `app.lifespan` before the scheduler starts).
  Key `ddp:pipeline_lock:<archive code>`, so `usa` and `us` share one. TTL `openstates_scrape.pipeline_lock_ttl_s`: sessions x
  (scrape Fargate wait + load timeout) + attempts x archive Fargate wait + retry delays + 1 h. `run_state_pipeline` raises
  **`PipelineBusy`** when the lock is held; both manual triggers take the lock before answering (409 when held), with the short
  `HANDOFF_TTL_S` (15 min), and hand the token to the background run, whose `state_lock(..., token=)` first confirms the token
  still owns the lock and extends it to the full TTL (`extend_state_lock`, compare-and-expire). So a run that is never
  dispatched frees the state within 15 min, and a stale token never runs (`PipelineBusy` / archive `skipped`). **Do not add a second overlap guard (the 30-minute debounce was removed because it blocked retries) or a
  recurring archive job.**
- Removed: the weekly per-state archive jobs (`openstates_archive_<state>`), `openstates_archive.jurisdictions`/`.schedule`/
  `.sync_time_utc`, `DEFAULT_ARCHIVE_JURISDICTIONS`, `run_archive_jobs`, the `all` archive target, the debounce.

## One pipeline per state (`pipelines/openstates_scrape.py`, SYNC-152)

PLAN-push-button-onboarding.md, "2026-11-10: One pipeline per state". There is no primary/secondary split any more.

- **`enrolled_scrape_states(config)`** — WHO is scraped: the manifest's `scrape` feature (status not `paused` or `probing`;
  `usa` for the federal one). The ONE answer for the scheduler, the manual trigger (`triggers._single_jurisdiction_targets`),
  the cadence review and the guard test; the manifest's `tier` is never read. `None` when the manifest cannot be read: the
  scheduler then keeps the jobs it has (none at startup) and the daily drift check alerts (`scrape` unverifiable). **Do not
  add a yaml list of scraped states, a tier, or an in-code fallback list.**
- **`state_timing(config, state)`** — WHEN: `openstates_scrape.timing.<state>` over `openstates_scrape.defaults` over the
  built-in weekly Sunday 02:00 UTC. Fields `floor` (nightly/weekly, a floor dynamic_cadence may raise), `day`, `start_utc`,
  `sessions` (run in turn; empty = one run with no session argument). Timing for a state that is not scraped is drift
  (`config_disagreements` feature `scrape_timing`). **SYNC-172:** every weekly state has its own `day` (one or two
  states a day, 12:00 UTC, MA alone on Monday); the SYNC-172 follow-up (2026-12-15) gave the former Sunday-default states one start per hour from 13:00 UTC on Tue-Sat and kept only ny, oh and dc on Sunday 02:00 (LegBot session ending 2026-12-31; the test pins that list) and put nj on Monday 13:00; the default only catches a newly scraped state.
  A `day` that is not a weekday name would silently fall back to Sunday in the scheduler, so
  `tests/test_sync_172_staggered_weekly_scrapes.py` checks every `day` in the real file.
- **`run_state_pipeline(state, config, archive_config, *, skip_people_check, people_checked, sessions, full)`** — the one path for the
  scheduled job `openstates_scrape_<state>` and `POST /trigger/openstates-scrape/<state>` (202): every session through
  `_run_scrape` (each in its own try), `_record_scrape_history` (`ddp:flow_history:openstates_scrape:<state>`, the
  OPEN-22/OPEN-139 record and checks, for every state), the broker signal, then ONE `openstates_archive.archive_with_retry`
  (None not archived / True / False; SYNC-153). Raises **`PipelineFailed`** when any session failed or the archive failed, so APScheduler
  logs an error; writes the status record `openstates_scrape_<state>` once, in `finally`. History, signal and status go through
  `_logged` (a failure is logged, never raised). `_run_scrape` itself no longer archives or signals.
  **SYNC-181, a whole-session re-import:** the trigger's `?sessions=` (comma-separated, each in the form of
  `timing.<state>.sessions`: a session code, then optional scraper `key=value`s; `session=`, `start=` and `full=` are
  refused) runs those sessions instead of the scheduled ones, and `?full=true` sets `cloud_scrape_trigger.FULL_COLLECTION`
  so the Fargate collection gets `full=true` (ddp-open-states `cloud_collector.py`: no `start=` cutoff; never on the
  load's command, so the load's key and lock stay the session's own). Cloud path only (a 400 otherwise). A full run
  renews the state's lock every `STATE_LOCK_RENEW_S` (`_keep_state_lock`) for as long as it lasts, so the nightly is
  refused throughout; the lock's TTL also counts the named sessions. Without either parameter the run and its answer
  are exactly as before. **Do not add a second re-import path** (no hand-launched `aws ecs run-task`: it takes no lock).
  **SYNC-278, comma-joined bills are refused:** `_parse_sessions` calls `_refuse_comma_joined_bills` (one guard, the only place `sessions` is split): an entry that is only a bill number (`HB4003`, `SB 12`) after an entry carrying `bill_no=` answers 400 `COMMA_BILL_LIST_MESSAGE` ("join bills with +, not commas ...") before the state lock or any task, one log line, no alert (12-18: 1,016 bills became 1,016 failing scrapes). Bills go in one entry, `bill_no=HB1+HB2`. No state is named. Known session codes all start with a digit or contain a dash (`90R`, `114S1`, `222`, `119`, `2027-2028`, `58th-1st-regular`); the assumption is that none is letters then digits only (`S1`, `AB12`), and a real session code placed BEFORE the `bill_no=` entry parses as before. Narrowing to 3+ digits was rejected (short comma-joined bills would pass). Do not add a second splitter.
- **Registration** (`scheduler._register_state_pipeline_jobs`): removes the retired ids first (`openstates_secondary_scrape*`,
  `openstates_primary_scrape_*`, `openstates_fl_scrape`, `openstates_wa_scrape`, `openstates_usa_scrape`), removes the job of a
  state no longer scraped, then adds one job per scraped state (`replace_existing`, `max_instances=1`, `coalesce`). A tempo
  change from the cadence review re-registers the same id without a weekday. **SYNC-156:** the daily cadence review
  (00:30 UTC, plus its catch-up 5 min after start-up) first calls `scheduler._sync_state_jobs_with_manifest`: when the
  manifest's scraped set differs from the `openstates_scrape_<state>` jobs, it re-runs this same registration with the
  current effective cadences, so a resumed state gets its job and a paused one loses it by the next review, with no
  restart (before the Redis reads, so a Redis outage does not hold it back). Existing jobs keep their ids and timing.
  **SYNC-232: the one watcher is the `sync_schedule_reload` job (every 60 s, `scheduler._reload_sync_schedule`).** It stats
  `sync_schedule.yaml`; when the file changed it re-reads it and, if the `openstates_scrape` or `openstates_archive` block
  differs, swaps those two blocks into the scheduler's config and calls the SAME `_sync_state_jobs_with_manifest` with
  `force=True` (the registration above, jobs replaced in place; a running pipeline is never cancelled: a replaced or removed
  APScheduler job leaves the running coroutine alone). A change to any other top-level block is only logged ("needs a
  restart"). A bad edit (not YAML, not a mapping, no `openstates_scrape` block, a key SYNC-157 refuses) changes nothing, logs
  one error and is not re-read until the file changes again. The set comparison there now ignores a state held for want of a
  timing entry (SYNC-223), so a held state does not trigger a re-registration every minute. **Do not add a second watcher job
  and do not copy the re-registration: extend this one.** The first deploy of this code still needs one ddp-sync restart
  (use `scripts/ddp-sync-safe-restart`, SYNC-277: it pauses, checks, restarts and resumes, and refuses while a load is in flight; a restart is
  a production step needing Ramon's own words, but no time window is required); after it a timing entry (SYNC-231) needs none.
- **Cadence review** covers every scraped state, reading `openstates_scrape:<state>` and, while that is empty, the retired
  `openstates_secondary_scrapes:<state>` (no longer written; expires within 30 days).
  **SYNC-266:** the review re-registers the scrape jobs when a stored override differs from what the jobs were last registered
  with (`before = dict(self._openstates_cadence)`, compared before it is overwritten), not only when it escalates. After a restart the
  jobs hold the yaml floors, so the catch-up review brings back an override that is already nightly. Excluded states and a state held
  for want of a timing entry are not counted as a difference; a failed re-registration leaves memory as it was, so the next review retries.
- `openstates_scrape.escalation` and `openstates_scrape.scrapebot_fallback` moved out of the retired `secondary` block.
- **Guard:** `tests/test_sync_152_one_pipeline_per_state.py` reads the real manifest (`OPENSTATES_ROOT`, else this Mac's
  default checkout) and the real `sync_schedule.yaml`: scraped states == job ids == manual targets, timing only for scraped
  states, no "primary"/"secondary" left in `openstates_scrape`.

## Jurisdiction drift check (`pipelines/jurisdiction_drift_check.py`, OPEN-330)

A daily job that compares THIS host's jurisdiction lists with ddp-open-states' `jurisdictions.yaml` and alerts through
`post_alert` (source `jurisdiction_drift_check`). It checks the live `sync_schedule.yaml` dict (hand-edited per host),
(before SYNC-157 also the host's own `DDP_OPENSTATES_JURISDICTIONS`, deleted; only when the host set
them: unset is not drift), and whether the manifest can answer at all: a missing, unreadable, or out-of-date checkout is
reported as "cannot verify" (the EC2 bind mount is never auto-pulled), because a monitor that cannot see must alert.
The alert repeats only when the findings change or after `jurisdiction_drift_check.repeat_days` (7). Default off per host
(`JURISDICTION_DRIFT_CHECK_ENABLED=true`), registered outside `_register_openstates_scrape_jobs` like the fork check. On the Mac it is set in `.env`; on the EC2 host it is set in `infrastructure/docker-compose.prod.yml` (per host, never in the shared `ddp-sync/credentials` secret).
Manual run: `POST /trigger/openstates-scrape/drift-check`. It reuses `jurisdiction_enrollment.config_disagreements`
(OPEN-328), so its logs are the weekly-review evidence for the dual-read. It cannot read the broker's env (another
host); that value is checked with `check-jurisdiction-drift.py --live` in ddp-open-states. `.github/workflows/
jurisdiction-drift.yml` runs the ddp-open-states drift script on ddp-sync PRs, advisory only (see that file).

**What each host's job can and cannot see.** It reads only its own process's settings, and since SYNC-157 those hold no
jurisdiction env list (`DDP_OPENSTATES_JURISDICTIONS` and `LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST` are deleted; a host that
still sets one is warned at start-up, `config.REMOVED_ENV`). The broker has none either: it derives the switched-on states from the
manifest `status` (BROKER-715; its `DDP_OPENSTATES_JURISDICTIONS` is gone, and the manifest key `enrollment.replica_routing` was
removed, so ddp-open-states' validator rejects it, #731, OPEN-1328). So the form
`check-jurisdiction-drift.py --live broker-prod:DDP_OPENSTATES_JURISDICTIONS=<value>` is now a usage error; the only NAME `--live`
still accepts is `LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST` (`--live <host>:LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST=<value>`, for a host
that still holds that retired value). An unset env list and one accidentally set empty look the same to the settings layer, so both are
"skipped"; the job names the skipped lists in its log line and flow status (`env_lists_not_set_on_this_host`) so the gap
is visible. An exception inside the job posts a (non-de-duplicated) "could not run" alert. If Slack succeeds but the Redis
status write fails, the de-duplication cannot persist and the alert repeats daily until Redis is back (the Redis warning
is logged).

**First-run checklist (per host, before leaving `JURISDICTION_DRIFT_CHECK_ENABLED=true` on):** pull the host's
ddp-open-states checkout (so the manifest has `legbot_replica`), set the flag, restart,
`POST /trigger/openstates-scrape/drift-check`, then confirm the `jurisdiction_drift_check: done` log line and
`ddp:flow:jurisdiction_drift_check`, and (once, on purpose) that a deliberately wrong list produces the Slack alert and
that correcting it clears the signature. Mac first.

## Session-date check (`pipelines/session_date_check.py`, OPEN-1265)
- **`run_session_date_check_job(config)`** — Daily (13:30 UTC, `openstates_scrape.session_date_check`). Runs ddp-open-states' READ-ONLY `check-session-dates.py` (`sys.executable`, under `<OPENSTATES_ROOT>`) which compares each manifest state's current and upcoming regular-session dates in the scrapers fork's `main` with upstream `openstates/openstates-scrapers` `main`, and reads the status file it wrote (`logs/session-date-status.json`). Why: a Voatz poll closes on the last day of its session, taken from our hand-kept `legislative_sessions` list. Alerts through the existing `post_alert` path (#automation-errors) only for a NEW difference (a start or end date that differs, or a session upstream has and our fork lacks; our own additions are never alerted; one that goes away and comes back is reported again) and for a read failure (a state not read, the script missing, crashing, or writing no new file: runs 1 and 3, then weekly; **never read as "no change", and an old status file is never read as this run's answer**). Memory: `logs/session-date-alert-state.json`. Sessions that need a real source (`needs_candidate`) are counted in the alert for OPEN-1264's table; candidates a person records live in `logs/session-date-candidates.json`. It never writes the session list, the broker or Voatz; a date is fixed by a pull request to the scrapers fork. Flow status `session_date_check` (`/health`). **First enable alerts once with every existing difference (a backlog message); after that only new ones.** **CAMS:** every alert goes through `post_alert` (CAMS operator-alerts first, direct Slack if CAMS is unreachable) with a `dedupe_key` = `session_date_check:` + a hash of the alert text: a retry of the same alert coalesces (CAMS posts one key once a day), a changed or added difference is a new key. This is not an exactly-once promise: if CAMS accepts but the answer is lost, the Slack fallback can post once more. The repos come from `fork_upstream_check.repos` (exactly one `openstates-scrapers` entry with `fork` and `upstream`; otherwise the run is reported as a failure and the script is not run). Freshness: the old status file is removed before the script runs, so a file that exists afterwards was written by this run.
- **Switches:** registered only when this host sets `SESSION_DATE_CHECK_ENABLED=true` (ONE host; default off) AND the shared yaml row `enabled: true` (**shipped `false`, until Ramon's go**). `_register_session_date_check_job` is separate from the scrape registration (like the fork check) and is also called by the SYNC-232 reload, so the yaml row's `enabled` and time apply to a running ddp-sync with no restart; the code itself and the host flag need the restart that ships them. **Do not add a second session-date comparison or a web-search step here: the comparison is the ddp-open-states script; candidates are recorded by a person or agent.**

## Session-list pre-flight (`pipelines/session_list_preflight.py`, OPEN-1475)
- **`run_session_list_preflight_job(config)`** — Weekly, **Saturday 13:00 UTC** (`openstates_scrape.session_list_preflight`: `day_of_week`, `sync_time_utc`), the day before the Sunday 02:00 UTC scrape window so a missing session can be added to the scraper's list (a PR and an image) before the scrape. Launches ddp-open-states' read-only **`cloud_session_list_check.py <run_id> <states>`** through `_launch_archive_fargate_task(..., task_definition_key="task_definition")` (the **collection** definition: no database login; no new `run_task` copy), waits (`_wait_for_task_stop`, hard stop 3,600 s; the task times each state out at 60 s), reads the per-state JSON `working-tier/session-list-check/<run_id>/session-list-check.json` (`read_result`: refuses an absent, unreadable or other-run result; a state it does not list is `unreadable`) and sends **one** `post_alert` (source `session_list_preflight`, `dedupe_key` = hash of the text) naming each state that is `mismatch` (core's own `check_session_list()` refusal text: scraper and unlisted sessions; also an empty list or no active session) or `unreadable`. A clean run sends nothing. A pre-flight that does not run to the end (no live state in the manifest, task did not start or exited other than 0/1, no result) is alerted too. Flow status `session_list_preflight` (`completed` / `attention` / `failed`).
- **Who:** every state the manifest calls `live` (`jurisdiction_enrollment` feature `live`); ddp-sync names no state (SYNC-157). **Switches:** registered only when this host sets `SESSION_LIST_PREFLIGHT_ENABLED=true` (ONE host; default off) AND the shared yaml row `enabled: true` (**shipped `false`, until Ramon's go**); also registered by the SYNC-232 reload, so the row's `enabled`, day and time apply with no restart. Needs a scrapers image that carries `cloud_session_list_check.py`.
- **Not built, on purpose:** an in-flight record (a restart during the few minutes of a run loses that week's answer; the next Saturday covers it), a per-state subset (the manifest has no key for it), an on-demand trigger route (the task can be launched by hand with the same command), any scraping or list fixing. **Do not copy `check_session_list()`'s comparison here or in the task: the task calls core's function, so the pre-flight cannot disagree with the scrape's own guard.** Guard: `tests/test_open_1475_session_list_preflight.py`.

## Fork upstream check (`pipelines/fork_upstream_check.py`)

- **`run_fork_upstream_check_job(config)`** — Daily (01:30 UTC, `openstates_scrape.fork_upstream_check` in `sync_schedule.yaml`). For each DDP fork (people, openstates-core, openstates-scrapers, api-v3) fetches the fork's `main` and its upstream's `main` over public https into a job-owned bare cache (`<OPENSTATES_ROOT>/logs/fork-upstream-cache/`, no credentials, never the live working trees) and counts upstream commits the fork lacks. Writes `<OPENSTATES_ROOT>/logs/fork-upstream-status.json` (per repo: `behind_count`, `oldest_age_days`, `titles`, `areas_changed`, `sensitive_paths_changed` for workflows/migrations/dependency files) for a reviewer to read, and flow status `fork_upstream_check` (shown by `/health`). Alerts through `post_alert` when the oldest missing commit is 3+ days old (tiers 3/7/14 days, then weekly) or a fetch fails (nights 1, 3, then weekly); the previous status file is the de-dup memory. Never merges, opens PRs or pushes. Registered only when `FORK_UPSTREAM_CHECK_ENABLED=true` on the host (default off; Mac Studio only). It has its own registration step (`_register_fork_upstream_check_job`) and does **not** depend on `OPENSTATES_SCRAPE_ENABLED`: the Mac has scraping off, and until PR #213 the check was tucked inside the scrape registration and silently never started. Do not move it back. Manual: `POST /trigger/openstates-scrape/fork-check`. This is the stalled-sync check SYNC-104 asked for. Alerts use `SLACK_BOT_TOKEN`, which the service gets from `ddp-agents/.env` through `scripts/start-ddp-sync.sh`; ddp-sync's own `.env` does not hold it, so a hand-run test must load it the same way. Delivery verified 2026-10-13 (a labelled test reached #automation-errors as CodeBot).

## Congress legislators source (`services/congress_legislators.py`)

- **`CongressLegislatorsSource`** — pre-warmed at app startup (reads 8.6 MB unitedstates YAML). Accessed from `app.state.congress_legislators`. **Do not re-read the YAML** — always pass the pre-warmed instance.
- **`CongressLegislator`** — bio data shape

## Wikipedia paragraph for each sitting legislator (`pipelines/wikipedia_descriptions.py`, SYNC-144, with BROKER-411 and BROKER-404)

Monthly job (Ramon, 2026-11-02: the fetch lives here, not in the broker's beat): fetches each sitting legislator's Wikipedia opening paragraph and posts it to the broker, which stores it as `WikipediaDescription` and serves it with its credit (CC BY-SA). **Do not add a second Wikipedia fetch, a second sender, or a Wikipedia paragraph path of any other kind.** The broker's own `refresh_wikipedia_descriptions` command is a manual dev tool only.

- **`run_wikipedia_descriptions_job(config, *, dry_run=False, jurisdictions=None, limit=None, trigger=...)`** — never raises; returns and logs (`wikipedia_descriptions_summary`) `{people, looked_at, left, counts: {found, no_link, not_an_article, empty, name_missing, unreachable}, skipped, sent: {changed, unchanged}, not_known_to_broker, post_failed, states_failed, stopped}`. Who: every jurisdiction `enrolled("scrape")` (the manifest, one list, `usa` spelled `us`), read through `OpenStatesPeopleClient.iter_jurisdiction` (this host's own api-v3); no list of its own. A state whose people cannot be read is `states_failed`, never a half list.
- **The rules are the broker's (`ddpbroker/wikipedia_descriptions.py`), copied because ddp-sync cannot import it; change them in both or neither:** `wikipedia_title` (first en.wikipedia.org `/wiki/` address in `sources`, then `links`), `family_name`/`trim` (at most 1,000 characters, cut at a sentence end)/`judge` (not a standard page -> `not_an_article`; empty; family name must be a whole word of the paragraph, accents folded, else `name_missing`), `fetch_summary` (summary service, 404 -> `{}`, 429 waits `Retry-After`: 5 s when absent, 1 to 60, 3 retries; any other failure -> `WikipediaUnavailable` -> reported `unreachable`), `Throttle` (4 requests a second). User agent: `build_user_agent(contact)` names DDP and its web address; the optional host setting `WIKIPEDIA_CONTACT` (`settings.wikipedia_contact`, default empty) adds a contact in the `name/version (organisation; url; contact)` form, and empty gives exactly `USER_AGENT`. **No address is ever written in code, the repo, docs, tests or tickets** (a test scans the job's source for an email pattern); tests use `contact-test.invalid`.
- **Sends** through `broker_client.write_legislator_wikipedia_description(openstates_id, payload)` -> `POST /api/legislators/<id>/wikipedia-description/` (service token, `DDP_BROKER_API_TOKEN`, like `write_organization_content`); id without `ocd-person/`, lower case. Payload: `fetched_at` (zone-aware) + `text`/`article_url`/`article_title`, or `status: skipped` + `skip_reason`. A repeat answers `changed: false`, so a second run changes nothing. Errors raise `BrokerRejected` (a `BrokerClientError` with `status_code`).
- **Failure rules:** one failed legislator is counted and skipped; 404 (broker has no page) is `not_known_to_broker`; 401 stops at once (`broker_token_refused`); `max_consecutive_failures` (10) Wikipedia failures or broker post failures in a row stop the run (`wikipedia_unavailable` / `broker_unavailable`); `max_runtime_seconds` (7200) ends it (`time_limit`; an `asyncio.timeout` around the whole run: the people listing, every Wikipedia wait and retry and every post; a bad number in the yaml is a stopped run with `error: ...`, not an exception); a broker 404 counts as an answer and resets the broker streak. A stopped run or `states_failed` sends ONE `post_alert(source="wikipedia_descriptions")` at the end; a dry run never sends an alert.
- **Dry run:** `scripts/wikipedia_descriptions.py [--jurisdictions wa,ut] [--limit N]` (dry run is the default, `--send` posts) or `POST /trigger/wikipedia-descriptions` (`dry_run=true` unless `dry_run=false`; 202; summary in the log; 409 on a host with the flag off). Dry run fetches and counts, sends and alerts nothing.
- **Gates:** `wikipedia_descriptions.*` in `sync_schedule.yaml` (`enabled: true`, `day_of_month: 3`, `sync_time_utc: "05:00"`, `requests_per_second`, `max_runtime_seconds`, `max_consecutive_failures`) AND the host setting `WIKIPEDIA_DESCRIPTIONS_ENABLED` (default **off**; the optional `WIKIPEDIA_CONTACT` is described above): registered by `_register_wikipedia_descriptions_job` as a monthly cron, `max_instances=1`. The host needs outbound HTTPS to en.wikipedia.org (not verified on EC2).
- Tests: `tests/test_sync_144_wikipedia_descriptions.py`, with the broker's captured Wikipedia answers in `tests/fixtures/wikipedia/`.

## Legislator bio pipeline (`pipelines/legislator_bio.py`)

- **`LegislatorBioPipeline`** — orchestrates bio sync. Entry: `run(options: BioSyncOptions) -> BioSyncReport`
  - `audit_federal_join_keys() -> AuditReport` — Audit A
  - `audit_bulk_import_readiness() -> AuditReport` — Audit B
  - `audit_state_join_keys(jurisdiction) -> AuditReport` — Audit C
- **`BioSyncOptions`** — `target, jurisdiction, auto_create, dry_run, limit, historical_since, strict_schema, upload_photos, upload_photos_dry_run`
- **`BioSyncReport`** — run summary with Zapier-formatted fields
- **`CMSLegislator`** — current CMS record shape (read side)
- **`AuditEntry`** / **`AuditReport`** — audit output shapes

## Votebot eval pipeline (`pipelines/votebot_eval.py`)

- **`run_votebot_eval(days, yaml_config, trigger) -> dict`** — main entry point (shared by cron + manual trigger)
- **`detect_regressions(metrics, thresholds, last_run) -> list[dict]`**
- **`push_eval_alert(headline, regressions, ...) -> bool`**
- Metric string constants (pinned — external log monitoring depends on these):
  - `METRIC_RUN_COMPLETED = "votebot_eval.scheduled_run_completed"`
  - `METRIC_REGRESSION = "votebot_eval.regression_detected"`
  - `METRIC_RUN_FAILED = "votebot_eval.run_failed"`
  - `METRIC_ALERT_SENT = "votebot_eval.alert_sent"`
  - `METRIC_ALERT_SKIPPED = "votebot_eval.alert_skipped"`
  - `METRIC_ALERT_FAILED = "votebot_eval.alert_failed"`
  - `METRIC_UNKNOWN_YAML_KEY = "votebot_eval.unknown_yaml_key"`
- Redis lock keys: `LOCK_KEY = "votebot:eval:running"`, `LAST_RUN_KEY = "votebot:eval:last_run"`

## Event-loop guard (`services/loop_guard.py`, SYNC-224)

On 2026-12-02 the whole process (scheduler included) stood still for 6 h 15 min; the likely cause is a plain `Path.read_text()` of
`task_result.json` on the event loop, from the artifacts folder on the external drive (the hang itself is not proven).

- **`run_disk_read(fn, *args, timeout=None)`** — any blocking read of the artifacts folder (`CAMS_ARTIFACTS_DIR`) goes through this: it runs on its
  own 4-thread pool (`disk-read`, never the default pool) and raises `DiskReadTimeout` (a `TimeoutError`, so an `OSError`) after
  `DISK_READ_TIMEOUT_SECONDS` (60). Used by `legbot_client` (result and logo-judge reads), the stale-dispatch sweep
  (`recover_stale_legbot_dispatches`: a timed-out read **leaves the dispatch recorded and retries next sweep**, never marks it failed) and
  `scrapebot_client`. **A new read of that folder on the loop goes through it; do not add `asyncio.to_thread` or a second pool for it.**
- **`LoopMonitor`** — started in `app.py`'s lifespan. A ticker on the loop writes a timestamp every 5 s; a daemon thread (`loop-monitor`) reads it and,
  when the loop has been quiet over 60 s, logs `event_loop_stalled` (every thread's stack, the loop's first) and sends ONE alert per stall
  (`post_alert(..., source="loop_monitor.stall")`, from that thread, never from the loop); the loop logs `event_loop_stall_recovered` when it is back.
  It does not replace AGENTS-271's `session_pipeline_no_progress` (a bill that makes no progress).

## Slack alerts (`slack_alerts.py`, `slack_identity.py`, SYNC-99)

**Every alert posted to Slack with `chat.postMessage` goes through one function. Don't write another `requests.post` to it.**

- **`post_alert(text, *, source, channel=None, dedupe_key=None) -> bool`** (`slack_alerts.py`) — **route first
  (SYNC-132):** when `OPERATOR_ALERT_URL` and a token (`OPERATOR_ALERT_TOKEN`, else `CAMS_API_TOKEN`) are set and
  `OPERATOR_ALERT_VIA_CAMS` is not `false`, POSTs `{v:1, source:"ddp-sync/<source>", text, channel?, dedupe_key?}` to
  ddp-agents' `/api/v1/operator-alerts` (5s, no redirects); any 2xx (`queued`, `duplicate`, `dropped_rate_limited`)
  means done, anything else logs `operator_alert_rejected` / `operator_alert_cams_unreachable` and falls through to
  the direct post (a CAMS-sent alert logs `operator_alert_sent_via_cams`, so route delivery is told apart from the
  fallback; to turn the route off on EC2 delete the `OPERATOR_ALERT_URL` line in `docker-compose.prod.yml` and recreate the
  container, since `render-env.sh` rewrites `.env`). `source` must match `[a-z0-9._-]{1,40}` (the route's format; a test scans every caller). **`post_alert` blocks (up to ~20s with the route unreachable): from an `async def` send it with `await asyncio.to_thread(post_alert, ...)` (SYNC-137; the same for the plain helpers that call it, e.g. `_alert_scrape_failure`); `tests/test_alerts_off_the_event_loop.py` fails if an async function calls one directly.** If the job is cancelled while the alert is being sent, the thread finishes the send (a thread cannot be cancelled); that is intended for an alert. The token
  is the main CAMS token: it is scrubbed from logs and goes only to `OPERATOR_ALERT_URL`. **Never read the token from
  `get_settings().cams_api_token`, and never store it in `ddp-sync/credentials` under `cams_api_token`**: that field
  is the code's "this host is the Mac" signal (`_mac_capable()`, replica routing), so EC2 would start behaving like
  the Mac. **Direct post:** the alerts channel
  (`HEALTH_ALERT_SLACK_CHANNEL`, default `#automation-errors`) with `SLACK_BOT_TOKEN`, 15s timeout, **as CodeBot**.
  **`dedupe_key` is made safe where it is sent (SYNC-221):** CAMS refuses a key outside `^[A-Za-z0-9:._-]{1,120}$` with a 422, and the Mac has no direct post, so the alert was lost (the paused-run alert's key carried the `+00:00` of a UTC timestamp: staff never got "LegBot runs have been paused"). `slack_alerts.safe_dedupe_key` replaces every other character with `-` and cuts to 120 inside `_post_to_route`, deterministically (the same alert keeps the same key, so CAMS's once-a-day dedupe still works). **Callers pass any text; do not sanitize at the call site or add a second rule** (a test scans every literal key, and one goes through `run_pause.alert_if_stale` to the route's body).
  Never raises; returns whether CAMS queued it or Slack accepted it. Via the route the channel comes from CAMS's own map. `source` (e.g. `"openstates_scrape.scrape_failure"`) names the
  caller in the log line. A missing token or a refused post logs `slack_alert_not_sent_no_token` /
  `slack_alert_failed` / `slack_alert_error` (with `source`) instead of a per-site event.
  **Tests can never send one (SYNC-148):** `tests/conftest.py` clears every alert variable (including `CAMS_API_TOKEN`), turns
  `dotenv.load_dotenv` into a no-op (a worktree inside the production folder used to find its `.env` and restore the route), and
  replaces `requests` inside `slack_alerts` with a stand-in whose `post` fails the test unless the test patched it
  (`ddp_sync.slack_alerts.requests.post` or `requests.post`). `tests/test_no_real_alerts_from_tests.py` pins all three. **Do not
  mock `post_alert` by clearing variables alone, and do not call `load_dotenv()` in a new test.**
- **`codebot_identity() -> dict`** (`slack_identity.py`) — the `username` / `icon_emoji` fields. Mirrors
  ddp-agents' `cams.slack_identity.identity_kwargs("codebot")` (this service can't import `cams`): same
  `CODEBOT_SLACK_USERNAME` / `CODEBOT_SLACK_ICON_EMOJI` variables, same defaults (`CodeBot`, `:robot_face:`), and an
  empty value means the default. Only `post_alert` should call it.
- **Why one function:** a payload with only `channel` and `text` makes Slack use the Slack app's own name, so the alert
  posts as **Agent Smith** instead of CodeBot. Setting the identity at each of six call sites fixed that once, but a
  seventh alert could copy the old payload; one function can't. `tests/test_slack_identity_alerts.py` **fails if any
  other module under `src/` contains the Slack post URL**.
- **Callers:** `_alert_scrape_failure`, `_alert_sustained_block`, `_alert_quiet_jurisdiction`
  (`pipelines/openstates_scrape.py`), `_alert_archive_failure` and the knowledge-base `_post_slack_alert`
  (`pipelines/openstates_archive.py`), `push_health_alert` (`pipelines/api_health_check.py`), the Wikipedia job's one end-of-run alert (`pipelines/wikipedia_descriptions.py`, SYNC-144).
- **Not covered:** alerts relayed through **Zapier webhooks** (`push_eval_alert`, the bio-sync and voatz-brevo
  summaries, `bill_org_sync`) never call `chat.postMessage`; their sender identity is set in the Zap, and the guard
  test does not see them.
- Needs the `chat:write.customize` scope on the Slack app; without it Slack ignores the two fields and the post still
  succeeds under the default name. On the Mac, `scripts/start-ddp-sync.sh` copies the two `CODEBOT_*` variables from
  `ddp-agents/.env` (PR #195). EC2 does not run that script: `infrastructure/render-env.sh` writes them from the
  `ddp-sync/credentials` secret's `codebot_slack_username` / `codebot_slack_icon_emoji` keys (SYNC-131), so the icon
  on EC2 is only as good as that secret.
- Mirrors in other repos: `ddp-open-states/lib/slack-alert.sh::post_slack_alert` (shell scripts) and the persona
  registry in ddp-agents (`cams/slack_identity.py`). Change a default name/icon/variable in one, change all three.
- **Merged 2026-10-06:** PRs #194 (identity), #195 (start script) and #196 (this single function). EC2 checked 2026-10-27 (SYNC-131): with the secret key set, a test alert posted under the name CodeBot
  in #automation-errors (read through the Slack API, which returns the name but no icon, so the picture was not checked there).

## Scheduler (`scheduler.py`)

- **`UpdateScheduler`** — APScheduler orchestrator. Singleton: `get_scheduler() -> UpdateScheduler | None`.
  - `start()` / `stop()`
  - `trigger_openstates_sync(force_all, webflow_only) -> dict` — manual bill sync
  - `trigger_bill_status_sync(all_sessions, jurisdiction) -> dict` — Flow 1 only
  - `_fetch_webflow_bills() -> list[dict]` — paginated Webflow CMS fetch (all bills)
  - `_run_daily_bill_sync() -> dict` — runs Flow 1 + Flow 2 based on `bill_sync` config block
- **`UpdateSchedulerFactory.get_instance()`** — singleton accessor

## Sync types (`sync/types.py`)

- **`ContentType`** enum — `BILL, LEGISLATOR, ORGANIZATION, WEBPAGE, TRAINING`
- **`SyncMode`** enum — `SINGLE, BATCH`
- **`SyncTarget`** enum — `ALL, WEBFLOW, PINECONE`
- **`SyncOptions`** — `content_type, mode, target, jurisdiction, limit, include_pdfs, include_openstates, all_sessions, slug, webflow_id, resume_task_id`
- **`SyncIdentifier`** — `slug, webflow_id, url`
- **`SyncResult`** — `success, items_processed, items_successful, items_failed, chunks_created, errors`

## Federal legislator cache (`sync/federal_legislator_cache.py`)

- **`FederalLegislatorCache`** — in-memory cache of 538 Congress members. `lookup_with_info(name) -> dict | None` — returns `{person_id, name, party, state}`. Used to enrich federal vote records with stable OpenStates person IDs. `refresh()` always fetches jurisdiction "us"; `_get_api_base_and_key("us") -> tuple[str, str, bool]` routes it to the local OpenStates replica instead of the public API when `"US"` is in `settings.ddp_openstates_jurisdictions` — mirrors `BillSyncService._get_api_base_and_key()` (SYNC-6/SYNC-8).

## Webflow API tokens (two, not interchangeable)

| Setting key | Scope | Used by |
|---|---|---|
| `webflow_api_token` | `cms:read cms:write` | All CMS PATCHes (bills, legislators, orgs) |
| `webflow_assets_read_write_key` | `assets:read assets:write` | Photo upload pipeline only |

Use `settings.webflow_scheduler_api_key` for scheduled write operations (has broader CMS write permissions than `webflow_votebot_api_key` which is read-mostly).

## Trigger endpoints (`api/routes/triggers.py`)

| Endpoint | Method | Description |
|---|---|---|
| `POST /trigger/bill-version-check` | Calls `scheduler.trigger_openstates_sync(force_all=False)` | Daily bill sync (Flow 1 + Flow 2) |
| `POST /trigger/bill-status-sync` | Calls `scheduler.trigger_bill_status_sync(...)` | Flow 1 only |
| `POST /trigger/legislator-bio-sync` | Calls `LegislatorBioPipeline.run(options)` | Bio + photo sync |
| `POST /trigger/knowledge-base-reconcile/{jurisdiction}` | Calls `knowledge_base_embedding.plan_reconcile(...)` in the background | SYNC-95 dry run of the reconcile pass; always read-only; result in the log |
| `POST /trigger/votebot-eval` | Calls `run_votebot_eval(...)` | Votebot evaluation run |
| `POST /trigger/webflow/{job}` | Runs webflow batch job by name | CMS batch jobs |
| `POST /trigger/verify-org-citations` | Calls `verify_org_citations(...)`, any number of items, one after another (SYNC-100). Synchronous by default; `background: true` (SYNC-106) answers 202 with a `run_id` and runs it in the background, one background run at a time (a second waits; a synchronous request is one citation and may overlap a background run, by design), recording progress in Redis (`ddp:verify_org_citations:run:*`, its own namespace, not the zombie-watchdog's) | Checks whether a cited page shows an organization holds a position on a bill and stores the answer, via `verify_and_store_position` (the same tail `find_bill_positions` research uses). The broker write is an upsert on (bill version, org, position, citation_url): a citation not on the bill is added, one that is has its verification updated, and an inconclusive answer never overwrites a settled row. For a manual batch, a visitor-flagged re-check, or a user-submitted citation. Costs one Claude call per item whether or not it was checked before |
| `GET /trigger/verify-org-citations/{run_id}` | Reads the Redis run record | SYNC-106: `status` (queued / running / finished / failed), `total`, `processed` (items handled in the order sent, so an interrupted run resumes by resending from there), outcome `counts`, timestamps, `error`; 404 if unknown; kept 7 days. A `running` record whose `updated_at` stops moving died with the process; nothing restarts it |
| `POST /trigger/slack-citations` | Runs `slack_citations.run_slack_citations_job(...)` once in the background (202) | SYNC-127: the nightly Slack #legislation pull, now, with the yaml `slack_citations` block as it stands (`mode: report_only` logs what it would send and writes nothing; `write` sends through `run_verify_org_citations_in_background`, so `GET /trigger/verify-org-citations/{run_id}` shows progress under the run id the `slack_citations_summary` log line names). 409 on a host whose `SLACK_CITATIONS_ENABLED` is off**With a JSON body `{since, until, limit?, mode?}` (SYNC-195): a one-off import of the citations posted from `since` through `until` (UTC days, both included), for a gap the nightly window never covered (the hand-sent batch ended 2026-10-07, the nightly `start_date` is 2026-10-19).** It reads that range instead of `_window`, takes its own `limit` (default: the yaml `max_citations_per_run`; 1 to 2000), and is **`report_only` unless the body says `"mode": "write"`** (even when the yaml says write). It runs on a copy of the yaml block, so `start_date` and `lookback_days` are never changed, and raises no age-out alert (nothing drops out of a window). The summary adds `window`, `bills` and `distinct_items` (the verification calls the batch can cost: the same citation in a bill's two threads is one). Handled messages are skipped, so sending the same range again continues where a capped run stopped. For a whole batch send an explicit `limit` above its size and read the report-only totals as complete only when `left_for_next_run` is 0. **Do not add a second manual import or edit `sync_schedule.yaml` for a one-off range.** No body: exactly as before. |
| `POST /trigger/wikipedia-descriptions` | Runs `wikipedia_descriptions.run_wikipedia_descriptions_job(...)` once in the background (202) | SYNC-144: a **dry run unless `dry_run=false`** (fetches Wikipedia and counts, sends nothing); `jurisdictions=wa,ut` and `limit=N` narrow it. 409 on a host whose `WIKIPEDIA_DESCRIPTIONS_ENABLED` is off |
| `POST /trigger/docker-cleanup` | Runs `docker_cleanup.run_docker_cleanup_job(settings.docker_prune_script, ...)` once in the background (202) | SYNC-119: ddp-agents' `deployment/scripts/docker-prune.sh` now, with the scheduled run's timeout and failure alert. 409 on a host whose `DOCKER_CLEANUP_ENABLED` is off |

## sync_schedule.yaml config blocks

Key config paths referenced in code (don't hardcode — always read from `self._sync_config`):

| Path | Default | Effect |
|---|---|---|
| `bill_sync.webflow_status.enabled` | `true` | Flow 1 on/off |
| `bill_sync.version_check.enabled` | `true` | Flow 2 (Pinecone) on/off |
| `openstates_archive.knowledge_base_embedding.enabled` | `false` in code, **`true` in the checked-in file since 2026-10-05**; WHO is the manifest's `enrollment.embedding` (SYNC-157, no yaml list) | SYNC-83 embedding hook on/off and enrolled jurisdictions; a host only acts if it also has `KNOWLEDGE_BASE_INDEX_NAME` |
| `openstates_archive.knowledge_base_embedding.backfill.blackout_start_utc` / `.blackout_end_utc` | `"04:45"` / `"07:00"` | SYNC-90 backfill pauses inside this UTC window (it was the 05:00 archive start, removed by SYNC-153; left as is until re-measured, plan open question 2) |
| `openstates_archive.bill_search_refresh.enabled` | `false` in code, **`true` in the checked-in file since 2026-10-05**; WHO is the manifest's `enrollment.search_refresh` (SYNC-157, no yaml list) | SYNC-87 bill-search refresh hook on/off and enrolled jurisdictions; a host only acts if it also has `RDS_OPENSTATES_API_BASE` and its key |
| `openstates_scrape.timing.fl` (no `sessions` key) | one run, no session argument | SYNC-130: FL's pipeline runs one scrape with no session argument, like every state without `sessions`, so the scraper scrapes every session marked `"active": True` in the scrapers image's `scrapers/fl/__init__.py` (each also needs its House `session_number` there). A new session is picked up when the image that activates it is deployed to Fargate (FL is cloud-owned); nothing here lists sessions. It used to loop over a hand-kept session list, and 2027 went unscraped for months. Two consequences: all active sessions share one incremental marker (`fl`), and FL's scraper skips bills whose last action predates it, so a session activated after its bills were filed gets those bills only on a full run (no marker) or when they move again; and a failing session stops the sessions after it in that run |
| `openstates_scrape.defaults` / `.timing.<state>` | weekly, Sunday, `"02:00"` / fl weekly, wa/usa/pa nightly in the checked-in file | SYNC-152: WHEN each scraped state runs (`state_timing`); WHO is the manifest. Replaces `primary` and `secondary.jurisdictions` |
| `slack_citations.*` | `enabled: true`, `mode: report_only`, `start_date`, `lookback_days: 30`, `thread_lookback_days: 730`, `max_citations_per_run: 200`, `sync_time_utc: "09:00"` | SYNC-127 nightly Slack pull; runs only where the host's `SLACK_CITATIONS_ENABLED=true` (default off) |
| `wikipedia_descriptions.*` | `enabled: true` (the host flag `WIKIPEDIA_DESCRIPTIONS_ENABLED`, default off, is the real switch), `day_of_month: 3`, `sync_time_utc: "05:00"`, `requests_per_second: 4`, `max_runtime_seconds: 7200`, `max_consecutive_failures: 10` | SYNC-144 monthly Wikipedia paragraph job (see its section) |
| `docker_cleanup.*` | `enabled: true`, `sync_time_utc: "06:30"` (finishes, timeout included, before the weekly launchd prune's Sunday 08:00), `timeout_seconds: 1800` | SYNC-119 nightly Docker cleanup (ddp-agents `docker-prune.sh`, path `DOCKER_PRUNE_SCRIPT`); runs only where the host's `DOCKER_CLEANUP_ENABLED=true` (default off; the Mac). The script owns every rule, its log and its own alert; the job adds the process-group timeout and a `post_alert` on a non-zero exit |
| `bill_version_check.max_updates_per_run` | `0` (unlimited) | Cap re-ingestions per run |
| `bill_version_check.skip_webflow_update` | `false` | Suppress Flow 1 writes |
| `rate_limit.requests_per_minute` | varies | Rate limiter config |
| `votebot_eval.thresholds.*` | see yaml | Regression detection thresholds |

---

## Discipline checklist for every new PLAN

Before sketching a new dataclass / service / helper:

1. **Grep first.** `grep -rn "class <Name>\|def <name>" src/ddp_sync/` and check this catalog.
2. **Check result types.** `VersionCheckResult`, `VersionSyncBatchResult`, `BillSyncResult`, `SyncBatchResult`, `IngestionResult` cover most pipeline return shapes. Don't add per-method result types.
3. **Check write paths.** `WebflowLookupService.update_bill_fields()` is the one Webflow PATCH primitive. Don't inline httpx calls to the Webflow API.
4. **Check Redis patterns.** `get_redis_store()` is the singleton. All methods no-op gracefully. Don't create new Redis clients.
5. **Check the rate limiter.** `RateLimitConfig.from_yaml()` + `RateLimiter` is the shared primitive. Don't add per-pipeline sleep loops.
6. **Check ingestion.** `IngestionPipeline.ingest_document()` is the one path to Pinecone. Don't call `VectorStoreService.upsert_documents()` directly from pipelines.
7. **Check document types.** New document types must be added to the table above AND to VoteBot's `VALID_RETRIEVAL_SOURCES` to avoid analytics warnings.

## What is running now: `services.activity` and `ddp-sync status` (SYNC-178)

`services/activity.py` is the ONE register of what this process is running: `start(run_id, kind, started_by=, ...)`,
`set_total`, `bill_started`, `bill_finished(outcome)`, `finish(outcome)`, `running()`, `recent()`. The session pipeline
(`run_legbot_pipeline`, which now takes `started_by`) reports each bill to it; every scheduled job registers itself through an
APScheduler listener (`scheduler_listener`, added in `UpdateScheduler.__init__`). It lives in memory (a run is alive exactly
while it is there) and mirrors to `ddp:activity:running` only so that `sweep_restart_leftovers()` (in `app.lifespan`, before
the scheduler starts) can show a run a restart killed as "stopped by a restart" in `ddp:activity:recent` (20 newest, 7 days).
Every Redis call fails open and never slows a run. `status_report.collect()` adds what ddp-sync already keeps (background
LegBot session runs, sync tasks, LegBot tasks in CAMS, in-flight Fargate jobs, the locks in `LOCK_PATTERNS`,
`scheduled_jobs()`, which `/schedule` also returns) and `format_text()` prints it for `ddp-sync status` (`cli.py`,
`scripts/ddp-sync`). Records are copied field by field: a LegBot task record can hold a broker token. **A new long-running
job reports to `activity`, and a new lock is added to `LOCK_PATTERNS`; do not add a second register or a second status
route.**
A staff single-bill run (`run_single_bill_full`, SYNC-203) registers as "LegBot single-bill run" (`started_by="trigger"`, `detail` = the bill's `gov_id`, "(dry run)" added for a dry run) and finishes on every exit including a crash or a cancelled request, so `ddp-sync status` lists it and says a restart is not safe while it works. Tests: `tests/test_sync_178_status.py`.

**No-progress alert for a LegBot session run (AGENTS-271).** Each entry also carries `last_progress_ts` (`activity.clock()`,
stamped by `start`, `bill_started`, `bill_finished` and `progress(run_id)`, which `_dispatch_artifact` calls whenever one
artifact finishes, written or failed). `run_legbot_pipeline` starts `_watch_no_progress` next to its bills: every 60 s, a run
with a bill in flight (`current` not empty; a run waiting for a slot behind another run is not quiet) and no stamp for
`NO_PROGRESS_ALERT_SECONDS` (600) sends ONE `post_alert(source="legbot.no_progress", dedupe_key="legbot_no_progress:<run id>")`
naming the run id, state, session, minutes and the bills in flight; after progress resumes, a later quiet stretch alerts again (CAMS may hold that repeat back for a day); a failed send is retried at the next check.
**Alert only: it never cancels or restarts anything** (the 1,800 s inference timeout still ends each wait). Why: 2026-11-26 a
Colima relink left two CAMS tasks at "running", both bill slots waited, nothing was written for 29 min 43 s and the run record's
`updated_at` kept moving. The run id is the pipeline's (`session_pipeline_run_start` log), not the background record's
`legbot-session-...` id. A constant, not a setting (Ramon can change it). **Do not add a second watcher or a second progress clock.**
Tests: `tests/test_agents_271_no_progress_alert.py`.

**Pause for LegBot runs (SYNC-212; `services/run_pause.py`, `ddp-sync pause` / `ddp-sync resume`).** One switch for all of this
process's LegBot session runs, so api-v3 or the broker can be rebuilt without LegBot reads failing (the 2026-11-29 08:58 UTC broker
recreate ended chunk 06: 19 x 502, three failed bills, breaker). While paused, `LegBotLine.acquire` queues even with a free place
and `release` hands a freed place to nobody (`LegBotLine.grant_waiting`, the one loop `release` and `resume` share), so no new bill
starts; a bill already holding a place finishes (nothing is cancelled or failed); the reads a run makes before its first bill
reaches a line go through `run_pause.light_read` (the candidate list and the polled ids in `run_legbot_pipeline`, the stale list
in `bill_artifact_redo`) and wait too. `resume` wakes the lines and the waiting reads in their normal order (polled first, runs
take turns: `LegBotLine`'s order is untouched), in the same process. `run_pause.pause_state()` is `running`, `pausing` (some
place is held or a read is running; `held` counts them, `waiting` counts the queued bills) or `paused` (none is). `ddp-sync status`
shows it first (SYNC-269: `LegBot runs: PAUSING|PAUSED since <UTC> (<age>) by <who>, reason: <why>`, or `LegBot runs: not paused`; a record
missing a field prints "unknown" / "?", never "None"; `status --json` carries the same as `pause`, straight from `pause_state()`, so
there is no second pause reader and the status never writes the switch); **SYNC-271:** while the do-not-resume marker (SYNC-211) is set it adds ONE line right under the pause line (`no-resume is set (since <UTC>, expires <UTC> (in Nm)): ...; `ddp-sync no-resume --clear` withdraws it`; nothing is printed when it is not set; the marker stores when it was set, not by whom) and `status --json` carries `no_resume` (`{set: false}`, `{set: true, set_at, expires_at, expires_in_s}`, or `{set: null}` when Redis could not be read, which is also named under `unreadable`); `status_report._no_resume` is the one reader (a GET and a TTL, like `_locks`), it never writes or clears the marker, and the 6 h expiry and the writers are untouched, and "Safe to rebuild api-v3 or the broker" is yes only when `paused`. HTTP: `POST /ddp-sync/v1/pause` (`{by, reason}`)
and `POST /ddp-sync/v1/resume`, behind the API key like `/status`; `by` and `reason` are one-line text. **Kept in Redis:** ONE key
(`ddp:run_pause`: who, when, why), read by `run_pause.restore()` in `app.lifespan` right after the Redis connect and again in
`reconnect_until_available`, before any run can be accepted, so a restart does not end a pause (a run resumed after a restart,
SYNC-211, waits behind it). A Redis that cannot save still pauses this process and says `saved: false`; a resume whose key cannot
be cleared says `cleared: false` (a restart would pause again until `resume` is sent once more); an unreadable record restores
as a pause by "unknown". **One alert** (`post_alert(source="legbot.run_paused", dedupe_key="legbot_run_paused:<paused_at>")`)
when a pause is older than `RUN_PAUSE_ALERT_AFTER_SECONDS` (`run_pause_alert_after_seconds`, default 7200; 0 = never), checked on
the background run's 60 s heartbeat in `run_session_pipeline_in_background`, which keeps beating while its bills wait; alert only,
nothing is resumed. AGENTS-271's watcher needs no change: a bill waiting for a place is not in `current`, so a paused run is quiet,
not stuck. **Not held by a pause:** a staff single-bill run (it bypasses the lines by design), scheduled jobs, scrapes, the
post-archive embedding hook, and CAMS tasks already running (they finish); `ddp-sync status` says so. **Do not add a second pause
switch, a per-run pause or a second Redis key for it:** anything that must wait for a pause goes through a `LegBotLine` or
`run_pause.light_read`. Tests: `tests/test_sync_212_pause_legbot_runs.py`.

**SYNC-272: `ddp-sync pause --run <id>` / `resume --run <id>` hold ONE background LegBot session run (`run_pause.hold_run` / `release_run` / `is_run_held`; `scraper_triggered_legbot.hold_session_run`; routes `POST /ddp-sync/v1/session-runs/<id>/hold` and `/release`).** The hold is a set (`_held_runs`) in `run_pause.py`, next to the global pause, saved as ONE Redis hash (`ddp:run_holds`: run id -> who/when/why) and re-read by `run_pause.restore()`; it is **not a second pause switch**: it is read at the one place bills get places. `LegBotLine.acquire` queues a held run's bill (a queue of held bills alone does not block another run's, `_grantable_waiting`), `LegBotLine._next` skips held runs, so a freed place goes to another run and the held run starts no new bill; in-flight bills finish and nothing is cancelled. `release_run` calls `grant_waiting()` on every line; the global `resume()` also does, and `_next` still skips held runs, so the global resume does NOT release a hold; the global pause still wins. A run's end (`run_session_pipeline_in_background`, a kill, `stop_previous_process_session_runs` marking it lost) releases its hold; a shutdown keeps it for the restart. `pause_state()` carries `held_runs` (only while any), `status` prints `HELD by ...` under the run. Not held: the run's pre-bill `light_read`s, its heartbeat and its session lock. **Do not add** a per-run pause flag elsewhere, a cache of held runs, or a hold-too-long alert (not asked for). Tests: `tests/test_sync_272_hold_one_run.py`.

**SYNC-268: `ddp-sync kill <run_id>` ends ONE background LegBot session run (`scraper_triggered_legbot.cancel_session_run`; route `POST /ddp-sync/v1/session-runs/<run_id>/kill`, `{by, reason}`, API key like `pause`).** A running background run is found in ONE place, `_ACTIVE_RUNS` (run id -> its asyncio task, set by `run_session_pipeline_in_background`, which both the route and a SYNC-211 resume go through). A kill records the request in `_CANCEL_REQUESTS`, then `task.cancel()`s the run: a run waiting in `run_pause.light_read` or at a `LegBotLine` place is woken by the cancel (both already handled `CancelledError`), so it works with the pause on, resumes nothing and is **not a second pause switch**; the pipeline's own `finally` stops its bills and releases the session lock (fenced); the run writes its record `cancelled` (`cancelled_by`, `cancelled_at`, `cancel_reason`, `error` = "cancelled by X: why") and returns. A cancel that is not a kill (a shutdown) is re-raised as before. **`cancelled` is in `SESSION_RUN_FINAL`**, so `session_run_as_read` never turns it into `lost` and `stop_previous_process_session_runs` (which only touches `queued`/`running`) never resumes it. A kill with no task in this process (not started yet, or a record whose process is gone) writes the record directly, and a not-yet-started run sees the request and ends. Bills in flight are stopped with the run (their CAMS tasks finish unattended, as at a restart); finished bills keep their stored results. The run registers before its first await and keeps the registration until it has stopped its heartbeat, and a kill request still present when it ends (also during its last save) wins over its result, so a kill is never lost to a race; one ddp-sync process serves the route and runs the background runs, so the registry is the whole truth. `_mark_cancelled` is the one place a record becomes `cancelled`. Answers: `cancelled`, `cancelling` (a bill had not stopped after `CANCEL_WAIT_SECONDS`, 30; the run still ends `cancelled`; the CLI exits 0), 404 unknown, 409 already ended. Not changed: the hand-off rule (SYNC-243), the pause (SYNC-212), the resume rules (SYNC-211). **Do not add** a second registry of runs, a per-run pause flag or a kill that deletes stored results. Tests: `tests/test_sync_268_kill_session_run.py`.
**SYNC-274: `ddp-sync kill <id>` ends ANY run ddp-sync can end, on the Mac and on EC2 (`pipelines/run_kill.py`, the same route and CLI as SYNC-268: `POST /ddp-sync/v1/session-runs/<id>/kill`).** The id is (in this order) a LegBot background session run (SYNC-268, unchanged); a persisted in-flight job of `inflight_fargate_jobs`: a scrape's cloud run id (`<state>-<hex>`), or the ARN / short id of a Fargate task ddp-sync launched for a scrape, load, archive, unmatched-voter check or people refresh; or a bare state code (`mi`) whose pipeline is running in this process. Anything else answers 404 and touches nothing. For a scrape/load/archive job or a state: (1) that state's pipeline records are cleared FIRST (a restart then resumes nothing: SYNC-208/210), (2) the pipeline's task is cancelled (`run_state_pipeline` runs its body as a task of its own and registers it in `run_kill`; no further session entry starts; the archive and LegBot hand-off do not run; its state lock is freed by the same `async with`; a cancel that is not the kill's, a shutdown, still propagates), (3) every task ARN of those records is stopped with ECS `stop_task` (best effort, one line each in the answer), (4) the status record `openstates_scrape_<state>` reads `cancelled` with `cancelled_by`, `cancel_reason`, `cancelled_at` (a kill with no pipeline here writes it itself). The unmatched-voter check and the people refresh end only their own task and record. Not covered: a Fargate task ddp-sync did not persist (backfill/trial tasks have no in-flight record) answers 404; and Redis being down hides the in-flight records (only a bare state code works then). Do not add a second kill path: extend `run_kill.kill_run`. **Second PR of SYNC-274: `ddp-sync pause` and `ddp-sync no-resume` apply to every kind of run.** Pause: `run_pause.gate(label)` is awaited at the start of each session entry of a state's pipeline (`openstates_scrape._run_state_pipeline_locked`) and at the start of every archive attempt (`openstates_archive._archive_with_retry`, so also each retry): while paused, no new scrape entry and no archive starts (the pipeline waits holding its state lock; a task already launched finishes; nothing is cancelled); `resume` wakes it; it shows as `pipelines_waiting` in `pause_state()` and `ddp-sync status`; a waiting step sends the stale-pause reminder itself (`alert_if_stale`, every `GATE_CHECK_SECONDS`), which before only a LegBot run's heartbeat did. No-resume: the LegBot start-up sweep reads and consumes the marker first and now remembers it (`scraper_triggered_legbot.no_resume_seen()`); `cloud_scrape_trigger.reconcile_inflight_fargate_jobs` then resumes NO persisted scrape, load, archive, unmatched-voter or people-refresh job: each record is cleared, its Fargate tasks stopped (`run_kill.stop_records_tasks`) and the state's status record written `cancelled` (`cancelled_by: no-resume`). Do not add a second pause switch or a second marker: extend `gate` and the reconcile.

**SYNC-179: start-up also ends the previous process's background LegBot session runs.** `scraper_triggered_legbot.stop_previous_process_session_runs()` (in `app.lifespan` before the scheduler, and on a late Redis connect in `reconnect_until_available`) marks every session-run record still `queued`/`running` as `lost` with error `RESTART_STOPPED_ERROR` ("stopped by a restart") and deletes every `ddp_sync:scraper_triggered_legbot:lock:*`, like SYNC-153's `clear_state_locks` for the pipeline locks: only this process takes those locks and writes those records. Before it, a restart left them "running" (and "Safe to restart: NO") for up to 10 minutes and the lock held until its TTL, so a resend was refused "already running". **A new lock or run record that dies with the process gets the same start-up clean-up, next to these.**

**SYNC-211: a background LegBot session run survives a restart: its request is saved in its record and the run is started AGAIN at start-up.** The record (`ddp:legbot_session:run:<id>`, `RedisStore.set_legbot_session_run`) now holds `request` (`scraper_triggered_legbot.session_run_request`: artifact types, the flags, `limit`, the caller's bill list, `require_trigger_enabled`, and `environment`, the "dev"/"prod" label of `X-DDP-Environment`; **never a token or an address**, the broker target is looked up again from this host's settings by that label through the route's own `_resolve_batch_broker_target`) and `resume_count`. The route writes it with the record before the 202 and passes the same record to `run_session_pipeline_in_background(..., record=)`, so the run's records (heartbeat, final) keep it. In `stop_previous_process_session_runs()` (still called from `app.lifespan` and the late-Redis path; the lifespan is unchanged) each `queued`/`running` record is now either **resumed**, under its **same run id** (so `ddp-sync status`, EC2's poller `_wait_for_mac_run`, which polls GET by that id and stops only on a final status, and whoever started the run keep following one run; the record is written `running`, `resume_count` + 1, `resumed_at`, **before** the run starts, so it never reads `lost` in between) with the session lock taken again by the normal wrapper, or marked `lost` as before, with `resume_refused` saying why: `do_not_resume_marker`, `resuming_is_off`, `resume_cap_reached`, a dry run, a bill list over `RESUME_MAX_BILL_CANDIDATES` (2,000: it is kept in the record, which every heartbeat rewrites), or `cannot_resume: ...` (the broker target is not configured on this host). A record with no saved request (written before SYNC-211) or with another `version` is `lost` exactly as under SYNC-179, with no reason. **Nothing in memory is restored**: a run started again re-reads the broker, whose coverage check skips covered artifacts and whose policy_statement work list offers only statements with no match row; only the bills in flight at the restart (about 1 or 2) are done again, and their CAMS tasks finish unattended. **Cap:** `LEGBOT_SESSION_RESUME_MAX` (`legbot_session_resume_max`, default 2, 0 = off, blank/garbage/negative falls back to 2 with a warning, like SYNC-196's setting): the restart after the cap marks the run `lost` and sends ONE alert (`post_alert(source="legbot_session.resume_cap", dedupe_key="legbot_session_resume_cap:<run id>")`), so a run that keeps taking ddp-sync down is not brought back for ever. **Do-not-resume marker** (a restart meant to STOP the runs): `ddp-sync no-resume` (POST `/ddp-sync/v1/session-runs/no-resume`; `--clear` = DELETE) sets Redis `ddp:legbot_session:no_resume` (6 h expiry); the next start-up reads it **once** and deletes it; if Redis cannot be read at that moment the answer is "do not resume". `ddp-sync status` says which runs a restart would start again ("would resume") and shows `resumed N time(s)` and `[not resumed: <reason>]`. **Not resumed ever:** dry runs, finished runs (`completed`/`partial`/`failed`/`lost`), staff single-bill runs (they are not background session runs). **Do not add** a second store for the request, a progress cursor in Redis (the broker is the progress record), or a resume path that mints a new run id.

**SYNC-276: a restart while ddp-sync is PAUSED does not count against the resume cap (Ramon 2026-12-19: "just make it simple").** The cap (`LEGBOT_SESSION_RESUME_MAX`, 2, unchanged) stops a crash loop; a person's pause, pull, restart, resume is not one (the NJ run was lost at the third planned deploy in 3 days). In `stop_previous_process_session_runs` the scan reads `run_pause.is_paused()` (the saved pause is restored by `run_pause.restore()` before the scan, in `app.lifespan` and in `reconnect_until_available` alike; **no second pause reader**): paused = each resumed run keeps `resume_count`, bumps `paused_resume_count` (display only) and is not stopped by the cap (a run already at the limit is resumed too); unpaused = exactly SYNC-211. `no-resume`, dry runs, not-resumable and the other refusals still apply while paused. `ddp-sync status` prints `resumed N time(s) after a restart (counted C of cap; P while paused)`. Tradeoff: a crash while paused is not counted either (the pause survives it), accepted because a paused ddp-sync starts no new bills. The README "Restarting ddp-sync safely" section is the written rule. **Do not add** a clean-shutdown marker, a time window or a progress credit (tried in the first version of this PR and dropped as too complicated), or a cap read from `paused_resume_count`. Tests: `tests/test_sync_276_paused_restart_not_counted.py`.

**SYNC-243: the post-archive LegBot hand-off takes only sessions that start in 2027 or later or have not ended yet.** In `pipelines/openstates_archive.py`, `_maybe_trigger_legbot_for_archive` passes what `resolve_touched_sessions` returned through `_sessions_worth_handing_to_legbot(jurisdiction, codes)` ONCE, before BOTH hand-off paths (in-process `trigger_scraper_session_pipeline` on the Mac, `_trigger_legbot_session_via_mac_wireguard` on EC2). Why: a full re-archive of a finished session touches every bill, so the whole old session was handed to LegBot (2026-12-05: RI 2026 with 3,016 bills, US 119 with 20,371, MI 2025-26 with 4,381). The rule (`_session_is_open_for_legbot`): keep when `start_date` is in 2027 or later, or `end_date` is blank, or `end_date` is today or later (`_today_utc()`, the one clock, patched in tests). Dates are api-v3's own session list read by the existing `OpenStatesSource.fetch_jurisdiction` (`LegislativeSession.start_date/end_date`), never the scraper's active flag. **Fails closed:** a session missing from the list, a list that cannot be fetched, or an end date that is not a date is dropped and logged at ERROR (`archiver_triggered_legbot_session_dropped_dates_unreadable`); a finished session is one INFO line (`..._dropped_finished`) naming jurisdiction and session code. A person can still start a dropped session on purpose (below). **Not filtered, on purpose:** `POST /trigger/bill-artifact-generation` and `trigger_scraper_session_pipeline`: a person names the session there; only the archive hook picks sessions by itself. **Do not add** a setting, a state test, a second session-date reader or a copy of this rule at another call site. Tests: `tests/test_sync_243_legbot_handoff_session_filter.py`.
