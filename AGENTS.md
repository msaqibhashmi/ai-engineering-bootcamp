# AGENTS.md

Guide for AI coding agents and contributors. Sagewing is a chat app for Gemini, OpenAI and Claude models: FastAPI API (`app/`) plus a Next.js client (`web/`). Phase 1 (generic chat) is done; Phase 2 (server-side conversations) and Phase 3 (RAG) are next.

Read `web/AGENTS.md` before touching `web/`: this Next.js version (16.x) differs from older releases, and its docs ship in `web/node_modules/next/dist/docs/`.

## Commands

| Task | Command |
|------|---------|
| Start everything (api :8000, web :3000) | `make up` (needs `.env` with `GEMINI_API_KEY`) |
| Stop | `make down` |
| API tests (in Docker) | `make test` |
| Web typecheck / lint / build | `cd web && npx tsc --noEmit && npm run lint && npm run build` |
| Web hot reload | `make web-dev` |
| RAG retrieval eval | `make rag-eval` (`CMD=run\|sweep\|answers`); data in `docs/rag-corpus/`, results in `docs/rag-eval/RESULTS.md` |

Compose is invoked as `docker compose` or `docker-compose`, whichever exists; the Makefile detects it. Run compose through `make` so `API_ACCESS_TOKEN` is set. Before finishing a change, run `make test`, then `tsc`, `lint`, and `make up` for anything touching both sides.

## Architecture

```
Browser -> web (Next.js server routes) -> api (FastAPI) -> Gemini | OpenAI | Anthropic
```

- The browser never talks to the API. `web/src/app/api/*/route.ts` proxy with `web/src/lib/upstream.ts`, which adds the bearer token and the client IP. Keep it that way: no token or API URL in client code.
- `/chat/stream` returns SSE events `sources` (only with `use_rag`), `token`, `usage`, `done`, `error`; `web/src/lib/chat.ts` (`readSSE`) parses them.

### API (`app/`)

| File | Role |
|------|------|
| `settings.py` | Frozen `Settings` from env (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `DEFAULT_MODEL`, `API_ACCESS_TOKEN`, `RATE_LIMIT_PER_MIN`, plus the RAG settings `EMBEDDING_MODEL`, `QDRANT_URL`, `QDRANT_COLLECTION`, `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`, `RAG_TOP_K`, `RAG_SCORE_THRESHOLD`, `RAG_MARKDOWN_AWARE`, `RAG_QUERY_REWRITE`, `RAG_REWRITE_MODEL`); `providers` = those with a key |
| `catalog.py` | Model allow-list, owning provider, prices, supported reasoning efforts per model. **Add or change models here only.** |
| `schemas.py` | Pydantic request/response models and input limits |
| `guard.py` | Bearer auth and sliding-window rate limit |
| `gateway.py` | Provider-neutral `Delta`/`Finished`/`UpstreamError`, the `Gateway` protocol, `MultiGateway` (routes by model) and `build_gateway` |
| `providers/` | `gemini.py`, `openai.py`, `anthropic.py`: the only code that imports each SDK |
| `rag/` | RAG: `chunking.py`, `embeddings.py` (protocol; SDK classes in `providers/`), `store.py` (Qdrant), `ingest.py`, `retrieval.py`, `prompt.py`, `rewrite.py` (follow-up query rewriting), `service.py` (`Rag`, used by `main.py`), `cli.py`, `eval.py` (retrieval eval). Embedding models live in `catalog.py` |
| `main.py` | `create_app(settings, gateway, rag)` and routes, including `POST /ingest`, `POST /retrieve` and `use_rag` on `/chat/stream` |

Tests inject a fake gateway (and fake embedder with in-memory Qdrant, see `tests/fakes.py`) through `create_app`; they need no key, network or Qdrant server.

### Web (`web/src/`)

- `components/chat/`: `chat.tsx` (layout and state wiring), `sidebar.tsx` (expanded panel plus icon rail), `search-dialog.tsx`, `composer.tsx`, `pickers.tsx`, `message.tsx`, `markdown.tsx`.
- `components/ui/`: shadcn components on `@base-ui/react` (not Radix): tooltips use `render={...}`, Select takes an `items` prop. `tip-button.tsx` is the standard icon button with a tooltip. `cn` comes from the `cn` package.
- `hooks/`: `use-chat.ts` (streaming, stop, regenerate), `use-chat-settings.ts` (model and effort, persisted), `use-conversations.ts`.
- `lib/conversation-store.ts`: conversations live in browser `localStorage`, exposed as an external store for `useSyncExternalStore`. **Phase 2 swaps its internals for API calls without changing callers.**
- `lib/brand.ts`: the product name and tagline. Use `BRAND`, never hard-code "Sagewing" in UI text.

## Conventions

- **Security:** never read, print or commit `.env` or `.api_token`. Do not hard-code keys. Keep API inputs size-capped (see `schemas.py`). `X-Forwarded-For` is only trusted through `TRUSTED_PROXY_HOPS` in `upstream.ts`; do not read it elsewhere.
- **Data:** use synthetic or anonymized data in tests, fixtures and examples. No PII.
- **Python:** type hints, async routes, small modules. New behavior needs a test in `tests/test_api.py`.
- **TypeScript:** strict mode, no `any`. Lint must pass; the React Compiler-style `react-hooks` rules are enforced (no mutating values during render).
- **UI:** match the existing look: pill tooltips, `rounded-full` icon hover with a 200ms transition, `cursor-pointer` on clickable non-button elements. Check both light and dark themes.
- **Dependencies:** permissive licenses only (MIT, Apache, BSD, ISC). Record notable ones in `THIRD_PARTY_NOTICES.md`.
- **Prices:** `catalog.py` prices are estimates; update them from each provider's pricing page and keep the `/models` response in sync.

## Adding a provider or model

- **Model:** add a `ModelSpec` in `catalog.py` (id, provider, prices, efforts). Nothing else changes.
- **Provider:** add `app/providers/<name>.py` with a class implementing `Gateway`, translate its SDK errors to `UpstreamError`, add the key to `Settings` and `build_gateway`, and the id prefix to `_PREFIXES` in `catalog.py`. Add the SDK to `requirements.txt` and `THIRD_PARTY_NOTICES.md`.

## Roadmap hooks

- **Phase 2, conversations:** add storage in the API (SQLite is the plan), endpoints for list/get/create/delete, then replace `conversation-store.ts` internals. Keep `useConversations` and component props stable.
- **Phase 3, RAG:** add an ingestion path and a retrieval step ahead of the gateway, with citations in `message.tsx`. Keep retrieval behind its own module so `main.py` stays thin.

## Do not

- Commit `web/.next`, `node_modules`, `.env`, `.api_token`, or `ngrok.log` (all git-ignored).
- Bypass the web proxy from client code, or weaken `guard.py` to make local testing easier (run with an empty `API_ACCESS_TOKEN` instead).
