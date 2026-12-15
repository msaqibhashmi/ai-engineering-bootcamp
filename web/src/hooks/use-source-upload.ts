"use client";

import { useCallback, useState } from "react";
import type { UploadRow } from "@/components/chat/source-parts";
import { ingestFile } from "@/lib/ingest";
import { notebookStore } from "@/lib/notebook-store";

/** Upload .txt/.md files into a notebook one by one, tracking per-file status for the UI. */
export function useSourceUpload(notebookId: string | null) {
  const [rows, setRows] = useState<UploadRow[]>([]);
  const [busy, setBusy] = useState(false);

  const upload = useCallback(
    async (files: File[]) => {
      if (!notebookId || files.length === 0) return;
      const patch = (index: number, row: Partial<UploadRow>) =>
        setRows((prev) => prev.map((r, i) => (i === index ? { ...r, ...row } : r)));

      setRows(files.map((f) => ({ name: f.name, status: "pending" })));
      setBusy(true);
      for (const [i, file] of files.entries()) {
        const outcome = await ingestFile(file, notebookId);
        if (outcome.ok) {
          const { chunks } = outcome.result;
          notebookStore.addSource(notebookId, { name: file.name, chunks });
          patch(i, { status: "done", detail: `${chunks} chunk${chunks === 1 ? "" : "s"}` });
        } else {
          patch(i, { status: "error", detail: outcome.error });
        }
      }
      setBusy(false);
    },
    [notebookId],
  );

  const clear = useCallback(() => setRows([]), []);

  return { rows, busy, upload, clear };
}
