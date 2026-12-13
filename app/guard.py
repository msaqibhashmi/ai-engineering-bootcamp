"""Access control: bearer-token check and a per-client sliding-window rate limit."""

import secrets
import time
from collections import deque
from collections.abc import Callable

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .settings import Settings


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = self._clock()
        if len(self._hits) > 10_000:
            self._forget_idle(now)
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] > self._window:
            hits.popleft()
        if len(hits) >= self._limit:
            return False
        hits.append(now)
        return True

    def _forget_idle(self, now: float) -> None:
        self._hits = {
            key: hits for key, hits in self._hits.items() if hits and now - hits[-1] <= self._window
        }


def build_access_guard(settings: Settings) -> Callable[[Request], None]:
    """FastAPI dependency enforcing the token (if configured) and the rate limit."""

    limiter = SlidingWindowLimiter(settings.rate_limit_per_minute)
    expected = f"Bearer {settings.access_token}".encode()

    # Declares the bearer scheme in OpenAPI so Swagger UI shows an Authorize button. The check
    # below still reads the raw header; this dependency only documents it.
    bearer_scheme = HTTPBearer(auto_error=False)

    def guard(request: Request, _docs: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> None:
        if settings.access_token:
            supplied = request.headers.get("authorization", "").encode()
            if not secrets.compare_digest(supplied, expected):
                raise HTTPException(status_code=401, detail="Invalid or missing access token")

        # X-Forwarded-For is only believed once the caller has proven it holds the token. That
        # caller (the web server) sends a single, already-verified address; take the last entry
        # so any client-supplied prefix is ignored.
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        trusted = settings.access_token and forwarded
        client = forwarded if trusted else (request.client.host if request.client else "unknown")

        if not limiter.allow(client):
            raise HTTPException(
                status_code=429, detail="Rate limit exceeded", headers={"Retry-After": "60"}
            )

    return guard
