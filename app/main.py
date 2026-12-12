"""Ask API — structured output, guardrails + retry, model swapping, and cost visibility on Gemini."""

import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger("ask-api")
logging.basicConfig(level=logging.INFO)

# Local dev: load .env next to the project root. In Docker the env vars come from the runtime.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Per-1K-token (input, output) USD from the Gemini API paid-tier price list (text input;
# output includes thinking tokens), checked 2026-12-12. The AI Studio free tier is $0 but has
# rate limits; these figures show what the same usage would cost on the paid tier.
# Source: https://ai.google.dev/gemini-api/docs/pricing
MODEL_PRICES_PER_1K: dict[str, tuple[float, float]] = {
    # Flash-Lite (cheapest family), newest first
    "gemini-3.5-flash-lite": (0.0003, 0.0025),
    "gemini-3.1-flash-lite": (0.00025, 0.0015),
    "gemini-2.5-flash-lite": (0.0001, 0.0004),
    # Flash (latest). List price doubles on 2027-01-01: update to (0.0015, 0.0075).
    "gemini-3.8-flash": (0.00075, 0.00375),
}

# Allowlist so callers can't make us spend tokens on arbitrary / expensive models.
ALLOWED_MODELS = set(MODEL_PRICES_PER_1K) | {DEFAULT_MODEL}


class Answer(BaseModel):
    """Structured model output — this is what turns a chatbot into a component."""

    answer: str
    confidence: float = Field(ge=0.0, le=1.0)
    sources_needed: bool


class AskRequest(BaseModel):
    """Typed request body so bad input is rejected before we spend tokens."""

    question: str = Field(min_length=1, max_length=8000)
    system_prompt: str | None = Field(default=None, max_length=4000)
    force_bad: bool = False  # Demo knob — first attempt breaks the schema on purpose.
    model: str | None = None  # Optional override to swap models live.


class AskResponse(BaseModel):
    """Typed response so callers always get the same shape back."""

    answer: Answer
    tokens_used: int
    model: str
    latency_ms: int
    cost_usd: float


class Usage(BaseModel):
    total: int
    prompt: int
    completion: int  # Includes thinking tokens, which Gemini bills as output.


@asynccontextmanager
async def lifespan(app: FastAPI):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set")
    # One client for the app's lifetime so connections are reused across requests.
    app.state.client = genai.Client(api_key=api_key)
    yield
    app.state.client.close()


app = FastAPI(title="Ask API", version="1.1.0", lifespan=lifespan)


def compute_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Turn real usage into dollars — same prompt, different model, different cost."""

    # Unknown models (e.g. a custom GEMINI_MODEL) fall back to the priciest known rate.
    input_per_1k, output_per_1k = MODEL_PRICES_PER_1K.get(
        model, max(MODEL_PRICES_PER_1K.values())
    )
    return (prompt_tokens / 1000 * input_per_1k) + (completion_tokens / 1000 * output_per_1k)


def extract_usage(response: types.GenerateContentResponse) -> Usage:
    meta = response.usage_metadata
    if meta is None:
        return Usage(total=0, prompt=0, completion=0)
    prompt = meta.prompt_token_count or 0
    total = meta.total_token_count or 0
    return Usage(total=total, prompt=prompt, completion=max(total - prompt, 0))


async def call_model_structured(
    client: genai.Client, question: str, model: str, system_prompt: str | None
) -> tuple[Answer, Usage]:
    """Gemini structured output forces exactly the Answer schema."""

    response = await client.aio.models.generate_content(
        model=model,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",
            response_schema=Answer,
        ),
    )

    parsed = response.parsed
    if isinstance(parsed, Answer):
        answer = parsed
    else:
        # SDK couldn't parse it for us — validate the raw text ourselves.
        if not response.text:
            raise ValueError("Model returned no parseable structured output")
        answer = Answer.model_validate_json(response.text)
    return answer, extract_usage(response)


async def call_model_unsafe(
    client: genai.Client, question: str, model: str, system_prompt: str | None
) -> tuple[Answer, Usage]:
    """
    Demo path: free-form JSON call, then validate locally.
    The bad instruction makes confidence a string so Pydantic rejects it reliably.
    """

    response = await client.aio.models.generate_content(
        model=model,
        contents=(
            f"{question}\n\n"
            "Reply with ONLY a JSON object using keys answer, confidence, sources_needed. "
            "Set confidence to the string 'very high' (not a number)."
        ),
        config=types.GenerateContentConfig(system_instruction=system_prompt),
    )

    # Guardrail: refuse malformed output instead of passing it through to clients.
    answer = Answer.model_validate_json(response.text or "")
    return answer, extract_usage(response)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
async def ask(body: AskRequest) -> AskResponse:
    """Answer one question with structured output, guardrails, and cost visibility."""

    model = body.model or DEFAULT_MODEL
    if model not in ALLOWED_MODELS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported model '{model}'. Allowed: {sorted(ALLOWED_MODELS)}",
        )

    client: genai.Client = app.state.client
    last_error: str | None = None

    # One retry keeps the logic legible while still protecting callers.
    for attempt in range(2):
        try:
            start = time.perf_counter()

            # First attempt with force_bad uses the unsafe path; the retry uses structured output.
            call = call_model_unsafe if body.force_bad and attempt == 0 else call_model_structured
            answer, usage = await call(client, body.question, model, body.system_prompt)

            latency_ms = int((time.perf_counter() - start) * 1000)
            cost_usd = compute_cost_usd(model, usage.prompt, usage.completion)

            return AskResponse(
                answer=answer,
                tokens_used=usage.total,
                model=model,
                latency_ms=latency_ms,
                cost_usd=round(cost_usd, 6),
            )
        except (ValidationError, ValueError) as exc:
            logger.warning("Schema validation failed (attempt %d): %s", attempt + 1, exc)
            last_error = str(exc)
        except genai_errors.APIError as exc:
            logger.error("Gemini API error: %s", exc)
            status = 429 if exc.code == 429 else 502
            raise HTTPException(status_code=status, detail="Upstream model error") from exc

    # Clean failure — never leak a half-parsed response to the client.
    raise HTTPException(
        status_code=502,
        detail=f"Model response failed schema validation after retry: {last_error}",
    )
