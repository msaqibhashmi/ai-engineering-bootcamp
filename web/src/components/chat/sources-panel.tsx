"use client";

import {
  ArrowUpDownIcon,
  CheckIcon,
  FileTextIcon,
  GripVerticalIcon,
  Loader2Icon,
  PanelRightCloseIcon,
  PlusIcon,
  Trash2Icon,
} from "lucide-react";
import { type ChangeEvent, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { TipButton } from "@/components/ui/tip-button";
import type { useSourceUpload } from "@/hooks/use-source-upload";
import { deleteRemote } from "@/lib/ingest";
import { notebookStore } from "@/lib/notebook-store";
import { type Notebook, type NotebookSource, isEnabled } from "@/lib/notebooks";
import { cn } from "@/lib/utils";
import { UploadStatusList } from "./source-parts";

type SortKey = "recent" | "title" | "type" | "custom";

const SORTS: { key: SortKey; label: string }[] = [
  { key: "recent", label: "Recent" },
  { key: "title", label: "Title" },
  { key: "type", label: "Type" },
  { key: "custom", label: "Custom order" },
];

const extension = (name: string) => name.slice(name.lastIndexOf(".") + 1).toLowerCase();

function sortSources(list: NotebookSource[], key: SortKey): NotebookSource[] {
  const byTitle = (a: NotebookSource, b: NotebookSource) => a.name.localeCompare(b.name, undefined, { numeric: true });
  if (key === "recent") return [...list].sort((a, b) => b.addedAt - a.addedAt);
  if (key === "title") return [...list].sort(byTitle);
  if (key === "type") return [...list].sort((a, b) => extension(a.name).localeCompare(extension(b.name)) || byTitle(a, b));
  return list;
}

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
  const [sort, setSort] = useState<SortKey>("recent");
  const [deleting, setDeleting] = useState<string | null>(null);
  const [dragName, setDragName] = useState<string | null>(null);
  const [overName, setOverName] = useState<string | null>(null);
  const [removeError, setRemoveError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function onPick(e: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    e.target.value = ""; // allow picking the same file again
    void upload(files);
  }

  async function remove(name: string) {
    if (!window.confirm(`Delete ${name} from this notebook? This cannot be undone.`)) return;
    setDeleting(name);
    setRemoveError(null);
    const ok = await deleteRemote(
      `/api/notebooks/${encodeURIComponent(notebook.id)}/sources?source=${encodeURIComponent(name)}`,
    );
    if (ok) notebookStore.removeSource(notebook.id, name);
    else setRemoveError(`Could not remove ${name}. Try again.`);
    setDeleting(null);
  }

  const count = notebook.sources.length;
  const enabledCount = notebook.sources.filter(isEnabled).length;
  const shown = sortSources(notebook.sources, sort);
  const allNames = notebook.sources.map((s) => s.name);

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
          // Only files dragged in from outside; reordering a row is handled by the row.
          if (!e.dataTransfer.types.includes("Files")) return;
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
              Sources <span className="text-muted-foreground">({enabledCount}/{count} in use)</span>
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
              <>
                <div className="flex items-center gap-2 px-2 py-1.5">
                  <DropdownMenu>
                    <DropdownMenuTrigger
                      aria-label={`Sort sources: ${SORTS.find((o) => o.key === sort)?.label}`}
                      className="flex size-7 cursor-pointer items-center justify-center rounded-full text-muted-foreground transition-colors duration-200 outline-none hover:bg-foreground/10 hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 data-popup-open:bg-foreground/10"
                    >
                      <ArrowUpDownIcon className="size-4" />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="start" finalFocus={false}>
                      {SORTS.map((o) => (
                        <DropdownMenuItem key={o.key} onClick={() => setSort(o.key)}>
                          <CheckIcon className={cn(sort !== o.key && "invisible")} /> {o.label}
                        </DropdownMenuItem>
                      ))}
                    </DropdownMenuContent>
                  </DropdownMenu>
                  <label className="ml-auto flex cursor-pointer items-center gap-2 text-sm text-muted-foreground">
                    Select all
                    <input
                      type="checkbox"
                      aria-label="Select all sources"
                      checked={enabledCount === count}
                      ref={(el) => {
                        if (el) el.indeterminate = enabledCount > 0 && enabledCount < count;
                      }}
                      onChange={() => notebookStore.setSourcesEnabled(notebook.id, allNames, enabledCount !== count)}
                      className="size-4 cursor-pointer accent-foreground"
                    />
                  </label>
                </div>
                <ul aria-label="Sources">
                  {shown.map((s, i) => (
                    <li
                      key={s.name}
                      draggable={sort === "custom"}
                      onDragStart={(e) => {
                        if (sort !== "custom") return;
                        setDragName(s.name);
                        e.dataTransfer.effectAllowed = "move";
                        e.dataTransfer.setData("text/plain", s.name);
                      }}
                      onDragOver={(e) => {
                        if (!dragName) return;
                        e.preventDefault();
                        setOverName(s.name);
                      }}
                      onDrop={(e) => {
                        if (!dragName) return;
                        e.preventDefault();
                        e.stopPropagation();
                        notebookStore.moveSource(notebook.id, dragName, i);
                        setDragName(null);
                        setOverName(null);
                      }}
                      onDragEnd={() => {
                        setDragName(null);
                        setOverName(null);
                      }}
                      className={cn(
                        "group flex items-center gap-2 rounded-lg px-1 py-1.5 hover:bg-muted",
                        dragName === s.name && "opacity-40",
                        overName === s.name && dragName !== s.name && "bg-muted ring-1 ring-foreground/20",
                      )}
                    >
                      {sort === "custom" && (
                        <button
                          type="button"
                          aria-label={`Reorder ${s.name}: drag, or press up and down arrows`}
                          onKeyDown={(e) => {
                            if (e.key === "ArrowUp" || e.key === "ArrowDown") {
                              e.preventDefault();
                              notebookStore.moveSource(notebook.id, s.name, i + (e.key === "ArrowUp" ? -1 : 1));
                            }
                          }}
                          className="flex size-5 shrink-0 cursor-grab items-center justify-center rounded text-muted-foreground transition-opacity duration-200 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 active:cursor-grabbing"
                        >
                          <GripVerticalIcon className="size-4" />
                        </button>
                      )}
                      <FileTextIcon className="ml-1 size-4 shrink-0 text-muted-foreground" />
                      <div className="min-w-0 flex-1">
                        <p className={cn("truncate text-sm font-medium", !isEnabled(s) && "text-muted-foreground")}>
                          {s.name}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {s.chunks} chunk{s.chunks === 1 ? "" : "s"}
                        </p>
                      </div>
                      {deleting === s.name ? (
                        <Loader2Icon className="size-4 animate-spin" />
                      ) : (
                        <TipButton
                          label={`Delete ${s.name}`}
                          side="left"
                          variant="ghost"
                          size="icon-sm"
                          disabled={busy || deleting !== null}
                          onClick={() => void remove(s.name)}
                          className="opacity-0 transition-opacity duration-200 group-hover:opacity-100 focus-visible:opacity-100"
                        >
                          <Trash2Icon />
                        </TipButton>
                      )}
                      <input
                        type="checkbox"
                        aria-label={`Use ${s.name} when answering`}
                        checked={isEnabled(s)}
                        onChange={() => notebookStore.setSourcesEnabled(notebook.id, [s.name], !isEnabled(s))}
                        className="mr-1 size-4 shrink-0 cursor-pointer accent-foreground"
                      />
                    </li>
                  ))}
                </ul>
              </>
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
