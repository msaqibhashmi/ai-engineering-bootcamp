# RAG evaluation

`docs/rag-corpus/` holds synthetic documents for a fictional bike shop ("Fernwick Cycles") plus
`eval.json`, the question set used to measure retrieval. Only `.txt` and `.md` documents live
there, because every one of them gets indexed. Everything here is invented: no real people,
customers, employees or contact details. Keep it that way (a test checks for emails and
phone numbers). Add new documents only with synthetic content.

Run it with `make rag-eval` (one configuration), `make rag-eval CMD=sweep` (chunk grid) or
`make rag-eval CMD=answers ARGS="--out /docs/rag-eval/answers.md"` (answers to grade by hand).
Embeddings are cached in `docs/rag-eval/.embedding-cache.json` (git-ignored) so reruns are free.
The latest numbers and decisions are in `RESULTS.md`.
