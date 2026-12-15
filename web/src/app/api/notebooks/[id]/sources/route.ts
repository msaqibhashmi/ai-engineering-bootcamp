import { API_URL, unreachable, upstreamError, upstreamHeaders } from "@/lib/upstream";

export const dynamic = "force-dynamic";

/** Remove one source (file) from a notebook: DELETE /api/notebooks/:id/sources?source=name.md */
export async function DELETE(req: Request, { params }: RouteContext<"/api/notebooks/[id]/sources">) {
  const { id } = await params;
  const source = new URL(req.url).searchParams.get("source") ?? "";
  let upstream: Response;
  try {
    upstream = await fetch(
      `${API_URL}/notebooks/${encodeURIComponent(id)}/sources?source=${encodeURIComponent(source)}`,
      { method: "DELETE", headers: upstreamHeaders(req), cache: "no-store" },
    );
  } catch {
    return unreachable();
  }
  if (!upstream.ok) return upstreamError(upstream);
  return Response.json(await upstream.json());
}
