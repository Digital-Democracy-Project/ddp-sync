"""SYNC-295: the READ-ONLY search index audit. Does what we recorded still match the vectors that are really stored?

Three things are compared, and this module is the only place that compares the last two:

1. documents (api-v3's embedding ledger) against the version records in Redis: `ledger_findings`, reused as it is;
2. the version records against the vectors in the knowledge-base index: for every recorded document, do the vectors
   `bill-text:<ocd_bill_id>:<document_id>-chunk-<n>` (n below `chunks`) and `bill-version-diff:<ocd_bill_id>:<document_id>-chunk-<n>`
   (n below `diff_chunks`) exist (exact-id fetch), does their metadata still say what the record says, and is there any vector
   under a bill's two prefixes that no record accounts for (list by prefix)?
3. organizations (SYNC-91): `organization:<broker id>-chunk-<n>` against `ddp:bill_version:organization:<id>`.

READ ONLY, by construction rather than by care:

* The vector store is reached only through `ReadOnlyVectors`, which holds the index handle privately and calls exactly
  `fetch` and `list_paginated` on it. It is built with `Pinecone.describe_index` + `Pinecone.Index(host=...)`, never with
  `VectorStoreService.index` (that property CREATES a missing index) and never with `VectorStoreService.delete`, an embedder or
  an ingestion pipeline.
* Redis is reached only through `ReadOnlyRecords`: MGET and SCAN_ITER (and PING at connect). No RedisStore (its helpers can
  PERSIST a key), no set, no expire.
* `tests/test_sync_295_search_index_audit.py` fails if this module or the script names a write method, and runs the whole audit
  against fakes that raise on anything but the read calls.

Counts only: nothing here returns or prints a bill id, a document text, an address, a host or an index name.
`text_hash` cannot be recomputed here (the text is not read), but a vector carries the hash of what it was made from as the
metadata key `content_hash` (`IngestionPipeline._hash_content`, the same sha256[:16] as `content_hash()` in
`knowledge_base_embedding`), so a recorded hash that disagrees with its vector's is counted as stale metadata.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator

import structlog

from ddp_sync.config import SyncSettings, knowledge_base_settings
from ddp_sync.pipelines.knowledge_base_embedding import (
    CACHE_SCHEMA,
    DOCUMENT_TYPE_DIFF,
    DOCUMENT_TYPE_TEXT,
    bills_in_sessions,
    diff_document_key,
    ledger_findings,
    session_scope,
    text_document_key,
)
from ddp_sync.pipelines.knowledge_base_entities import DOCUMENT_TYPE_ORGANIZATION, ORG_PAGE_SIZE, organization_key
from ddp_sync.services import broker_client, local_openstates_client
from ddp_sync.services.broker_client import BrokerClientError
from ddp_sync.services.redis_store import BILL_VERSION_PREFIX

logger = structlog.get_logger()

FETCH_BATCH = 100  # ids per fetch call: the vector store allows more, 100 keeps a response (with its values) small
LIST_PAGE = 100  # the most ids one list call returns (the client's own limit)
ORGANIZATION_RECORD_PREFIX = f"{BILL_VERSION_PREFIX}organization:"
ORGANIZATION_VECTOR_PREFIX = "organization:"

# The cost model of --plan. ASSUMPTIONS, not measurements: a first run on one small state replaces them with the numbers the
# run itself reports (`read_calls`, `read_units`). Per the vector store's published pricing a fetch costs 1 read unit per 10
# vectors (at least 1) and a list call about 1; the seconds per call is a guess.
FETCH_VECTORS_PER_READ_UNIT = 10
ASSUMED_SECONDS_PER_CALL = 0.15


class ReadBudgetExhausted(Exception):
    """The run's `--max-read-calls` is spent: the audit stops cleanly and says so."""


class AuditInputError(Exception):
    """An input the audit needs could not be read (api-v3, the broker, Redis); the reason is a short code, never a message."""


# -- the two read-only doors ---------------------------------------------------------------------------------------------


