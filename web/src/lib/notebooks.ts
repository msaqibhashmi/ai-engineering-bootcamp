import type { ChatMessage } from "@/lib/chat";
import { titleFrom } from "@/lib/conversations";

/** `enabled: false` keeps a source in the notebook but out of searches; absent means enabled. */
export type NotebookSource = { name: string; chunks: number; addedAt: number; enabled?: boolean };

export const isEnabled = (source: NotebookSource): boolean => source.enabled !== false;

/** One chat inside a notebook. */
export type NotebookThread = {
  id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  messages: ChatMessage[];
};

/** A set of sources plus the chats about them. Chats in a notebook always use RAG on its sources. */
export type Notebook = {
  id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  sources: NotebookSource[];
  threads: NotebookThread[];
};

export const NOTEBOOKS_STORAGE_KEY = "sagewing.notebooks.v1";
const MAX_NOTEBOOKS = 100;

export function loadNotebooks(): Notebook[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(NOTEBOOKS_STORAGE_KEY) ?? "[]");
    return Array.isArray(parsed) ? parsed.map(migrate) : [];
  } catch {
    return [];
  }
}

/** Older notebooks kept a single chat in `messages`; it becomes the first thread. */
function migrate(raw: Notebook & { messages?: ChatMessage[] }): Notebook {
  const { messages, ...rest } = raw;
  if (Array.isArray(rest.threads)) return rest;
  const threads: NotebookThread[] = messages?.length
    ? [
        {
          id: crypto.randomUUID(),
          title: titleFrom(messages),
          createdAt: rest.createdAt,
          updatedAt: rest.updatedAt,
          messages,
        },
      ]
    : [];
  return { ...rest, threads };
}

export function saveNotebooks(list: Notebook[]): void {
  try {
    localStorage.setItem(NOTEBOOKS_STORAGE_KEY, JSON.stringify(list.slice(0, MAX_NOTEBOOKS)));
  } catch {
    // Storage full or unavailable: notebooks stay in memory for this session.
  }
}

/** A readable default name from the first file, e.g. "rate-limits.md" becomes "rate-limits". */
export function defaultTitle(fileNames: string[]): string {
  const first = fileNames[0]?.replace(/\.(txt|md)$/i, "").trim();
  return first || "Untitled notebook";
}
