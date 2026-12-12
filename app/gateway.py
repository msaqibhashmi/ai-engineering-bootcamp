"""Provider-neutral types and routing. Provider SDKs live only under app/providers/."""

import logging
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Protocol

from .catalog import provider_for
from .schemas import ChatTurn
from .settings import Settings

logger = logging.getLogger("sagewing.gateway")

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


class MultiGateway:
    """Sends each request to the provider that owns the requested model."""

    def __init__(self, providers: dict[str, Gateway]):
        self._providers = providers

    def _for(self, model: str) -> Gateway:
        gateway = self._providers.get(provider_for(model) or "")
        if gateway is None:
            raise UpstreamError(400, f"No provider is configured for model '{model}'")
        return gateway

    def stream(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> AsyncIterator[Delta | Finished]:
        return self._for(model).stream(turns, model, system_prompt, effort)

    async def complete(
        self, turns: Sequence[ChatTurn], model: str, system_prompt: str | None, effort: str | None
    ) -> Completion:
        return await self._for(model).complete(turns, model, system_prompt, effort)

    async def aclose(self) -> None:
        for gateway in self._providers.values():
            await gateway.aclose()


def build_gateway(settings: Settings) -> MultiGateway:
    """One gateway per provider that has an API key. SDKs are imported only when used."""

    providers: dict[str, Gateway] = {}
    if settings.gemini_api_key:
        from .providers.gemini import GeminiGateway

        providers["gemini"] = GeminiGateway(settings.gemini_api_key)
    if settings.openai_api_key:
        from .providers.openai import OpenAIGateway

        providers["openai"] = OpenAIGateway(settings.openai_api_key)
    if settings.anthropic_api_key:
        from .providers.anthropic import AnthropicGateway

        providers["anthropic"] = AnthropicGateway(settings.anthropic_api_key)
    logger.info("Providers enabled: %s", ", ".join(providers) or "none")
    return MultiGateway(providers)
