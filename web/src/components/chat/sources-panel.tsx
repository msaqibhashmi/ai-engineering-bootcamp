"use client";

import { FileTextIcon, Loader2Icon, PanelRightCloseIcon, PlusIcon, Trash2Icon } from "lucide-react";
import { type ChangeEvent, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { TipButton } from "@/components/ui/tip-button";
import type { useSourceUpload } from "@/hooks/use-source-upload";
import { deleteRemote } from "@/lib/ingest";
import { notebookStore } from "@/lib/notebook-store";
import type { Notebook } from "@/lib/notebooks";
import { cn } from "@/lib/utils";
import { UploadStatusList } from "./source-parts";

/** Right-hand panel of an open notebook: its sources, with add and remove. */
export function SourcesPanel({
  notebook,
  uploads,
  open,
  mobileOpen,
  onClose,
}: {
  notebook: Notebook;
  uploads: ReturnType<typeof useSourceUpload>;
  /** Desktop: show the panel beside the chat. */
  open: boolean;
  /** Mobile: slide the panel over the chat. */
  mobileOpen: boolean;
  onClose: () => void;
}) {
  const { rows, busy, upload, clear } = uploads;
  const [removing, setRemoving] = useState<string | null>(null);
  const [removeError, setRemoveError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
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

  const count = notebook.sources.length;

  return (
    <>
      {mobileOpen && (
        <button
          aria-label="Close sources"
          onClick={onClose}
          className="fixed inset-0 z-30 bg-black/40 lg:hidden"
        />
      )}
      <aside
        aria-label="Sources"
        inert={!open && !mobileOpen}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDragging(false);
        }}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (!busy) void upload(Array.from(e.dataTransfer.files));
        }}
        className={cn(
          "fixed inset-y-0 right-0 z-40 flex w-80 shrink-0 flex-col overflow-hidden border-l bg-sidebar text-sidebar-foreground transition-transform duration-300 ease-out",
          "lg:relative lg:translate-x-0 lg:transition-[width] lg:duration-300",
          mobileOpen ? "translate-x-0" : "translate-x-full",
          open ? "lg:w-80" : "lg:w-0 lg:border-l-0",
        )}
      >
        {dragging && (
          <div className="pointer-events-none absolute inset-2 z-10 flex items-center justify-center rounded-xl border-2 border-dashed border-foreground/40 bg-background/80 text-sm font-medium">
            Drop files to add them
          </div>
        )}
        <div className="flex w-80 min-h-0 flex-1 flex-col">
          <div className="flex items-center justify-between gap-2 px-4 pt-3 pb-2">
            <h2 className="text-sm font-medium">
              Sources <span className="text-muted-foreground">({count})</span>
            </h2>
            <TipButton label="Close sources" side="left" variant="ghost" size="icon" onClick={onClose}>
              <PanelRightCloseIcon />
            </TipButton>
          </div>

          <div className="px-3 pb-2">
            <input
              ref={inputRef}
              type="file"
              multiple
              accept=".txt,.md,text/plain,text/markdown"
              className="hidden"
              onChange={onPick}
            />
            <Button
              onClick={() => inputRef.current?.click()}
              disabled={busy}
              className="h-9 w-full cursor-pointer gap-2 rounded-full"
            >
              {busy ? <Loader2Icon className="animate-spin" /> : <PlusIcon />}
              {busy ? "Adding…" : "Add source"}
            </Button>
            <p className="px-1 pt-1.5 text-center text-xs text-muted-foreground">
              or drop .txt and .md files anywhere here
            </p>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-2">
            {count === 0 ? (
              <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed px-3 py-8 text-center text-muted-foreground">
                <FileTextIcon className="size-6" />
                <p className="text-xs">Your sources will appear here.</p>
              </div>
            ) : (
              <ul aria-label="Sources">
                {notebook.sources.map((s) => (
                  <li key={s.name} className="group flex items-center gap-2 rounded-lg px-2 py-1.5 hover:bg-muted">
                    <FileTextIcon className="size-4 shrink-0 text-muted-foreground" />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{s.name}</p>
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
                        className="opacity-0 transition-opacity duration-200 group-hover:opacity-100 focus-visible:opacity-100"
                      >
                        <Trash2Icon />
                      </TipButton>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {removeError && (
              <p role="alert" className="px-2 pt-1 text-xs text-destructive">
                {removeError}
              </p>
            )}
          </div>

          {rows.length > 0 && (
            <div className="border-t px-3 py-2 text-sm">
              <UploadStatusList rows={rows} />
              {!busy && (
                <button
                  type="button"
                  onClick={clear}
                  className="mt-1 cursor-pointer text-xs text-muted-foreground transition-colors duration-200 hover:text-foreground"
                >
                  Dismiss
                </button>
              )}
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