class ReadOnlyVectors:
    """The only way this audit reaches the vector store. Holds the index handle privately and calls `fetch` and
    `list_paginated` on it, nothing else; every call spends from a hard budget first, so a run can never exceed it."""

    def __init__(self, index: Any, namespace: str, *, max_read_calls: int):
        self._index = index
        self._namespace = namespace
        self._max = max_read_calls
        self.calls = 0
        self.read_units = 0

    def _spend(self) -> None:
        if self.calls >= self._max:
            raise ReadBudgetExhausted()
        self.calls += 1

    def _note(self, response: Any) -> None:
        units = getattr(getattr(response, "usage", None), "read_units", None)
        if isinstance(units, int):
            self.read_units += units

    def fetch(self, ids: list[str]) -> dict[str, dict]:
        """`{id: metadata}` for the ids the store holds (an id it does not hold is simply absent)."""
        self._spend()
        response = self._index.fetch(ids=ids, namespace=self._namespace)
        self._note(response)
        return {vid: dict(getattr(vec, "metadata", None) or {}) for vid, vec in (response.vectors or {}).items()}

    def list_ids(self, prefix: str) -> Iterator[str]:
        """Every vector id that starts with `prefix`, a page of up to `LIST_PAGE` per call."""
        token = None
        while True:
            self._spend()
            page = self._index.list_paginated(prefix=prefix, limit=LIST_PAGE, pagination_token=token, namespace=self._namespace)
            self._note(page)
            for item in page.vectors or []:
                yield item.id
            pagination = getattr(page, "pagination", None)
            token = getattr(pagination, "next", None) if pagination else None
            if not token:
                return


class ReadOnlyRecords:
    """The only way this audit reaches Redis: MGET of record keys and SCAN_ITER of a key pattern."""

    def __init__(self, client: Any):
        self._client = client

    async def get_many(self, keys: list[str]) -> list[dict | None]:
        """The parsed JSON object under each key, None for a missing, unparsable or non-object value. Raises on a Redis error
        (an outage must never read as "nothing is recorded")."""
        import json

        out: list[dict | None] = []
        for start in range(0, len(keys), 1000):
            for raw in await self._client.mget(keys[start:start + 1000]):
                try:
                    value = json.loads(raw) if raw else None
                except ValueError:
                    value = None
                out.append(value if isinstance(value, dict) else None)
        return out

    async def scan(self, pattern: str) -> list[str]:
        return [key async for key in self._client.scan_iter(match=pattern, count=1000)]


def open_read_only_vectors(settings: SyncSettings, *, max_read_calls: int) -> ReadOnlyVectors:
    """The knowledge-base index (never the legacy one: `knowledge_base_settings` refuses it), opened without any create."""
    kb = knowledge_base_settings(settings)
    from pinecone import Pinecone

    client = Pinecone(api_key=kb.pinecone_api_key)
    host = client.describe_index(kb.pinecone_index_name).host
    return ReadOnlyVectors(client.Index(host=host), kb.pinecone_namespace, max_read_calls=max_read_calls)


async def open_read_only_records(settings: SyncSettings) -> ReadOnlyRecords:
    import redis.asyncio as aioredis

    client = aioredis.from_url(settings.redis_url, decode_responses=True)
    await client.ping()
    return ReadOnlyRecords(client)


# -- what the records say should exist -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Expected:
    """One vector the record says exists: the metadata its record says it must carry."""

    fields: tuple[tuple[str, Any], ...]


def _count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def recorded_documents(record: dict | None) -> dict[str, dict]:
    """`{archived document id: its record entry}` of a bill's version record (empty for no record or another schema)."""
    if not isinstance(record, dict) or record.get("schema") != CACHE_SCHEMA:
        return {}
    documents = record.get("documents")
    if not isinstance(documents, dict):
        return {}
    return {str(aid): entry for aid, entry in documents.items() if isinstance(entry, dict)}


def expected_for_bill(ocd_bill_id: str, record: dict | None, jurisdiction: str) -> dict[str, Expected]:
    """`{vector id: Expected}` for every recorded document of one bill, ORPHANS INCLUDED: a recorded document api-v3 no
    longer lists still has its vectors until the orphan batch removes them, and they are tracked, not untracked."""
    out: dict[str, Expected] = {}
    for aid, entry in recorded_documents(record).items():
        for doc_type, key_fn, count_field, hash_field in (
            (DOCUMENT_TYPE_TEXT, text_document_key, "chunks", "text_hash"),
            (DOCUMENT_TYPE_DIFF, diff_document_key, "diff_chunks", "diff_hash"),
        ):
            key = key_fn(ocd_bill_id, aid)
            recorded_hash = entry.get(hash_field)
            for n in range(_count(entry.get(count_field))):
                fields: list[tuple[str, Any]] = [
                    ("document_type", doc_type), ("document_id", aid), ("bill_id", ocd_bill_id),
                    ("jurisdiction", jurisdiction.upper()), ("chunk_index", n),
                ]
                if isinstance(recorded_hash, str) and recorded_hash:
                    fields.append(("content_hash", recorded_hash))
                out[f"{key}-chunk-{n}"] = Expected(tuple(fields))
    return out


