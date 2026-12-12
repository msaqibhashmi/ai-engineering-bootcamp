"""Models the API will talk to, and what their usage would cost."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelSpec:
    id: str
    input_per_million: float  # USD per 1M prompt tokens
    output_per_million: float  # USD per 1M output tokens (thinking tokens are billed as output)
    # Thinking levels the model accepts. Source: https://ai.google.dev/gemini-api/docs/thinking
    efforts: tuple[str, ...] = ("low", "medium", "high")


# Paid-tier list prices for text input, checked 2026-12-12 against
# https://ai.google.dev/gemini-api/docs/pricing. The AI Studio free tier costs nothing but is
# rate limited; these figures show what the same usage would cost on the paid tier.
CATALOG: dict[str, ModelSpec] = {
    spec.id: spec
    for spec in (
        ModelSpec("gemini-3.8-flash", 0.75, 3.75),
        ModelSpec("gemini-3.5-flash-lite", 0.30, 2.50, ("minimal", "low", "medium", "high")),
        ModelSpec("gemini-3.1-flash-lite", 0.25, 1.50, ("minimal", "low", "medium", "high")),
        ModelSpec("gemini-2.5-flash-lite", 0.10, 0.40),
    )
}


def allowed_model_ids(default_model: str) -> list[str]:
    """Catalog models from the most to the least capable (priciest first), then a custom default."""

    ranked = sorted(CATALOG.values(), key=lambda s: s.output_per_million, reverse=True)
    ids = [spec.id for spec in ranked]
    return ids if default_model in CATALOG else [*ids, default_model]


def efforts_for(model: str) -> tuple[str, ...]:
    """Thinking levels a model accepts; empty for models we have no data about."""

    spec = CATALOG.get(model)
    return spec.efforts if spec else ()


def estimate_cost(model: str, prompt_tokens: int, output_tokens: int) -> float:
    """USD for one call. Unknown models are priced at the highest known rate, never lower."""

    spec = CATALOG.get(model) or max(CATALOG.values(), key=lambda s: s.output_per_million)
    return (prompt_tokens * spec.input_per_million + output_tokens * spec.output_per_million) / 1e6
