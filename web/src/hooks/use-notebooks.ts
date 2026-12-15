"use client";

import { useSyncExternalStore } from "react";
import { notebookStore } from "@/lib/notebook-store";

export function useNotebooks() {
  return useSyncExternalStore(
    notebookStore.subscribe,
    notebookStore.getSnapshot,
    notebookStore.getServerSnapshot,
  );
}
