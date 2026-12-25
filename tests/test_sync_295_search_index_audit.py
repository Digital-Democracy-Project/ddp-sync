"""SYNC-295: the READ-ONLY search index audit (`pipelines/search_index_audit.py`, `scripts/audit_search_index.py`).

Fakes only: no network, no real Redis, no vector store. The safety tests are the point: the audit runs against an index
and a Redis that raise on anything but the read calls, and the source of both files is checked for any write method."""

from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
from types import SimpleNamespace

import pytest

from ddp_sync.config import SyncSettings
from ddp_sync.ingestion.pipeline import IngestionPipeline
from ddp_sync.pipelines import knowledge_base_embedding as kb
from ddp_sync.pipelines import knowledge_base_entities as ents
from ddp_sync.pipelines import search_index_audit as audit
from ddp_sync.services.redis_store import BILL_VERSION_PREFIX

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODULE_PATH = ROOT / "src/ddp_sync/pipelines/search_index_audit.py"
SCRIPT_PATH = ROOT / "scripts/audit_search_index.py"

B1 = "0b1c2d3e-0000-0000-0000-000000000001"
B2 = "0b1c2d3e-0000-0000-0000-000000000002"
B3 = "0b1c2d3e-0000-0000-0000-000000000003"


# -- fakes that refuse everything but a read ------------------------------------------------------------------------------


