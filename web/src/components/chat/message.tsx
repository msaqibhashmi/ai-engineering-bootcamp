"use client";

import { AlertCircleIcon, CheckIcon, CopyIcon, RefreshCwIcon } from "lucide-react";
import { useState } from "react";
import { TipButton } from "@/components/ui/tip-button";
import type { ChatMessage } from "@/lib/chat";
import { SourceList, linkCitations } from "./citations";
import { Markdown } from "./markdown";

function Dots() {
  return (
    <div className="flex h-7 items-center gap-1" aria-label="Thinking">
      {[0, 150, 300].map((delay) => (
        <span
          key={delay}
          className="size-1.5 animate-pulse rounded-full bg-muted-foreground"
          style={{ animationDelay: `${delay}ms` }}
        />
      ))}
    </div>
  );
}

export function Message({
  message,
  isLast,
  streaming,
  onRegenerate,
}: {
  message: ChatMessage;
  isLast: boolean;
  streaming: boolean;
  onRegenerate: () => void;
}) {
  const [copied, setCopied] = useState(false);

  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl bg-muted px-4 py-2.5 whitespace-pre-wrap break-words">
          {message.content}
        </div>
      </div>
    );
  }

  const waiting = streaming && isLast && !message.content;
  const busy = streaming && isLast;
  const { usage, sources } = message;

  async function copy() {
    await navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className="flex flex-col gap-2">
      {waiting ? (
        <Dots />
      ) : (
        message.content && (
          <Markdown sources={sources}>
            {sources ? linkCitations(message.content, sources.length) : message.content}
          </Markdown>
        )
      )}

      {sources && sources.length > 0 && !busy && <SourceList sources={sources} />}

      {message.error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
        >
          <AlertCircleIcon className="mt-0.5 size-4 shrink-0" />
          <span>{message.error}</span>
        </div>
      )}

      {!busy && (
        <div className="flex items-center gap-1 text-xs text-muted-foreground">
          {message.content && (
            <TipButton
              label={copied ? "Copied" : "Copy"}
              side="top"
              variant="ghost"
              size="icon-sm"
              onClick={copy}
            >
              {copied ? <CheckIcon /> : <CopyIcon />}
            </TipButton>
          )}
          {isLast && (
            <TipButton
              label="Regenerate"
              side="top"
              variant="ghost"
              size="icon-sm"
              onClick={onRegenerate}
            >
              <RefreshCwIcon />
            </TipButton>
          )}
          {usage && (
            <span className="ml-1 tabular-nums">
              {usage.model} · {usage.tokens_used.toLocaleString()} tokens ·{" "}
              {(usage.latency_ms / 1000).toFixed(1)}s · ${usage.cost_usd.toFixed(6)}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
