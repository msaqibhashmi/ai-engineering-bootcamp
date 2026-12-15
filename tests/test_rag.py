"""RAG tests. They need no API key, network or Qdrant server: a fake embedder and Qdrant's
in-memory mode stand in for them."""

import asyncio

import pytest

from app.catalog import default_embedding_model
from app.rag.chunking import doc_id_for, split_text
from app.rag.ingest import ingest_text
from app.rag.retrieval import retrieve
from app.rag.store import QdrantStore
from app.settings import Settings

from fakes import DIMS, FakeEmbedder


def run(coro):
    return asyncio.run(coro)


def make_store() -> QdrantStore:
    return QdrantStore(":memory:", "test_chunks")


COFFEE = "Grind the coffee beans finely and tamp the espresso grounds evenly. " * 12
TOKENS = "Rotate the access token by stopping the stack and deleting the token file. " * 12


def test_split_respects_size_overlap_and_offsets():
    text = ". ".join(f"Sentence number {i} about nothing in particular" for i in range(60))
    chunks = split_text(text, "doc.md", chunk_size=200, chunk_overlap=40)
    assert len(chunks) > 3
    assert all(len(c.text) <= 200 for c in chunks)
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert all(text[c.start : c.start + len(c.text)] == c.text for c in chunks)
    # Consecutive chunks overlap: the next one starts before the previous one ends.
    assert all(b.start < a.start + len(a.text) for a, b in zip(chunks, chunks[1:]))
    assert {c.doc_id for c in chunks} == {doc_id_for("doc.md")}


def test_split_rejects_bad_sizes():
    with pytest.raises(ValueError):
        split_text("hello", "a", chunk_size=100, chunk_overlap=100)
    with pytest.raises(ValueError):
        split_text("hello", "a", chunk_size=0, chunk_overlap=0)


def test_settings_validate_chunking():
    assert Settings().rag_chunk_size == 500 and Settings().rag_chunk_overlap == 100
    with pytest.raises(ValueError):
        Settings(rag_chunk_size=100, rag_chunk_overlap=100)
    with pytest.raises(ValueError):
        Settings(rag_top_k=0)


def test_default_embedding_model_follows_provider_keys():
    assert default_embedding_model({"gemini", "openai"}) == "gemini-embedding-001"
    assert default_embedding_model({"openai"}) == "text-embedding-3-small"
    assert default_embedding_model({"anthropic"}) is None
    assert default_embedding_model({"openai"}, "text-embedding-3-small") == "text-embedding-3-small"
    assert default_embedding_model({"openai"}, "not-a-model") is None


def test_ingest_then_retrieve_ranks_relevant_document_first():
    async def scenario():
        embedder, store = FakeEmbedder(), make_store()
        kwargs = dict(embedder=embedder, store=store, chunk_size=300, chunk_overlap=30)
        a = await ingest_text("espresso.txt", COFFEE, **kwargs)
        b = await ingest_text("tokens.md", TOKENS, **kwargs)
        assert a.chunks > 0 and b.chunks > 0 and a.doc_id != b.doc_id
        hits = await retrieve("how do I tamp espresso grounds", embedder=embedder, store=store, top_k=3)
        assert hits and hits[0].source == "espresso.txt"
        assert hits == sorted(hits, key=lambda h: h.score, reverse=True)
        assert ("document" in {k for _, k in embedder.calls}) and embedder.calls[-1][1] == "query"
        await store.aclose()

    run(scenario())


def test_reingesting_a_source_replaces_its_chunks():
    async def scenario():
        embedder, store = FakeEmbedder(), make_store()
        kwargs = dict(embedder=embedder, store=store, chunk_overlap=0)
        await ingest_text("a.txt", COFFEE, chunk_size=200, **kwargs)
        await ingest_text("a.txt", "Completely different content about rate limits.", chunk_size=200, **kwargs)
        hits = await retrieve("coffee espresso", embedder=embedder, store=store, top_k=50)
        assert [h.text for h in hits] == ["Completely different content about rate limits."]
        await store.aclose()

    run(scenario())


def test_score_threshold_filters_unrelated_chunks():
    async def scenario():
        embedder, store = FakeEmbedder(), make_store()
        await ingest_text("tokens.md", TOKENS, embedder=embedder, store=store, chunk_size=300, chunk_overlap=0)
        unrelated = await retrieve(
            "quantum chromodynamics", embedder=embedder, store=store, top_k=3, score_threshold=0.5
        )
        assert unrelated == []
        related = await retrieve(
            "rotate the access token", embedder=embedder, store=store, top_k=3, score_threshold=0.5
        )
        assert related
        await store.aclose()

    run(scenario())


def test_blank_query_returns_nothing_without_embedding():
    async def scenario():
        embedder = FakeEmbedder()
        assert await retrieve("   ", embedder=embedder, store=make_store(), top_k=3) == []
        assert embedder.calls == []

    run(scenario())


def test_collection_dimension_mismatch_is_refused():
    async def scenario():
        store = make_store()
        await store.ensure_collection(DIMS)
        await store.ensure_collection(DIMS)  # idempotent
        with pytest.raises(RuntimeError, match="vector size"):
            await store.ensure_collection(DIMS * 2)
        await store.aclose()

    run(scenario())


def test_document_ids_are_scoped_by_notebook():
    nb = "11111111-aaaa-4aaa-8aaa-111111111111"
    assert doc_id_for("a.md", nb) != doc_id_for("a.md")
    assert doc_id_for("a.md", nb) != doc_id_for("a.md", "22222222-bbbb-4bbb-8bbb-222222222222")
    assert doc_id_for("a.md", nb) == doc_id_for("a.md", nb)
    assert {c.notebook_id for c in split_text("hello world", "a.md", 100, 0, nb)} == {nb}
