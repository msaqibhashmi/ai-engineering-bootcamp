"use client";

import { NotebookIcon, PanelLeftIcon, PanelRightIcon, PlusIcon } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Logo } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { TipButton } from "@/components/ui/tip-button";
import { useChat } from "@/hooks/use-chat";
import { useChatSettings } from "@/hooks/use-chat-settings";
import { useConversations } from "@/hooks/use-conversations";
import { useNotebooks } from "@/hooks/use-notebooks";
import { useSourceUpload } from "@/hooks/use-source-upload";
import { BRAND } from "@/lib/brand";
import { conversationStore } from "@/lib/conversation-store";
import { deleteRemote } from "@/lib/ingest";
import { notebookStore } from "@/lib/notebook-store";
import { isEnabled } from "@/lib/notebooks";
import { Composer } from "./composer";
import { EditableTitle } from "./editable-title";
import { Message } from "./message";
import { EffortPicker, ModelPicker } from "./pickers";
import { SearchDialog } from "./search-dialog";
import { Sidebar } from "./sidebar";
import { RecentThreads } from "./recent-threads";
import { SourcesPanel } from "./sources-panel";

const SUGGESTIONS = [
  "Explain retrieval-augmented generation in simple terms",
  "Write a Python function to deduplicate a list, preserving order",
  "Give me a 3-day itinerary for Lisbon",
  "What are the trade-offs between SQL and NoSQL?",
];

