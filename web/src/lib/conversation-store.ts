// Browser-local conversation storage, shaped as an external store for useSyncExternalStore.
// Phase 2 will replace the localStorage calls with API calls; callers won't change.

import type { ChatMessage } from "@/lib/chat";
import {
  type Conversation,
  STORAGE_EVENT_KEY,
  loadFromStorage,
  saveToStorage,
  titleFrom,
} from "@/lib/conversations";

const EMPTY: Conversation[] = [];
const listeners = new Set<() => void>();
let cache: Conversation[] | null = null;

function read(): Conversation[] {
  if (cache === null) cache = loadFromStorage();
  return cache;
}

function commit(next: Conversation[]) {
  cache = next;
  saveToStorage(next);
  listeners.forEach((listener) => listener());
}

export const conversationStore = {
  subscribe(listener: () => void) {
    listeners.add(listener);
    // Keep several open tabs in sync.
    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_EVENT_KEY) {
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

  /** Create or update a conversation; a no-op when nothing changed. */
  upsert(id: string, messages: ChatMessage[]) {
    if (messages.length === 0) return;
    const list = read();
    const existing = list.find((c) => c.id === id);
    if (existing && JSON.stringify(existing.messages) === JSON.stringify(messages)) return;

    const now = Date.now();
    const updated: Conversation = existing
      ? { ...existing, messages, updatedAt: now }
      : { id, title: titleFrom(messages), createdAt: now, updatedAt: now, messages };
    commit([updated, ...list.filter((c) => c.id !== id)]);
  },

  /** Rename without touching order or timestamps. Blank titles are ignored. */
  rename(id: string, title: string) {
    const next = title.replace(/\s+/g, " ").trim().slice(0, 100);
    if (!next) return;
    const list = read();
    if (!list.some((c) => c.id === id && c.title !== next)) return;
    commit(list.map((c) => (c.id === id ? { ...c, title: next } : c)));
  },

  remove(id: string) {
    commit(read().filter((c) => c.id !== id));
  },
};
