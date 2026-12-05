"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowUp, BarChart3, Folder, Plus, Search, Sigma, Square, Table2 } from "lucide-react";
import { checkHealth, streamChat } from "@/lib/api";
import { getChat, newId, saveChat } from "@/lib/chatStore";
import {
  askAboutFilePrompt,
  baseName,
  describeError,
  listDataFiles,
  type DataFileList,
  type UploadResult,
} from "@/lib/dataApi";
import { useFileUpload } from "@/lib/useFileUpload";
import { listProviders, updateProvider, type ProviderConfig } from "@/lib/settingsApi";
import type { ChatTurn } from "@/lib/types";
import MessageBubble from "./MessageBubble";
import ModelPicker from "./chat/ModelPicker";
import UploadStatus from "./data/UploadStatus";
import { NEW_ANALYSIS_EVENT } from "./sidebar/Sidebar";

// Unique across reloads: restored chats keep their turn ids.
const nextId = newId;

/** History sent to the runtime: drops failed/stopped answers together with the question they belonged to. */
function historyOf(turns: ChatTurn[]): ChatTurn[] {
  const out: ChatTurn[] = [];
  for (const t of turns) {
    if (t.role === "assistant" && (t.error || t.stopped)) {
      if (out[out.length - 1]?.role === "user") out.pop();
      continue;
    }
    out.push(t);
  }
  return out;
}

const SUGGESTIONS = [
  { icon: Table2, text: "Profile my dataset: columns, types, missing values" },
  { icon: Search, text: "Find outliers and anomalies in the data" },
  { icon: BarChart3, text: "Plot the main trend over time" },
  { icon: Sigma, text: "Which factors drive the result the most?" },
];