export function Chat() {
  const settings = useChatSettings();
  const conversations = useConversations();
  const notebooks = useNotebooks();
  // The open notebook, if any. Chats inside it always use RAG on its sources; regular chats never do.
  const [activeNotebookId, setActiveNotebookId] = useState<string | null>(null);
  // Only the ticked sources of the open notebook are searched.
  const activeSources = useMemo(
    () => notebooks.find((n) => n.id === activeNotebookId)?.sources.filter(isEnabled).map((s) => s.name),
    [notebooks, activeNotebookId],
  );
  const { messages, streaming, send, regenerate, stop, load, getMessages } = useChat({
    model: settings.model,
    effort: settings.effort,
    notebookId: activeNotebookId ?? undefined,
    sources: activeSources,
  });

  const uploads = useSourceUpload(activeNotebookId);
  // The open chat thread inside the open notebook; null shows the notebook home (recent chats).
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [activeId, setActiveId] = useState(() => crypto.randomUUID());
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [panelOpen, setPanelOpen] = useState(true);
  const [mobilePanelOpen, setMobilePanelOpen] = useState(false);

  const scrollRef = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);

  // Save the conversation when a reply starts and when it finishes (not on every token).
  useEffect(() => {
    if (activeNotebookId) {
      if (activeThreadId) notebookStore.setThread(activeNotebookId, activeThreadId, getMessages());
    } else conversationStore.upsert(activeId, getMessages());
  }, [activeId, activeNotebookId, activeThreadId, streaming, messages.length, getMessages]);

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
    // Typing on the notebook home starts a new thread.
    if (activeNotebookId && !activeThreadId) setActiveThreadId(crypto.randomUUID());
    send(text);
  }

  /** Save what's on screen, whether a chat or a notebook (including a partial reply). */
  function saveCurrent() {
    if (activeNotebookId) {
      if (activeThreadId) notebookStore.setThread(activeNotebookId, activeThreadId, getMessages());
    } else conversationStore.upsert(activeId, getMessages());
  }

  /** Show another regular conversation. */
  function switchTo(id: string, next: typeof messages) {
    saveCurrent();
    uploads.clear();
    stickToBottom.current = true;
    load(next);
    setActiveNotebookId(null);
    setActiveThreadId(null);
    setActiveId(id);
    setMobileOpen(false);
  }

  function openNotebook(id: string) {
    // Read the store, not the rendered list: a notebook created a moment ago may not be in it yet.
    const target = notebookStore.getSnapshot().find((n) => n.id === id);
    if (!target) return;
    saveCurrent();
    uploads.clear();
    stickToBottom.current = true;
    // Always land on the notebook home: recent chats, from which one can be reopened.
    load([]);
    setActiveNotebookId(id);
    setActiveThreadId(null);
    setMobileOpen(false);
  }

  /** Like a new chat: an empty notebook opens at once, ready for sources. */
  function newNotebook() {
    setPanelOpen(true);
    setMobilePanelOpen(true);
    // Already on an empty notebook: reuse it instead of piling up blank ones.
    if (notebook && notebook.sources.length === 0 && notebook.threads.length === 0) {
      setMobileOpen(false);
      return;
    }
    openNotebook(notebookStore.create("").id);
  }

  function openThread(threadId: string) {
    const thread = notebook?.threads.find((t) => t.id === threadId);
    if (!thread) return;
    stickToBottom.current = true;
    load(thread.messages);
    setActiveThreadId(threadId);
  }

  function deleteNotebook(id: string) {
    notebookStore.remove(id);
    // Best effort: also drop its chunks from the vector store.
    void deleteRemote(`/api/notebooks/${encodeURIComponent(id)}`);
    if (id === activeNotebookId) {
      load([]);
      setActiveNotebookId(null);
      setActiveThreadId(null);
      setActiveId(crypto.randomUUID());
    }
  }

  function newChat() {
    // Already on an empty chat: nothing to switch to, just keep the cursor in the box.
    if (activeNotebookId === null && messages.length === 0 && !streaming) {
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

  const notebook = notebooks.find((n) => n.id === activeNotebookId);
  const title = notebook?.title ?? conversations.find((c) => c.id === activeId)?.title;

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
        notebooks={notebooks}
        activeNotebookId={activeNotebookId}
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onNewChat={newChat}
        onNewNotebook={newNotebook}
        onSearch={() => setSearchOpen(true)}
        onSelect={selectChat}
        onRename={conversationStore.rename}
        onDelete={deleteChat}
        onSelectNotebook={openNotebook}
        onRenameNotebook={notebookStore.rename}
        onDeleteNotebook={deleteNotebook}
        onClose={toggleSidebar}
      />

      <div className="relative flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 items-center gap-2 px-3 md:hidden">
          <TipButton label="Open sidebar" side="right" variant="ghost" size="icon" onClick={toggleSidebar}>
            <PanelLeftIcon />
          </TipButton>
          <span className="min-w-0 flex-1 truncate text-sm font-medium">{title ?? BRAND.name}</span>
          {notebook && (
            <TipButton label="Show sources" side="left" variant="ghost" size="icon" onClick={() => setMobilePanelOpen(true)}>
              <PanelRightIcon />
            </TipButton>
          )}
        </header>
        {notebook && !panelOpen && (
          <div className="absolute top-3 right-3 z-20 hidden lg:block">
            <TipButton label="Show sources" side="left" variant="ghost" size="icon" onClick={() => setPanelOpen(true)}>
              <PanelRightIcon />
            </TipButton>
          </div>
        )}

        <div ref={scrollRef} onScroll={onScroll} className="flex-1 overflow-y-auto">
          <div
            key={activeId}
            className="mx-auto flex min-h-full w-full max-w-3xl animate-in flex-col gap-8 px-4 py-8 duration-300 ease-out fade-in-0 slide-in-from-bottom-2"
          >
            {messages.length === 0 && notebook ? (
              <div className="my-auto flex flex-col items-center gap-4 text-center">
                <NotebookIcon className="size-12 text-muted-foreground" />
                <div className="flex flex-col gap-1">
                  <EditableTitle title={notebook.title} onRename={(title) => notebookStore.rename(notebook.id, title)} />
                  <p className="text-muted-foreground">
                    {notebook.sources.length === 0
                      ? "Add sources, then ask questions about them."
                      : `Ask a question about your ${notebook.sources.length} source${notebook.sources.length === 1 ? "" : "s"}, or reopen a recent chat.`}
                  </p>
                </div>
                {notebook.threads.length > 0 && (
                  <RecentThreads
                    threads={notebook.threads}
                    onOpen={openThread}
                    onRename={(threadId, title) => notebookStore.renameThread(notebook.id, threadId, title)}
                    onDelete={(threadId) => notebookStore.removeThread(notebook.id, threadId)}
                  />
                )}
                {notebook.sources.length === 0 && (
                  <Button
                    onClick={() => {
                      setPanelOpen(true);
                      setMobilePanelOpen(true);
                    }}
                    className="cursor-pointer"
                  >
                    <PlusIcon /> Add sources
                  </Button>
                )}
              </div>
            ) : messages.length === 0 ? (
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

        {!(notebook && notebook.sources.length === 0) && (
        <div className="mx-auto w-full max-w-3xl px-4 pb-4">
          <Composer
            streaming={streaming}
            focusKey={activeNotebookId ?? activeId}
            disabled={notebook !== undefined && activeSources?.length === 0}
            placeholder={
              notebook
                ? activeSources?.length === 0
                  ? "Select at least one source to ask"
                  : `Ask “${notebook.title}”…`
                : undefined
            }
            onSend={handleSend}
            onStop={stop}
          />
          <div className="mt-1.5 flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
            <p className="text-xs text-muted-foreground">
              {notebook
                ? "Answers come only from this notebook's sources. Check important information."
                : "AI can make mistakes. Check important information."}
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
        )}
      </div>
      {notebook && (
        <SourcesPanel
          notebook={notebook}
          uploads={uploads}
          open={panelOpen}
          mobileOpen={mobilePanelOpen}
          onClose={() => {
            setPanelOpen(false);
            setMobilePanelOpen(false);
          }}
        />
      )}
    </div>
  );
}
