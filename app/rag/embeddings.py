"""Provider-neutral embedding interface. SDK-specific classes live in app/providers/."""

from collections.abc import Sequence
from typing import Literal, Protocol

from ..catalog import EMBEDDING_CATALOG, default_embedding_model
from ..settings import Settings

Kind = Literal["document", "query"]

# Texts per provider request; keeps each call well under provider input limits.
BATCH_SIZE = 64


class Embedder(Protocol):
    model: str
    dimensions: int

    async def embed(self, texts: Sequence[str], kind: Kind) -> list[list[float]]:
        """One vector per text, in order. `kind` lets providers tune for documents vs queries."""
        ...

    async def aclose(self) -> None: ...


def batched(texts: Sequence[str], size: int = BATCH_SIZE) -> list[Sequence[str]]:
    return [texts[i : i + size] for i in range(0, len(texts), size)]


def build_embedder(settings: Settings) -> Embedder:
    """Embedder for the configured (or first available) catalog model. SDKs load lazily."""

    model = default_embedding_model(settings.providers, settings.embedding_model)
    if model is None:
        raise RuntimeError(
            "No embedding model available: set EMBEDDING_MODEL to a catalog model, "
            "and provide the API key of its provider (Gemini or OpenAI)"
        )
    spec = EMBEDDING_CATALOG[model]
    if spec.provider == "gemini" and settings.gemini_api_key:
        from ..providers.gemini import GeminiEmbedder

        return GeminiEmbedder(settings.gemini_api_key, spec.id, spec.dimensions)
    if spec.provider == "openai" and settings.openai_api_key:
        from ..providers.openai import OpenAIEmbedder

        return OpenAIEmbedder(settings.openai_api_key, spec.id, spec.dimensions)
    raise RuntimeError(f"Embedding model '{model}' needs an API key for provider '{spec.provider}'")
