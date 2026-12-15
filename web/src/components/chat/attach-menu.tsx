"use client";

import { PlusIcon, UploadIcon } from "lucide-react";
import { type ChangeEvent, useRef } from "react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

/** The "+" inside the chat box: a menu for adding sources to the open notebook. */
export function AttachMenu({
  disabled,
  onFiles,
}: {
  disabled?: boolean;
  onFiles: (files: File[]) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);

  function onPick(e: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    e.target.value = ""; // allow picking the same file again
    onFiles(files);
  }

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".txt,.md,text/plain,text/markdown"
        className="hidden"
        onChange={onPick}
      />
      <DropdownMenu>
        <DropdownMenuTrigger
          aria-label="Add sources"
          disabled={disabled}
          className="flex size-8 shrink-0 cursor-pointer items-center justify-center rounded-full text-muted-foreground transition-colors duration-200 ease-out outline-none hover:bg-foreground/10 hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-50"
        >
          <PlusIcon className="size-5" />
        </DropdownMenuTrigger>
        <DropdownMenuContent side="top" align="start" finalFocus={false}>
          <DropdownMenuItem onClick={() => inputRef.current?.click()}>
            <UploadIcon /> Upload file
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </>
  );
}
