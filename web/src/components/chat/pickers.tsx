"use client";

import { BrainIcon } from "lucide-react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { EffortChoice, ModelInfo } from "@/lib/chat";
import { cn } from "@/lib/utils";

const TRIGGER =
  "w-auto gap-1.5 border-0 bg-transparent px-2 text-xs text-muted-foreground shadow-none hover:bg-muted hover:text-foreground dark:bg-transparent dark:hover:bg-muted";

const EFFORT_LABELS: Record<EffortChoice, string> = {
  auto: "Auto",
  minimal: "Minimal",
  low: "Low",
  medium: "Medium",
  high: "High",
};

export function ModelPicker({
  models,
  model,
  onChange,
}: {
  models: ModelInfo[];
  model: string | undefined;
  onChange: (id: string) => void;
}) {
  if (!model || models.length === 0) return null;

  return (
    <Select value={model} onValueChange={(v) => v && onChange(v)}>
      <SelectTrigger size="sm" aria-label="Model" className={TRIGGER}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent side="top" align="end">
        {models.map((m) => (
          <SelectItem key={m.id} value={m.id}>
            {m.id}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export function EffortPicker({
  supported,
  effort,
  onChange,
}: {
  supported: string[];
  effort: EffortChoice;
  onChange: (value: EffortChoice) => void;
}) {
  if (supported.length === 0) return null;

  const options = ["auto", ...supported] as EffortChoice[];
  const items = options.map((value) => ({ value, label: EFFORT_LABELS[value] }));

  return (
    <Select items={items} value={effort} onValueChange={(v) => v && onChange(v as EffortChoice)}>
      <SelectTrigger size="sm" aria-label="Effort" className={cn(TRIGGER)}>
        <BrainIcon className="size-3.5" />
        <SelectValue />
      </SelectTrigger>
      <SelectContent side="top" align="end">
        {items.map((item) => (
          <SelectItem key={item.value} value={item.value}>
            {item.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
