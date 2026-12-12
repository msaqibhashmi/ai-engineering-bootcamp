"""Thin wrapper around the Anthropic SDK, so the rest of the app never imports it."""

import logging
from collections.abc import AsyncIterator, Sequence

import anthropic

from ..gateway import DEFAULT_SYSTEM_PROMPT, Completion, Delta, Finished, UpstreamError
from ..schemas import ChatTurn

logger = logging.getLogger("sagewing.providers.anthropic")

MAX_OUTPUT_TOKENS = 16_000


def _params(
    turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
) -> dict:
    params: dict = {
        "model": model,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "system": system_prompt or DEFAULT_SYSTEM_PROMPT,
        "messages": [{"role": t.role, "content": t.content} for t in turns],
    }
    if effort:
        params["output_config"] = {"effort": effort}
    return params


def _translate(exc: anthropic.APIError) -> UpstreamError:
    logger.error("Anthropic API error: %s", exc)
    if isinstance(exc, anthropic.RateLimitError):
        return UpstreamError(429, "Rate limit reached, try again shortly.")
    return UpstreamError(502, "Upstream model error")


def _check(message: anthropic.types.Message) -> None:
    if message.stop_reason == "refusal":
        raise UpstreamError(502, "The model declined to answer this request")


def _usage(message: anthropic.types.Message) -> Finished:
    u = message.usage
    prompt = u.input_tokens + (u.cache_creation_input_tokens or 0) + (u.cache_read_input_tokens or 0)
    return Finished(prompt, prompt + u.output_tokens)


class AnthropicGateway:
    def __init__(self, api_key: str):
        self._client = anthropic.AsyncAnthropic(api_key=api_key)

    async def stream(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> AsyncIterator[Delta | Finished]:
        emitted = False
        try:
            async with self._client.messages.stream(
                **_params(turns, model, system_prompt, effort)
            ) as stream:
                async for text in stream.text_stream:
                    emitted = True
                    yield Delta(text)
                final = await stream.get_final_message()
        except anthropic.APIError as exc:
            raise _translate(exc) from exc
        _check(final)
        if not emitted:
            raise UpstreamError(502, "Model returned no content")
        yield _usage(final)

    async def complete(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> Completion:
        try:
            message = await self._client.messages.create(
                **_params(turns, model, system_prompt, effort)
            )
        except anthropic.APIError as exc:
            raise _translate(exc) from exc
        _check(message)
        text = "".join(b.text for b in message.content if b.type == "text")
        if not text:
            raise UpstreamError(502, "Model returned no content")
        return Completion(text, _usage(message))

    async def aclose(self) -> None:
        await self._client.close()
