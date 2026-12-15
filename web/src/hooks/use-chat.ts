"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { type ChatMessage, type EffortChoice, errorMessage, readSSE } from "@/lib/chat";

export function useChat({
  model,
  effort,
  notebookId,
  sources,
}: {
  model: string | undefined;
  effort: EffortChoice;
  /** Set while a notebook is open: answers then come from that notebook's sources only. */
  notebookId?: string;
  /** With a notebook: the file names to search. Left out, every source is searched. */
  sources?: string[];
}) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streaming, setStreaming] = useState(false);
  // Mirror of `messages` so callbacks always see the latest list without stale closures.
  const messagesRef = useRef<ChatMessage[]>([]);
  const abortRef = useRef<AbortController | null>(null);

  const commit = useCallback((next: ChatMessage[] | ((prev: ChatMessage[]) => ChatMessage[])) => {
    const value = typeof next === "function" ? next(messagesRef.current) : next;
    messagesRef.current = value;
    setMessages(value);
  }, []);

  /** Stream an assistant reply for `history`, which must end with a user message. */
  const run = useCallback(
    async (history: ChatMessage[]) => {
      const assistantId = crypto.randomUUID();
      commit([...history, { id: assistantId, role: "assistant", content: "" }]);

      const controller = new AbortController();
      abortRef.current = controller;
      setStreaming(true);

      const patch = (fn: (m: ChatMessage) => ChatMessage) =>
        commit((prev) => prev.map((m) => (m.id === assistantId ? fn(m) : m)));

      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "content-type": "application/json" },
          signal: controller.signal,
          body: JSON.stringify({
            model,
            effort: effort === "auto" ? undefined : effort,
            // Regular chats never use documents; notebook chats always do, scoped to the notebook.
            use_rag: notebookId !== undefined,
            notebook_id: notebookId,
            sources,
            messages: history
              .filter((m) => m.content.trim() && !m.error)
              .map(({ role, content }) => ({ role, content })),
          }),
        });
        if (!res.ok || !res.body) throw new Error(await errorMessage(res));

        for await (const ev of readSSE(res.body)) {
          if (ev.event === "sources") patch((m) => ({ ...m, sources: ev.data.sources }));
          else if (ev.event === "token") patch((m) => ({ ...m, content: m.content + ev.data.text }));
          else if (ev.event === "usage") patch((m) => ({ ...m, usage: ev.data }));
          else if (ev.event === "error") throw new Error(ev.data.message);
        }
      } catch (err) {
        if (controller.signal.aborted) {
          // User pressed Stop: keep what streamed so far, drop an empty bubble.
          commit((prev) => prev.filter((m) => !(m.id === assistantId && !m.content)));
          return;
        }
        patch((m) => ({
          ...m,
          error: err instanceof Error ? err.message : "Something went wrong",
        }));
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
          setStreaming(false);
        }
      }
    },
    [commit, model, effort, notebookId, sources],
  );

  const send = useCallback(
    (text: string) => {
      const content = text.trim();
      if (!content || abortRef.current) return;
      void run([...messagesRef.current, { id: crypto.randomUUID(), role: "user", content }]);
    },
    [run],
  );

  const regenerate = useCallback(() => {
    if (abortRef.current) return;
    const current = messagesRef.current;
    const lastUser = current.findLastIndex((m) => m.role === "user");
    if (lastUser === -1) return;
    void run(current.slice(0, lastUser + 1));
  }, [run]);

  const stop = useCallback(() => abortRef.current?.abort(), []);

  /** Replace the visible conversation (e.g. when switching chats), stopping any stream. */
  const load = useCallback(
    (next: ChatMessage[]) => {
      abortRef.current?.abort();
      commit(next);
    },
    [commit],
  );

  const getMessages = useCallback(() => messagesRef.current, []);

  // Cancel any in-flight stream when the page unmounts.
  useEffect(() => () => abortRef.current?.abort(), []);

  return { messages, streaming, send, regenerate, stop, load, getMessages };
}
