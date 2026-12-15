"""Ingestion: split text, embed the chunks, and replace the source's points in the store."""

from dataclasses import dataclass

from .chunking import doc_id_for, split_text
from .embeddings import BATCH_SIZE, Embedder, batched
from .store import VectorStore


@dataclass(frozen=True)
class IngestResult:
    doc_id: str
    source: str
    chunks: int


async def ingest_text(
    source: str,
    text: str,
    *,
    embedder: Embedder,
    store: VectorStore,
    chunk_size: int,
    chunk_overlap: int,
    notebook_id: str | None = None,
    markdown_aware: bool = False,
) -> IngestResult:
    """Index `text` under `source` (in `notebook_id` if given). The same source replaces its chunks."""

    chunks = split_text(
        text,
        source,
        chunk_size,
        chunk_overlap,
        notebook_id,
        markdown=markdown_aware and source.lower().endswith(".md"),
    )
    vectors: list[list[float]] = []
    for batch in batched([c.text for c in chunks], BATCH_SIZE):
        vectors.extend(await embedder.embed(batch, "document"))
    if len(vectors) != len(chunks):
        raise RuntimeError("Embedder returned a different number of vectors than texts")
    await store.ensure_collection(embedder.dimensions)
    doc_id = doc_id_for(source, notebook_id)
    await store.replace_document(doc_id, chunks, vectors)
    return IngestResult(doc_id, source, len(chunks))
