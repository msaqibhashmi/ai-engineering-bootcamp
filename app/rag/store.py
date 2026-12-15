"""Vector store: a small protocol plus the Qdrant implementation."""

import uuid
from dataclasses import dataclass
from typing import Protocol

from qdrant_client import AsyncQdrantClient, models

from .chunking import Chunk

_POINT_NAMESPACE = uuid.UUID("0b6c6a52-2f1c-4d0e-8c7a-3d8b6f4f9a21")


@dataclass(frozen=True)
class Hit:
    score: float  # cosine similarity, higher is closer
    source: str
    chunk_index: int
    start: int
    text: str


class VectorStore(Protocol):
    async def ensure_collection(self, dimensions: int) -> None: ...

    async def replace_document(
        self, doc_id: str, chunks: list[Chunk], vectors: list[list[float]]
    ) -> None:
        """Delete the document's existing points, then insert these chunks."""
        ...

    async def search(
        self,
        vector: list[float],
        top_k: int,
        score_threshold: float | None = None,
        notebook_id: str | None = None,
        sources: list[str] | None = None,
    ) -> list[Hit]:
        """Closest chunks; only from `notebook_id` and, when given, only from these `sources`."""
        ...

    async def delete(self, notebook_id: str, source: str | None = None) -> None:
        """Remove a whole notebook, or just one source of it."""
        ...

    async def aclose(self) -> None: ...


def _match(**fields: str) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key=k, match=models.MatchValue(value=v)) for k, v in fields.items()]
    )


def point_id(doc_id: str, index: int) -> str:
    return str(uuid.uuid5(_POINT_NAMESPACE, f"{doc_id}:{index}"))


class QdrantStore:
    def __init__(self, url: str, collection: str):
        self._url = url
        self._collection = collection
        self._connection: AsyncQdrantClient | None = None
        self._ready_dimensions: int | None = None

    @property
    def _client(self) -> AsyncQdrantClient:
        """Created on first use, so building the app never touches the network."""

        if self._connection is None:
            # ":memory:" gives an in-process store, used by tests and quick experiments.
            self._connection = (
                AsyncQdrantClient(location=self._url)
                if self._url == ":memory:"
                else AsyncQdrantClient(url=self._url)
            )
        return self._connection

    async def ensure_collection(self, dimensions: int) -> None:
        """Create the collection if missing; refuse to reuse one built with other dimensions."""

        if self._ready_dimensions == dimensions:
            return
        if await self._client.collection_exists(self._collection):
            info = await self._client.get_collection(self._collection)
            vectors = info.config.params.vectors
            size = vectors.size if isinstance(vectors, models.VectorParams) else None
            if size != dimensions:
                raise RuntimeError(
                    f"Collection '{self._collection}' has vector size {size}, expected {dimensions}. "
                    "The embedding model changed: use a new QDRANT_COLLECTION or delete this one "
                    "and re-ingest."
                )
        else:
            await self._client.create_collection(
                self._collection,
                vectors_config=models.VectorParams(size=dimensions, distance=models.Distance.COSINE),
            )
        # Indexes make deleting and filtering by document or notebook efficient. Creating one that
        # already exists is harmless, and it also upgrades collections made before notebooks.
        for field in ("doc_id", "notebook_id", "source"):
            await self._client.create_payload_index(
                self._collection, field, models.PayloadSchemaType.KEYWORD
            )
        self._ready_dimensions = dimensions

    async def replace_document(
        self, doc_id: str, chunks: list[Chunk], vectors: list[list[float]]
    ) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors must have the same length")
        await self._delete_where(doc_id=doc_id)
        if not chunks:
            return
        await self._client.upsert(
            self._collection,
            points=[
                models.PointStruct(
                    id=point_id(chunk.doc_id, chunk.index),
                    vector=vector,
                    payload={
                        "doc_id": chunk.doc_id,
                        "source": chunk.source,
                        "chunk_index": chunk.index,
                        "start": chunk.start,
                        "text": chunk.text,
                        **({"notebook_id": chunk.notebook_id} if chunk.notebook_id else {}),
                    },
                )
                for chunk, vector in zip(chunks, vectors, strict=True)
            ],
            wait=True,
        )

    async def search(
        self,
        vector: list[float],
        top_k: int,
        score_threshold: float | None = None,
        notebook_id: str | None = None,
        sources: list[str] | None = None,
    ) -> list[Hit]:
        conditions: list[models.Condition] = []
        if notebook_id:
            conditions.append(models.FieldCondition(key="notebook_id", match=models.MatchValue(value=notebook_id)))
        if sources is not None:
            conditions.append(models.FieldCondition(key="source", match=models.MatchAny(any=sources)))
        response = await self._client.query_points(
            self._collection,
            query=vector,
            limit=top_k,
            score_threshold=score_threshold,
            query_filter=models.Filter(must=conditions) if conditions else None,
            with_payload=True,
        )
        return [
            Hit(
                score=point.score,
                source=point.payload["source"],
                chunk_index=point.payload["chunk_index"],
                start=point.payload["start"],
                text=point.payload["text"],
            )
            for point in response.points
            if point.payload
        ]

    async def delete(self, notebook_id: str, source: str | None = None) -> None:
        if not await self._client.collection_exists(self._collection):
            return
        await self._delete_where(notebook_id=notebook_id, **({"source": source} if source else {}))

    async def _delete_where(self, **fields: str) -> None:
        await self._client.delete(
            self._collection, points_selector=models.FilterSelector(filter=_match(**fields)), wait=True
        )

    async def aclose(self) -> None:
        if self._connection is not None:
            await self._connection.close()

