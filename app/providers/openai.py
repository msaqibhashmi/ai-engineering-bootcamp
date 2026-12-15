"""Thin wrapper around the OpenAI SDK (Chat Completions), so the rest of the app never imports it."""

import logging
from collections.abc import AsyncIterator, Sequence

import openai

from ..gateway import DEFAULT_SYSTEM_PROMPT, Completion, Delta, Finished, UpstreamError
from ..rag.embeddings import Kind, batched
from ..schemas import ChatTurn

logger = logging.getLogger("sagewing.providers.openai")


def _messages(turns: Sequence[ChatTurn], system_prompt: str | None) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": system_prompt or DEFAULT_SYSTEM_PROMPT},
        *({"role": turn.role, "content": turn.content} for turn in turns),
    ]


def _extra(effort: str | None) -> dict[str, str]:
    return {"reasoning_effort": effort} if effort else {}


def _translate(exc: openai.APIError) -> UpstreamError:
    logger.error("OpenAI API error: %s", exc)
    if isinstance(exc, openai.RateLimitError):
        return UpstreamError(429, "Rate limit reached, try again shortly.")
    return UpstreamError(502, "Upstream model error")


def _usage(usage: openai.types.CompletionUsage | None) -> Finished:
    if usage is None:
        return Finished(0, 0)
    return Finished(usage.prompt_tokens, usage.total_tokens)


class OpenAIGateway:
    def __init__(self, api_key: str):
        self._client = openai.AsyncOpenAI(api_key=api_key)

    async def stream(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> AsyncIterator[Delta | Finished]:
        usage = None
        emitted = False
        try:
            chunks = await self._client.chat.completions.create(
                model=model,
                messages=_messages(turns, system_prompt),
                stream=True,
                stream_options={"include_usage": True},
                **_extra(effort),
            )
            async for chunk in chunks:
                if chunk.usage:
                    usage = chunk.usage
                if chunk.choices and chunk.choices[0].delta.content:
                    emitted = True
                    yield Delta(chunk.choices[0].delta.content)
        except openai.APIError as exc:
            raise _translate(exc) from exc
        if not emitted:
            raise UpstreamError(502, "Model returned no content")
        yield _usage(usage)

    async def complete(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> Completion:
        try:
            response = await self._client.chat.completions.create(
                model=model, messages=_messages(turns, system_prompt), **_extra(effort)
            )
        except openai.APIError as exc:
            raise _translate(exc) from exc
        text = response.choices[0].message.content if response.choices else None
        if not text:
            raise UpstreamError(502, "Model returned no content")
        return Completion(text, _usage(response.usage))

    async def aclose(self) -> None:
        await self._client.close()


class OpenAIEmbedder:
    def __init__(self, api_key: str, model: str, dimensions: int):
        self._client = openai.AsyncOpenAI(api_key=api_key)
        self.model = model
        self.dimensions = dimensions

    async def embed(self, texts: Sequence[str], kind: Kind) -> list[list[float]]:
        # OpenAI embeddings do not distinguish documents from queries, so `kind` is unused.
        vectors: list[list[float]] = []
        try:
            for batch in batched(texts):
                response = await self._client.embeddings.create(
                    model=self.model, input=list(batch), dimensions=self.dimensions
                )
                vectors.extend(item.embedding for item in sorted(response.data, key=lambda d: d.index))
        except openai.APIError as exc:
            raise _translate(exc) from exc
        return vectors

    async def aclose(self) -> None:
        await self._client.close()
