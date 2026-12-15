"""Runtime configuration, read once from the environment."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_MODEL = "gemini-3.5-flash-lite"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    # Empty means "DEFAULT_MODEL if available, else the cheapest enabled model".
    default_model: str = ""
    # Shared secret between the web server and this API. Empty disables auth (local dev only).
    access_token: str = ""
    rate_limit_per_minute: int = 30
    # RAG. Empty embedding_model means "first catalog embedding model whose provider has a key".
    embedding_model: str = ""
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "sagewing_chunks"
    # Chunk sizes are in characters (RecursiveCharacterTextSplitter default length function).
    rag_chunk_size: int = 500
    rag_chunk_overlap: int = 100
    rag_top_k: int = 4
    rag_score_threshold: float = 0.0
    # Rewrite follow-up questions into standalone search queries with a cheap model (one extra call
    # per follow-up). Empty rag_rewrite_model means the cheapest enabled chat model.
    # Prefer headings as split points in .md files.
    rag_markdown_aware: bool = True
    rag_query_rewrite: bool = False
    rag_rewrite_model: str = ""

    def __post_init__(self) -> None:
        if self.rag_chunk_size < 1:
            raise ValueError("RAG_CHUNK_SIZE must be at least 1")
        if not 0 <= self.rag_chunk_overlap < self.rag_chunk_size:
            raise ValueError("RAG_CHUNK_OVERLAP must be >= 0 and smaller than RAG_CHUNK_SIZE")
        if self.rag_top_k < 1:
            raise ValueError("RAG_TOP_K must be at least 1")
        if not 0.0 <= self.rag_score_threshold <= 1.0:
            raise ValueError("RAG_SCORE_THRESHOLD must be between 0 and 1")

    @property
    def providers(self) -> frozenset[str]:
        """Providers that have an API key."""
        keys = {
            "gemini": self.gemini_api_key,
            "openai": self.openai_api_key,
            "anthropic": self.anthropic_api_key,
        }
        return frozenset(name for name, key in keys.items() if key)

    @classmethod
    def from_env(cls) -> "Settings":
        # For local runs; in containers the variables come from the runtime instead.
        load_dotenv(Path(__file__).resolve().parent.parent / ".env")
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
            # GEMINI_MODEL is the pre-multi-provider name, still honored.
            default_model=(os.getenv("DEFAULT_MODEL") or os.getenv("GEMINI_MODEL") or "").strip(),
            access_token=os.getenv("API_ACCESS_TOKEN", ""),
            rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MIN", "30")),
            embedding_model=os.getenv("EMBEDDING_MODEL", "").strip(),
            qdrant_url=os.getenv("QDRANT_URL", "http://localhost:6333").strip(),
            qdrant_collection=os.getenv("QDRANT_COLLECTION", "sagewing_chunks").strip(),
            rag_chunk_size=int(os.getenv("RAG_CHUNK_SIZE", "500")),
            rag_chunk_overlap=int(os.getenv("RAG_CHUNK_OVERLAP", "100")),
            rag_top_k=int(os.getenv("RAG_TOP_K", "4")),
            rag_score_threshold=float(os.getenv("RAG_SCORE_THRESHOLD", "0.0")),
            rag_markdown_aware=os.getenv("RAG_MARKDOWN_AWARE", "true").strip().lower() in ("1", "true", "yes", "on"),
            rag_query_rewrite=os.getenv("RAG_QUERY_REWRITE", "false").strip().lower() in ("1", "true", "yes", "on"),
            rag_rewrite_model=os.getenv("RAG_REWRITE_MODEL", "").strip(),
        )