def _same(found: Any, wanted: Any) -> bool:
    if isinstance(wanted, int):  # a number comes back from the store as a float
        try:
            return float(found) == wanted
        except (TypeError, ValueError):
            return False
    return found is not None and str(found) == str(wanted)


def disagreements(metadata: dict, expected: Expected) -> list[str]:
    """The metadata keys on which a stored vector disagrees with its record (a missing key disagrees)."""
    return [name for name, wanted in expected.fields if not _same(metadata.get(name), wanted)]


# -- the work shared by bills and organizations --------------------------------------------------------------------------


@dataclass
class Tally:
    expected: int = 0
    found: int = 0
    untracked: int = 0
    stale: int = 0
    stale_by_field: Counter = field(default_factory=Counter)

    def add(self, other: "Tally") -> None:
        self.expected += other.expected
        self.found += other.found
        self.untracked += other.untracked
        self.stale += other.stale
        self.stale_by_field += other.stale_by_field

    @property
    def missing(self) -> int:
        return self.expected - self.found


def compare_fetched(expected: dict[str, Expected], vectors: ReadOnlyVectors) -> Tally:
    """Fetch every expected id (FETCH_BATCH per call) and count the ones present and the ones whose metadata disagrees."""
    tally = Tally(expected=len(expected))
    ids = list(expected)
    for start in range(0, len(ids), FETCH_BATCH):
        batch = ids[start:start + FETCH_BATCH]
        for vid, metadata in vectors.fetch(batch).items():
            if vid not in expected:  # the store answered with an id nobody asked for: not ours to count
                continue
            tally.found += 1
            bad = disagreements(metadata, expected[vid])
            if bad:
                tally.stale += 1
                for name in bad:
                    tally.stale_by_field[name] += 1
    return tally


def count_untracked(prefixes: list[str], expected_ids: set[str], vectors: ReadOnlyVectors) -> int:
    return sum(1 for prefix in prefixes for vid in vectors.list_ids(prefix) if vid not in expected_ids)


# -- bills (level 2) -----------------------------------------------------------------------------------------------------


@dataclass
class StateInputs:
    state: str
    ledger: dict[str, dict[str, str | None]]  # the bills in scope (after any session limit and sample)
    listing_complete: bool
    bills_listed: int  # in the state's listed set, before any `--max-bills` sample
    records: dict[str, dict | None]


async def load_state_inputs(
    state: str, records: ReadOnlyRecords, *, api_base: str, api_key: str, root: str, max_bills: int | None = None
) -> StateInputs:
    """api-v3's ledger of one state, limited to the manifest's `embedding_sessions` exactly as the ledger pass is
    (`session_scope`, `bills_in_sessions`), and the version record of each listed bill. Reads only."""
    sessions = session_scope(state, root)
    allowed = None
    if sessions is not None:
        allowed = await bills_in_sessions(state, sessions, api_base=api_base, api_key=api_key)
        if allowed is None:
            raise AuditInputError("session_scope_unreadable")
    listed = await local_openstates_client.list_embedding_ledger(state, api_base=api_base, api_key=api_key)
    if listed is None:
        raise AuditInputError("ledger_unreadable")
    ledger, complete = listed
    if allowed is not None:
        ledger = {i: docs for i, docs in ledger.items() if i in allowed}
    ids = sorted(ledger)
    total = len(ids)
    if max_bills is not None:
        ids = ids[:max_bills]
    values = await records.get_many([BILL_VERSION_PREFIX + i for i in ids])
    return StateInputs(state, {i: ledger[i] for i in ids}, complete, total, dict(zip(ids, values, strict=True)))


@dataclass
class StatePlan:
    state: str
    bills_listed: int
    bills_in_scope: int
    documents_recorded: int
    vectors_expected: int
    fetch_calls: int
    list_calls: int
    read_units: int

    @property
    def read_calls(self) -> int:
        return self.fetch_calls + self.list_calls

    @property
    def seconds(self) -> float:
        return self.read_calls * ASSUMED_SECONDS_PER_CALL


