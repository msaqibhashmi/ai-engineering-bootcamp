"use client";

import { MessageSquareIcon } from "lucide-react";
import type { NotebookThread } from "@/lib/notebooks";
import { NavRow } from "./sidebar";

/** Recent chats of a notebook, newest first; shown on its home so one can be reopened. */
export function RecentThreads({
  threads,
  onOpen,
  onRename,
  onDelete,
}: {
  threads: NotebookThread[];
  onOpen: (id: string) => void;
  onRename: (id: string, title: string) => void;
  onDelete: (id: string) => void;
}) {
  const recent = [...threads].sort((a, b) => b.updatedAt - a.updatedAt).slice(0, 8);
  return (
    <section aria-label="Recent chats" className="w-full max-w-md text-left">
      <h3 className="px-3 pb-1 text-xs font-medium text-muted-foreground">Recent chats</h3>
      <ul>
        {recent.map((t) => (
          <NavRow
            key={t.id}
            title={t.title}
            kind="Chat"
            icon={<MessageSquareIcon className="size-4 shrink-0 text-muted-foreground" />}
            active={false}
            onSelect={() => onOpen(t.id)}
            onRename={(title) => onRename(t.id, title)}
            onDelete={() => onDelete(t.id)}
          />
        ))}
      </ul>
    </section>
  );
}
