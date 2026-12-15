"""Retrieval evaluation: measure how often the right chunk comes back, and tune settings with data.

    python -m app.rag.eval run   --corpus docs/rag-corpus --dataset docs/rag-corpus/eval.json
    python -m app.rag.eval sweep --corpus docs/rag-corpus --dataset docs/rag-corpus/eval.json
    python -m app.rag.eval answers --corpus ... --dataset ... --out answers.md   (manual grading)

Each run indexes the corpus into a throwaway in-memory Qdrant, retrieves the top RETRIEVE_DEPTH
chunks per question once, and derives every k / threshold variant from that, so sweeps are cheap.
A chunk is relevant when it comes from the expected source and contains an evidence phrase."""

import argparse
import asyncio
import hashlib
import json
import re
import statistics
import warnings
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from ..gateway import UpstreamError
from ..schemas import ChatTurn
from ..settings import Settings
from .embeddings import Embedder, Kind, build_embedder
from .ingest import ingest_text
from .store import Hit, QdrantStore

RETRIEVE_DEPTH = 10
SUFFIXES = {".txt", ".md"}
Rewriter = Callable[["EvalCase"], Awaitable[str]]


@dataclass(frozen=True)
class EvalCase:
    id: str
    question: str
    answerable: bool
    source: str | None = None
    evidence: tuple[str, ...] = ()
    history: tuple[ChatTurn, ...] = ()


@dataclass(frozen=True)
class Config:
    chunk_size: int = 800
    chunk_overlap: int = 100
    markdown_aware: bool = False

    def label(self) -> str:
        return f"{self.chunk_size}/{self.chunk_overlap}{' md' if self.markdown_aware else ''}"


@dataclass
class CaseResult:
    case: EvalCase
    query: str
    hits: list[Hit] = field(default_factory=list)  # best first, up to RETRIEVE_DEPTH


@dataclass(frozen=True)
class Metrics:
    hit_at_1: float
    hit_at_k: float
    mrr: float
    false_accept: float  # unanswerable questions that still returned a chunk
    avg_context_chars: float  # prompt size proxy: text of the returned chunks
    answerable: int
    unanswerable: int


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def load_dataset(path: Path) -> list[EvalCase]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [
        EvalCase(
            id=c["id"],
            question=c["question"],
            answerable=c["answerable"],
            source=c.get("source"),
            evidence=tuple(c.get("evidence", ())),
            history=tuple(ChatTurn(**t) for t in c.get("history", ())),
        )
        for c in raw["cases"]
    ]


def corpus_files(corpus: Path) -> list[Path]:
    return sorted(p for p in corpus.iterdir() if p.suffix.lower() in SUFFIXES)


def is_relevant(hit: Hit, case: EvalCase) -> bool:
    return hit.source == case.source and any(_norm(e) in _norm(hit.text) for e in case.evidence)


def returned(result: CaseResult, k: int, threshold: float) -> list[Hit]:
    """What the chat would receive: top-k chunks scoring at least the threshold."""

    return [h for h in result.hits[:k] if h.score >= threshold]


def compute_metrics(results: Sequence[CaseResult], k: int, threshold: float) -> Metrics:
    answerable = [r for r in results if r.case.answerable]
    unanswerable = [r for r in results if not r.case.answerable]

    def rank(r: CaseResult) -> int | None:
        for i, hit in enumerate(returned(r, k, threshold), 1):
            if is_relevant(hit, r.case):
                return i
        return None

    ranks = [rank(r) for r in answerable]
    mean = lambda xs: statistics.fmean(xs) if xs else 0.0  # noqa: E731
    return Metrics(
        hit_at_1=mean([rk == 1 for rk in ranks]),
        hit_at_k=mean([rk is not None for rk in ranks]),
        mrr=mean([1 / rk if rk else 0.0 for rk in ranks]),
        false_accept=mean([bool(returned(r, k, threshold)) for r in unanswerable]),
        avg_context_chars=mean([sum(len(h.text) for h in returned(r, k, threshold)) for r in results]),
        answerable=len(answerable),
        unanswerable=len(unanswerable),
    )


