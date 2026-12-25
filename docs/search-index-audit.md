# Search index audit runbook (SYNC-295)

`scripts/audit_search_index.py` answers one question per state: **do the records we keep (Redis) and the vectors really stored in
the knowledge-base index still agree?** It is READ ONLY and prints counts only. Design and the reuse list: `primitives.md`,
"Search index audit".

Who runs it: the production agent, on a request from the `notes/ops-handoff` branch that Ramon has approved. Nobody runs it
from a dev checkout, and nothing in it needs, or may be given, a go for any write. Reads cost money (read units), so a run
never starts without `--max-read-calls`.

## What it compares

| Level | Compares | Where |
| --- | --- | --- |
| 1 | api-v3's embedding ledger with the version records: `missing_documents`, `changed_documents`, `orphan_documents` | `ledger_findings`, the code the ledger pass and the route dry run use, from the same read |
| 2 | each recorded document with its vectors: `missing_vectors`, `untracked_vectors`, `stale_vectors` | this script |
| 3 | the organizations ddp-broker-py lists with `organization:<id>` records and vectors (`--organizations`) | this script |

Vector ids it checks (read from `knowledge_base_embedding` and `ingestion/pipeline.py`, and proved by a test that runs the real
embedder): `bill-text:<ocd_bill_id>:<document_id>-chunk-<n>` for n below the record's `chunks`,
`bill-version-diff:<ocd_bill_id>:<document_id>-chunk-<n>` for n below `diff_chunks`, `organization:<id>-chunk-<n>` for n below the
organization record's `chunks`. `<ocd_bill_id>` is the bare id the ledger uses.

* **missing**: a vector the record says exists and an exact-id fetch does not return.
* **untracked**: a vector under `bill-text:<bill>:` or `bill-version-diff:<bill>:` (list by prefix, every listed bill) that no
  record accounts for, such as a chunk past the recorded count or a document nobody recorded. A recorded document api-v3 no longer
  lists (an orphan) still has recorded vectors: it counts as `orphan_documents`, not as untracked.
* **stale**: a stored vector whose metadata disagrees with its record: `document_type`, `document_id`, `bill_id`, `jurisdiction`
  (the state upper-case), `chunk_index`, and `content_hash` against the record's `text_hash` / `diff_hash` (the vector carries the
  same sha256 prefix of the text it was made from, so a changed text shows here without the text being read). The JSON output
  has the count per field (`stale_by_field`). A vector from before the writer stamped `content_hash` would show as stale on that
  field only: say so, do not treat it as damage.
* **Limit of untracked:** it is found per listed bill, by that bill's two prefixes (ids have no state prefix, so a state cannot be
  listed as a whole). A vector of a bill that is neither in the state's listing nor anywhere in the index's recorded bills cannot be
  found this way; the bills that are recorded but no longer listed are the orphans of level 1. A partial listing
  (`listing_complete` false) is shown in its own column and the pass line requires it true.
* Not checked: that the vector's embedding values match its text (no text is read, nothing is embedded).

## How to run (prod agent, approved request only)

1. `.venv/bin/python scripts/audit_search_index.py --state <code> --plan` (or `--all-states --plan`). No vector-store call:
   it reads api-v3 and Redis and prints, per state, bills, recorded documents, vectors expected, fetch calls, list calls, read
   units and seconds, smallest state first. The units and seconds are estimates (see "Cost" below).
2. First real run, small state, sampled: `--state <smallest> --max-bills 20 --max-read-calls 300`. Compare `read_calls` and
   `read_units` in the output with the plan, and put the measured figures in the report.
3. Then one state at a time, smallest first, `--max-read-calls` set from the plan with a margin. `--all-states` does the same
   in one command (sizes first, then the states in that order, stopping at the budget); prefer a state at a time for the big
   ones. The US is last: expect tens of thousands of read calls.
4. `--organizations` (level 3) is separate and cheap: one fetch per 100 organization vectors and a listing of the `organization:`
   prefix. It also SCANs Redis for `ddp:bill_version:organization:*` (read only, incremental).
5. Quiet window only: not 05:00 to 07:00 UTC, not within 20 minutes of 03:00 UTC, not during a speed test, not while that state's
   scrape, archive, embedding or walk is in flight (the audit does not take the state lock: a run in flight changes records and
   vectors between the two reads and would show false differences).

`--format json` prints one object (states, total, organizations); the default is a TSV table with a TOTAL row. Progress goes to
stderr. Exit status: 0 audited to the end, 1 an input could not be read or a state failed, 2 stopped on `--max-read-calls`
(the counts then cover only `bills_audited` of `bills_listed`; `complete` is false).

## The pass line

Per state: `missing_vectors 0`, `untracked_vectors 0`, `stale_vectors 0`, and the level-1 columns `missing_documents 0`,
`changed_documents 0`, `orphan_documents 0`, with `complete` true and `listing_complete` true. Organizations: `missing_vectors 0`,
`untracked_vectors 0`, `stale_vectors 0`, `recorded_not_listed 0`.

Known exceptions until their own production steps are done (they are not faults of the audit):

* `orphan_documents` above 0 in the 11 states pending Ramon's orphan batch (AL, NH, SC, UT, US, AZ, WA, MI, VA, NJ, AR);
* New Mexico (re-key: run on v240 first, then the orphan deletion): its numbers are read and reported, not judged;
* NH's 243 notice documents pending their real-text embed: `changed_documents` 243 until then.

Report one table (state by the TSV columns) and a list of every state that misses the pass line, with the column and why.

## Cost (an estimate until a first run measures it)

Reads are billed in read units. The plan assumes a fetch costs 1 unit per 10 vectors (at least 1), a list call about 1, and 0.15 s
per call; the run reports the units the store itself says it used (`read_units`, empty when the client does not report them).
Calls per state are about: `2 x bills` (two prefixes per bill, more when a prefix holds over 100 ids) plus `vectors / 100`
(fetches). A state of 19 bills is under 100 calls; one of 40,000 bills (the US) is over 80,000 list calls plus the fetches.

## What it will never do

Write, delete, update, create or configure anything. Enforced three ways: the vector store and Redis are reached only through
two small classes that call `fetch` / `list_paginated` and `mget` / `scan_iter`; the index is opened with `describe_index` and the
host (never `VectorStoreService.index`, which creates a missing index), and the legacy index is refused; and
`tests/test_sync_295_search_index_audit.py` fails if either file names a write method or a write helper, and runs the audit
against stores that raise on every other call.
