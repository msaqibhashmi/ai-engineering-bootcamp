"""Retrieval: embed the question and fetch the closest chunks."""

from .embeddings import Embedder
from .store import Hit, VectorStore


async def retrieve(
    query: str,
    *,
    embedder: Embedder,
    store: VectorStore,
    top_k: int,
    score_threshold: float | None = None,
    notebook_id: str | None = None,
) -> list[Hit]:
    """Top-k chunks by cosine similarity, best first, dropping any below the threshold.

    With `notebook_id`, only that notebook's chunks are searched."""

    if not query.strip():
        return []
    await store.ensure_collection(embedder.dimensions)
    [vector] = await embedder.embed([query], "query")
    return await store.search(vector, top_k, score_threshold or None, notebook_id)
