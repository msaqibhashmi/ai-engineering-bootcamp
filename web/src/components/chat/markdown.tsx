"use client";

import "highlight.js/styles/github-dark.css";
import { CheckIcon, CopyIcon } from "lucide-react";
import { type ReactNode, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";
import { Button } from "@/components/ui/button";
import type { Source } from "@/lib/chat";
import { CITE_PREFIX, CitationChip } from "./citations";

function CodeBlock({ children }: { children: ReactNode }) {
  const preRef = useRef<HTMLPreElement>(null);
  const [copied, setCopied] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(preRef.current?.innerText ?? "");
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className="group relative not-prose my-4">
      <Button
        variant="secondary"
        size="icon-xs"
        onClick={copy}
        aria-label="Copy code"
        className="absolute top-2 right-2 opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100"
      >
        {copied ? <CheckIcon /> : <CopyIcon />}
      </Button>
      <pre
        ref={preRef}
        className="overflow-x-auto rounded-lg bg-[#0d1117] p-4 text-[13px] leading-relaxed text-[#e6edf3]"
      >
        {children}
      </pre>
    </div>
  );
}

export function Markdown({ children, sources }: { children: string; sources?: Source[] }) {
  return (
    <div className="prose prose-neutral dark:prose-invert max-w-none prose-p:leading-7 prose-pre:p-0 prose-code:before:content-none prose-code:after:content-none [&_:not(pre)>code]:rounded [&_:not(pre)>code]:bg-muted [&_:not(pre)>code]:px-1.5 [&_:not(pre)>code]:py-0.5 [&_:not(pre)>code]:font-normal">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeHighlight]}
        components={{
          pre: ({ children }) => <CodeBlock>{children}</CodeBlock>,
          a: ({ children, href, ...props }) => {
            const cited = href?.startsWith(CITE_PREFIX)
              ? sources?.find((s) => s.n === Number(href.slice(CITE_PREFIX.length)))
              : undefined;
            if (cited) return <CitationChip source={cited} />;
            return (
              <a {...props} href={href} target="_blank" rel="noopener noreferrer">
                {children}
              </a>
            );
          },
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