class CachingEmbedder:
    """Remembers vectors (in memory and optionally on disk) so repeated texts cost nothing, and
    waits out provider rate limits (free tiers allow about 100 embeddings a minute)."""

    BATCH = 40
    RETRY_WAIT_SECONDS = 65
    MAX_RETRIES = 8

    def __init__(self, inner: Embedder, path: Path | None = None):
        self._inner = inner
        self._path = path
        self._cache: dict[str, list[float]] = {}
        if path and path.exists():
            self._cache = json.loads(path.read_text(encoding="utf-8"))
        self.model = inner.model
        self.dimensions = inner.dimensions

    def _key(self, kind: str, text: str) -> str:
        return f"{self.model}|{self.dimensions}|{kind}|{hashlib.sha256(text.encode()).hexdigest()}"

    def _save(self) -> None:
        if self._path:
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._cache), encoding="utf-8")
            tmp.replace(self._path)

    async def _embed_batch(self, texts: list[str], kind: Kind) -> list[list[float]]:
        for attempt in range(self.MAX_RETRIES):
            try:
                return await self._inner.embed(texts, kind)
            except UpstreamError as exc:
                if exc.status != 429 or attempt == self.MAX_RETRIES - 1:
                    raise
                print(f"  rate limited; waiting {self.RETRY_WAIT_SECONDS}s...", flush=True)
                await asyncio.sleep(self.RETRY_WAIT_SECONDS)
        raise AssertionError("unreachable")

    async def embed(self, texts: Sequence[str], kind: Kind) -> list[list[float]]:
        missing = [t for t in dict.fromkeys(texts) if self._key(kind, t) not in self._cache]
        for i in range(0, len(missing), self.BATCH):
            batch = missing[i : i + self.BATCH]
            for text, vector in zip(batch, await self._embed_batch(batch, kind), strict=True):
                self._cache[self._key(kind, text)] = vector
            self._save()
        return [self._cache[self._key(kind, t)] for t in texts]

    async def aclose(self) -> None:
        await self._inner.aclose()


async def run_config(
    config: Config,
    corpus: Path,
    cases: Sequence[EvalCase],
    embedder: Embedder,
    rewriter: Rewriter | None = None,
) -> list[CaseResult]:
    """Index the corpus with `config` and retrieve for every case."""

    store = QdrantStore(":memory:", "eval")
    try:
        for path in corpus_files(corpus):
            await ingest_text(
                path.name,
                path.read_text(encoding="utf-8"),
                embedder=embedder,
                store=store,
                chunk_size=config.chunk_size,
                chunk_overlap=config.chunk_overlap,
                markdown_aware=config.markdown_aware,
            )
        results = []
        for case in cases:
            query = await rewriter(case) if rewriter and case.history else case.question
            [vector] = await embedder.embed([query], "query")
            results.append(CaseResult(case, query, await store.search(vector, RETRIEVE_DEPTH)))
        return results
    finally:
        await store.aclose()


# --- reporting --------------------------------------------------------------------------------


def _pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def metrics_row(label: str, m: Metrics) -> str:
    return (
        f"| {label} | {_pct(m.hit_at_1)} | {_pct(m.hit_at_k)} | {m.mrr:.3f} | "
        f"{_pct(m.false_accept)} | {m.avg_context_chars:.0f} |"
    )


def table(rows: list[str], first: str, k: int) -> str:
    header = (
        f"| {first} | hit@1 | hit@{k} | MRR | false accepts | avg context chars |\n"
        "|---|---|---|---|---|---|"
    )
    return "\n".join([header, *rows])


def misses(results: Sequence[CaseResult], k: int, threshold: float) -> list[str]:
    lines = []
    for r in results:
        got = returned(r, k, threshold)
        if r.case.answerable and not any(is_relevant(h, r.case) for h in got):
            best = r.hits[0] if r.hits else None
            where = next((i for i, h in enumerate(r.hits, 1) if is_relevant(h, r.case)), None)
            lines.append(
                f"- `{r.case.id}`: expected {r.case.source}; top hit "
                f"{best.source if best else 'none'} ({best.score:.2f}); relevant chunk at rank "
                f"{where or f'>{RETRIEVE_DEPTH}'}"
            )
        elif not r.case.answerable and got:
            lines.append(f"- `{r.case.id}` (unanswerable) returned {got[0].source} at score {got[0].score:.2f}")
    return lines


