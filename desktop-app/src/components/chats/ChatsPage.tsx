"use client";

import { useMemo, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { MessagesSquare, Pin, PinOff, Search, Trash2 } from "lucide-react";
import {
  chatStats,
  deleteChat,
  getChatsSnapshot,
  parseChats,
  setPinned,
  subscribeChats,
  type StoredChat,
} from "@/lib/chatStore";

const noopSubscribe = () => () => {};
const DAY = 24 * 60 * 60 * 1000;

function startOfDay(ts: number): number {
  const d = new Date(ts);
  d.setHours(0, 0, 0, 0);
  return d.getTime();
}

function groupOf(chat: StoredChat, today: number): string {
  if (chat.pinned) return "Pinned";
  const day = startOfDay(chat.updatedAt);
  if (day >= today) return "Today";
  if (day >= today - DAY) return "Yesterday";
  return "Earlier";
}

function whenLabel(chat: StoredChat, today: number): string {
  const d = new Date(chat.updatedAt);
  return startOfDay(chat.updatedAt) >= today - DAY
    ? d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })
    : d.toLocaleDateString(undefined, { dateStyle: "medium" });
}

const iconButton =
  "grid h-7 w-7 place-items-center rounded-md text-text-muted transition-colors hover:bg-background hover:text-text-primary focus-visible:ring-1 focus-visible:ring-accent focus-visible:outline-none";

export default function ChatsPage() {
  const router = useRouter();
  const hydrated = useSyncExternalStore(noopSubscribe, () => true, () => false);
  const raw = useSyncExternalStore(subscribeChats, getChatsSnapshot, () => null);
  const chats = useMemo(() => parseChats(raw), [raw]);
  const [query, setQuery] = useState("");
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [today] = useState(() => startOfDay(Date.now()));

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return [...chats]
      .filter(
        (c) =>
          !q ||
          c.title.toLowerCase().includes(q) ||
          c.turns.some((t) => t.content.toLowerCase().includes(q)),
      )
      .sort((a, b) => b.updatedAt - a.updatedAt);
  }, [chats, query]);

  const groups = useMemo(() => {
    const map = new Map<string, StoredChat[]>();
    for (const c of filtered) {
      const key = groupOf(c, today);
      map.set(key, [...(map.get(key) ?? []), c]);
    }
    return ["Pinned", "Today", "Yesterday", "Earlier"]
      .filter((k) => map.has(k))
      .map((k) => [k, map.get(k)!] as const);
  }, [filtered, today]);

  const open = (id: string) => router.push(`/?chat=${encodeURIComponent(id)}`);

  return (
    <div className="h-full overflow-y-auto bg-background">
      <div className="mx-auto w-full max-w-3xl px-6 py-10">
        <div className="animate-rise">
          <h1 className="font-display text-4xl text-text-primary">Chats</h1>
          <p className="mt-2 text-sm text-text-secondary">
            Your past analyses. Open one to pick up where you left off.
          </p>
        </div>

        {hydrated && chats.length > 0 && (
          <div className="animate-rise relative mt-6" style={{ animationDelay: "60ms" }}>
            <Search
              size={14}
              className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-text-muted"
            />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search chats"
              aria-label="Search chats"
              className="w-full rounded-lg border border-border bg-surface py-2 pr-3 pl-9 text-sm text-text-primary outline-none transition-colors placeholder:text-text-muted focus:border-accent"
            />
          </div>
        )}

        {!hydrated && (
          <div className="mt-8 overflow-hidden rounded-xl border border-border bg-surface">
            {[0, 1, 2].map((i) => (
              <div
                key={i}
                className="space-y-2 border-b border-border-subtle px-4 py-3.5 last:border-b-0"
              >
                <div className="h-3 w-64 animate-pulse rounded bg-surface-hover" />
                <div className="h-2.5 w-32 animate-pulse rounded bg-surface-hover" />
              </div>
            ))}
          </div>
        )}

        {hydrated && chats.length === 0 && (
          <div className="animate-rise mt-8 flex flex-col items-center rounded-xl border border-dashed border-border px-6 py-16 text-center">
            <MessagesSquare size={26} strokeWidth={1.5} className="text-text-muted" />
            <div className="mt-3 text-sm font-medium text-text-primary">No chats yet</div>
            <p className="mt-1 max-w-sm text-xs text-text-secondary">
              Every analysis you run is saved here automatically, on this device.
            </p>
            <Link
              href="/"
              className="mt-5 rounded-lg bg-accent px-4 py-2 text-xs font-medium text-accent-foreground transition-all hover:brightness-110 active:scale-95"
            >
              Start an analysis
            </Link>
          </div>
        )}

        {hydrated && chats.length > 0 && filtered.length === 0 && (
          <div className="mt-10 text-center text-xs text-text-secondary">
            No chats match “{query}”.
          </div>
        )}

        {groups.map(([label, list]) => (
          <section key={label} className="animate-rise mt-7">
            <div className="mb-2 font-mono text-[10px] uppercase tracking-widest text-text-muted">
              {label}
            </div>
            <div className="overflow-hidden rounded-xl border border-border bg-surface">
              {list.map((c) => {
                const { questions, steps } = chatStats(c.turns);
                const confirming = confirmId === c.id;

                return (
                  <div
                    key={c.id}
                    role="button"
                    tabIndex={0}
                    onClick={() => open(c.id)}
                    onKeyDown={(e) => {
                      if (e.target !== e.currentTarget) return;
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        open(c.id);
                      }
                    }}
                    className="group flex cursor-pointer items-center gap-3 border-b border-border-subtle px-4 py-3 transition-colors last:border-b-0 hover:bg-surface-hover focus-visible:bg-surface-hover focus-visible:outline-none"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm text-text-primary">{c.title}</div>
                      <div className="mt-0.5 font-mono text-[11px] text-text-muted">
                        {whenLabel(c, today)} · {questions} {questions === 1 ? "question" : "questions"}
                        {steps > 0 && ` · ${steps} ${steps === 1 ? "step" : "steps"}`}
                      </div>
                    </div>

                    {confirming ? (
                      <div
                        className="flex items-center gap-1.5"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <span className="text-xs text-text-secondary">Delete?</span>
                        <button
                          onClick={() => {
                            deleteChat(c.id);
                            setConfirmId(null);
                          }}
                          className="rounded-md bg-danger px-2 py-1 text-xs font-medium text-background transition-all hover:brightness-110"
                        >
                          Delete
                        </button>
                        <button
                          onClick={() => setConfirmId(null)}
                          className="rounded-md border border-border px-2 py-1 text-xs text-text-secondary transition-colors hover:text-text-primary"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <div
                        className="flex items-center gap-0.5"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          onClick={() => setPinned(c.id, !c.pinned)}
                          aria-label={c.pinned ? "Unpin chat" : "Pin chat"}
                          title={c.pinned ? "Unpin" : "Pin"}
                          className={`${iconButton} ${c.pinned ? "text-accent" : ""}`}
                        >
                          {c.pinned ? <PinOff size={14} /> : <Pin size={14} />}
                        </button>
                        <button
                          onClick={() => setConfirmId(c.id)}
                          aria-label="Delete chat"
                          title="Delete"
                          className={`${iconButton} hover:text-danger`}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
