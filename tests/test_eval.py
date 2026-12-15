"""The eval harness itself, and the integrity of the synthetic corpus it runs on."""

import asyncio
import json
import re
from pathlib import Path

import pytest
from fakes import FakeEmbedder

from app.rag.chunking import split_text
from app.rag.eval import (
    CachingEmbedder,
    CaseResult,
    Config,
    EvalCase,
    compute_metrics,
    corpus_files,
    is_relevant,
    load_dataset,
    returned,
    run_config,
)
from app.rag.store import Hit

CORPUS = Path(__file__).resolve().parent.parent / "docs" / "rag-corpus"


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def hit(source, text, score):
    return Hit(score=score, source=source, chunk_index=0, start=0, text=text)


CASE = EvalCase("c", "q", True, "a.md", ("magic phrase",))
MISS = EvalCase("n", "q", False)


def test_dataset_is_well_formed_and_evidence_exists_in_the_corpus():
    cases = load_dataset(CORPUS / "eval.json")
    assert len(cases) >= 30 and len({c.id for c in cases}) == len(cases)
    assert any(not c.answerable for c in cases) and any(c.history for c in cases)
    for case in cases:
        if not case.answerable:
            continue
        text = norm((CORPUS / case.source).read_text(encoding="utf-8"))
        assert case.evidence and all(norm(e) in text for e in case.evidence), case.id
        if case.history:
            assert case.history[-1].role == "assistant", case.id


def test_relevance_needs_the_right_source_and_evidence_whitespace_insensitively():
    assert is_relevant(hit("a.md", "x Magic\n phrase y", 0.9), CASE)
    assert not is_relevant(hit("b.md", "magic phrase", 0.9), CASE)
    assert not is_relevant(hit("a.md", "something else", 0.9), CASE)


def test_metrics_rank_threshold_and_false_accepts():
    hits = [hit("b.md", "no", 0.9), hit("a.md", "the magic phrase", 0.7), hit("c.md", "no", 0.3)]
    found = CaseResult(CASE, "q", hits)
    miss = CaseResult(MISS, "q", [hit("b.md", "no", 0.6)])

    m = compute_metrics([found, miss], k=3, threshold=0.0)
    assert (m.hit_at_1, m.hit_at_k, m.mrr, m.false_accept) == (0.0, 1.0, 0.5, 1.0)
    assert m.avg_context_chars == (len("no") * 2 + len("the magic phrase") + 2) / 2

    assert compute_metrics([found, miss], k=1, threshold=0.0).hit_at_k == 0.0  # k cuts the list
    strict = compute_metrics([found, miss], k=3, threshold=0.65)
    assert strict.hit_at_k == 1.0 and strict.false_accept == 0.0
    assert compute_metrics([found], k=3, threshold=0.8).hit_at_k == 0.0  # relevant hit under threshold
    assert [h.score for h in returned(found, 3, 0.65)] == [0.9, 0.7]


def test_run_config_indexes_the_corpus_and_finds_obvious_answers():
    cases = [c for c in load_dataset(CORPUS / "eval.json") if c.id in {"ret-helmet", "mnt-chain-lube", "neg-capital"}]
    results = asyncio.run(run_config(Config(400, 50), CORPUS, cases, FakeEmbedder()))
    assert [r.case.id for r in results] == [c.id for c in cases]
    assert all(len(r.hits) == 10 for r in results)  # RETRIEVE_DEPTH chunks per question
    assert all(r.hits == sorted(r.hits, key=lambda h: h.score, reverse=True) for r in results)
    assert {h.source for r in results for h in r.hits} <= {p.name for p in corpus_files(CORPUS)}


def test_follow_up_cases_use_the_rewriter_only_when_there_is_history():
    cases = [c for c in load_dataset(CORPUS / "eval.json") if c.id in {"fu-motor", "ret-helmet"}]

    async def rewriter(case):
        return "e-bike motor warranty"

    results = asyncio.run(run_config(Config(), CORPUS, cases, FakeEmbedder(), rewriter))
    assert {r.case.id: r.query for r in results} == {
        "fu-motor": "e-bike motor warranty",
        "ret-helmet": "Can I return a helmet I already wore?",
    }


def test_caching_embedder_avoids_repeat_calls_and_survives_restarts(tmp_path):
    inner = FakeEmbedder()
    path = tmp_path / "cache.json"
    cached = CachingEmbedder(inner, path)
    first = asyncio.run(cached.embed(["a", "b", "a"], "document"))
    asyncio.run(cached.embed(["a", "b"], "document"))
    asyncio.run(cached.embed(["a"], "query"))  # kinds are cached separately
    assert [n for n, _ in inner.calls] == [2, 1]
    assert first[0] == first[2]

    inner2 = FakeEmbedder()
    again = asyncio.run(CachingEmbedder(inner2, path).embed(["a", "b"], "document"))
    assert inner2.calls == [] and again == first[:2] and json.loads(path.read_text())


def test_markdown_splitting_prefers_headings():
    text = "# Title\n\nIntro line.\n\n## Part one\n\n" + "alpha beta gamma. " * 12 + "\n\n## Part two\n\n" + "delta epsilon. " * 12
    md = split_text(text, "a.md", 300, 0, markdown=True)
    assert any(c.text.startswith("## Part two") for c in md)  # a section starts its own chunk
    assert not any("alpha" in c.text and "## Part two" in c.text for c in md)  # and is not glued on
    assert split_text(text, "a.md", 300, 0)  # the default splitter still works on the same text


def test_only_corpus_documents_are_indexed():
    names = [p.name for p in corpus_files(CORPUS)]
    assert len(names) >= 8 and "README.md" not in names  # every .md/.txt here is indexed
    assert all(n.endswith((".md", ".txt")) for n in names)
