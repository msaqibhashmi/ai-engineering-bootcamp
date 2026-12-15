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

/** The inline citation: shows the source file; hover or focus shows the passage it came from. */
export function CitationChip({ source }: { source: Source }) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <button
            type="button"
            aria-label={`Source: ${source.source}`}
            className="mx-0.5 inline-flex h-5 max-w-40 cursor-pointer items-center gap-1 rounded-full bg-muted px-2 align-baseline text-[11px] font-medium text-muted-foreground transition-colors duration-200 ease-out hover:bg-foreground/10 hover:text-foreground"
          />
        }
      >
        <FileTextIcon className="size-3 shrink-0" />
        <span className="truncate">{source.source}</span>
      </TooltipTrigger>
      <TooltipContent side="top" className="max-w-xs text-left">
        <p className="font-medium">{source.source}</p>
        <p className="mt-1 opacity-80">{snippet(source.text)}</p>
      </TooltipContent>
    </Tooltip>
  );
}
