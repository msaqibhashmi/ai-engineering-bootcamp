"use client";

import {
  MoreHorizontalIcon,
  PanelLeftCloseIcon,
  PanelLeftIcon,
  PencilIcon,
  SearchIcon,
  SquarePenIcon,
  Trash2Icon,
} from "lucide-react";
import { useState } from "react";
import { Logo } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { TipButton } from "@/components/ui/tip-button";
import { BRAND } from "@/lib/brand";
import { type Conversation, groupByRecency } from "@/lib/conversations";
import { cn } from "@/lib/utils";
import { ThemeToggle } from "./theme-toggle";

function ChatRow({
  conversation: c,
  active,
  onSelect,
  onRename,
  onDelete,
}: {
  conversation: Conversation;
  active: boolean;
  onSelect: () => void;
  onRename: (title: string) => void;
  onDelete: () => void;
}) {
  const [editing, setEditing] = useState(false);

  function finish(save: boolean, value: string) {
    setEditing(false);
    if (save) onRename(value);
  }

  if (editing) {
    return (
      <li className="px-1 py-0.5">
        <input
          autoFocus
          defaultValue={c.title}
          maxLength={100}
          aria-label="Chat name"
          onFocus={(e) => e.currentTarget.select()}
          onBlur={(e) => finish(true, e.currentTarget.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.nativeEvent.isComposing) finish(true, e.currentTarget.value);
            else if (e.key === "Escape") finish(false, "");
          }}
          className="w-full rounded-lg border bg-background px-2.5 py-1.5 text-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        />
      </li>
    );
  }

  return (
    <li className="group relative">
      <button
        onClick={onSelect}
        aria-current={active ? "page" : undefined}
        className={cn(
          "w-full truncate rounded-lg px-3 py-2 pr-9 text-left text-sm transition-colors hover:bg-muted",
          active && "bg-muted font-medium",
        )}
      >
        {c.title}
      </button>
      <DropdownMenu>
        <DropdownMenuTrigger
          aria-label={`Chat options: ${c.title}`}
          className="absolute top-1/2 right-1.5 flex size-6 -translate-y-1/2 cursor-pointer items-center justify-center rounded-full opacity-0 transition-opacity duration-200 outline-none group-hover:opacity-100 hover:bg-background focus-visible:opacity-100 focus-visible:ring-3 focus-visible:ring-ring/50 data-popup-open:opacity-100"
        >
          <MoreHorizontalIcon className="size-4" />
        </DropdownMenuTrigger>
        <DropdownMenuContent finalFocus={false}>
          <DropdownMenuItem onClick={() => setEditing(true)}>
            <PencilIcon /> Rename
          </DropdownMenuItem>
          <DropdownMenuItem variant="destructive" onClick={onDelete}>
            <Trash2Icon /> Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </li>
  );
}

