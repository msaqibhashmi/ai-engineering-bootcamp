"""Models the API will talk to, and what their usage would cost."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelSpec:
    id: str
    provider: str  # "gemini", "openai" or "anthropic"
    input_per_million: float  # USD per 1M prompt tokens
    output_per_million: float  # USD per 1M output tokens (thinking tokens are billed as output)
    # Thinking levels the model accepts. Source: https://ai.google.dev/gemini-api/docs/thinking
    efforts: tuple[str, ...] = ("low", "medium", "high")


PROVIDERS = ("gemini", "openai", "anthropic")
_PREFIXES = {"gemini-": "gemini", "gpt-": "openai", "claude-": "anthropic"}

# List prices for text input in USD per 1M tokens, checked 2026-12-12 against each provider's
# pricing page (ai.google.dev/gemini-api/docs/pricing, developers.openai.com/api/docs/pricing,
# platform.claude.com/docs/en/about-claude/pricing). The Gemini free tier costs nothing but is
# rate limited; these figures show what the same usage would cost on a paid tier.
# Efforts are the reasoning levels each model is known to accept; empty means "provider decides".
CATALOG: dict[str, ModelSpec] = {
    spec.id: spec
    for spec in (
        ModelSpec("gemini-3.8-flash", "gemini", 0.75, 3.75),
        ModelSpec("gemini-3.5-flash-lite", "gemini", 0.30, 2.50, ("minimal", "low", "medium", "high")),
        ModelSpec("gemini-3.1-flash-lite", "gemini", 0.25, 1.50, ("minimal", "low", "medium", "high")),
        ModelSpec("gemini-2.5-flash-lite", "gemini", 0.10, 0.40),
        ModelSpec("gpt-6.3-astra", "openai", 8.00, 40.00, ("low", "medium", "high")),
        ModelSpec("gpt-6.2-sol", "openai", 2.00, 10.00, ("low", "medium", "high")),
        ModelSpec("gpt-6.1-terra", "openai", 1.00, 5.00, ()),
        ModelSpec("gpt-6-luna", "openai", 0.10, 0.50, ()),
        ModelSpec("claude-fable-5-2", "anthropic", 8.00, 40.00, ("low", "medium", "high")),
        ModelSpec("claude-opus-5-5", "anthropic", 4.00, 20.00, ("low", "medium", "high")),
        ModelSpec("claude-sonnet-5-5", "anthropic", 2.00, 10.00, ("low", "medium", "high")),
        ModelSpec("claude-haiku-5-5", "anthropic", 0.10, 0.50, ("low", "medium", "high")),
    )
}


@dataclass(frozen=True)
class EmbeddingSpec:
    id: str
    provider: str  # "gemini" or "openai" (Anthropic has no embeddings API)
    dimensions: int  # vector size we request and store
    per_million: float  # USD per 1M input tokens


# Embedding models for RAG, in order of preference when none is configured. The prices are
# estimates (see the note above); verify them on each provider's pricing page before relying on them.
# Changing the model or its dimensions requires re-ingesting: vectors from different models are
# not comparable, and a Qdrant collection has a fixed vector size.
EMBEDDING_CATALOG: dict[str, EmbeddingSpec] = {
    spec.id: spec
    for spec in (
        EmbeddingSpec("gemini-embedding-001", "gemini", 768, 0.15),
        EmbeddingSpec("text-embedding-3-small", "openai", 1536, 0.02),
    )
}


def default_embedding_model(providers: set[str] | frozenset[str], configured: str = "") -> str | None:
    """The configured embedding model, else the first catalog model whose provider has a key."""

    if configured:
        return configured if EMBEDDING_CATALOG.get(configured, None) else None
    return next((s.id for s in EMBEDDING_CATALOG.values() if s.provider in providers), None)


def provider_for(model: str) -> str | None:
    """Catalog provider, or one inferred from the id prefix for custom models."""

    spec = CATALOG.get(model)
    if spec:
        return spec.provider
    return next((p for prefix, p in _PREFIXES.items() if model.startswith(prefix)), None)


def allowed_model_ids(providers: set[str] | frozenset[str], custom_default: str = "") -> list[str]:
    """Catalog models of the enabled providers, priciest (most capable) first.

    A custom default model (not in the catalog) is appended when its provider is enabled."""

    ranked = sorted(
        (s for s in CATALOG.values() if s.provider in providers),
        key=lambda s: s.output_per_million,
        reverse=True,
    )
    ids = [spec.id for spec in ranked]
    if custom_default and custom_default not in CATALOG and provider_for(custom_default) in providers:
        ids.append(custom_default)
    return ids


def efforts_for(model: str) -> tuple[str, ...]:
    """Thinking levels a model accepts; empty for models we have no data about."""

    spec = CATALOG.get(model)
    return spec.efforts if spec else ()


def estimate_cost(model: str, prompt_tokens: int, output_tokens: int) -> float:
    """USD for one call. Unknown models are priced at the highest known rate, never lower."""

    spec = CATALOG.get(model) or max(CATALOG.values(), key=lambda s: s.output_per_million)
    return (prompt_tokens * spec.input_per_million + output_tokens * spec.output_per_million) / 1e6