export default function Chat() {
  const searchParams = useSearchParams();
  const chatParam = searchParams.get("chat");
  const prefill = searchParams.get("ask");
  // Id of the stored conversation being continued (null = not saved yet).
  const chatIdRef = useRef<string | null>(chatParam);
  const [turns, setTurns] = useState<ChatTurn[]>(() => getChat(chatParam)?.turns ?? []);
  const savedTurnsRef = useRef(turns);
  const [input, setInput] = useState(prefill ?? "");
  const [folder, setFolder] = useState<DataFileList | null>(null);
  const [busy, setBusy] = useState(false);
  const [providers, setProviders] = useState<ProviderConfig[]>([]);
  const [runtimeUp, setRuntimeUp] = useState<boolean | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const busyRef = useRef(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  // A file uploaded from the composer: refresh the folder chip and, if the
  // box is empty, start the question for the user.
  const handleSaved = useCallback((r: UploadResult) => {
    setFolder({ path: r.path, files: r.files });
    const entity = r.files.find((f) => f.name === r.saved)?.entity ?? r.saved;
    setInput((cur) => (cur.trim() ? cur : askAboutFilePrompt(entity)));
    inputRef.current?.focus();
  }, []);
  const upload = useFileUpload(handleSaved);

  useEffect(() => {
    let cancelled = false;

    const poll = async () => {
      const up = await checkHealth();
      if (!cancelled) setRuntimeUp(up);
    };

    poll();
    const id = setInterval(poll, 3000);

    listProviders()
      .then((list) => {
        if (!cancelled) setProviders(list);
      })
      .catch(() => {});

    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  // Leaving the page mid-answer stops the run on the runtime too.
  useEffect(() => {
    return () => {
      // Reads the controller of the run in flight at unmount time, on purpose.
      abortRef.current?.abort();
    };
  }, []);

  // Data folder chip: fetched whenever the runtime becomes reachable.
  useEffect(() => {
    if (!runtimeUp) return;
    let cancelled = false;
    listDataFiles()
      .then((f) => {
        if (!cancelled) setFolder(f);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [runtimeUp]);

  // "Ask" on the Data page opens chat with ?ask=<prompt>: focus the composer
  // and drop the param so a reload doesn't refill it.
  useEffect(() => {
    const el = inputRef.current;
    if (!prefill || !el) return;
    el.focus();
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
    window.history.replaceState(null, "", "/");
  }, [prefill]);

  // "New Analysis" in the sidebar clears the conversation.
  useEffect(() => {
    const onNew = () => {
      if (busyRef.current) return;
      chatIdRef.current = null;
      setTurns([]);
      setInput("");
      if (window.location.search) window.history.replaceState(null, "", "/");
    };
    window.addEventListener(NEW_ANALYSIS_EVENT, onNew);
    return () => window.removeEventListener(NEW_ANALYSIS_EVENT, onNew);
  }, []);

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [turns]);

  // Autosave once an answer has finished (not on every streamed update, and
  // not when a stored chat has just been opened).
  useEffect(() => {
    if (busy || turns.length === 0 || savedTurnsRef.current === turns) return;
    savedTurnsRef.current = turns;
    chatIdRef.current = saveChat(chatIdRef.current, turns);
  }, [busy, turns]);

  function selectProvider(id: number) {
    setProviders((ps) => ps.map((p) => ({ ...p, is_default: p.id === id })));
    updateProvider(id, { is_default: true }).catch(() =>
      listProviders()
        .then(setProviders)
        .catch(() => {}),
    );
  }

  function resizeInput() {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }

  function stop() {
    abortRef.current?.abort();
  }

  async function send() {
    const message = input.trim();

    if (!message || busy) return;

    const userTurn: ChatTurn = {
      id: nextId(),
      role: "user",
      content: message,
    };

    setTurns((t) => [...t, userTurn]);
    setInput("");
    if (inputRef.current) inputRef.current.style.height = "auto";
    setBusy(true);
    busyRef.current = true;

    const assistantId = nextId();

    setTurns((t) => [
      ...t,
      {
        id: assistantId,
        role: "assistant",
        content: "",
        toolActivity: [],
      },
    ]);

    try {
      // No provider/system passed: the runtime resolves the default
      // provider and the resolved system prompt from Settings.
      const controller = new AbortController();
      abortRef.current = controller;
      for await (const evt of streamChat(
        message,
        historyOf(turns),
        undefined,
        undefined,
        controller.signal,
      )) {
        setTurns((t) =>
          t.map((turn) => {
            if (turn.id !== assistantId) return turn;

            if (evt.type === "token") {
              return {
                ...turn,
                content: turn.content + evt.data.text,
                streaming: true,
                streamed: true,
              };
            }

            if (evt.type === "retry") {
              return { ...turn, content: "", streaming: false };
            }

            if (evt.type === "tool_call") {
              // Text streamed before a tool call is narration, not the answer: drop it.
              turn = { ...turn, content: "", streaming: false };
              return {
                ...turn,
                toolActivity: [
                  ...(turn.toolActivity ?? []),
                  { kind: "call", data: evt.data },
                ],
              };
            }

            if (evt.type === "tool_result") {
              return {
                ...turn,
                toolActivity: [
                  ...(turn.toolActivity ?? []),
                  { kind: "result", data: evt.data },
                ],
              };
            }

            if (evt.type === "final") {
              return {
                ...turn,
                content: evt.data.content ?? "",
                streaming: false,
              };
            }

            if (evt.type === "error") {
              return {
                ...turn,
                content: evt.data.message,
                error: true,
                streaming: false,
              };
            }

            return turn;
          }),
        );
      }
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") {
        setTurns((t) =>
          t.map((turn) =>
            turn.id === assistantId ? { ...turn, stopped: true, streaming: false } : turn,
          ),
        );
        return;
      }
      // Network drop mid-request: show it instead of leaving the turn empty.
      setTurns((t) =>
        t.map((turn) =>
          turn.id === assistantId
            ? { ...turn, content: describeError(e), error: true, streaming: false }
            : turn,
        ),
      );
    } finally {
      setBusy(false);
      busyRef.current = false;
      abortRef.current = null;
    }
  }

  const empty = turns.length === 0;
  const fileCount = folder ? new Set(folder.files.map((f) => f.name)).size : 0;

  return (
    <div className="flex h-screen flex-col bg-background">
      <header className="flex items-center justify-between px-6 py-3">
        <div className="flex items-center gap-4">
        <div className="flex items-center gap-2 font-mono text-[11px] text-text-secondary">
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              runtimeUp
                ? "bg-success"
                : runtimeUp === false
                  ? "bg-danger"
                  : "bg-text-muted"
            }`}
          />
          {runtimeUp ? "Runtime live" : runtimeUp === false ? "Runtime offline" : "Connecting…"}
        </div>

        {runtimeUp && folder && (
          <Link
            href="/data"
            title={folder.path ?? undefined}
            className="flex items-center gap-1.5 rounded-md border border-border bg-surface px-2 py-1 font-mono text-[11px] text-text-secondary transition-colors hover:border-accent hover:text-text-primary"
          >
            <Folder size={12} />
            {folder.path ? baseName(folder.path) : "No folder"} · {fileCount}{" "}
            {fileCount === 1 ? "file" : "files"}
          </Link>
        )}
        </div>
      </header>

      <div ref={scrollRef} className="bg-dots flex-1 overflow-y-auto px-6">
        <div className="mx-auto h-full w-full max-w-3xl">
          {empty ? (
            <div className="flex h-full flex-col justify-center pb-16">
              <div className="animate-rise font-mono text-[11px] uppercase tracking-widest text-accent">
                Causly Analyst
              </div>
              <h1
                className="animate-rise mt-3 font-display text-5xl leading-[1.05] text-text-primary sm:text-6xl"
                style={{ animationDelay: "60ms" }}
              >
                What should we
                <br />
                look into?
              </h1>

              <div className="mt-10 grid gap-2 sm:grid-cols-2">
                {SUGGESTIONS.map(({ icon: Icon, text }, i) => (
                  <button
                    key={text}
                    onClick={() => {
                      setInput(text);
                      inputRef.current?.focus();
                    }}
                    className="animate-rise group flex items-start gap-3 rounded-xl border border-border bg-surface px-4 py-3 text-left text-sm text-text-secondary transition-all duration-200 hover:-translate-y-0.5 hover:border-accent hover:bg-surface-elevated hover:text-text-primary"
                    style={{ animationDelay: `${140 + i * 70}ms` }}
                  >
                    <Icon
                      size={16}
                      strokeWidth={1.8}
                      className="mt-0.5 shrink-0 text-text-muted transition-colors group-hover:text-accent"
                    />
                    {text}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            turns.map((t, i) => (
              <MessageBubble
                key={t.id}
                turn={t}
                pending={busy && i === turns.length - 1}
              />
            ))
          )}
        </div>
      </div>

      <div className="px-6 pt-2 pb-4">
        <div className="mx-auto w-full max-w-3xl">
          <div className="rounded-2xl border border-border bg-surface-elevated p-2 shadow-sm transition-colors focus-within:border-accent">
            <UploadStatus
              state={upload.state}
              onReplace={upload.replace}
              onDismiss={upload.dismiss}
            />
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => {
                setInput(e.target.value);
                resizeInput();
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
              rows={1}
              placeholder="Ask about your data…"
              className="block max-h-[200px] w-full resize-none bg-transparent px-2 py-1.5 text-sm text-text-primary outline-none placeholder:text-text-muted"
            />

            <div className="mt-1 flex items-center gap-1">
              <button
                onClick={() => fileInputRef.current?.click()}
                disabled={busy || upload.state.status === "uploading"}
                aria-label="Upload a CSV or Excel file"
                title="Upload a CSV or Excel file"
                className="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary focus-visible:ring-1 focus-visible:ring-accent focus-visible:outline-none disabled:opacity-40"
              >
                <Plus size={16} />
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,.xlsx,.xls"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) upload.start(file);
                  e.target.value = "";
                }}
              />

              <ModelPicker
                providers={providers}
                onSelect={selectProvider}
                disabled={busy}
              />

              <button
                onClick={busy ? stop : send}
                disabled={!busy && !input.trim()}
                aria-label={busy ? "Stop" : "Send"}
                title={busy ? "Stop" : "Send"}
                className="ml-auto grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-accent text-accent-foreground transition-all duration-150 hover:brightness-110 active:scale-95 disabled:scale-100 disabled:opacity-30"
              >
                {busy ? (
                  <Square size={13} fill="currentColor" />
                ) : (
                  <ArrowUp size={17} strokeWidth={2.4} />
                )}
              </button>
            </div>
          </div>

          <div className="mt-2 text-center font-mono text-[10px] text-text-muted">
            Enter to send · Shift+Enter for a new line
          </div>
        </div>
      </div>
    </div>
  );
}
