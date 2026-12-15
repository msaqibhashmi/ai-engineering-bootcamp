import { API_URL, unreachable, upstreamError, upstreamHeaders } from "@/lib/upstream";

export const dynamic = "force-dynamic";

/** Remove every chunk of a notebook from the vector store. */
export async function DELETE(req: Request, { params }: RouteContext<"/api/notebooks/[id]">) {
  const { id } = await params;
  let upstream: Response;
  try {
    upstream = await fetch(`${API_URL}/notebooks/${encodeURIComponent(id)}`, {
      method: "DELETE",
      headers: upstreamHeaders(req),
      cache: "no-store",
    });
  } catch {
    return unreachable();
  }
  if (!upstream.ok) return upstreamError(upstream);
  return Response.json(await upstream.json());
}
