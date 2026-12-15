# RAG evaluation results

Setup: `gemini-embedding-001` (768 dims), 9 synthetic "Fernwick Cycles" docs, 34 cases (29 answerable incl. 4 follow-ups with chat history, 5 unanswerable). Reproduce with `make rag-eval` (see `README.md`). One change at a time; k=4 and no score threshold unless stated.

**Caveat:** the corpus is tiny (~25-45 chunks), so recall@4 saturates at 97-100%. hit@1, MRR and context size are the metrics that discriminate. Re-measure on a real corpus before trusting the absolute numbers.

## Baseline (old defaults: 800/100, plain splitter)

hit@1 69%, hit@4 100%, MRR 0.833, false accepts 100%, avg context 2290 chars.

## Chunk size / overlap (hit@1 / MRR / avg context chars)

| size/overlap | plain | markdown-aware |
|---|---|---|
| 400/0 | 86% / 0.920 / 1161 | 86% / 0.917 / 1152 |
| 400/100 | 86% / 0.902 / 1214 | 86% / 0.917 / 1152 |
| 400/200 | 86% / 0.902 / 1250 | 86% / 0.917 / 1172 |
| 800/0 | 66% / 0.828 / 2399 | 72% / 0.856 / 2241 |
| 800/100 | 69% / 0.833 / 2290 | 72% / 0.856 / 2241 |
| 800/200 | 66% / 0.816 / 2345 | 79% / 0.891 / 2281 |
| 1200/0 | 79% / 0.897 / 3151 | 90% / 0.948 / 3105 |
| 1200/100 | 79% / 0.891 / 3166 | 90% / 0.948 / 3105 |
| 1200/200 | 79% / 0.891 / 3180 | 86% / 0.931 / 3142 |
| 500/100 | | 86% / 0.922 / 1405 |
| 600/100 | | 83% / 0.908 / 1722 |
| 1000/100 | | 83% / 0.914 / 3016 |

- Smaller chunks give better hit@1 with far less context. Overlap barely matters.
- Markdown-aware separators help at 800 and 1200 and are neutral at 400.
- **Chosen: 500/100, markdown-aware** (86% / 0.922 / 1405 chars vs 69% / 0.833 / 2290 baseline).

## k and minimum score (500/100, markdown-aware)

| k | recall | MRR | avg context |
|---|---|---|---|
| 1 | 86% | 0.862 | 384 |
| 2 | 97% | 0.914 | 705 |
| 4 | 100% | 0.922 | 1405 |
| 8 | 100% | 0.922 | 2695 |

| min score | recall@4 | false accepts | avg context |
|---|---|---|---|
| 0.00 | 100% | 100% | 1405 |
| 0.60 | 100% | 40% | 1180 |
| 0.65 | 90% | 0% | 692 |
| 0.70 | 69% | 0% | 307 |

Unanswerable questions score 0.52-0.64 (nearest hard negative 0.64). **Kept k=4 and threshold 0** by default: any threshold that rejects every unanswerable question also drops 10% of answerable ones, and the score cut-off is embedding-model specific. Set `RAG_SCORE_THRESHOLD` (0.60-0.65) per deployment; the prompt already tells the model to say when the excerpts don't answer.

## Query rewriting for follow-ups (`gemini-3.1-flash-lite`)

| | hit@1 | MRR |
|---|---|---|
| off | 86% | 0.922 |
| on | 93% | 0.966 |

Follow-ups such as "And what about the motor?" become "What is the warranty period for an e-bike motor?". Cost: one small LLM call per follow-up, not counted in the `usage` event. **Off by default** (`RAG_QUERY_REWRITE=true` to enable); on failure it falls back to the original question. Note: with no `RAG_REWRITE_MODEL` the cheapest catalog model is used, and `gemini-2.5-flash-lite` currently returns 404 from Google, so set `RAG_REWRITE_MODEL` (e.g. `gemini-3.1-flash-lite`) when enabling it.

## Not done

Hybrid (BM25 + vector) search and a re-ranker: recall@k is already 100% here, so there is nothing to measure improvement against. Revisit with a larger corpus where recall@k drops.

## Faithfulness

Manual rubric (grounded / cites correctly / admits missing info): generate answers with `make rag-eval CMD=answers ARGS="--chunk-size 500 --chunk-overlap 100 --markdown --out /docs/rag-eval/answers.md"` and grade them by hand. Not yet graded.
