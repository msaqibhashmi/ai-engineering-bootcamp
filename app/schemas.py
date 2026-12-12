"""Request and response shapes for the HTTP API."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Effort = Literal["minimal", "low", "medium", "high"]

MAX_TURN_CHARS = 8_000
MAX_CONVERSATION_CHARS = 60_000
MAX_TURNS = 50


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_TURN_CHARS)


class ChatRequest(BaseModel):
    """The whole conversation. The server is stateless until conversations are persisted."""

    messages: list[ChatTurn] = Field(min_length=1, max_length=MAX_TURNS)
    system_prompt: str | None = Field(default=None, max_length=4_000)
    model: str | None = None
    effort: Effort | None = None  # Thinking level; None lets the model decide.

    @model_validator(mode="after")
    def _check_shape(self) -> "ChatRequest":
        if self.messages[-1].role != "user":
            raise ValueError("The last message must come from the user")
        if sum(len(turn.content) for turn in self.messages) > MAX_CONVERSATION_CHARS:
            raise ValueError("Conversation is too long")
        return self


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_TURN_CHARS)
    system_prompt: str | None = Field(default=None, max_length=4_000)
    model: str | None = None
    effort: Effort | None = None


class TokenUsage(BaseModel):
    model: str
    tokens_used: int
    latency_ms: int
    cost_usd: float


class AskReply(BaseModel):
    answer: str
    usage: TokenUsage


class ModelEntry(BaseModel):
    id: str
    provider: str | None
    input_per_1k: float | None
    output_per_1k: float | None
    efforts: list[str]


class ModelList(BaseModel):
    default: str
    models: list[ModelEntry]
