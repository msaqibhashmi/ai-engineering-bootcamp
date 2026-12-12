"""Sagewing API: streaming chat and one-shot answers on Gemini, OpenAI or Claude models."""

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from .catalog import CATALOG, allowed_model_ids, efforts_for, estimate_cost, provider_for
from .gateway import Delta, Finished, Gateway, UpstreamError, build_gateway
from .guard import build_access_guard
from .schemas import (
    AskReply,
    AskRequest,
    ChatRequest,
    ChatTurn,
    ModelEntry,
    ModelList,
    TokenUsage,
)
from .settings import DEFAULT_MODEL, Settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sagewing")


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def create_app(settings: Settings | None = None, gateway: Gateway | None = None) -> FastAPI:
    """Build the app. Tests inject their own settings and gateway."""

    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not settings.providers:
            raise RuntimeError(
                "Set at least one of GEMINI_API_KEY, OPENAI_API_KEY or ANTHROPIC_API_KEY"
            )
        if not settings.access_token:
            logger.warning("API_ACCESS_TOKEN is not set: the API is unauthenticated (dev only)")
        app.state.gateway = gateway or build_gateway(settings)
        yield
        await app.state.gateway.aclose()

    app = FastAPI(title="Sagewing API", version="2.0.0", lifespan=lifespan)
    guard = Depends(build_access_guard(settings))
    allowed = allowed_model_ids(settings.providers, settings.default_model)
    if settings.default_model and settings.default_model not in allowed:
        raise RuntimeError(
            f"DEFAULT_MODEL '{settings.default_model}' is unknown or its provider has no API key"
        )
    default_model = settings.default_model or (
        DEFAULT_MODEL
        if DEFAULT_MODEL in allowed
        else min(allowed, key=lambda m: CATALOG[m].output_per_million, default="")
    )

    def pick_model(requested: str | None) -> str:
        model = requested or default_model
        if model not in allowed:
            raise HTTPException(status_code=400, detail=f"Unsupported model '{model}'. Allowed: {allowed}")
        return model

    def check_effort(model: str, effort: str | None) -> None:
        if effort and effort not in efforts_for(model):
            supported = list(efforts_for(model))
            raise HTTPException(
                status_code=400,
                detail=f"Model '{model}' does not support effort '{effort}'. Supported: {supported}",
            )

    def usage_for(model: str, started: float, finished: Finished) -> TokenUsage:
        cost = estimate_cost(model, finished.prompt_tokens, finished.output_tokens)
        return TokenUsage(
            model=model,
            tokens_used=finished.total_tokens,
            latency_ms=int((time.perf_counter() - started) * 1000),
            cost_usd=round(cost, 6),
        )

    async def chat_events(request: ChatRequest, model: str) -> AsyncIterator[str]:
        """token* → usage → done, or a single error event."""

        started = time.perf_counter()
        finished: Finished | None = None
        try:
            async for item in app.state.gateway.stream(
                request.messages, model, request.system_prompt, request.effort
            ):
                if isinstance(item, Delta):
                    yield _sse("token", {"text": item.text})
                else:
                    finished = item
        except UpstreamError as exc:
            yield _sse("error", {"message": exc.public_message, "code": exc.status})
            return
        except Exception:
            logger.exception("Unexpected streaming failure")
            yield _sse("error", {"message": "Unexpected error", "code": 500})
            return

        yield _sse("usage", usage_for(model, started, finished or Finished(0, 0)).model_dump())
        yield _sse("done", {})

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/models", response_model=ModelList, dependencies=[guard])
    async def models() -> ModelList:
        def entry(model_id: str) -> ModelEntry:
            spec = CATALOG.get(model_id)
            return ModelEntry(
                id=model_id,
                provider=provider_for(model_id),
                input_per_1k=spec.input_per_million / 1000 if spec else None,
                output_per_1k=spec.output_per_million / 1000 if spec else None,
                efforts=list(efforts_for(model_id)),
            )

        return ModelList(default=default_model, models=[entry(m) for m in allowed])

    @app.post("/chat/stream", dependencies=[guard])
    async def chat_stream(request: ChatRequest) -> StreamingResponse:
        """Multi-turn chat streamed token by token as Server-Sent Events."""

        model = pick_model(request.model)
        check_effort(model, request.effort)
        return StreamingResponse(
            chat_events(request, model),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.post("/ask", response_model=AskReply, dependencies=[guard])
    async def ask(request: AskRequest) -> AskReply:
        """One question, one complete answer, no streaming."""

        model = pick_model(request.model)
        check_effort(model, request.effort)
        started = time.perf_counter()
        try:
            completion = await app.state.gateway.complete(
                [ChatTurn(role="user", content=request.question)],
                model,
                request.system_prompt,
                request.effort,
            )
        except UpstreamError as exc:
            raise HTTPException(status_code=exc.status, detail=exc.public_message) from exc
        return AskReply(answer=completion.text, usage=usage_for(model, started, completion.finished))

    return app


app = create_app()
