import type { ChatMessage } from "@/lib/chat";

export type NotebookSource = { name: string; chunks: number; addedAt: number };

/** A set of sources plus the chat about them. Chats in a notebook always use RAG on its sources. */
export type Notebook = {
  id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  sources: NotebookSource[];
  messages: ChatMessage[];
};

export const NOTEBOOKS_STORAGE_KEY = "sagewing.notebooks.v1";
const MAX_NOTEBOOKS = 100;

export function loadNotebooks(): Notebook[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(NOTEBOOKS_STORAGE_KEY) ?? "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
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
