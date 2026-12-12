# Sagewing web

Next.js (App Router), React, Tailwind and shadcn/ui chat client for the Sagewing API. See the [root README](../README.md) for setup.

```bash
make web-dev   # from the repo root: hot reload against the running API on :8000
```

Server routes in `src/app/api/` proxy to the API and attach the access token, so it never reaches the browser. Env: `API_URL` (default `http://localhost:8000`) and `API_ACCESS_TOKEN`.
