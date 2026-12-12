"use client";

import { MessageSquareIcon, SearchIcon } from "lucide-react";
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  type Conversation,
  groupByRecency,
  matchesQuery,
  snippetFor,
} from "@/lib/conversations";
import { cn } from "@/lib/utils";

function Highlight({ text, query }: { text: string; query: string }) {
  const q = query.trim();
  if (!q) return <>{text}</>;
  const parts = text.split(new RegExp(`(${q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "i"));
  return (
    <>
      {parts.map((part, i) =>
        part.toLowerCase() === q.toLowerCase() ? (
          <mark key={i} className="rounded-sm bg-primary/15 text-inherit">
            {part}
          </mark>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </>
  );
}

function SearchPanel({
  conversations,
  onSelect,
}: {
  conversations: Conversation[];
  onSelect: (id: string) => void;
}) {
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);

  const groups = useMemo(
    () => groupByRecency(conversations.filter((c) => matchesQuery(c, query))),
    [conversations, query],
  );
  const rows: Conversation[] = useMemo(() => groups.flatMap((g) => g.items), [groups]);

  useEffect(() => {
    listRef.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  }, [active, rows]);

  function choose(row: Conversation | undefined) {
    if (row) onSelect(row.id);
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (rows.length === 0) return;
      const step = e.key === "ArrowDown" ? 1 : -1;
      setActive((a) => (a + step + rows.length) % rows.length);
    } else if (e.key === "Enter" && !e.nativeEvent.isComposing) {
      e.preventDefault();
      choose(rows[active]);
    }
  }

  const rowClass = (selected: boolean) =>
    cn(
      "flex w-full cursor-pointer items-start gap-3 rounded-xl px-3 py-2.5 text-left text-sm transition-colors duration-100",
      selected && "bg-muted",
    );

  return (
    <>
      <div className="flex items-center gap-3 border-b px-4">
        <SearchIcon className="size-4 shrink-0 text-muted-foreground" />
        <Input
          autoFocus
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setActive(0);
          }}
          onKeyDown={onKeyDown}
          placeholder="Search chats"
          aria-label="Search chats"
          className="h-14 border-0 bg-transparent px-0 text-base shadow-none focus-visible:ring-0 dark:bg-transparent"
        />
      </div>

      <div ref={listRef} role="listbox" aria-label="Results" className="max-h-[55vh] overflow-y-auto p-2">
        {groups.map((group) => (
          <div key={group.label} className="mt-2 first:mt-0">
            <h3 className="px-3 pt-2 pb-1 text-xs font-medium text-muted-foreground">{group.label}</h3>
            {group.items.map((c) => {
              const i = rows.findIndex((r) => r.id === c.id);
              const snippet = snippetFor(c, query);
              return (
                <div
                  key={c.id}
                  role="option"
                  aria-selected={active === i}
                  onClick={() => onSelect(c.id)}
                  onMouseMove={() => setActive(i)}
                  className={rowClass(active === i)}
                >
                  <MessageSquareIcon className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate">
                      <Highlight text={c.title} query={query} />
                    </span>
                    {snippet && (
                      <span className="mt-0.5 block truncate text-xs text-muted-foreground">
                        <Highlight text={snippet} query={query} />
                      </span>
                    )}
                  </span>
                </div>
              );
            })}
          </div>
        ))}

        {rows.length === 0 && (
          <p className="px-3 py-10 text-center text-sm text-muted-foreground">
            No chats match “{query.trim()}”.
          </p>
        )}
      </div>

      <div className="hidden items-center gap-4 border-t px-4 py-2 text-xs text-muted-foreground sm:flex">
        <span>↑↓ to navigate</span>
        <span>↵ to open</span>
        <span>esc to close</span>
      </div>
    </>
  );
}

export function SearchDialog({
  open,
  onOpenChange,
  conversations,
  onSelect,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  conversations: Conversation[];
  onSelect: (id: string) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className="top-[16%] -translate-y-0 gap-0 overflow-hidden rounded-2xl p-0 sm:max-w-xl"
      >
        <DialogTitle className="sr-only">Search chats</DialogTitle>
        <DialogDescription className="sr-only">
          Find a conversation by title or message text.
        </DialogDescription>
        <SearchPanel
          conversations={conversations}
          onSelect={(id) => {
            onSelect(id);
            onOpenChange(false);
          }}
        />
      </DialogContent>
    </Dialog>
  );
}