class ReadOnlyFakeIndex:
    """A vector store holding `store` ({id: metadata}). Any attribute but `fetch` and `list_paginated` is a failed test."""

    def __init__(self, store: dict[str, dict], namespace: str = "ns"):
        self.store = store
        self.namespace = namespace
        self.fetch_sizes: list[int] = []
        self.list_calls = 0

    def __getattr__(self, name):  # only reached for an attribute the class does not define
        raise AssertionError(f"the audit touched the vector store's `{name}`; it may only fetch and list")

    def fetch(self, *, ids, namespace=""):
        assert namespace == self.namespace
        assert 0 < len(ids) <= audit.FETCH_BATCH
        self.fetch_sizes.append(len(ids))
        found = {i: SimpleNamespace(metadata=dict(self.store[i]), values=[0.1]) for i in ids if i in self.store}
        return SimpleNamespace(vectors=found, usage=SimpleNamespace(read_units=max(1, len(ids) // 10)))

    def list_paginated(self, *, prefix=None, limit=None, pagination_token=None, namespace=""):
        assert namespace == self.namespace and limit == audit.LIST_PAGE
        self.list_calls += 1
        matching = sorted(i for i in self.store if i.startswith(prefix or ""))
        start = int(pagination_token or 0)
        page = matching[start:start + limit]
        nxt = str(start + limit) if start + limit < len(matching) else None
        return SimpleNamespace(vectors=[SimpleNamespace(id=i) for i in page], pagination=SimpleNamespace(next=nxt),
                               usage=SimpleNamespace(read_units=1))


class ReadOnlyFakeRedis:
    """Redis with `mget` and `scan_iter` only."""

    def __init__(self, values: dict[str, dict]):
        self.values = {k: json.dumps(v) for k, v in values.items()}

    def __getattr__(self, name):
        raise AssertionError(f"the audit touched Redis `{name}`; it may only mget and scan")

    async def mget(self, keys):
        return [self.values.get(k) for k in keys]

    async def scan_iter(self, match=None, count=None):
        prefix = match.rstrip("*")
        for key in sorted(self.values):
            if key.startswith(prefix):
                yield key


def _vectors(store, budget=10_000):
    return audit.ReadOnlyVectors(ReadOnlyFakeIndex(store), "ns", max_read_calls=budget)


# -- a consistent world: records and the vectors the embedder would have written for them -----------------------------------


def _record(**docs):
    return {"schema": kb.CACHE_SCHEMA, "documents": docs}


def _vector_meta(doc_type, bill, aid, n, content_hash="h", state="FL"):
    return {"document_type": doc_type, "document_id": aid, "bill_id": bill, "jurisdiction": state,
            "chunk_index": float(n), "content_hash": content_hash}


def _store_for(bill, aid, chunks, diff_chunks, text_hash="th", diff_hash="dh", state="FL"):
    store = {}
    for n in range(chunks):
        store[f"bill-text:{bill}:{aid}-chunk-{n}"] = _vector_meta("bill-text", bill, aid, n, text_hash, state)
    for n in range(diff_chunks):
        store[f"bill-version-diff:{bill}:{aid}-chunk-{n}"] = _vector_meta("bill-version-diff", bill, aid, n, diff_hash, state)
    return store


def _inputs(records, state="fl", complete=True):
    ledger = {b: {a: "t1" for a in kb_docs(r)} for b, r in records.items()}
    return audit.StateInputs(state, ledger, complete, len(ledger), records)


def kb_docs(record):
    return (record or {}).get("documents") or {}


def _stamped(chunks, diff_chunks=0, text_hash="th", diff_hash="dh"):
    return {"text_hash": text_hash, "chunks": chunks, "diff_chunks": diff_chunks, "diff_hash": diff_hash,
            "source_updated_at": "t1"}


@pytest.fixture
def world():
    records = {
        B1: _record(**{"11": _stamped(3), "12": _stamped(2, 1)}),
        B2: _record(**{"21": _stamped(1)}),
    }
    store = {}
    store |= _store_for(B1, "11", 3, 0)
    store |= _store_for(B1, "12", 2, 1)
    store |= _store_for(B2, "21", 1, 0)
    return records, store


# -- ids, shapes and the clean case -----------------------------------------------------------------------------------------


def test_expected_ids_use_the_embedders_own_keys(world):
    records, _ = world
    expected = audit.expected_for_bill(B1, records[B1], "fl")
    assert set(expected) == {
        f"bill-text:{B1}:11-chunk-0", f"bill-text:{B1}:11-chunk-1", f"bill-text:{B1}:11-chunk-2",
        f"bill-text:{B1}:12-chunk-0", f"bill-text:{B1}:12-chunk-1", f"bill-version-diff:{B1}:12-chunk-0",
    }
    # the very helpers the embedder writes with
    assert f"{kb.text_document_key(B1, '11')}-chunk-0" in expected
    assert f"{kb.diff_document_key(B1, '12')}-chunk-0" in expected


def test_a_bill_with_no_record_or_another_schema_expects_nothing():
    assert audit.expected_for_bill(B1, None, "fl") == {}
    assert audit.expected_for_bill(B1, {"schema": 1, "documents": {"11": {"chunks": 3}}}, "fl") == {}
    assert audit.expected_for_bill(B1, _record(**{"11": {"chunks": "3", "diff_chunks": True}}), "fl") == {}


def test_a_consistent_state_passes_the_line(world):
    records, store = world
    result = audit.audit_state(_inputs(records), _vectors(store))
    assert (result.missing_vectors, result.untracked_vectors, result.stale_vectors) == (0, 0, 0)
    assert (result.missing_documents, result.changed_documents, result.orphan_documents) == (0, 0, 0)
    assert result.vectors_expected == result.vectors_found == 7
    assert result.documents_recorded == 3 and result.bills_audited == 2 and result.complete
    assert result.stopped_reason is None


def test_missing_vectors_are_counted(world):
    records, store = world
    del store[f"bill-text:{B1}:11-chunk-1"]
    del store[f"bill-version-diff:{B1}:12-chunk-0"]
    result = audit.audit_state(_inputs(records), _vectors(store))
    assert (result.vectors_expected, result.vectors_found, result.missing_vectors) == (7, 5, 2)
    assert result.untracked_vectors == 0 and result.stale_vectors == 0


def test_untracked_vectors_are_counted_under_both_prefixes(world):
    records, store = world
    store[f"bill-text:{B1}:11-chunk-3"] = _vector_meta("bill-text", B1, "11", 3, "th")  # a chunk past `chunks`
    store |= _store_for(B1, "99", 2, 0)  # a document nobody recorded
    store[f"bill-version-diff:{B2}:21-chunk-0"] = _vector_meta("bill-version-diff", B2, "21", 0)  # a diff the record has none of
    result = audit.audit_state(_inputs(records), _vectors(store))
    assert result.untracked_vectors == 4
    assert result.missing_vectors == 0


def test_vectors_of_a_bill_nobody_listed_are_not_this_states_to_count(world):
    records, store = world
    store |= _store_for(B3, "31", 2, 0)
    assert audit.audit_state(_inputs(records), _vectors(store)).untracked_vectors == 0


def test_a_listed_bill_with_no_record_still_has_its_prefixes_listed(world):
    records, store = world
    records[B3] = None
    store |= _store_for(B3, "31", 2, 0)
    inputs = _inputs({k: v for k, v in records.items() if v})
    inputs.ledger[B3] = {"31": "t1"}
    inputs.records[B3] = None
    inputs.bills_listed = len(inputs.ledger)
    result = audit.audit_state(inputs, _vectors(store))
    assert result.untracked_vectors == 2
    assert result.missing_documents == 1  # level 1, from the same read


@pytest.mark.parametrize("key, value, field", [
    ("jurisdiction", "fl", "jurisdiction"),   # lower-case: the embedder writes the state upper-case
    ("jurisdiction", "TX", "jurisdiction"),
    ("bill_id", B2, "bill_id"),
    ("document_id", "999", "document_id"),
    ("document_type", "bill-version-diff", "document_type"),
    ("chunk_index", 7.0, "chunk_index"),
    ("content_hash", "changed", "content_hash"),
])
def test_stale_metadata_is_counted_by_field(world, key, value, field):
    records, store = world
    store[f"bill-text:{B1}:11-chunk-0"][key] = value
    result = audit.audit_state(_inputs(records), _vectors(store))
    assert result.stale_vectors == 1 and result.stale_by_field == {field: 1}
    assert result.missing_vectors == 0 and result.untracked_vectors == 0


def test_a_missing_metadata_key_is_stale(world):
    records, store = world
    del store[f"bill-text:{B1}:11-chunk-0"]["content_hash"]
    assert audit.audit_state(_inputs(records), _vectors(store)).stale_by_field == {"content_hash": 1}


def test_a_chunk_index_that_comes_back_as_a_float_is_the_same_number(world):
    records, store = world  # `_vector_meta` stores 0.0, 1.0 ...: the store returns numbers as floats
    assert audit.audit_state(_inputs(records), _vectors(store)).stale_vectors == 0


def test_orphans_are_tracked_not_untracked(world):
    records, store = world
    inputs = _inputs(records)
    del inputs.ledger[B2]["21"]  # api-v3 no longer lists the document, but it is recorded and its vector is there
    result = audit.audit_state(inputs, _vectors(store))
    assert result.orphan_documents == 1 and result.untracked_vectors == 0 and result.missing_vectors == 0


# -- what the embedder really writes (id and metadata shape round trip) -------------------------------------------------------


class _Chunk:
    def __init__(self, index):
        self.index, self.content = index, f"chunk {index}"


class _RecordingStore:
    def __init__(self):
        self.documents = []

    async def upsert_documents(self, documents, batch_size=100):
        self.documents.extend(documents)
        return len(documents)


class _Chunker:
    async def chunk_text_async(self, content, metadata):
        return [_Chunk(i) for i in range(max(1, len(content) // 100))]


class _EmbedRedis:
    is_available = True

    def __init__(self):
        self.versions = {}

    async def get_bill_version(self, key):
        return self.versions.get(key)

    async def set_bill_version(self, key, data, *, persistent=False, only_if_absent=False):
        self.versions[key] = data
        return True


@pytest.mark.asyncio
async def test_the_audit_agrees_with_what_the_real_embedder_and_pipeline_write():
    """KnowledgeBaseEmbedder + IngestionPipeline unchanged; only the vector store and the chunker are fakes. What lands in the
    fake store must satisfy every check the audit makes (ids, `document_id` override, upper-case state, `content_hash`)."""
    settings = SyncSettings(knowledge_base_index_name="ddp-knowledge-base")
    pipeline = IngestionPipeline.__new__(IngestionPipeline)  # its __init__ would load a tokenizer over the network
    pipeline.settings, pipeline._processed_hashes = settings, set()
    pipeline.vector_store = _RecordingStore()
    pipeline.chunking = _Chunker()
    redis = _EmbedRedis()
    embedder = kb.KnowledgeBaseEmbedder(settings, pipeline=pipeline, redis_store=redis)
    text_a, text_b, diff_b = "introduced text " * 20, "amended text " * 30, "--- a\n+++ b\n" + "@@ change @@\n" * 10
    bill = {
        "id": f"ocd-bill/{B1}", "identifier": "HB 1", "session": "2026", "sources": [{"url": "https://leg.example/hb1"}],
        "versions": [
            {"note": "Introduced", "date": "2026-01-01", "archived_document_id": 11, "version_stage": "introduced",
             "version_ordinal": 0, "links": [{"raw_text": text_a}]},
            {"note": "Sub", "date": "2026-02-01", "archived_document_id": 12, "version_stage": "amendment",
             "version_ordinal": 1, "links": [{"raw_text": text_b}], "diff_from_previous_version": diff_b},
        ],
    }
    stats = await embedder.embed_bill(B1, "fl", bill, kb.EmbedScope(diffs=True))
    assert stats["undone"] == []
    store = {d.id: d.metadata for d in pipeline.vector_store.documents}
    assert any(i.startswith("bill-version-diff:") for i in store)

    result = audit.audit_state(_inputs({B1: redis.versions[B1]}), _vectors(store))
    assert result.vectors_expected == len(store) > 3
    assert (result.missing_vectors, result.untracked_vectors, result.stale_vectors) == (0, 0, 0), result.stale_by_field


# -- batching, paging, the budget ----------------------------------------------------------------------------------------------


def test_fetches_are_batched_and_lists_are_paged():
    records = {B1: _record(**{"11": _stamped(250)})}
    store = _store_for(B1, "11", 250, 0)
    index = ReadOnlyFakeIndex(store)
    vectors = audit.ReadOnlyVectors(index, "ns", max_read_calls=1000)
    result = audit.audit_state(_inputs(records), vectors)
    assert index.fetch_sizes == [100, 100, 50]
    assert index.list_calls == 3 + 1  # 250 text ids in pages of 100, one call for the empty diff prefix
    assert result.missing_vectors == result.untracked_vectors == result.stale_vectors == 0
    assert result.read_calls == 7 and result.read_units == vectors.read_units > 0


def test_a_spent_budget_stops_cleanly_with_exact_counts_for_the_bills_audited():
    records = {f"0b1c2d3e-0000-0000-0000-{n:012d}": _record(**{"1": _stamped(60)}) for n in range(1, 5)}
    store = {}
    for b in records:
        store |= _store_for(b, "1", 60, 0)
    index = ReadOnlyFakeIndex(store)
    vectors = audit.ReadOnlyVectors(index, "ns", max_read_calls=6)
    result = audit.audit_state(_inputs(records), vectors)
    assert result.stopped_reason == "read_call_budget" and not result.complete
    assert vectors.calls == 6  # never one over
    assert result.bills_audited == 2  # the first group of two bills finished (2 fetches + 4 lists), the second could not
    assert result.vectors_expected == result.vectors_found == 60 * result.bills_audited  # only finished bills are counted
    assert result.missing_vectors == 0


def test_a_budget_of_exactly_enough_completes():
    records = {B1: _record(**{"11": _stamped(2)})}
    result = audit.audit_state(_inputs(records), _vectors(_store_for(B1, "11", 2, 0), budget=3))  # 1 fetch + 2 lists
    assert result.complete and result.read_calls == 3


def test_plan_counts_without_any_vector_store(world):
    records, _ = world
    plan = audit.plan_state(_inputs(records))
    assert (plan.bills_in_scope, plan.documents_recorded, plan.vectors_expected) == (2, 3, 7)
    assert plan.fetch_calls == 1 and plan.list_calls == 4  # two prefixes per bill
    assert plan.read_units == 1 + 4 and plan.seconds == plan.read_calls * audit.ASSUMED_SECONDS_PER_CALL


# -- organizations (level 3) -----------------------------------------------------------------------------------------------------


def _org_store(org_id, chunks, **overrides):
    key = ents.organization_key(org_id)
    return {f"{key}-chunk-{n}": {"document_type": "organization", "document_id": key, "broker_org_id": str(org_id),
                                 "chunk_index": float(n), **overrides} for n in range(chunks)}


@pytest.mark.asyncio
async def test_organizations_are_audited_against_their_records():
    pages = [{"results": [{"id": 5}, {"id": 6}], "next": "x"}, {"results": [{"id": 7}], "next": None}]

    async def list_page(*, page, page_size):
        assert page_size == ents.ORG_PAGE_SIZE
        return pages[page - 1]

    key = lambda i: f"{BILL_VERSION_PREFIX}organization:{i}"  # noqa: E731
    redis = ReadOnlyFakeRedis({
        key(5): {"schema": kb.CACHE_SCHEMA, "hash": "x", "chunks": 2},
        key(6): {"schema": kb.CACHE_SCHEMA, "hash": "x", "chunks": 1},
        key(9): {"schema": kb.CACHE_SCHEMA, "hash": "x", "chunks": 1},   # recorded, no longer listed
        f"{BILL_VERSION_PREFIX}{B1}": {"schema": 2, "documents": {}},      # a bill record: not an organization
    })
    inputs = await audit.load_organization_inputs(audit.ReadOnlyRecords(redis), list_page)
    assert inputs.listed_ids == {"5", "6", "7"} and set(inputs.records) == {"5", "6", "9"} and inputs.listing_complete

    store = _org_store(5, 2) | _org_store(6, 1, document_type="bill-text") | _org_store(9, 1)
    store |= _org_store(77, 1)  # untracked
    del store["organization:5-chunk-1"]
    result = audit.audit_organizations(inputs, _vectors(store))
    assert (result.organizations_listed, result.organizations_recorded) == (3, 3)
    assert (result.recorded_not_listed, result.listed_without_record) == (1, 1)
    assert (result.vectors_expected, result.vectors_found, result.missing_vectors) == (4, 3, 1)
    assert (result.untracked_vectors, result.stale_vectors) == (1, 1) and result.stale_by_field == {"document_type": 1}


@pytest.mark.asyncio
async def test_a_broker_that_cannot_be_listed_is_reported_incomplete():
    async def list_page(*, page, page_size):
        raise audit.BrokerClientError("down")

    inputs = await audit.load_organization_inputs(audit.ReadOnlyRecords(ReadOnlyFakeRedis({})), list_page)
    assert not inputs.listing_complete and inputs.listed_ids == set()


def test_organizations_stopped_on_the_budget_report_no_made_up_counts():
    inputs = audit.OrganizationInputs({"5"}, True, {"5": {"schema": kb.CACHE_SCHEMA, "chunks": 2}})
    result = audit.audit_organizations(inputs, _vectors(_org_store(5, 2), budget=1))
    assert result.stopped_reason == "read_call_budget" and not result.complete
    assert result.vectors_expected == 2 and result.missing_vectors is None and result.untracked_vectors is None


# -- inputs from api-v3 and Redis ------------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_state_inputs_come_from_the_ledger_and_the_records(monkeypatch):
    seen = {}

    async def ledger(state, *, api_base, api_key):
        seen["args"] = (state, api_base, api_key)
        return {B2: {"21": "t1"}, B1: {"11": "t1"}, B3: {"31": "t1"}}, False

    monkeypatch.setattr(audit.local_openstates_client, "list_embedding_ledger", ledger)
    monkeypatch.setattr(audit, "session_scope", lambda state, root: None)
    redis = ReadOnlyFakeRedis({f"{BILL_VERSION_PREFIX}{B1}": _record(**{"11": _stamped(1)})})
    inputs = await audit.load_state_inputs("fl", audit.ReadOnlyRecords(redis), api_base="http://api", api_key="k", root="/r")
    assert seen["args"] == ("fl", "http://api", "k")
    assert list(inputs.ledger) == sorted([B1, B2, B3]) and not inputs.listing_complete
    assert inputs.records[B1] and inputs.records[B2] is None

    sample = await audit.load_state_inputs("fl", audit.ReadOnlyRecords(redis), api_base="a", api_key="", root="/r", max_bills=1)
    assert list(sample.ledger) == [B1] and sample.bills_listed == 3


@pytest.mark.asyncio
async def test_the_manifests_session_limit_is_applied_like_the_ledger_pass(monkeypatch):
    async def ledger(state, *, api_base, api_key):
        return {B1: {"11": "t1"}, B2: {"21": "t1"}}, True

    async def in_sessions(state, sessions, *, api_base, api_key):
        assert sessions == ["2026"]
        return {B2}

    monkeypatch.setattr(audit.local_openstates_client, "list_embedding_ledger", ledger)
    monkeypatch.setattr(audit, "session_scope", lambda state, root: ["2026"])
    monkeypatch.setattr(audit, "bills_in_sessions", in_sessions)
    inputs = await audit.load_state_inputs("fl", audit.ReadOnlyRecords(ReadOnlyFakeRedis({})), api_base="a", api_key="", root="/r")
    assert list(inputs.ledger) == [B2] and inputs.bills_listed == 1


@pytest.mark.asyncio
async def test_an_unreadable_ledger_is_an_error_never_an_empty_state(monkeypatch):
    async def ledger(state, *, api_base, api_key):
        return None

    monkeypatch.setattr(audit.local_openstates_client, "list_embedding_ledger", ledger)
    monkeypatch.setattr(audit, "session_scope", lambda state, root: None)
    with pytest.raises(audit.AuditInputError):
        await audit.load_state_inputs("fl", audit.ReadOnlyRecords(ReadOnlyFakeRedis({})), api_base="a", api_key="", root="/r")


# -- opening the store: never a create, never the legacy index ---------------------------------------------------------------------


def test_the_index_is_opened_by_describe_and_host_never_created(monkeypatch):
    calls = []

    class FakePinecone:
        def __init__(self, api_key):
            calls.append("init")

        def describe_index(self, name):
            calls.append(("describe", name))
            return SimpleNamespace(host="h.example")

        def Index(self, name="", host=""):  # noqa: N802
            calls.append(("Index", name, host))
            return ReadOnlyFakeIndex({})

        def __getattr__(self, name):
            raise AssertionError(f"the audit called Pinecone.{name}")

    import pinecone

    monkeypatch.setattr(pinecone, "Pinecone", FakePinecone)
    settings = SyncSettings(knowledge_base_index_name="kb-index", pinecone_namespace="ns")
    vectors = audit.open_read_only_vectors(settings, max_read_calls=3)
    assert calls == ["init", ("describe", "kb-index"), ("Index", "", "h.example")]
    assert isinstance(vectors, audit.ReadOnlyVectors)


def test_the_legacy_index_and_an_unset_index_are_refused():
    with pytest.raises(ValueError):
        audit.open_read_only_vectors(SyncSettings(knowledge_base_index_name="votebot-large"), max_read_calls=3)
    with pytest.raises(ValueError):
        audit.open_read_only_vectors(SyncSettings(knowledge_base_index_name=""), max_read_calls=3)


# -- READ ONLY, proved ---------------------------------------------------------------------------------------------------------------

# Names that write, delete, create or configure anything, or that reach a helper which does. FORBIDDEN_NAMES may not appear as
# a name, an import or an attribute; FORBIDDEN_ATTRS are generic verbs that may not be CALLED on anything (`set(...)` the
# builtin is fine, `client.set(...)` is not). (`.index` is not listed: `VectorStoreService` is, and it carries the creating one.)
FORBIDDEN_NAMES = {
    "VectorStoreService", "VectorStoreServiceFactory", "delete_surplus_chunks", "_delete_document_vectors",
    "KnowledgeBaseEmbedder", "IngestionPipeline", "embed_bill", "embed_entity", "embed_organizations", "embed_archived_bills",
    "run_ledger_embed", "ingest_document", "set_bill_version", "find_unrecorded_bill_versions", "get_redis_store", "RedisStore",
    "run_ledger_embed_in_background", "remove_introduced_draft_vectors", "upsert_documents",
}
FORBIDDEN_ATTRS = FORBIDDEN_NAMES | {
    "upsert", "delete", "delete_all", "update", "create_index", "configure_index", "delete_index", "create_collection",
    "create_backup", "restore", "rename", "import_data", "start_import", "set", "setex", "setnx", "mset", "expire", "pexpire",
    "persist", "hset", "hdel", "sadd", "srem", "rpush", "lpush", "lpop", "rpop", "incr", "decr", "unlink", "flushdb",
    "flushall", "eval", "evalsha", "pipeline", "xadd", "publish",
}


def _uses(path):
    """(kind, name) for every attribute, bare name, import and keyword in the file."""
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Attribute):
            yield "attr", node.attr
        elif isinstance(node, ast.Name):
            yield "name", node.id
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                yield "name", alias.name.split(".")[-1]


@pytest.mark.parametrize("path", [MODULE_PATH, SCRIPT_PATH], ids=["module", "script"])
def test_no_write_or_create_or_delete_name_appears_in_the_audit_code(path):
    found = sorted({n for kind, n in _uses(path) if n in (FORBIDDEN_ATTRS if kind == "attr" else FORBIDDEN_NAMES)})
    assert found == [], f"{path.name} names a write-capable method or helper: {found}"


def test_the_only_calls_on_the_stores_are_reads():
    """Every method called on the index handle, the Pinecone client and the Redis client is on the read list."""
    called: dict[str, set[str]] = {}
    for node in ast.walk(ast.parse(MODULE_PATH.read_text())):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            called.setdefault(ast.unparse(node.func.value), set()).add(node.func.attr)
    assert called["self._index"] == {"fetch", "list_paginated"}
    assert called["self._client"] == {"mget", "scan_iter"}
    assert called["client"] <= {"describe_index", "Index", "ping"}  # the Pinecone client, then the Redis client at connect


def test_the_public_surface_of_the_two_doors_is_reads_only():
    public_vectors = {n for n in dir(audit.ReadOnlyVectors) if not n.startswith("_")}
    public_records = {n for n in dir(audit.ReadOnlyRecords) if not n.startswith("_")}
    assert public_vectors == {"fetch", "list_ids"}
    assert public_records == {"get_many", "scan"}


@pytest.mark.asyncio
async def test_a_whole_run_against_stores_that_raise_on_any_other_call_makes_only_reads(world, monkeypatch):
    records, store = world
    redis = ReadOnlyFakeRedis({f"{BILL_VERSION_PREFIX}{b}": r for b, r in records.items()})

    async def ledger(state, *, api_base, api_key):
        return {b: {a: "t1" for a in kb_docs(r)} for b, r in records.items()}, True

    monkeypatch.setattr(audit.local_openstates_client, "list_embedding_ledger", ledger)
    monkeypatch.setattr(audit, "session_scope", lambda state, root: None)
    inputs = await audit.load_state_inputs("fl", audit.ReadOnlyRecords(redis), api_base="a", api_key="", root="/r")
    index = ReadOnlyFakeIndex(store)
    result = audit.audit_state(inputs, audit.ReadOnlyVectors(index, "ns", max_read_calls=100))
    assert result.complete and (result.missing_vectors, result.untracked_vectors, result.stale_vectors) == (0, 0, 0)
    assert index.store == store  # nothing was added, changed or removed


def test_the_fake_really_does_raise_on_a_write():
    """The safety tests above are only as good as the fakes: a write on them must fail loudly."""
    with pytest.raises(AssertionError):
        ReadOnlyFakeIndex({}).upsert(vectors=[])
    with pytest.raises(AssertionError):
        ReadOnlyFakeIndex({}).delete(ids=["a"])
    with pytest.raises(AssertionError):
        ReadOnlyFakeRedis({}).set("k", "v")


# -- the command line ------------------------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("audit_search_index_script", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("argv", [
    [],                                                     # nothing to audit: there is no default
    ["--plan"],                                             # still nothing named
    ["--state", "ia"],                                      # a real run needs a read budget
    ["--state", "ia", "--max-read-calls", "0"],
    ["--state", "ia", "--all-states", "--plan"],            # exclusive
    ["--all-states", "--max-bills", "5", "--plan"],         # a trial is one state
    ["--state", "ia", "--max-bills", "0", "--plan"],
])
def test_bad_command_lines_are_refused(script, argv):
    with pytest.raises(SystemExit):
        script.parse_args(argv)


def test_good_command_lines_parse(script):
    assert script.parse_args(["--state", "ia", "--plan"]).plan
    args = script.parse_args(["--state", "ia", "--max-bills", "20", "--max-read-calls", "200"])
    assert (args.state, args.max_bills, args.max_read_calls) == ("ia", 20, 200)
    assert script.parse_args(["--all-states", "--plan"]).all_states
    assert script.parse_args(["--organizations", "--max-read-calls", "50"]).organizations


def test_the_output_is_counts_only(script, capsys, world):
    records, store = world
    result = audit.audit_state(_inputs(records), _vectors(store))
    script.emit([result], None, "tsv")
    out = capsys.readouterr().out
    lines = out.strip().splitlines()
    assert lines[0].split("\t")[0] == "state" and lines[1].startswith("fl\t") and lines[2].startswith("TOTAL\t")
    for secret in (B1, B2, "bill-text", "ocd"):
        assert secret not in out
    script.emit([result], None, "json")
    data = json.loads(capsys.readouterr().out)
    assert data["total"]["vectors_expected"] == 7 and data["states"][0]["state"] == "fl"


def test_an_unexpected_error_prints_its_class_only(script, monkeypatch, capsys):
    async def boom(args):
        raise RuntimeError("https://secret-host.example/index-name-123")

    monkeypatch.setattr(script, "main_async", boom)
    monkeypatch.setattr(script, "parse_args", lambda: script.argparse.Namespace())
    assert script.main() == 1
    err = capsys.readouterr().err
    assert "RuntimeError" in err and "secret-host" not in err and "index-name" not in err


def test_an_incomplete_ledger_is_carried_into_the_output(script, capsys, world):
    records, store = world
    result = audit.audit_state(_inputs(records, complete=False), _vectors(store))
    assert result.listing_complete is False and result.complete is True  # every listed bill was audited; the LIST was partial
    script.emit([result], None, "tsv")
    header, row = capsys.readouterr().out.splitlines()[:2]
    assert dict(zip(header.split("\t"), row.split("\t"), strict=True))["listing_complete"] == "False"
