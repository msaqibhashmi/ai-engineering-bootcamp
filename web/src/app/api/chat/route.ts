import { API_URL, unreachable, upstreamError, upstreamHeaders } from "@/lib/upstream";

export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  let upstream: Response;
  try {
    upstream = await fetch(`${API_URL}/chat/stream`, {
      method: "POST",
      headers: upstreamHeaders(req),
      body: await req.text(),
      // Aborting in the browser (Stop button) cancels the upstream stream too.
      signal: req.signal,
      cache: "no-store",
    });
  } catch {
    return unreachable();
  }

  if (!upstream.ok || !upstream.body) return upstreamError(upstream);

  return new Response(upstream.body, {
    headers: {
      "content-type": "text/event-stream",
      "cache-control": "no-cache, no-transform",
      "x-accel-buffering": "no",
    },
  });
}
