"""Sagewing API: streaming chat and one-shot answers on Gemini, OpenAI or Claude models."""

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Path, Query
from fastapi.responses import StreamingResponse

from .catalog import CATALOG, allowed_model_ids, efforts_for, estimate_cost, provider_for
from .gateway import DEFAULT_SYSTEM_PROMPT, Delta, Finished, Gateway, UpstreamError, build_gateway
from .guard import build_access_guard
from .schemas import (
    AskReply,
    AskRequest,
    ChatRequest,
    ChatTurn,
    DeleteReply,
    IngestReply,
    IngestRequest,
    ModelEntry,
    ModelList,
    NOTEBOOK_ID_PATTERN,
    RetrievedChunk,
    RetrieveReply,
    RetrieveRequest,
    TokenUsage,
)
from .rag.prompt import build_system_prompt
from .rag.rewrite import standalone_query
from .rag.service import Rag, build_rag
from .settings import DEFAULT_MODEL, Settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sagewing")


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def create_app(
    settings: Settings | None = None, gateway: Gateway | None = None, rag: Rag | None = None
) -> FastAPI:
    """Build the app. Tests inject their own settings, gateway and RAG service."""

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
        app.state.rag = rag or build_rag(settings)
        yield
        await app.state.gateway.aclose()
        if app.state.rag:
            await app.state.rag.aclose()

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

    rewrite_model = settings.rag_rewrite_model or min(
        allowed, key=lambda m: CATALOG[m].output_per_million if m in CATALOG else float("inf"), default=""
    )
    if settings.rag_rewrite_model and settings.rag_rewrite_model not in allowed:
        raise RuntimeError(
            f"RAG_REWRITE_MODEL '{settings.rag_rewrite_model}' is unknown or its provider has no API key"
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

    def require_rag() -> Rag:
        if app.state.rag is None:
            raise HTTPException(
                status_code=503,
                detail="Document search is not configured (needs a Gemini or OpenAI API key)",
            )
        return app.state.rag

    async def chat_events(request: ChatRequest, model: str) -> AsyncIterator[str]:
        """[sources] → token* → usage → done, or a single error event."""

        started = time.perf_counter()
        finished: Finished | None = None
        system_prompt = request.system_prompt
        try:
            if request.use_rag:
                question = request.messages[-1].content
                query = question
                if settings.rag_query_rewrite and len(request.messages) > 1:
                    # Follow-ups like "and the motor?" only make sense with the conversation.
                    query = await standalone_query(
                        app.state.gateway, rewrite_model, request.messages[:-1], question
                    )
                hits = await app.state.rag.retrieve(
                    query, notebook_id=request.notebook_id, sources=request.sources
                )
                yield _sse(
                    "sources",
                    {
                        "sources": [
                            {"n": n, **RetrievedChunk(**vars(hit)).model_dump()}
                            for n, hit in enumerate(hits, 1)
                        ],
                        # Only present when the search query differs from what the user typed.
                        **({"query": query} if query != question else {}),
                    },
                )
                system_prompt = build_system_prompt(system_prompt or DEFAULT_SYSTEM_PROMPT, hits)
            async for item in app.state.gateway.stream(
                request.messages, model, system_prompt, request.effort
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
        if request.use_rag:
            require_rag()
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

    @app.post("/ingest", response_model=IngestReply, dependencies=[guard])
    async def ingest(request: IngestRequest) -> IngestReply:
        """Chunk, embed and index a .txt or .md document; the same `source` replaces its old chunks."""

        rag = require_rag()
        default_size, default_overlap = rag.defaults
        size = request.chunk_size or default_size
        overlap = default_overlap if request.chunk_overlap is None else request.chunk_overlap
        if overlap >= size:
            raise HTTPException(status_code=422, detail="chunk_overlap must be smaller than chunk_size")
        try:
            result = await rag.ingest(
                request.source, request.text, size, overlap, request.notebook_id
            )
        except UpstreamError as exc:
            raise HTTPException(status_code=exc.status, detail=exc.public_message) from exc
        return IngestReply(
            doc_id=result.doc_id,
            source=result.source,
            chunks=result.chunks,
            chunk_size=size,
            chunk_overlap=overlap,
        )

    @app.post("/retrieve", response_model=RetrieveReply, dependencies=[guard])
    async def retrieve(request: RetrieveRequest) -> RetrieveReply:
        """The closest chunks for a query, best first. No model call: use it to check retrieval."""

        rag = require_rag()
        try:
            hits = await rag.retrieve(
                request.query, request.top_k, request.score_threshold, request.notebook_id, request.sources
            )
        except UpstreamError as exc:
            raise HTTPException(status_code=exc.status, detail=exc.public_message) from exc
        return RetrieveReply(hits=[RetrievedChunk(**vars(hit)) for hit in hits])

    @app.delete("/notebooks/{notebook_id}", response_model=DeleteReply, dependencies=[guard])
    async def delete_notebook(
        notebook_id: str = Path(pattern=NOTEBOOK_ID_PATTERN),
    ) -> DeleteReply:
        """Remove every chunk of a notebook. Deleting a notebook with no chunks is not an error."""

        return await _delete(notebook_id, None)

    @app.delete("/notebooks/{notebook_id}/sources", response_model=DeleteReply, dependencies=[guard])
    async def delete_notebook_source(
        notebook_id: str = Path(pattern=NOTEBOOK_ID_PATTERN),
        source: str = Query(min_length=1, max_length=200),
    ) -> DeleteReply:
        """Remove one source (file) from a notebook."""

        return await _delete(notebook_id, source)

    async def _delete(notebook_id: str, source: str | None) -> DeleteReply:
        rag = require_rag()
        try:
            await rag.delete(notebook_id, source)
        except UpstreamError as exc:
            raise HTTPException(status_code=exc.status, detail=exc.public_message) from exc
        return DeleteReply()

    return app


app = create_app()
