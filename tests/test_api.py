import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.catalog import estimate_cost
from app.gateway import Completion, Delta, Finished, MultiGateway, UpstreamError
from app.schemas import ChatTurn
from app.main import create_app
from app.settings import Settings

TOKEN = "test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
CONVERSATION = {
    "messages": [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "hello"},
        {"role": "user", "content": "how are you?"},
    ]
}


class FakeGateway:
    def __init__(self, fail_with: UpstreamError | None = None):
        self.fail_with = fail_with
        self.seen_roles: list[str] = []

    async def stream(self, turns, model, system_prompt, effort):
        self.seen_roles = [t.role for t in turns]
        self.seen_effort = effort
        if self.fail_with:
            raise self.fail_with
        yield Delta("Hel")
        yield Delta("lo")
        yield Finished(prompt_tokens=1000, total_tokens=1500)

    async def complete(self, turns, model, system_prompt, effort):
        if self.fail_with:
            raise self.fail_with
        return Completion("Paris", Finished(prompt_tokens=10, total_tokens=30))

    async def aclose(self):
        pass


def make_client(gateway=None, rate_limit=100, token=TOKEN):
    settings = Settings(gemini_api_key="x", access_token=token, rate_limit_per_minute=rate_limit)
    return TestClient(create_app(settings, gateway or FakeGateway()))


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for frame in filter(None, text.split("\n\n")):
        lines = dict(line.split(": ", 1) for line in frame.split("\n"))
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_health_is_open():
    with make_client() as client:
        assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("path", ["/models"])
def test_protected_routes_require_token(path):
    with make_client() as client:
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"Authorization": "Bearer wrong"}).status_code == 401
        assert client.get(path, headers=AUTH).status_code == 200


def test_chat_stream_emits_tokens_usage_done_and_maps_roles():
    gateway = FakeGateway()
    with make_client(gateway) as client:
        response = client.post("/chat/stream", json=CONVERSATION, headers=AUTH)

    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    assert [name for name, _ in events] == ["token", "token", "usage", "done"]
    assert "".join(d["text"] for n, d in events if n == "token") == "Hello"
    usage = dict(events)["usage"]
    assert usage["tokens_used"] == 1500
    assert usage["cost_usd"] == pytest.approx(estimate_cost("gemini-3.5-flash-lite", 1000, 500))
    assert gateway.seen_roles == ["user", "assistant", "user"]


def test_chat_stream_reports_upstream_failure_as_error_event():
    gateway = FakeGateway(UpstreamError(429, "Rate limit reached, try again shortly."))
    with make_client(gateway) as client:
        events = parse_sse(client.post("/chat/stream", json=CONVERSATION, headers=AUTH).text)
    assert events == [("error", {"message": "Rate limit reached, try again shortly.", "code": 429})]


@pytest.mark.parametrize(
    "body",
    [
        {"messages": []},
        {"messages": [{"role": "assistant", "content": "x"}]},
        {"messages": [{"role": "user", "content": ""}]},
        {"messages": [{"role": "user", "content": "x" * 8001}]},
        {"messages": [{"role": "user", "content": "x"}] * 51},
    ],
)
def test_chat_rejects_invalid_conversations(body):
    with make_client() as client:
        assert client.post("/chat/stream", json=body, headers=AUTH).status_code == 422


def test_unknown_model_is_rejected():
    with make_client() as client:
        response = client.post("/chat/stream", json={**CONVERSATION, "model": "gpt-4o"}, headers=AUTH)
    assert response.status_code == 400


def test_ask_returns_answer_and_usage():
    with make_client() as client:
        body = client.post("/ask", json={"question": "Capital of France?"}, headers=AUTH).json()
    assert body["answer"] == "Paris"
    assert body["usage"]["tokens_used"] == 30


def test_ask_maps_upstream_errors():
    with make_client(FakeGateway(UpstreamError(502, "Upstream model error"))) as client:
        response = client.post("/ask", json={"question": "hi"}, headers=AUTH)
    assert response.status_code == 502
    assert response.json() == {"detail": "Upstream model error"}


def test_rate_limit_applies_per_client():
    with make_client(rate_limit=2) as client:
        codes = [client.get("/models", headers=AUTH).status_code for _ in range(3)]
        other = client.get("/models", headers={**AUTH, "X-Forwarded-For": "203.0.113.9"})
    assert codes == [200, 200, 429]
    assert other.status_code == 200