def k_table(results: Sequence[CaseResult], threshold: float, ks: Sequence[int] = (1, 2, 3, 4, 5, 8)) -> str:
    rows = [
        f"| {k} | {_pct(m.hit_at_k)} | {m.mrr:.3f} | {m.avg_context_chars:.0f} |"
        for k in ks
        for m in [compute_metrics(results, k, threshold)]
    ]
    return "| k | recall | MRR | avg context chars |\n|---|---|---|---|\n" + "\n".join(rows)


def threshold_table(results: Sequence[CaseResult], k: int, thresholds: Sequence[float]) -> str:
    rows = [
        f"| {t:.2f} | {_pct(m.hit_at_k)} | {_pct(m.false_accept)} | {m.avg_context_chars:.0f} |"
        for t in thresholds
        for m in [compute_metrics(results, k, t)]
    ]
    return (
        f"| min score | recall@{k} | false accepts | avg context chars |\n|---|---|---|---|\n"
        + "\n".join(rows)
    )


# --- CLI --------------------------------------------------------------------------------------


def _ints(value: str) -> list[int]:
    return [int(v) for v in value.split(",") if v.strip()]


async def _rewriter(settings: Settings, enabled: bool, model_id: str = "") -> tuple[Rewriter | None, Callable[[], Awaitable[None]]]:
    """A query rewriter backed by the cheapest enabled chat model, when requested."""

    async def nothing() -> None:
        return None

    if not enabled:
        return None, nothing
    from ..catalog import CATALOG, allowed_model_ids
    from ..gateway import build_gateway
    from .rewrite import standalone_query

    gateway = build_gateway(settings)
    model = model_id or settings.rag_rewrite_model or min(
        allowed_model_ids(settings.providers), key=lambda m: CATALOG[m].output_per_million
    )
    print(f"Query rewriting with {model}")

    async def rewrite(case: EvalCase) -> str:
        return await standalone_query(gateway, model, case.history, case.question)

    return rewrite, gateway.aclose


async def _main(args: argparse.Namespace) -> None:
    settings = Settings.from_env()
    corpus, cases = Path(args.corpus), load_dataset(Path(args.dataset))
    cache = Path(args.cache) if args.cache else None
    embedder = CachingEmbedder(build_embedder(settings), cache)
    rewriter, close_rewriter = await _rewriter(settings, getattr(args, "rewrite", False), getattr(args, "rewrite_model", ""))
    k, threshold = args.k, args.threshold
    try:
        print(f"Embedding model {embedder.model}; {len(cases)} cases; k={k}, threshold={threshold}\n")
        if args.command == "sweep":
            rows = []
            for md in (False, True) if args.markdown == "both" else (args.markdown == "yes",):
                for size in _ints(args.sizes):
                    for overlap in _ints(args.overlaps):
                        if overlap >= size:
                            continue
                        cfg = Config(size, overlap, md)
                        results = await run_config(cfg, corpus, cases, embedder)
                        rows.append(metrics_row(cfg.label(), compute_metrics(results, k, threshold)))
            print(table(rows, "size/overlap", k))
        elif args.command == "run":
            cfg = Config(args.chunk_size, args.chunk_overlap, args.markdown)
            results = await run_config(cfg, corpus, cases, embedder, rewriter)
            m = compute_metrics(results, k, threshold)
            print(f"Config {cfg.label()}, rewrite={'on' if rewriter else 'off'}\n")
            print(table([metrics_row(cfg.label(), m)], "config", k))
            print(f"\n({m.answerable} answerable, {m.unanswerable} unanswerable)\n\nBy k:\n")
            print(k_table(results, threshold))
            print("\nBy minimum score:\n")
            print(threshold_table(results, k, [0.0, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75]))
            if problems := misses(results, k, threshold):
                print("\nMisses and false accepts:\n" + "\n".join(problems))
            if args.json:
                Path(args.json).write_text(json.dumps({
                    "config": cfg.label(),
                    "k": k,
                    "threshold": threshold,
                    "metrics": m.__dict__,
                    "cases": [
                        {"id": r.case.id, "query": r.query,
                         "top": [{"source": h.source, "score": round(h.score, 4)} for h in r.hits[:5]]}
                        for r in results
                    ],
                }, indent=2))
        else:
            await _answers(args, settings, corpus, cases, embedder, rewriter)
    finally:
        await close_rewriter()
        await embedder.aclose()


