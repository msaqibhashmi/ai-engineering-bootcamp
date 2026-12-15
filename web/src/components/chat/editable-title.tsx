"use client";

import { PencilIcon } from "lucide-react";
import { useState } from "react";

/** A heading that turns into a text box when clicked; Enter or blur saves, Escape cancels. */
export function EditableTitle({ title, onRename }: { title: string; onRename: (title: string) => void }) {
  const [editing, setEditing] = useState(false);

  function finish(save: boolean, value: string) {
    setEditing(false);
    if (save && value.trim() && value.trim() !== title) onRename(value);
  }

  if (editing) {
    return (
      <input
        autoFocus
        defaultValue={title}
        maxLength={100}
        aria-label="Notebook name"
        onFocus={(e) => e.currentTarget.select()}
        onBlur={(e) => finish(true, e.currentTarget.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.nativeEvent.isComposing) finish(true, e.currentTarget.value);
          else if (e.key === "Escape") finish(false, "");
        }}
        className="w-full max-w-md rounded-lg border bg-background px-3 py-1 text-center text-2xl font-semibold tracking-tight outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      />
    );
  }

  return (
    <h2 className="text-2xl font-semibold tracking-tight">
      <button
        type="button"
        onClick={() => setEditing(true)}
        aria-label={`Rename notebook: ${title}`}
        className="group inline-flex max-w-full cursor-pointer items-center gap-2 rounded-lg px-2 py-0.5 transition-colors duration-200 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        <span className="truncate">{title}</span>
        <PencilIcon className="size-4 shrink-0 text-muted-foreground opacity-0 transition-opacity duration-200 group-hover:opacity-100 group-focus-visible:opacity-100" />
      </button>
    </h2>
  );
}
