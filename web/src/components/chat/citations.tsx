"use client";

import { FileTextIcon } from "lucide-react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Source } from "@/lib/chat";

export const CITE_PREFIX = "#cite-";

/**
 * Turn [n] markers into markdown links the renderer shows as chips. Markers inside code (fenced
 * or inline) are left alone, and so are numbers with no matching source.
 */
export function linkCitations(text: string, sourceCount: number): string {
  return text
    .split(/(```[\s\S]*?```|`[^`\n]*`)/g)
    .map((part, i) =>
      i % 2 === 1
        ? part
        : part.replace(/\[(\d{1,2})\](?!\()/g, (whole, n: string) =>
            Number(n) >= 1 && Number(n) <= sourceCount ? `[${n}](${CITE_PREFIX}${n})` : whole,
          ),
    )
    .join("");
}

function snippet(text: string, max = 240): string {
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length > max ? `${flat.slice(0, max)}…` : flat;
}

/** The inline [n] marker: hover or focus shows where the passage came from. */
export function CitationChip({ source }: { source: Source }) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <button
            type="button"
            aria-label={`Source ${source.n}: ${source.source}`}
            className="mx-0.5 inline-flex h-5 min-w-5 cursor-pointer items-center justify-center rounded-full bg-muted px-1.5 align-baseline text-[11px] font-medium text-muted-foreground transition-colors duration-200 ease-out hover:bg-foreground/10 hover:text-foreground"
          />
        }
      >
        {source.n}
      </TooltipTrigger>
      <TooltipContent side="top" className="max-w-xs text-left">
        <p className="font-medium">{source.source}</p>
        <p className="mt-1 opacity-80">{snippet(source.text)}</p>
      </TooltipContent>
    </Tooltip>
  );
}

/** Collapsible list of the passages an answer was grounded in. */
export function SourceList({ sources }: { sources: Source[] }) {
  if (sources.length === 0) return null;
  return (
    <details className="group rounded-lg border bg-muted/30 text-sm">
      <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2 text-muted-foreground transition-colors duration-200 hover:text-foreground">
        <FileTextIcon className="size-4" />
        <span>
          {sources.length} source{sources.length === 1 ? "" : "s"}
        </span>
        <span className="ml-auto text-xs group-open:hidden">Show</span>
        <span className="ml-auto hidden text-xs group-open:inline">Hide</span>
      </summary>
      <ol className="flex flex-col gap-3 border-t px-3 py-3">
        {sources.map((s) => (
          <li key={s.n} className="flex gap-2">
            <span className="mt-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-muted px-1.5 text-[11px] font-medium text-muted-foreground">
              {s.n}
            </span>
            <div className="min-w-0">
              <p className="text-xs text-muted-foreground">
                <span className="font-medium text-foreground">{s.source}</span> · chunk {s.chunk_index + 1} ·
                score {s.score.toFixed(2)}
              </p>
              <p className="mt-1 whitespace-pre-wrap break-words">{s.text}</p>
            </div>
          </li>
        ))}
      </ol>
    </details>
  );
}
