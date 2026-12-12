"""Thin wrapper around the Google Gen AI SDK, so the rest of the app never imports it."""

import logging
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Protocol

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from .schemas import ChatTurn

logger = logging.getLogger("sagewing.gemini")

DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful, concise assistant. Format answers in Markdown and use fenced code "
    "blocks with a language tag for code."
)


class UpstreamError(Exception):
    """A model-provider failure, carrying only what is safe to show a client."""

    def __init__(self, status: int, public_message: str):
        super().__init__(public_message)
        self.status = status
        self.public_message = public_message


@dataclass(frozen=True)
class Delta:
    text: str


@dataclass(frozen=True)
class Finished:
    prompt_tokens: int
    total_tokens: int

    @property
    def output_tokens(self) -> int:
        # Total minus prompt also covers thinking tokens, which are billed as output.
        return max(self.total_tokens - self.prompt_tokens, 0)


@dataclass(frozen=True)
class Completion:
    text: str
    finished: Finished


class Gateway(Protocol):
    def stream(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> AsyncIterator[Delta | Finished]: ...

    async def complete(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> Completion: ...

    async def aclose(self) -> None: ...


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
