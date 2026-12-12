// Server-only helpers: the browser never sees the API URL or the access token.

export const API_URL = process.env.API_URL ?? "http://localhost:8000";

// Number of reverse proxies you run in front of this server (for example 1 for ngrok).
// 0 means X-Forwarded-For is client-controlled, so it is ignored and the API rate-limits
// all traffic from this server as one client.
const TRUSTED_PROXY_HOPS = Math.max(0, Number.parseInt(process.env.TRUSTED_PROXY_HOPS ?? "0", 10) || 0);

/**
 * The end user's IP. Each trusted proxy appends the address it saw to X-Forwarded-For, so
 * counting from the right skips anything the client wrote itself and can't be spoofed.
 */
export function clientIp(req: Request): string | undefined {
  if (TRUSTED_PROXY_HOPS === 0) return undefined;
  const hops = (req.headers.get("x-forwarded-for") ?? "").split(",").map((h) => h.trim()).filter(Boolean);
  return hops.length >= TRUSTED_PROXY_HOPS ? hops[hops.length - TRUSTED_PROXY_HOPS] : undefined;
}

export function upstreamHeaders(req: Request): Headers {
  const headers = new Headers({ "content-type": "application/json" });
  const token = process.env.API_ACCESS_TOKEN;
  if (token) headers.set("authorization", `Bearer ${token}`);
  const ip = clientIp(req);
  if (ip) headers.set("x-forwarded-for", ip);
  return headers;
}

/** Turn a failed upstream response into a safe JSON error for the browser. */
export async function upstreamError(res: Response): Promise<Response> {
  if (res.status === 401) {
    return Response.json(
      { detail: "The web server's API token is missing or wrong." },
      { status: 500 },
    );
  }
  const body = await res.text();
  return new Response(body, {
    status: res.status,
    headers: { "content-type": res.headers.get("content-type") ?? "application/json" },
  });
}

export function unreachable(): Response {
  return Response.json({ detail: "Cannot reach the API." }, { status: 502 });
}
