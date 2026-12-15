// Browser-local notebook storage, shaped as an external store for useSyncExternalStore.
// Chunks live in the API's vector store; this keeps the notebook's name, source list and chat.

import type { ChatMessage } from "@/lib/chat";
import {
  NOTEBOOKS_STORAGE_KEY,
  type Notebook,
  type NotebookSource,
  loadNotebooks,
  saveNotebooks,
} from "@/lib/notebooks";

const EMPTY: Notebook[] = [];
const listeners = new Set<() => void>();
let cache: Notebook[] | null = null;

function read(): Notebook[] {
  if (cache === null) cache = loadNotebooks();
  return cache;
}

function commit(next: Notebook[]) {
  cache = next;
  saveNotebooks(next);
  listeners.forEach((listener) => listener());
}

function cleanTitle(title: string): string {
  return title.replace(/\s+/g, " ").trim().slice(0, 100);
}

function update(id: string, change: (n: Notebook) => Notebook) {
  const list = read();
  if (!list.some((n) => n.id === id)) return;
  commit(list.map((n) => (n.id === id ? change(n) : n)));
}

export const notebookStore = {
  subscribe(listener: () => void) {
    listeners.add(listener);
    const onStorage = (e: StorageEvent) => {
      if (e.key === NOTEBOOKS_STORAGE_KEY) {
        cache = null;
        listener();
      }
    };
    window.addEventListener("storage", onStorage);
    return () => {
      listeners.delete(listener);
      window.removeEventListener("storage", onStorage);
    };
  },

  getSnapshot: read,
  getServerSnapshot: () => EMPTY,

  create(title: string): Notebook {
    const now = Date.now();
    const notebook: Notebook = {
      id: crypto.randomUUID(),
      title: cleanTitle(title) || "Untitled notebook",
      createdAt: now,
      updatedAt: now,
      sources: [],
      messages: [],
    };
    commit([notebook, ...read()]);
    return notebook;
  },

  rename(id: string, title: string) {
    const next = cleanTitle(title);
    if (!next) return;
    update(id, (n) => (n.title === next ? n : { ...n, title: next }));
  },

  remove(id: string) {
    commit(read().filter((n) => n.id !== id));
  },

  /** Save the chat. A no-op when nothing changed or the notebook no longer exists. */
  setMessages(id: string, messages: ChatMessage[]) {
    const existing = read().find((n) => n.id === id);
    if (!existing || JSON.stringify(existing.messages) === JSON.stringify(messages)) return;
    update(id, (n) => ({ ...n, messages, updatedAt: Date.now() }));
  },

  /** Add a source, or replace the one with the same file name. */
  addSource(id: string, source: Omit<NotebookSource, "addedAt">) {
    update(id, (n) => ({
      ...n,
      sources: [
        ...n.sources.filter((s) => s.name !== source.name),
        { ...source, addedAt: Date.now() },
      ],
    }));
  },

  removeSource(id: string, name: string) {
    update(id, (n) => ({ ...n, sources: n.sources.filter((s) => s.name !== name) }));
  },
};
