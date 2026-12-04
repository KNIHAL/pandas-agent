"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { checkHealth, streamChat } from "@/lib/api";
import { listProviders, type ProviderConfig } from "@/lib/settingsApi";
import type { ChatTurn } from "@/lib/types";
import MessageBubble from "./MessageBubble";

let idCounter = 0;
const nextId = () => `t${++idCounter}`;

export default function Chat() {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [defaultProvider, setDefaultProvider] = useState<ProviderConfig | null>(null);
  const [runtimeUp, setRuntimeUp] = useState<boolean | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;

    const poll = async () => {
      const up = await checkHealth();
      if (!cancelled) setRuntimeUp(up);
    };

    poll();
    const id = setInterval(poll, 3000);

    listProviders()
      .then((providers) => {
        if (!cancelled) setDefaultProvider(providers.find((p) => p.is_default) ?? null);
      })
      .catch(() => {});

    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [turns]);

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
    setBusy(true);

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
      for await (const evt of streamChat(message, turns.filter((t) => !t.error))) {
        setTurns((t) =>
          t.map((turn) => {
            if (turn.id !== assistantId) return turn;

            if (evt.type === "tool_call") {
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
              };
            }

            if (evt.type === "error") {
              return {
                ...turn,
                content: evt.data.message,
                error: true,
              };
            }

            return turn;
          }),
        );
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex h-screen flex-col bg-background">
      <header className="flex items-center justify-between border-b border-border px-4 py-3">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-text-primary">
            Panda Agent
          </span>

          <span
            className={`h-1.5 w-1.5 rounded-full ${runtimeUp
                ? "bg-emerald-500"
                : runtimeUp === false
                  ? "bg-red-500"
                  : "bg-text-muted"
              }`}
            title={runtimeUp ? "Runtime connected" : "Runtime not reachable"}
          />
        </div>

        <Link
          href="/settings"
          className="rounded-md px-2 py-1 text-xs text-text-secondary hover:bg-surface-hover hover:text-text-primary"
        >
          {defaultProvider ? `${defaultProvider.display_label} ✓` : "Connect model"}
        </Link>
      </header>

      <div ref={scrollRef} className="flex-1 overflow-y-auto px-4">
        <div className="mx-auto h-full w-full max-w-3xl">
          {turns.length === 0 && (
            <div className="flex h-full items-center justify-center text-sm text-text-muted">
              Ask about your data — load a file, run analysis, or start an
              investigation.
            </div>
          )}

          {turns.map((t, i) => (
            <MessageBubble
              key={t.id}
              turn={t}
              pending={busy && i === turns.length - 1}
            />
          ))}
        </div>
      </div>

      <div className="border-t border-border px-4 py-3">
        <div className="mx-auto flex w-full max-w-3xl items-end gap-2">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
            rows={1}
            placeholder="Message Panda Agent…"
            className="flex-1 resize-none rounded-xl border border-border bg-transparent px-3 py-2 text-sm text-text-primary outline-none focus:border-accent/50"
          />

          <button
            onClick={send}
            disabled={busy || !input.trim()}
            className="rounded-xl bg-accent px-4 py-2 text-sm font-medium text-accent-foreground disabled:opacity-40"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