async def _answers(
    args: argparse.Namespace,
    settings: Settings,
    corpus: Path,
    cases: Sequence[EvalCase],
    embedder: Embedder,
    rewriter: Rewriter | None,
) -> None:
    """Generate answers from the retrieved context into a Markdown file for manual grading."""

    from ..catalog import CATALOG, allowed_model_ids
    from ..gateway import DEFAULT_SYSTEM_PROMPT, build_gateway
    from .prompt import build_system_prompt

    gateway = build_gateway(settings)
    model = args.model or min(allowed_model_ids(settings.providers), key=lambda m: CATALOG[m].output_per_million)
    cfg = Config(args.chunk_size, args.chunk_overlap, args.markdown)
    results = await run_config(cfg, corpus, cases, embedder, rewriter)
    out = [
        "# Answer review\n",
        f"Config {cfg.label()}, k={args.k}, threshold={args.threshold}, model {model}.\n",
        "Grade each answer 0-2 on **faithful** (only claims supported by the sources; 2 = fully, "
        "1 = minor unsupported detail, 0 = invents facts) and **relevant** (answers the question). "
        "For unanswerable questions, 2 means it clearly says the documents do not cover it.\n",
    ]
    try:
        for r in results:
            hits = returned(r, args.k, args.threshold)
            turns = [*r.case.history, ChatTurn(role="user", content=r.case.question)]
            completion = await gateway.complete(
                turns, model, build_system_prompt(DEFAULT_SYSTEM_PROMPT, hits), None
            )
            kind = "answerable" if r.case.answerable else "UNANSWERABLE"
            sources = ", ".join(f"[{n}] {h.source} ({h.score:.2f})" for n, h in enumerate(hits, 1)) or "none"
            out.append(
                f"## {r.case.id} ({kind})\n\n**Question:** {r.case.question}\n\n"
                f"**Sources:** {sources}\n\n**Answer:** {completion.text.strip()}\n\n"
                "**Faithful (0-2):** ?  **Relevant (0-2):** ?\n"
            )
    finally:
        await gateway.aclose()
    Path(args.out).write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote {args.out}: grade it by hand and record the totals in docs/rag-eval/RESULTS.md")


def main() -> None:
    # Local (in-memory) Qdrant ignores payload indexes and warns about it on every run.
    warnings.filterwarnings("ignore", message="Payload indexes have no effect")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--corpus", default="docs/rag-corpus")
        p.add_argument("--dataset", default="docs/rag-corpus/eval.json")
        p.add_argument("--k", type=int, default=4)
        p.add_argument("--threshold", type=float, default=0.0)
        p.add_argument("--cache", default="docs/rag-eval/.embedding-cache.json",
                       help="embedding cache file (makes reruns free); empty disables it")

    def chunking(p: argparse.ArgumentParser) -> None:
        p.add_argument("--chunk-size", type=int, default=800)
        p.add_argument("--chunk-overlap", type=int, default=100)
        p.add_argument("--markdown", action="store_true", help="markdown-aware splitting for .md files")
        p.add_argument("--rewrite", action="store_true", help="rewrite follow-up questions with a cheap model")
        p.add_argument("--rewrite-model", default="", help="chat model for --rewrite (default: RAG_REWRITE_MODEL or cheapest)")

    run = sub.add_parser("run", help="metrics for one configuration")
    common(run)
    chunking(run)
    run.add_argument("--json", help="also write per-case results here")
    sweep = sub.add_parser("sweep", help="grid over chunk size and overlap")
    common(sweep)
    sweep.add_argument("--sizes", default="400,800,1200")
    sweep.add_argument("--overlaps", default="0,100,200")
    sweep.add_argument("--markdown", choices=["no", "yes", "both"], default="both")
    answers = sub.add_parser("answers", help="write generated answers for manual grading")
    common(answers)
    chunking(answers)
    answers.add_argument("--model")
    answers.add_argument("--out", default="answers.md")
    asyncio.run(_main(parser.parse_args()))


if __name__ == "__main__":
    main()
