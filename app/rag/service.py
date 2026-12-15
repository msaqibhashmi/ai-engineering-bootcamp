"""One object the HTTP layer talks to: ingestion and retrieval with the configured defaults."""

import logging

from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from ..gateway import UpstreamError
from ..settings import Settings
from .embeddings import Embedder, build_embedder
from .ingest import IngestResult, ingest_text
from .retrieval import retrieve
from .store import Hit, QdrantStore, VectorStore

logger = logging.getLogger("sagewing.rag")

_STORE_ERRORS = (ResponseHandlingException, UnexpectedResponse, ConnectionError, OSError)


class Rag:
    def __init__(self, embedder: Embedder, store: VectorStore, settings: Settings):
        self.embedder = embedder
        self.store = store
        self._settings = settings

    @property
    def defaults(self) -> tuple[int, int]:
        return self._settings.rag_chunk_size, self._settings.rag_chunk_overlap

    async def ingest(
        self,
        source: str,
        text: str,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        notebook_id: str | None = None,
    ) -> IngestResult:
        """Index text under `source`. Raises ValueError for an invalid size/overlap pair."""

        size = chunk_size or self._settings.rag_chunk_size
        overlap = self._settings.rag_chunk_overlap if chunk_overlap is None else chunk_overlap
        try:
            result = await ingest_text(
                source,
                text,
                embedder=self.embedder,
                store=self.store,
                chunk_size=size,
                chunk_overlap=overlap,
                notebook_id=notebook_id,
                markdown_aware=self._settings.rag_markdown_aware,
            )
            # Counts and ids only: file names, text and questions can be sensitive.
            logger.info("ingested doc=%s chunks=%d size=%d overlap=%d", result.doc_id, result.chunks, size, overlap)
            return result
        except _STORE_ERRORS as exc:
            raise _store_down(exc) from exc
        except RuntimeError as exc:
            raise _misconfigured(exc) from exc

    async def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        score_threshold: float | None = None,
        notebook_id: str | None = None,
        sources: list[str] | None = None,
    ) -> list[Hit]:
        threshold = self._settings.rag_score_threshold if score_threshold is None else score_threshold
        try:
            hits = await retrieve(
                query,
                embedder=self.embedder,
                store=self.store,
                top_k=top_k or self._settings.rag_top_k,
                score_threshold=threshold,
                notebook_id=notebook_id,
                sources=sources,
            )
            logger.info(
                "retrieval: scoped=%s hits=%d scores=%s",
                notebook_id is not None,
                len(hits),
                [round(h.score, 3) for h in hits],
            )
            return hits
        except _STORE_ERRORS as exc:
            raise _store_down(exc) from exc
        except RuntimeError as exc:
            raise _misconfigured(exc) from exc

    async def delete(self, notebook_id: str, source: str | None = None) -> None:
        """Remove a notebook's chunks, or just those of one of its sources."""

        try:
            await self.store.delete(notebook_id, source)
        except _STORE_ERRORS as exc:
            raise _store_down(exc) from exc

    async def aclose(self) -> None:
        await self.embedder.aclose()
        await self.store.aclose()


def _store_down(exc: Exception) -> UpstreamError:
    logger.error("Vector store unreachable: %s", exc)
    return UpstreamError(503, "Document store unavailable")


def _misconfigured(exc: RuntimeError) -> UpstreamError:
    logger.error("Vector store misconfigured: %s", exc)
    return UpstreamError(503, "Document store misconfigured")


def build_rag(settings: Settings) -> Rag | None:
    """RAG needs an embedding provider (Gemini or OpenAI key). None when unavailable."""

    try:
        embedder = build_embedder(settings)
    except RuntimeError as exc:
        logger.warning("RAG disabled: %s", exc)
        return None
    logger.info("RAG enabled: %s, collection %s", embedder.model, settings.qdrant_collection)
    return Rag(embedder, QdrantStore(settings.qdrant_url, settings.qdrant_collection), settings)