def plan_state(inputs: StateInputs) -> StatePlan:
    """What `audit_state` would read, counted from the records alone (no vector-store call). An estimate: a list call returns up
    to LIST_PAGE ids and each bill needs the two prefixes, so list calls are at least two per bill."""
    documents = expected_total = list_calls = 0
    for ocd_bill_id in inputs.ledger:
        record = inputs.records.get(ocd_bill_id)
        documents += len(recorded_documents(record))
        text = diff = 0
        for vid in expected_for_bill(ocd_bill_id, record, inputs.state):
            if vid.startswith(f"{DOCUMENT_TYPE_TEXT}:"):
                text += 1
            else:
                diff += 1
        expected_total += text + diff
        list_calls += max(1, math.ceil(text / LIST_PAGE)) + max(1, math.ceil(diff / LIST_PAGE))
    fetch_calls = math.ceil(expected_total / FETCH_BATCH)
    units = math.ceil(expected_total / FETCH_VECTORS_PER_READ_UNIT) + list_calls
    return StatePlan(inputs.state, inputs.bills_listed, len(inputs.ledger), documents, expected_total, fetch_calls, list_calls, units)


@dataclass
class StateResult:
    state: str
    bills_listed: int = 0
    bills_audited: int = 0
    documents_recorded: int = 0
    vectors_expected: int = 0
    vectors_found: int = 0
    missing_vectors: int = 0
    untracked_vectors: int = 0
    stale_vectors: int = 0
    stale_by_field: dict[str, int] = field(default_factory=dict)
    missing_documents: int = 0  # level 1, from the same read: a listed document the record does not have
    changed_documents: int = 0
    orphan_documents: int = 0
    listing_complete: bool = True
    complete: bool = False  # every bill in scope was audited
    stopped_reason: str | None = None  # "read_call_budget" | an error code
    read_calls: int = 0
    read_units: int = 0


def audit_state(
    inputs: StateInputs, vectors: ReadOnlyVectors, *, progress: Callable[[str], None] | None = None
) -> StateResult:
    """Compare one state's records with its vectors. Bills are taken in groups whose expected vectors fill one fetch; a group
    counts only once all its calls finished, so a stop on the read budget leaves exact counts for the bills audited
    (`bills_audited`) and `complete` False."""
    findings = ledger_findings(inputs.ledger, inputs.records, delete_orphans=True)
    result = StateResult(
        state=inputs.state, bills_listed=inputs.bills_listed, listing_complete=inputs.listing_complete,
        documents_recorded=sum(len(recorded_documents(r)) for r in inputs.records.values()),
        missing_documents=sum(f["missing"] for f in findings.values()),
        changed_documents=sum(f["changed"] for f in findings.values()),
        orphan_documents=sum(f["orphaned"] for f in findings.values()),
    )
    total = Tally()
    group: list[tuple[str, dict[str, Expected]]] = []
    group_size = 0
    audited = 0
    reported = [0]

    def flush() -> None:
        nonlocal group, group_size, audited
        merged = {vid: e for _, exp in group for vid, e in exp.items()}
        tally = compare_fetched(merged, vectors)
        for ocd_bill_id, exp in group:
            tally.untracked += count_untracked(
                [f"{DOCUMENT_TYPE_TEXT}:{ocd_bill_id}:", f"{DOCUMENT_TYPE_DIFF}:{ocd_bill_id}:"], set(exp), vectors
            )
        total.add(tally)
        audited += len(group)
        group, group_size = [], 0
        if progress and audited - reported[0] >= 500:
            reported[0] = audited
            progress(f"{inputs.state}: {audited} of {len(inputs.ledger)} bills audited, {vectors.calls} read calls")

    try:
        for ocd_bill_id in inputs.ledger:
            exp = expected_for_bill(ocd_bill_id, inputs.records.get(ocd_bill_id), inputs.state)
            group.append((ocd_bill_id, exp))
            group_size += len(exp)
            if group_size >= FETCH_BATCH:
                flush()
        if group:
            flush()
        result.complete = True
    except ReadBudgetExhausted:
        result.stopped_reason = "read_call_budget"
    result.bills_audited = audited
    result.vectors_expected, result.vectors_found = total.expected, total.found
    result.missing_vectors = total.missing
    result.untracked_vectors, result.stale_vectors = total.untracked, total.stale
    result.stale_by_field = dict(total.stale_by_field)
    result.read_calls, result.read_units = vectors.calls, vectors.read_units
    return result


