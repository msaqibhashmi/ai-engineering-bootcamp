// Browser-local notebook storage, shaped as an external store for useSyncExternalStore.
// Chunks live in the API's vector store; this keeps the notebook's name, source list and chat.

import type { ChatMessage } from "@/lib/chat";
import { titleFrom } from "@/lib/conversations";
import {
  NOTEBOOKS_STORAGE_KEY,
  type Notebook,
  type NotebookSource,
  defaultTitle,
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
      threads: [],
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

  /** Save a chat thread (created on first save). A no-op when nothing changed or it is empty. */
  setThread(id: string, threadId: string, messages: ChatMessage[]) {
    const existing = read().find((n) => n.id === id);
    if (!existing || messages.length === 0) return;
    const thread = existing.threads.find((t) => t.id === threadId);
    if (thread && JSON.stringify(thread.messages) === JSON.stringify(messages)) return;
    const now = Date.now();
    update(id, (n) => {
      const saved = {
        id: threadId,
        title: titleFrom(messages),
        createdAt: thread?.createdAt ?? now,
        updatedAt: now,
        messages,
      };
      const rest = n.threads.filter((t) => t.id !== threadId);
      return { ...n, threads: [saved, ...rest], updatedAt: now };
    });
  },

  renameThread(id: string, threadId: string, title: string) {
    const next = cleanTitle(title);
    if (!next) return;
    update(id, (n) => ({
      ...n,
      threads: n.threads.map((t) => (t.id === threadId && t.title !== next ? { ...t, title: next } : t)),
    }));
  },

  removeThread(id: string, threadId: string) {
    update(id, (n) => ({ ...n, threads: n.threads.filter((t) => t.id !== threadId) }));
  },

  /** Add a source, or replace the one with the same file name. */
  addSource(id: string, source: Omit<NotebookSource, "addedAt">) {
    update(id, (n) => ({
      ...n,
      // A notebook still named by default takes its first file's name.
      title: n.sources.length === 0 && n.title === defaultTitle([]) ? defaultTitle([source.name]) : n.title,
      sources: [
        ...n.sources.filter((s) => s.name !== source.name),
        { ...source, addedAt: Date.now() },
      ],
    }));
  },

  /** Include or leave out sources when the notebook is searched. */
  setSourcesEnabled(id: string, names: string[], enabled: boolean) {
    update(id, (n) => ({
      ...n,
      sources: n.sources.map((s) => (names.includes(s.name) ? { ...s, enabled } : s)),
    }));
  },

  /** Move the source called `name` to position `to` (0-based). */
  moveSource(id: string, name: string, to: number) {
    update(id, (n) => {
      const from = n.sources.findIndex((s) => s.name === name);
      const target = Math.max(0, Math.min(to, n.sources.length - 1));
      if (from < 0 || from === target) return n;
      const sources = [...n.sources];
      const [moved] = sources.splice(from, 1);
      sources.splice(target, 0, moved);
      return { ...n, sources };
    });
  },

  removeSource(id: string, name: string) {
    update(id, (n) => ({ ...n, sources: n.sources.filter((s) => s.name !== name) }));
  },
};
