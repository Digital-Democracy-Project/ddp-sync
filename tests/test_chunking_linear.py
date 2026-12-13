"""SYNC-263: the token chunker counts characters in one pass and runs off the event loop."""

import asyncio
import random
import time

import pytest

from ddp_sync.ingestion.chunking import Chunk, ChunkingService


def _old_chunk_by_tokens(svc: ChunkingService, text: str, metadata):
    """The pre-SYNC-263 algorithm, kept here as the independent reference (quadratic prefix decodes)."""
    tokens = svc.encoding.encode(text)
    chunks = []
    start = 0
    while start < len(tokens):
        end = min(start + svc.chunk_size, len(tokens))
        chunk_tokens = tokens[start:end]
        chunks.append(
            Chunk(
                content=svc.encoding.decode(chunk_tokens),
                index=len(chunks),
                token_count=len(chunk_tokens),
                start_char=len(svc.encoding.decode(tokens[:start])),
                end_char=len(svc.encoding.decode(tokens[:end])),
                metadata=metadata,
            )
        )
        if end >= len(tokens):
            break
        new_start = end - svc.chunk_overlap
        if new_start <= start:
            new_start = start + 1
        start = new_start
    return chunks


def _words(n: int, seed: int = 1) -> str:
    rnd = random.Random(seed)
    vocab = [
        "the",
        "bill",
        "shall",
        "section",
        "appropriated",
        "fund",
        "of",
        "State",
        "1234",
        "(a)",
        "§",
        "—",
    ]
    return " ".join(rnd.choice(vocab) for _ in range(n))


TEXTS = {
    "ascii": _words(6000),
    "accents": ("Réponse sénatoriale à l'amendement, naïve façade. " * 400),
    "cjk": ("这是一个法案的文本。立法机关应当拨款。" * 600),
    "emoji": ("vote \U0001f5f3️ yes \U0001f44d\U0001f3fd no ❌ " * 500),
    "mixed": (_words(800) + " Ñandú 日本語 \U0001f600 ") * 8,
    "replacement_char": "bad � char �� " * 600,
    "one_token": "hello",
    "one_chunk": _words(300),
    "exact_chunk": None,  # filled below
    "tiny_overlap_edge": _words(900),
}


def _exact_chunk_text(svc):
    # a text of exactly chunk_size tokens
    toks = svc.encoding.encode(_words(2000))[: svc.chunk_size]
    return svc.encoding.decode(toks)


@pytest.mark.parametrize("name", sorted(TEXTS))
@pytest.mark.parametrize(
    "size,overlap", [(750, 150), (50, 10), (20, 30), (7, 0), (1, 0)]
)
def test_new_equals_old(name, size, overlap):
    svc = ChunkingService(chunk_size=size, chunk_overlap=overlap)
    text = TEXTS[name] if TEXTS[name] is not None else _exact_chunk_text(svc)
    if size < 20:
        text = text[:3000]  # keep the reference's quadratic cost small
    meta = {"k": "v"}
    assert svc._chunk_by_tokens(text, meta) == _old_chunk_by_tokens(svc, text, meta)


def test_split_multibyte_boundaries_really_occur():
    """Guard: the non-ASCII cases above do cut a character between two tokens (else they prove nothing)."""
    svc = ChunkingService(chunk_size=3, chunk_overlap=1)
    toks = svc.encoding.encode(TEXTS["emoji"][:200])
    split = [i for i in range(1, len(toks)) if "�" in svc.encoding.decode(toks[:i])]
    assert split
    assert svc._chunk_by_tokens(TEXTS["emoji"][:200], None) == _old_chunk_by_tokens(
        svc, TEXTS["emoji"][:200], None
    )


def _one_paragraph(chars: int) -> str:
    return (_words(chars // 4))[:chars]


def test_800k_single_paragraph_under_one_second():
    svc = ChunkingService()
    text = _one_paragraph(800_000)
    t = time.perf_counter()
    chunks = svc._chunk_by_tokens(text, None)
    assert time.perf_counter() - t < 1.0
    assert chunks[-1].end_char == len(text)


def test_8m_single_paragraph_under_fifteen_seconds():
    svc = ChunkingService()
    text = _one_paragraph(8_000_000)
    t = time.perf_counter()
    svc._chunk_by_tokens(text, None)
    assert time.perf_counter() - t < 15.0


@pytest.mark.asyncio
async def test_chunking_does_not_block_the_event_loop():
    svc = ChunkingService()
    ticks = []

    def slow_chunk_text(text, metadata=None):
        time.sleep(0.5)  # a blocking fake: on the loop this would stop every tick
        return []

    svc.chunk_text = slow_chunk_text

    async def ticker():
        while True:
            ticks.append(time.perf_counter())
            await asyncio.sleep(0.02)

    task = asyncio.create_task(ticker())
    await asyncio.sleep(0.05)
    await svc.chunk_text_async("x")
    task.cancel()
    assert len(ticks) >= 10
    assert max(b - a for a, b in zip(ticks, ticks[1:])) < 0.2


@pytest.mark.asyncio
async def test_pipeline_chunks_off_the_loop():
    """`ingest_document` keeps ticking while a (blocking, fake) chunker runs."""
    from ddp_sync.ingestion.pipeline import IngestionPipeline

    pipe = IngestionPipeline.__new__(IngestionPipeline)
    pipe._processed_hashes = set()

    class BlockingChunker(ChunkingService):
        def chunk_text(self, text, metadata=None):
            time.sleep(0.5)
            return []  # "No chunks" ends ingest_document before any embedding

    pipe.chunking = BlockingChunker()
    ticks = []

    async def ticker():
        while True:
            ticks.append(time.perf_counter())
            await asyncio.sleep(0.02)

    class Meta:
        document_id = "d"

        def to_dict(self):
            return {}

    task = asyncio.create_task(ticker())
    await asyncio.sleep(0.05)
    await pipe.ingest_document("some text", Meta(), skip_duplicates=False)
    task.cancel()
    assert len(ticks) >= 10
    assert max(b - a for a, b in zip(ticks, ticks[1:])) < 0.2
