# ai-engineering-bootcamp

My working repo for the **[Agentic AI Engineering Bootcamp and Certificate](https://maven.com/tailabs/ai-engineering-bootcamp)** by [TAI Labs](https://maven.com/tailabs) on Maven.

- **Instructors:** Dr. Aki Wijesundara and Manu Jayawardana
- **Format:** Live cohort, about 5 hrs/week (2 hrs live, 2 hrs projects, 1 hr async), followed by a build sprint
- **Live sessions:** 4 Friday engineering sessions (build and deploy with live debugging) plus 1 Thursday Evals masterclass
- **Prerequisites:** Basic Python and a coding agent (Claude Code or Cursor); no prior AI/ML background needed

## Course content

| # | Module | What it covers |
|---|--------|----------------|
| 1 | **Engineer against a model** | Live LLM service with structured outputs, guardrails and validation; token economics (cost, latency, model selection); context engineering |
| 2 | **RAG and retrieval** | Embeddings, vector search, chunking, reranking on your own data; measuring retrieval quality; knowing when RAG is the wrong tool |
| 3 | **Agents and orchestration** | Hand-written agent loop with tool calling before frameworks; multi-agent orchestration with LangGraph; MCP (tools) and A2A (agent-to-agent); loop and graph engineering |
| 4 | **Evals (TRACE framework)** | Traces and error analysis; code assertions and validated LLM-as-judge gated in CI; trajectory-based and sandboxed agent evaluation |
| 5 | **Agent memory and skills** | Short-term, long-term and skill-based memory; graph + vector hybrid memory with consolidation; always-on agent connected to WhatsApp or Slack |
| 6 | **Capstone and portfolio** | One capstone built in weekly increments, evaluated and deployed; Demo Day; interview prep on defending design decisions |

## Weekly builds

| Week | Build |
|------|-------|
| 1 | Production LLM API endpoint |
| 2 | RAG pipeline, measured and improved |
| 3 | Multi-agent system |
| 4 | Evaluated build with traces; agent with memory |
| Sprint | Final capstone, deployed and presented at Demo Day |

## Tech stack

LLM APIs (OpenAI), LangGraph, MCP, A2A, a vector database, Claude Code / Cursor, and TRACE-style evals with LLM-as-judge and CI gating.

## Outcomes

- Agentic AI Engineering certificate
- Portfolio of deployed systems: LLM service, measured RAG pipeline, multi-agent system, evaluated build, agent with memory
- Public capstone demo and GitHub repo

## Repo conventions

- Secrets live in `.env` (git-ignored; never commit it). Use placeholders in any shared examples.
- Use anonymized or synthetic data only for exercises.

> Course details are summarized from the public [Maven course page](https://maven.com/tailabs/ai-engineering-bootcamp) and may change between cohorts.
