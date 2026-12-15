"""Learning CLI: index a folder of .txt/.md files and query it, printing chunks and scores.

    python -m app.rag.cli ingest docs/rag-samples [--show-chunks]
    python -m app.rag.cli query "How do I rotate an API token?"
"""

import argparse
import asyncio
from pathlib import Path

from ..settings import Settings
from .chunking import split_text
from .embeddings import build_embedder
from .ingest import ingest_text
from .retrieval import retrieve
from .store import QdrantStore

SUFFIXES = {".txt", ".md"}


async def _ingest(args: argparse.Namespace, settings: Settings) -> None:
    size = args.chunk_size or settings.rag_chunk_size
    overlap = settings.rag_chunk_overlap if args.chunk_overlap is None else args.chunk_overlap
    files = sorted(p for p in Path(args.path).rglob("*") if p.suffix.lower() in SUFFIXES)
    if not files:
        raise SystemExit(f"No .txt or .md files under {args.path}")
    embedder, store = build_embedder(settings), QdrantStore(settings.qdrant_url, settings.qdrant_collection)
    try:
        print(f"Embedding model {embedder.model} ({embedder.dimensions} dims), chunks {size}/{overlap}")
        for path in files:
            text = path.read_text(encoding="utf-8")
            source = path.relative_to(args.path).as_posix()
            if args.show_chunks:
                for chunk in split_text(text, source, size, overlap):
                    print(f"--- {source} #{chunk.index} @{chunk.start} ({len(chunk.text)} chars)\n{chunk.text}")
            result = await ingest_text(
                source, text, embedder=embedder, store=store, chunk_size=size, chunk_overlap=overlap
            )
            print(f"{result.source}: {result.chunks} chunks")
    finally:
        await embedder.aclose()
        await store.aclose()


async def _query(args: argparse.Namespace, settings: Settings) -> None:
    embedder, store = build_embedder(settings), QdrantStore(settings.qdrant_url, settings.qdrant_collection)
    try:
        hits = await retrieve(
            args.question,
            embedder=embedder,
            store=store,
            top_k=args.top_k or settings.rag_top_k,
            score_threshold=settings.rag_score_threshold,
        )
    finally:
        await embedder.aclose()
        await store.aclose()
    for rank, hit in enumerate(hits, 1):
        print(f"[{rank}] score={hit.score:.3f} {hit.source} #{hit.chunk_index}\n{hit.text}\n")
    if not hits:
        print("No chunks above the score threshold.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    ingest = sub.add_parser("ingest", help="index a folder of .txt/.md files")
    ingest.add_argument("path")
    ingest.add_argument("--chunk-size", type=int, help="override RAG_CHUNK_SIZE")
    ingest.add_argument("--chunk-overlap", type=int, help="override RAG_CHUNK_OVERLAP")
    ingest.add_argument("--show-chunks", action="store_true", help="print every chunk")
    query = sub.add_parser("query", help="show the closest chunks for a question")
    query.add_argument("question")
    query.add_argument("--top-k", type=int, help="override RAG_TOP_K")
    args = parser.parse_args()
    settings = Settings.from_env()
    asyncio.run(_ingest(args, settings) if args.command == "ingest" else _query(args, settings))


if __name__ == "__main__":
    main()
