"""Thin wrapper around the Google Gen AI SDK, so the rest of the app never imports it."""

import asyncio
import logging
from collections.abc import AsyncIterator, Sequence

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from ..gateway import DEFAULT_SYSTEM_PROMPT, Completion, Delta, Finished, UpstreamError
from ..rag.embeddings import Kind, batched
from ..schemas import ChatTurn

logger = logging.getLogger("sagewing.providers.gemini")

# Seconds to wait before each retry of a rate-limited embedding request (the last is unused).
EMBED_RETRY_DELAYS = (2, 5, 10, 20)


def _contents(turns: Sequence[ChatTurn]) -> list[types.Content]:
    return [
        types.Content(
            role="user" if turn.role == "user" else "model",
            parts=[types.Part(text=turn.content)],
        )
        for turn in turns
    ]


def _config(system_prompt: str | None, effort: str | None) -> types.GenerateContentConfig:
    thinking = (
        types.ThinkingConfig(thinking_level=types.ThinkingLevel(effort.upper())) if effort else None
    )
    return types.GenerateContentConfig(
        system_instruction=system_prompt or DEFAULT_SYSTEM_PROMPT, thinking_config=thinking
    )


def _translate(exc: genai_errors.APIError) -> UpstreamError:
    logger.error("Gemini API error: %s", exc)
    if exc.code == 429:
        return UpstreamError(429, "Rate limit reached, try again shortly.")
    return UpstreamError(502, "Upstream model error")


def _usage(response: types.GenerateContentResponse | None) -> Finished:
    meta = response.usage_metadata if response else None
    if meta is None:
        return Finished(0, 0)
    return Finished(meta.prompt_token_count or 0, meta.total_token_count or 0)


class GeminiGateway:
    def __init__(self, api_key: str):
        self._client = genai.Client(api_key=api_key)

    async def stream(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> AsyncIterator[Delta | Finished]:
        last = None
        emitted = False
        try:
            chunks = await self._client.aio.models.generate_content_stream(
                model=model, contents=_contents(turns), config=_config(system_prompt, effort)
            )
            async for chunk in chunks:
                last = chunk
                if chunk.text:
                    emitted = True
                    yield Delta(chunk.text)
        except genai_errors.APIError as exc:
            raise _translate(exc) from exc
        if not emitted:
            raise UpstreamError(502, "Model returned no content")
        yield _usage(last)

    async def complete(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> Completion:
        try:
            response = await self._client.aio.models.generate_content(
                model=model, contents=_contents(turns), config=_config(system_prompt, effort)
            )
        except genai_errors.APIError as exc:
            raise _translate(exc) from exc
        if not response.text:
            raise UpstreamError(502, "Model returned no content")
        return Completion(response.text, _usage(response))

    async def aclose(self) -> None:
        self._client.close()


class GeminiEmbedder:
    def __init__(self, api_key: str, model: str, dimensions: int):
        self._client = genai.Client(api_key=api_key)
        self.model = model
        self.dimensions = dimensions

    async def embed(self, texts: Sequence[str], kind: Kind) -> list[list[float]]:
        task = "RETRIEVAL_DOCUMENT" if kind == "document" else "RETRIEVAL_QUERY"
        vectors: list[list[float]] = []
        try:
            for batch in batched(texts):
                response = await self._embed_batch(batch, task)
                vectors.extend(_normalized(e.values or []) for e in response.embeddings or [])
        except genai_errors.APIError as exc:
            raise _translate(exc) from exc
        return vectors

    async def _embed_batch(self, batch: Sequence[str], task: str) -> types.EmbedContentResponse:
        """One embedding request, retried with backoff while the provider answers 429 (quota is
        per minute, so a short wait usually clears it)."""

        for attempt, delay in enumerate(EMBED_RETRY_DELAYS):
            try:
                return await self._client.aio.models.embed_content(
                    model=self.model,
                    contents=list(batch),
                    config=types.EmbedContentConfig(
                        task_type=task, output_dimensionality=self.dimensions
                    ),
                )
            except genai_errors.APIError as exc:
                if exc.code != 429 or attempt == len(EMBED_RETRY_DELAYS) - 1:
                    raise
                logger.warning("Gemini embeddings rate limited; retrying in %ss", delay)
                await asyncio.sleep(delay)
        raise AssertionError("unreachable")

    async def aclose(self) -> None:
        self._client.close()


def _normalized(vector: list[float]) -> list[float]:
    """Truncated (reduced-dimension) Gemini embeddings are not unit length; cosine needs no
    normalizing, but keeping vectors unit length makes scores comparable across settings."""

    norm = sum(v * v for v in vector) ** 0.5
    return [v / norm for v in vector] if norm else vector
