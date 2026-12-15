import { API_URL, unreachable, upstreamError, upstreamHeaders } from "@/lib/upstream";

export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  let upstream: Response;
  try {
    upstream = await fetch(`${API_URL}/ingest`, {
      method: "POST",
      headers: upstreamHeaders(req),
      body: await req.text(),
      cache: "no-store",
    });
  } catch {
    return unreachable();
  }
  if (!upstream.ok) return upstreamError(upstream);
  return Response.json(await upstream.json());
}
