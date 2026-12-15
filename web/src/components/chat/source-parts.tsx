"use client";

import { CheckCircle2Icon, CircleAlertIcon, Loader2Icon } from "lucide-react";
import { cn } from "@/lib/utils";

export type UploadRow = { name: string; status: "pending" | "done" | "error"; detail?: string };

export function UploadStatusList({ rows }: { rows: UploadRow[] }) {
  if (rows.length === 0) return null;
  return (
    <ul className="flex max-h-48 flex-col gap-2 overflow-y-auto" aria-live="polite">
      {rows.map((row, i) => (
        <li key={`${row.name}-${i}`} className="flex items-start gap-2">
          {row.status === "pending" && <Loader2Icon className="mt-0.5 size-4 shrink-0 animate-spin" />}
          {row.status === "done" && <CheckCircle2Icon className="mt-0.5 size-4 shrink-0 text-emerald-600" />}
          {row.status === "error" && <CircleAlertIcon className="mt-0.5 size-4 shrink-0 text-destructive" />}
          <div className="min-w-0">
            <p className="truncate font-medium">{row.name}</p>
            {row.detail && (
              <p className={cn("text-xs", row.status === "error" ? "text-destructive" : "text-muted-foreground")}>
                {row.detail}
              </p>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}