def test_unknown_model_cost_is_never_cheaper_than_known():
    assert estimate_cost("mystery-model", 1000, 1000) >= estimate_cost("gemini-3.5-flash-lite", 1000, 1000)


def test_effort_is_forwarded_to_the_gateway():
    gateway = FakeGateway()
    with make_client(gateway) as client:
        client.post("/chat/stream", json={**CONVERSATION, "effort": "high"}, headers=AUTH)
    assert gateway.seen_effort == "high"


@pytest.mark.parametrize(
    ("model", "effort", "status"),
    [
        ("gemini-3.5-flash-lite", "minimal", 200),
        ("gemini-3.8-flash", "minimal", 400),  # not supported by this model
        ("gemini-3.8-flash", "high", 200),
    ],
)
def test_effort_is_checked_per_model(model, effort, status):
    with make_client() as client:
        response = client.post(
            "/chat/stream", json={**CONVERSATION, "model": model, "effort": effort}, headers=AUTH
        )
    assert response.status_code == status


def test_models_list_exposes_supported_efforts():
    with make_client() as client:
        models = {m["id"]: m for m in client.get("/models", headers=AUTH).json()["models"]}
    assert models["gemini-3.5-flash-lite"]["efforts"] == ["minimal", "low", "medium", "high"]
    assert models["gemini-3.8-flash"]["efforts"] == ["low", "medium", "high"]


def test_models_are_listed_from_highest_to_lowest_tier():
    with make_client() as client:
        ids = [m["id"] for m in client.get("/models", headers=AUTH).json()["models"]]
    assert ids == [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
    ]


def test_forwarded_for_prefix_cannot_dodge_the_limit():
    """A client-supplied prefix is ignored; only the address the trusted web server vouches for counts."""
    with make_client(rate_limit=2) as client:
        codes = [
            client.get("/models", headers={**AUTH, "X-Forwarded-For": f"198.51.100.{i}, 203.0.113.7"}).status_code
            for i in range(3)
        ]
    assert codes == [200, 200, 429]


def multi_client(**keys):
    settings = Settings(access_token=TOKEN, rate_limit_per_minute=100, **keys)
    return TestClient(create_app(settings, FakeGateway()))


def test_models_cover_every_provider_with_a_key():
    with multi_client(gemini_api_key="x", openai_api_key="x", anthropic_api_key="x") as client:
        body = client.get("/models", headers=AUTH).json()
    providers = {m["provider"] for m in body["models"]}
    assert providers == {"gemini", "openai", "anthropic"}
    assert body["default"] == "gemini-3.5-flash-lite"


def test_models_exclude_providers_without_a_key():
    with multi_client(anthropic_api_key="x") as client:
        body = client.get("/models", headers=AUTH).json()
        refused = client.post(
            "/chat/stream", json={**CONVERSATION, "model": "gpt-6-luna"}, headers=AUTH
        )
    assert {m["provider"] for m in body["models"]} == {"anthropic"}
    assert body["default"] == "claude-haiku-5-5"  # cheapest enabled model
    assert refused.status_code == 400


def test_app_refuses_to_start_without_any_key():
    with pytest.raises(RuntimeError):
        with multi_client():
            pass


def test_unavailable_default_model_fails_at_startup():
    with pytest.raises(RuntimeError):
        create_app(Settings(openai_api_key="x", default_model="claude-opus-5-5"), FakeGateway())


class TaggedGateway(FakeGateway):
    def __init__(self, tag):
        super().__init__()
        self.tag = tag

    async def complete(self, turns, model, system_prompt, effort):
        return Completion(self.tag, Finished(1, 2))


def test_multigateway_routes_by_model_provider():
    gateway = MultiGateway({"gemini": TaggedGateway("g"), "anthropic": TaggedGateway("a")})
    turns = [ChatTurn(role="user", content="hi")]

    def text(model):
        return asyncio.run(gateway.complete(turns, model, None, None)).text

    assert text("claude-opus-5-5") == "a"
    assert text("gemini-3.8-flash") == "g"
    with pytest.raises(UpstreamError):
        text("gpt-6-luna")