export function Sidebar({
  conversations,
  activeId,
  collapsed,
  mobileOpen,
  onNewChat,
  onSearch,
  onSelect,
  onRename,
  onDelete,
  onClose,
}: {
  conversations: Conversation[];
  activeId: string;
  /** Desktop: shrink to a slim icon rail. */
  collapsed: boolean;
  /** Mobile: slide the sidebar over the chat. */
  mobileOpen: boolean;
  onNewChat: () => void;
  onSearch: () => void;
  onSelect: (id: string) => void;
  onRename: (id: string, title: string) => void;
  onDelete: (id: string) => void;
  onClose: () => void;
}) {
  const groups = groupByRecency(conversations);

  return (
    <>
      {mobileOpen && (
        <button
          aria-label="Close sidebar"
          onClick={onClose}
          className="fixed inset-0 z-30 bg-black/40 md:hidden"
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 w-72 shrink-0 overflow-hidden border-r bg-sidebar text-sidebar-foreground transition-transform duration-300 ease-out",
          "md:static md:translate-x-0 md:transition-[width] md:duration-300",
          mobileOpen ? "translate-x-0" : "-translate-x-full",
          collapsed ? "md:w-14" : "md:w-72",
        )}
      >
        {/* Collapsed state: a slim rail of icons. */}
        <div
          inert={!collapsed}
          className={cn(
            "absolute inset-y-0 left-0 hidden w-14 flex-col items-center gap-1 py-3 transition-opacity duration-300 md:flex",
            collapsed ? "opacity-100 delay-100" : "pointer-events-none opacity-0",
          )}
        >
          {/* The logo swaps to the open-sidebar icon on hover or keyboard focus. */}
          <TipButton
            label="Open sidebar"
            side="right"
            variant="ghost"
            onClick={onClose}
            className="relative mb-2 size-10 cursor-pointer"
          >
            <Logo
              id="sw-rail"
              className="absolute size-8 transition-all duration-200 ease-out group-hover/button:scale-75 group-hover/button:opacity-0 group-focus-visible/button:scale-75 group-focus-visible/button:opacity-0"
            />
            <PanelLeftIcon className="absolute size-5 scale-75 opacity-0 transition-all duration-200 ease-out group-hover/button:scale-100 group-hover/button:opacity-100 group-focus-visible/button:scale-100 group-focus-visible/button:opacity-100" />
          </TipButton>
          <TipButton label="New" side="right" variant="ghost" size="icon" onClick={onNewChat}>
            <SquarePenIcon />
          </TipButton>
          <TipButton label="Search" side="right" variant="ghost" size="icon" onClick={onSearch}>
            <SearchIcon />
          </TipButton>
          <div className="mt-auto">
            <ThemeToggle />
          </div>
        </div>

        {/* Expanded state: full panel, fixed width so it never reflows while resizing. */}
        <div
          inert={collapsed && !mobileOpen}
          className={cn(
            "absolute inset-y-0 left-0 flex w-72 flex-col transition-opacity duration-200",
            collapsed && "md:pointer-events-none md:opacity-0",
          )}
        >
        <div className="flex items-center justify-between gap-2 px-3 pt-3">
          <button
            onClick={onNewChat}
            aria-label={`${BRAND.name}: start a new chat`}
            className="group flex cursor-pointer items-center gap-2 rounded-xl px-1 py-1 transition-opacity duration-200 hover:opacity-80 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            <Logo
              id="sw-sidebar"
              className="size-7 transition-transform duration-300 ease-out group-hover:scale-105 group-active:scale-95"
            />
            <span className="text-lg font-semibold tracking-tight">{BRAND.name}</span>
          </button>
          <div className="flex items-center">
            <TipButton label="Search" variant="ghost" size="icon" onClick={onSearch}>
              <SearchIcon />
            </TipButton>
            <TipButton label="Close sidebar" variant="ghost" size="icon" onClick={onClose}>
              <PanelLeftCloseIcon />
            </TipButton>
          </div>
        </div>

        <div className="flex flex-col gap-2 p-3">
          <Button variant="secondary" className="justify-start gap-2" onClick={onNewChat}>
            <SquarePenIcon /> New
          </Button>
        </div>

        <nav aria-label="Chats" className="min-h-0 flex-1 overflow-y-auto px-2 pb-2">
          {groups.length === 0 ? (
            <p className="px-3 py-6 text-center text-sm text-muted-foreground">
              Your chats will appear here.
            </p>
          ) : (
            groups.map((group) => (
              <div key={group.label} className="mb-3">
                <h2 className="px-3 pb-1 text-xs font-medium text-muted-foreground">{group.label}</h2>
                <ul>
                  {group.items.map((c) => (
                    <ChatRow
                      key={c.id}
                      conversation={c}
                      active={c.id === activeId}
                      onSelect={() => onSelect(c.id)}
                      onRename={(title) => onRename(c.id, title)}
                      onDelete={() => onDelete(c.id)}
                    />
                  ))}
                </ul>
              </div>
            ))
          )}
        </nav>

        <div className="flex items-center justify-between border-t px-3 py-2">
          <p className="text-xs text-muted-foreground">Chats are saved in this browser</p>
          <ThemeToggle />
        </div>
        </div>
      </aside>
    </>
  );
}
