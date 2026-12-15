"""Split documents into overlapping chunks."""

import uuid
from dataclasses import dataclass

from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

# Fixed namespace so the same source name always maps to the same document id.
_DOC_NAMESPACE = uuid.UUID("5a6e7d30-8b0e-4c59-9a43-6f1e2f7c1d10")


def doc_id_for(source: str, notebook_id: str | None = None) -> str:
    """Deterministic id per (notebook, source): re-ingesting a source replaces its chunks, and
    the same file name in two notebooks stays separate."""

    return str(uuid.uuid5(_DOC_NAMESPACE, f"{notebook_id}\0{source}" if notebook_id else source))


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    source: str
    index: int
    start: int  # character offset of the chunk in the original text
    text: str
    notebook_id: str | None = None


def split_text(
    text: str,
    source: str,
    chunk_size: int,
    chunk_overlap: int,
    notebook_id: str | None = None,
    markdown: bool = False,
) -> list[Chunk]:
    """Recursively split on paragraphs, then lines, sentences and words, keeping the overlap.

    With `markdown`, headings and fenced blocks are preferred split points, so a section is less
    likely to be cut in half. Sizes are in characters. Raises ValueError for an invalid size/overlap."""

    if chunk_size < 1 or not 0 <= chunk_overlap < chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size (>= 1)")
    options = {"chunk_size": chunk_size, "chunk_overlap": chunk_overlap, "add_start_index": True}
    splitter = (
        RecursiveCharacterTextSplitter.from_language(Language.MARKDOWN, **options)
        if markdown
        else RecursiveCharacterTextSplitter(**options)
    )
    doc_id = doc_id_for(source, notebook_id)
    return [
        Chunk(doc_id, source, index, doc.metadata["start_index"], doc.page_content, notebook_id)
        for index, doc in enumerate(splitter.create_documents([text]))
    ]
