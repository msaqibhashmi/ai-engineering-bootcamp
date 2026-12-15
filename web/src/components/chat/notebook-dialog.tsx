"use client";

import { Loader2Icon, UploadIcon, XIcon } from "lucide-react";
import { type ChangeEvent, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { ingestFile } from "@/lib/ingest";
import { notebookStore } from "@/lib/notebook-store";
import { defaultTitle } from "@/lib/notebooks";
import { type UploadRow, UploadStatusList } from "./source-parts";

/** Create a notebook and add its first sources in one step. */
export function NotebookDialog({
  onOpenChange,
  onCreated,
}: {
  onOpenChange: (open: boolean) => void;
  /** Called with the new notebook's id once it should be shown. */
  onCreated: (id: string) => void;
}) {
  const [title, setTitle] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [rows, setRows] = useState<UploadRow[]>([]);
  const [createdId, setCreatedId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const update = (index: number, row: Partial<UploadRow>) =>
    setRows((prev) => prev.map((r, i) => (i === index ? { ...r, ...row } : r)));

  function onPick(e: ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(e.target.files ?? []);
    e.target.value = "";
    // Keep one entry per file name: the API replaces same-named sources anyway.
    setFiles((prev) => [...prev.filter((f) => !picked.some((p) => p.name === f.name)), ...picked]);
  }

  async function create() {
    setBusy(true);
    const notebook = notebookStore.create(title.trim() || defaultTitle(files.map((f) => f.name)));
    setCreatedId(notebook.id);
    setRows(files.map((f) => ({ name: f.name, status: "pending" })));

    let failed = false;
    for (const [i, file] of files.entries()) {
      const outcome = await ingestFile(file, notebook.id);
      if (outcome.ok) {
        notebookStore.addSource(notebook.id, { name: file.name, chunks: outcome.result.chunks });
        update(i, { status: "done", detail: `${outcome.result.chunks} chunks` });
      } else {
        failed = true;
        update(i, { status: "error", detail: outcome.error });
      }
    }
    setBusy(false);
    // Everything worked: go straight to the notebook. Otherwise let the user read the errors.
    if (!failed) {
      onCreated(notebook.id);
      onOpenChange(false);
    }
  }

  const created = createdId !== null;

  return (
    <Dialog open onOpenChange={(open) => !busy && onOpenChange(open)}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>New notebook</DialogTitle>
          <DialogDescription>
            A notebook answers questions only from the .txt and .md files you add to it.
          </DialogDescription>
        </DialogHeader>

        {!created && (
          <>
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Name
              <Input
                autoFocus
                value={title}
                maxLength={100}
                placeholder={defaultTitle(files.map((f) => f.name))}
                onChange={(e) => setTitle(e.target.value)}
                className="text-sm"
              />
            </label>
            <input
              ref={inputRef}
              type="file"
              multiple
              accept=".txt,.md,text/plain,text/markdown"
              className="hidden"
              onChange={onPick}
            />
            <Button variant="outline" onClick={() => inputRef.current?.click()} className="cursor-pointer">
              <UploadIcon /> Choose files
            </Button>
            {files.length > 0 && (
              <ul className="flex max-h-40 flex-col gap-1 overflow-y-auto" aria-label="Selected files">
                {files.map((f) => (
                  <li key={f.name} className="flex items-center gap-2 rounded-lg px-2 py-1 hover:bg-muted">
                    <span className="min-w-0 flex-1 truncate">{f.name}</span>
                    <button
                      type="button"
                      aria-label={`Remove ${f.name}`}
                      onClick={() => setFiles((prev) => prev.filter((p) => p !== f))}
                      className="flex size-5 cursor-pointer items-center justify-center rounded-full transition-colors duration-200 hover:bg-foreground/10"
                    >
                      <XIcon className="size-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
        <UploadStatusList rows={rows} />

        <DialogFooter>
          {created ? (
            <Button
              onClick={() => {
                onCreated(createdId);
                onOpenChange(false);
              }}
              disabled={busy}
              className="cursor-pointer"
            >
              Open notebook
            </Button>
          ) : (
            <Button onClick={create} disabled={busy} className="cursor-pointer">
              {busy && <Loader2Icon className="animate-spin" />}
              Create notebook
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
