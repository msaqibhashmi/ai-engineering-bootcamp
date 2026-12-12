"use client";

import { PanelLeftIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Logo } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { TipButton } from "@/components/ui/tip-button";
import { useChat } from "@/hooks/use-chat";
import { useChatSettings } from "@/hooks/use-chat-settings";
import { useConversations } from "@/hooks/use-conversations";
import { BRAND } from "@/lib/brand";
import { conversationStore } from "@/lib/conversation-store";
import { Composer } from "./composer";
import { Message } from "./message";
import { EffortPicker, ModelPicker } from "./pickers";
import { SearchDialog } from "./search-dialog";
import { Sidebar } from "./sidebar";

const SUGGESTIONS = [
  "Explain retrieval-augmented generation in simple terms",
  "Write a Python function to deduplicate a list, preserving order",
  "Give me a 3-day itinerary for Lisbon",
  "What are the trade-offs between SQL and NoSQL?",
];

export function Chat() {
  const settings = useChatSettings();
  const conversations = useConversations();
  const { messages, streaming, send, regenerate, stop, load, getMessages } = useChat({
    model: settings.model,
    effort: settings.effort,
  });

  const [activeId, setActiveId] = useState(() => crypto.randomUUID());
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);

  const scrollRef = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);

  // Save the conversation when a reply starts and when it finishes (not on every token).
  useEffect(() => {
    conversationStore.upsert(activeId, getMessages());
  }, [activeId, streaming, messages.length, getMessages]);

  // Cmd/Ctrl+K opens search from anywhere.
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen(true);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  // Follow the stream, unless the user scrolled up to read.
  useEffect(() => {
    const el = scrollRef.current;
    if (el && stickToBottom.current) el.scrollTo({ top: el.scrollHeight });
  }, [messages]);

  function onScroll() {
    const el = scrollRef.current;
    if (el) stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  }

  function handleSend(text: string) {
    stickToBottom.current = true;
    send(text);
  }

  /** Save what's on screen (including a partial reply), then show another conversation. */
  function switchTo(id: string, next: typeof messages) {
    conversationStore.upsert(activeId, getMessages());
    stickToBottom.current = true;
    load(next);
    setActiveId(id);
    setMobileOpen(false);
  }

  function newChat() {
    // Already on an empty chat: nothing to switch to, just keep the cursor in the box.
    if (messages.length === 0 && !streaming) {
      setMobileOpen(false);
      return;
    }
    switchTo(crypto.randomUUID(), []);
  }

  function selectChat(id: string) {
    const target = conversations.find((c) => c.id === id);
    if (target) switchTo(id, target.messages);
  }

  function deleteChat(id: string) {
    conversationStore.remove(id);
    if (id === activeId) {
      load([]);
      setActiveId(crypto.randomUUID());
    }
  }

  function toggleSidebar() {
    if (window.matchMedia("(min-width: 768px)").matches) setCollapsed((c) => !c);
    else setMobileOpen((o) => !o);
  }

  const title = conversations.find((c) => c.id === activeId)?.title;

  return (
    <div className="flex h-dvh">
      <SearchDialog
        open={searchOpen}
        onOpenChange={setSearchOpen}
        conversations={conversations}
        onSelect={selectChat}
      />
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onNewChat={newChat}
        onSearch={() => setSearchOpen(true)}
        onSelect={selectChat}
        onRename={conversationStore.rename}
        onDelete={deleteChat}
        onClose={toggleSidebar}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 items-center gap-2 px-3 md:hidden">
          <TipButton label="Open sidebar" side="right" variant="ghost" size="icon" onClick={toggleSidebar}>
            <PanelLeftIcon />
          </TipButton>
          <span className="truncate text-sm font-medium">{title ?? BRAND.name}</span>
        </header>

        <div ref={scrollRef} onScroll={onScroll} className="flex-1 overflow-y-auto">
          <div
            key={activeId}
            className="mx-auto flex min-h-full w-full max-w-3xl animate-in flex-col gap-8 px-4 py-8 duration-300 ease-out fade-in-0 slide-in-from-bottom-2"
          >
            {messages.length === 0 ? (
              <div className="my-auto flex flex-col items-center gap-6 text-center">
                <Logo id="sw-hero" className="size-16" />
                <div className="flex flex-col gap-1">
                  <h1 className="text-3xl font-semibold tracking-tight">{BRAND.name}</h1>
                  <p className="text-muted-foreground">{BRAND.tagline}</p>
                </div>
                <div className="grid w-full gap-2 sm:grid-cols-2">
                  {SUGGESTIONS.map((s) => (
                    <Button
                      key={s}
                      variant="outline"
                      onClick={() => handleSend(s)}
                      className="h-auto justify-start px-4 py-3 text-left font-normal whitespace-normal"
                    >
                      {s}
                    </Button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m, i) => (
                <Message
                  key={m.id}
                  message={m}
                  isLast={i === messages.length - 1}
                  streaming={streaming}
                  onRegenerate={regenerate}
                />
              ))
            )}
          </div>
        </div>

        <div className="mx-auto w-full max-w-3xl px-4 pb-4">
          <Composer streaming={streaming} focusKey={activeId} onSend={handleSend} onStop={stop} />
          <div className="mt-1.5 flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
            <p className="text-xs text-muted-foreground">
              AI can make mistakes. Check important information.
            </p>
            <div className="flex items-center gap-0.5">
              <ModelPicker
                models={settings.models}
                model={settings.model}
                onChange={settings.setModel}
              />
              <EffortPicker
                supported={settings.supportedEfforts}
                effort={settings.effort}
                onChange={settings.setEffort}
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
