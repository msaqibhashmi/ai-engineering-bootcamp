"""Guards for the project's privacy, logging and dependency rules (see AGENTS.md)."""

import asyncio
import logging
import re
from pathlib import Path

from fakes import FakeEmbedder

from app.rag.service import Rag
from app.rag.store import QdrantStore
from app.settings import Settings

ROOT = Path(__file__).resolve().parent.parent
TEXT_SUFFIXES = {".md", ".txt", ".json"}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<![\w.$])\+?\d[\d ().-]{8,}\d(?![\w])")
LONG_NUMBER = re.compile(r"\b\d{13,19}\b")  # card or account number shapes


def sample_files() -> list[Path]:
    folders = [ROOT / "docs" / "rag-corpus", ROOT / "docs" / "rag-samples", ROOT / "docs" / "rag-eval"]
    return [p for f in folders for p in f.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES and not p.name.startswith(".")]


def test_sample_documents_contain_no_personal_data():
    files = sample_files()
    assert len(files) >= 10
    for path in files:
        text = path.read_text(encoding="utf-8")
        for name, pattern in (("email", EMAIL), ("phone", PHONE), ("long number", LONG_NUMBER)):
            assert not pattern.search(text), f"{path.relative_to(ROOT)} looks like it contains a {name}"


def test_pii_patterns_do_catch_the_obvious():
    assert EMAIL.search("write to jane.doe@example.com") and PHONE.search("call +44 20 7946 0958")
    assert LONG_NUMBER.search("card 4111111111111111") and not PHONE.search("costs $1,500 and 100 requests")


def test_logs_contain_scores_but_never_questions_file_names_or_text(caplog):
    secret_text = "ZEBRA-SECRET-PASSAGE about our confidential pricing"
    secret_question = "tell me about the ZEBRA-SECRET-PASSAGE"

    async def scenario():
        rag = Rag(FakeEmbedder(), QdrantStore(":memory:", "log_test"), Settings(gemini_api_key="x"))
        await rag.ingest("confidential-pricing.md", secret_text, notebook_id="11111111-aaaa-4aaa-8aaa-111111111111")
        await rag.retrieve(secret_question, notebook_id="11111111-aaaa-4aaa-8aaa-111111111111")
        await rag.aclose()

    with caplog.at_level(logging.DEBUG):
        asyncio.run(scenario())

    logged = "\n".join(r.getMessage() for r in caplog.records)
    assert "retrieval:" in logged and "scores=[" in logged and "ingested doc=" in logged
    for private in ("ZEBRA", "confidential", "pricing", "tell me"):
        assert private not in logged


def test_qdrant_image_is_pinned_and_matches_the_client_version():
    compose = (ROOT / "docker-compose.yml").read_text()
    image = re.search(r"image:\s*qdrant/qdrant:v(\d+)\.(\d+)\.(\d+)", compose)
    assert image, "pin the Qdrant image to an exact version, not latest"
    client = re.search(r"qdrant-client>=(\d+)\.(\d+)", (ROOT / "requirements.txt").read_text())
    assert client and client.groups()[:2] == image.groups()[:2], "keep client and server on the same minor"


def test_every_python_dependency_is_listed_in_the_third_party_notices():
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text().lower()
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        name = re.split(r"[\[<>=~! ]", line.strip(), maxsplit=1)[0].lower()
        if name:
            assert name in notices, f"{name} is missing from THIRD_PARTY_NOTICES.md"
