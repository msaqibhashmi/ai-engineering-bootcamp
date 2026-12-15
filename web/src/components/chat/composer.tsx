"use client";

import { ArrowUpIcon, SquareIcon } from "lucide-react";
import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { BRAND } from "@/lib/brand";

export function Composer({
  streaming,
  focusKey,
  disabled = false,
  placeholder,
  leading,
  onSend,
  onStop,
}: {
  streaming: boolean;
  /** Blocks typing and sending, e.g. a notebook with no sources yet. */
  disabled?: boolean;
  placeholder?: string;
  /** Controls shown at the start of the box, e.g. the notebook's "+" menu. */
  leading?: ReactNode;
  /** Changes when a different chat is shown, so the cursor returns to the box. */
  focusKey: string;
  onSend: (text: string) => void;
  onStop: () => void;
}) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    ref.current?.focus();
  }, [focusKey, disabled]);

  function submit() {
    if (!value.trim() || streaming || disabled) return;
    onSend(value);
    setValue("");
    // Reset the auto-grown height after clearing.
    if (ref.current) ref.current.style.height = "auto";
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  }

  return (
    <div className="flex items-end gap-2 rounded-3xl border bg-background p-2 shadow-sm transition-shadow focus-within:ring-3 focus-within:ring-ring/30 dark:bg-input/30">
      {leading}
      <Textarea
        ref={ref}
        value={value}
        rows={1}
        autoFocus
        maxLength={8000}
        disabled={disabled}
        placeholder={placeholder ?? `Ask ${BRAND.name}…`}
        aria-label="Message"
        onChange={(e) => {
          setValue(e.target.value);
          e.target.style.height = "auto";
          e.target.style.height = `${Math.min(e.target.scrollHeight, 200)}px`;
        }}
        onKeyDown={onKeyDown}
        className="max-h-[200px] min-h-10 flex-1 resize-none rounded-none border-0 bg-transparent px-2 py-2 text-base shadow-none focus-visible:ring-0 md:text-sm dark:bg-transparent"
      />
      {streaming ? (
        <Button
          size="icon"
          variant="secondary"
          onClick={onStop}
          aria-label="Stop generating"
          className="rounded-full"
        >
          <SquareIcon className="fill-current" />
        </Button>
      ) : (
        <Button
          size="icon"
          onClick={submit}
          disabled={!value.trim() || disabled}
          aria-label="Send message"
          className="rounded-full"
        >
          <ArrowUpIcon />
        </Button>
      )}
    </div>
  );
}
