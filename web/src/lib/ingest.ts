import { type IngestResult, ingestErrorMessage } from "@/lib/chat";

// Mirrors the API limits so obvious mistakes are caught before uploading.
export const MAX_SOURCE_CHARS = 200_000;
const ACCEPTED = /\.(txt|md)$/i;

export type IngestOutcome = { ok: true; result: IngestResult } | { ok: false; error: string };

/** Read a .txt or .md file in the browser and add it to a notebook (server-default chunking). */
export async function ingestFile(file: File, notebookId: string): Promise<IngestOutcome> {
  if (!ACCEPTED.test(file.name)) return { ok: false, error: "Only .txt and .md files are supported." };
  const text = await file.text();
  if (!text.trim()) return { ok: false, error: "The file is empty." };
  if (text.length > MAX_SOURCE_CHARS) {
    return { ok: false, error: `Too large (limit ${MAX_SOURCE_CHARS.toLocaleString()} characters).` };
  }
  try {
    const res = await fetch("/api/ingest", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        source: file.name,
        text,
        notebook_id: notebookId,
      }),
    });
    if (!res.ok) return { ok: false, error: await ingestErrorMessage(res) };
    return { ok: true, result: await res.json() };
  } catch {
    return { ok: false, error: "Upload failed. Check your connection." };
  }
}

/** Best-effort removal of vectors; the notebook is removed locally either way. */
export async function deleteRemote(url: string): Promise<boolean> {
  try {
    return (await fetch(url, { method: "DELETE" })).ok;
  } catch {
    return false;
  }
}
