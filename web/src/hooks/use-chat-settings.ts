"use client";

import { useEffect, useMemo, useState } from "react";
import type { EffortChoice, ModelInfo } from "@/lib/chat";

const MODEL_KEY = "chat.model";
const EFFORT_KEY = "chat.effort";

/** Models from the API plus the user's remembered model and effort choices. */
export function useChatSettings() {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [model, setModelState] = useState<string | undefined>();
  const [effort, setEffortState] = useState<EffortChoice>("auto");

  useEffect(() => {
    let cancelled = false;
    fetch("/api/models")
      .then((res) => (res.ok ? res.json() : Promise.reject(res.status)))
      .then((data: { default: string; models: ModelInfo[] }) => {
        if (cancelled) return;
        setModels(data.models);
        const saved = localStorage.getItem(MODEL_KEY);
        setModelState(data.models.some((m) => m.id === saved) ? saved! : data.default);
        setEffortState((localStorage.getItem(EFFORT_KEY) as EffortChoice | null) ?? "auto");
      })
      .catch(() => {
        // The chat still works with the server defaults if the list can't load.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Efforts the selected model accepts; the saved choice falls back to auto if unsupported.
  const supportedEfforts = useMemo(
    () => models.find((m) => m.id === model)?.efforts ?? [],
    [models, model],
  );
  const effectiveEffort: EffortChoice =
    effort !== "auto" && supportedEfforts.includes(effort) ? effort : "auto";

  return {
    models,
    model,
    setModel(id: string) {
      setModelState(id);
      localStorage.setItem(MODEL_KEY, id);
    },
    supportedEfforts,
    effort: effectiveEffort,
    setEffort(value: EffortChoice) {
      setEffortState(value);
      localStorage.setItem(EFFORT_KEY, value);
    },
  };
}
