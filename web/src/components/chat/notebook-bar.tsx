"use client";

import { FileTextIcon, NotebookIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Notebook } from "@/lib/notebooks";

/** Header of an open notebook: its name and a way to manage its sources. */
export function NotebookBar({ notebook, onSources }: { notebook: Notebook; onSources: () => void }) {
  const count = notebook.sources.length;
  return (
    <div className="mx-auto flex w-full max-w-3xl items-center gap-2 px-4 pt-3">
      <NotebookIcon className="size-4 shrink-0 text-muted-foreground" />
      <h1 className="min-w-0 flex-1 truncate text-sm font-medium">{notebook.title}</h1>
      <Button
        variant="outline"
        size="sm"
        onClick={onSources}
        className="cursor-pointer rounded-full transition-colors duration-200"
      >
        <FileTextIcon />
        {count} source{count === 1 ? "" : "s"}
      </Button>
    </div>
  );
}
