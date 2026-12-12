import type { ChatMessage } from "@/lib/chat";

export type Conversation = {
  id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  messages: ChatMessage[];
};

const STORAGE_KEY = "sagewing.conversations.v1";
const MAX_CONVERSATIONS = 200;

export function titleFrom(messages: ChatMessage[]): string {
  const first = messages.find((m) => m.role === "user")?.content ?? "New chat";
  const flat = first.replace(/\s+/g, " ").trim();
  return flat.length > 60 ? `${flat.slice(0, 57)}…` : flat;
}

export function loadFromStorage(): Conversation[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveToStorage(list: Conversation[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(list.slice(0, MAX_CONVERSATIONS)));
  } catch {
    // Storage full or unavailable: chats stay in memory for this session.
  }
}

export const STORAGE_EVENT_KEY = STORAGE_KEY;

/** Case-insensitive match against the title and every message. */
export function matchesQuery(conversation: Conversation, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return (
    conversation.title.toLowerCase().includes(q) ||
    conversation.messages.some((m) => m.content.toLowerCase().includes(q))
  );
}

export type ConversationGroup = { label: string; items: Conversation[] };

/** Group (already newest-first) conversations like Today / Yesterday / Previous 7 days. */
export function groupByRecency(list: Conversation[], now = new Date()): ConversationGroup[] {
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const day = 24 * 60 * 60 * 1000;
  const buckets: ConversationGroup[] = [
    { label: "Today", items: [] },
    { label: "Yesterday", items: [] },
    { label: "Previous 7 days", items: [] },
    { label: "Older", items: [] },
  ];
  for (const c of list) {
    const age = startOfToday - c.updatedAt;
    if (age <= 0) buckets[0].items.push(c);
    else if (age <= day) buckets[1].items.push(c);
    else if (age <= 7 * day) buckets[2].items.push(c);
    else buckets[3].items.push(c);
  }
  return buckets.filter((b) => b.items.length > 0);
}

/** A short excerpt around the first message that contains the query, if the title doesn't. */
export function snippetFor(conversation: Conversation, query: string, radius = 48): string | null {
  const q = query.trim().toLowerCase();
  if (!q || conversation.title.toLowerCase().includes(q)) return null;
  for (const message of conversation.messages) {
    const flat = message.content.replace(/[*_`#>]/g, "").replace(/\s+/g, " ");
    const at = flat.toLowerCase().indexOf(q);
    if (at === -1) continue;
    const start = Math.max(0, at - radius);
    const end = Math.min(flat.length, at + q.length + radius);
    return `${start > 0 ? "…" : ""}${flat.slice(start, end)}${end < flat.length ? "…" : ""}`;
  }
  return null;
}
