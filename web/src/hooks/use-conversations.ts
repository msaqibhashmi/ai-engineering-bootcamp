"use client";

import { useSyncExternalStore } from "react";
import { conversationStore } from "@/lib/conversation-store";

export function useConversations() {
  return useSyncExternalStore(
    conversationStore.subscribe,
    conversationStore.getSnapshot,
    conversationStore.getServerSnapshot,
  );
}
