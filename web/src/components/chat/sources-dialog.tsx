"use client";

import { FileTextIcon, Loader2Icon, Trash2Icon, UploadIcon } from "lucide-react";
import { type ChangeEvent, useRef, useState } from "react";
import { useSourceUpload } from "@/hooks/use-source-upload";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { TipButton } from "@/components/ui/tip-button";
import { deleteRemote } from "@/lib/ingest";
import { notebookStore } from "@/lib/notebook-store";
import type { Notebook } from "@/lib/notebooks";
import { UploadStatusList } from "./source-parts";

/** Manage a notebook's sources: see them, add more, remove some. */
export function SourcesDialog({
  notebook,
  onOpenChange,
}: {
  notebook: Notebook;
  onOpenChange: (open: boolean) => void;
}) {
  const { rows, busy, upload } = useSourceUpload(notebook.id);
  const [removing, setRemoving] = useState<string | null>(null);
  const [removeError, setRemoveError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  function onPick(e: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    e.target.value = ""; // allow picking the same file again
    void upload(files);
  }

  async function remove(name: string) {
    setRemoving(name);
    setRemoveError(null);
    const ok = await deleteRemote(
      `/api/notebooks/${encodeURIComponent(notebook.id)}/sources?source=${encodeURIComponent(name)}`,
    );
    if (ok) notebookStore.removeSource(notebook.id, name);
    else setRemoveError(`Could not remove ${name}. Try again.`);
    setRemoving(null);
  }

  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Sources</DialogTitle>
          <DialogDescription>
            Answers in “{notebook.title}” come only from these .txt and .md files. Adding a file with
            the same name replaces it.
          </DialogDescription>
        </DialogHeader>

        {notebook.sources.length === 0 ? (
          <p className="rounded-lg border border-dashed px-3 py-4 text-center text-muted-foreground">
            No sources yet.
          </p>
        ) : (
          <ul className="flex max-h-48 flex-col gap-1 overflow-y-auto" aria-label="Sources">
            {notebook.sources.map((s) => (
              <li key={s.name} className="flex items-center gap-2 rounded-lg px-2 py-1.5 hover:bg-muted">
                <FileTextIcon className="size-4 shrink-0 text-muted-foreground" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{s.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {s.chunks} chunk{s.chunks === 1 ? "" : "s"}
                  </p>
                </div>
                {removing === s.name ? (
                  <Loader2Icon className="size-4 animate-spin" />
                ) : (
                  <TipButton
                    label={`Remove ${s.name}`}
                    side="left"
                    variant="ghost"
                    size="icon-sm"
                    disabled={busy || removing !== null}
                    onClick={() => remove(s.name)}
                  >
                    <Trash2Icon />
                  </TipButton>
                )}
              </li>
            ))}
          </ul>
        )}
        {removeError && (
          <p role="alert" className="text-xs text-destructive">
            {removeError}
          </p>
        )}

        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".txt,.md,text/plain,text/markdown"
          className="hidden"
          onChange={onPick}
        />
        <Button onClick={() => inputRef.current?.click()} disabled={busy} className="cursor-pointer">
          {busy ? <Loader2Icon className="animate-spin" /> : <UploadIcon />}
          {busy ? "Adding…" : "Add sources"}
        </Button>
        <UploadStatusList rows={rows} />
      </DialogContent>
    </Dialog>
  );
}