# -- organizations (level 3) ---------------------------------------------------------------------------------------------


@dataclass
class OrganizationInputs:
    listed_ids: set[str]
    listing_complete: bool
    records: dict[str, dict | None]  # organization id -> its record, for every record Redis holds


async def load_organization_inputs(
    records: ReadOnlyRecords,
    list_page: Callable[..., Any] = broker_client.list_organizations,
) -> OrganizationInputs:
    """The ids ddp-broker-py's public list shows (the same paging as `embed_organizations`, list only: no detail read) and every
    organization version record Redis holds (SCAN, so a record for an organization the broker no longer lists is seen)."""
    ids: set[str] = set()
    complete, page = True, 1
    try:
        while True:
            body = await list_page(page=page, page_size=ORG_PAGE_SIZE)
            results = body.get("results")
            if not isinstance(results, list):
                raise BrokerClientError("organization list has no results")
            ids |= {str(o["id"]) for o in results if isinstance(o, dict) and o.get("id") is not None}
            if not body.get("next") or not results:
                break
            page += 1
    except BrokerClientError:
        complete = False
    keys = sorted(await records.scan(f"{ORGANIZATION_RECORD_PREFIX}*"))
    values = await records.get_many(keys)
    by_id = {key.removeprefix(ORGANIZATION_RECORD_PREFIX): value for key, value in zip(keys, values, strict=True)}
    return OrganizationInputs(ids, complete, by_id)


@dataclass
class OrganizationResult:
    organizations_listed: int = 0
    listing_complete: bool = True
    organizations_recorded: int = 0
    recorded_not_listed: int = 0
    listed_without_record: int = 0  # includes organizations with no description, which are skipped by design
    vectors_expected: int = 0
    vectors_found: int | None = None  # None: the read budget ran out before they could be counted
    missing_vectors: int | None = None
    untracked_vectors: int | None = None
    stale_vectors: int | None = None
    stale_by_field: dict[str, int] = field(default_factory=dict)
    complete: bool = False
    stopped_reason: str | None = None
    read_calls: int = 0
    read_units: int = 0


def expected_for_organizations(records: dict[str, dict | None]) -> dict[str, Expected]:
    out: dict[str, Expected] = {}
    for org_id, record in records.items():
        if not isinstance(record, dict) or record.get("schema") != CACHE_SCHEMA:
            continue
        key = organization_key(org_id)
        for n in range(_count(record.get("chunks"))):
            out[f"{key}-chunk-{n}"] = Expected((
                ("document_type", DOCUMENT_TYPE_ORGANIZATION), ("document_id", key), ("broker_org_id", org_id), ("chunk_index", n),
            ))
    return out


def plan_organizations(inputs: OrganizationInputs) -> tuple[int, int]:
    """`(vectors expected, estimated read calls)`: the fetches plus the pages of the one `organization:` listing."""
    expected = len(expected_for_organizations(inputs.records))
    return expected, math.ceil(expected / FETCH_BATCH) + max(1, math.ceil(expected / LIST_PAGE))


def audit_organizations(inputs: OrganizationInputs, vectors: ReadOnlyVectors) -> OrganizationResult:
    recorded = {i for i, r in inputs.records.items() if isinstance(r, dict) and r.get("schema") == CACHE_SCHEMA}
    result = OrganizationResult(
        organizations_listed=len(inputs.listed_ids), listing_complete=inputs.listing_complete,
        organizations_recorded=len(recorded), recorded_not_listed=len(recorded - inputs.listed_ids),
        listed_without_record=len(inputs.listed_ids - recorded),
    )
    expected = expected_for_organizations(inputs.records)
    result.vectors_expected = len(expected)
    try:
        tally = compare_fetched(expected, vectors)
        tally.untracked = count_untracked([ORGANIZATION_VECTOR_PREFIX], set(expected), vectors)
    except ReadBudgetExhausted:
        result.stopped_reason = "read_call_budget"
    else:
        result.complete = True
        result.vectors_found, result.missing_vectors = tally.found, tally.missing
        result.untracked_vectors, result.stale_vectors = tally.untracked, tally.stale
        result.stale_by_field = dict(tally.stale_by_field)
    result.read_calls, result.read_units = vectors.calls, vectors.read_units
    return result
