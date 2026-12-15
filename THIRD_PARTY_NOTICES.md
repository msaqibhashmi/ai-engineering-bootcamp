# Third-party notices

Sagewing is MIT-licensed (see [LICENSE](LICENSE)). It depends on the open-source
packages below. A full audit of the production dependency trees (npm and pip) found
only permissive licenses (MIT, ISC, BSD, Apache-2.0, 0BSD, BlueOak-1.0.0, PSF) plus
the three notes at the end.

## Code included in this repository

| Component | License | Where |
|---|---|---|
| [shadcn/ui](https://ui.shadcn.com) components (copyright shadcn) | MIT | `web/src/components/ui/` |
| [highlight.js](https://highlightjs.org) `github-dark` theme | BSD-3-Clause | imported from the npm package |

## Main runtime dependencies

| Package | License |
|---|---|
| Next.js, React, Tailwind CSS, next-themes, react-markdown, remark-gfm, rehype-highlight | MIT |
| Base UI (`@base-ui/react`), `cn`, class-variance-authority, tw-animate-css | MIT |
| lucide-react | ISC |
| FastAPI, Pydantic | MIT |
| Uvicorn, python-dotenv | BSD-3-Clause |
| google-genai | Apache-2.0 |
| openai (Python SDK) | Apache-2.0 |
| anthropic (Python SDK) | MIT |
| qdrant-client | Apache-2.0 |
| langchain-text-splitters (and its dependency langchain-core) | MIT |
| Qdrant server (separate container image, `qdrant/qdrant`) | Apache-2.0 |
| [Geist](https://vercel.com/font) font (loaded via `next/font`) | SIL Open Font License 1.1 |

## Notes

- **sharp / libvips (LGPL-3.0-or-later):** installed as an optional dependency of Next.js
  for image optimization. It is used unmodified as a separate, dynamically linked binary.
- **caniuse-lite (CC-BY-4.0):** browser-support data used at build time by the toolchain.
- **certifi (MPL-2.0):** CA bundle used unmodified by the Python HTTP stack.

## Trademarks and affiliation

Gemini and Google are trademarks of Google LLC; OpenAI and GPT of OpenAI, Inc.; Claude of
Anthropic, PBC. Next.js and Vercel are trademarks of
Vercel, Inc. Sagewing is an independent project and is not affiliated with, endorsed
by, or sponsored by any of them. Model names appear only to identify which model is in use.
The Sagewing logo is original artwork released under the project's MIT license; the
name "Sagewing" is a working name and has not undergone a formal trademark search.
