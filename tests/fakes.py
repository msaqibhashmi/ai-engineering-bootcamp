"""Test doubles shared by the API and RAG tests."""

import hashlib
import math
import re

DIMS = 64


class FakeEmbedder:
    """Hashed bag-of-words vectors: texts sharing words get similar vectors."""

    model = "fake-embedding"
    dimensions = DIMS

    def __init__(self) -> None:
        self.calls: list[tuple[int, str]] = []

    async def embed(self, texts, kind):
        self.calls.append((len(texts), kind))
        return [self._vector(t) for t in texts]

    @staticmethod
    def _vector(text: str) -> list[float]:
        vec = [0.0] * DIMS
        for word in re.findall(r"[a-z]+", text.lower()):
            vec[int(hashlib.sha256(word.encode()).hexdigest(), 16) % DIMS] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    async def aclose(self) -> None:
        pass
