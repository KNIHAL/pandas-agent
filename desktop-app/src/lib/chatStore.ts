import type { ChatTurn } from "./types";

/**
 * Chat history lives in localStorage for now (the runtime is stateless).
 * Everything here is defensive: storage can be unavailable or full.
 */

export interface StoredChat {
  id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  pinned: boolean;
  turns: ChatTurn[];
}

const KEY = "causly-chats-v1";
const CHANGED = "causly:chats-changed";
const MAX_RESULT_CHARS = 20_000;

export function newId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
}

export function parseChats(raw: string | null): StoredChat[] {
  if (!raw) return [];
  try {
    const value = JSON.parse(raw);
    return Array.isArray(value) ? (value as StoredChat[]) : [];
  } catch {
    return [];
  }
}

export function getChatsSnapshot(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export function subscribeChats(callback: () => void): () => void {
  window.addEventListener(CHANGED, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(CHANGED, callback);
    window.removeEventListener("storage", callback);
  };
}

function readAll(): StoredChat[] {
  return parseChats(getChatsSnapshot());
}

function write(chats: StoredChat[]): boolean {
  try {
    localStorage.setItem(KEY, JSON.stringify(chats));
    window.dispatchEvent(new Event(CHANGED));
    return true;
  } catch {
    return false;
  }
}

/** Writes the list; if storage is full, drops the oldest unpinned chats (never the first one). */
function persist(chats: StoredChat[]): void {
  let list = chats;
  while (true) {
    if (write(list)) return;
    const victim = list
      .slice(1)
      .filter((c) => !c.pinned)
      .sort((a, b) => a.updatedAt - b.updatedAt)[0];
    if (!victim) return;
    list = list.filter((c) => c.id !== victim.id);
  }
}

function clean(turns: ChatTurn[]): ChatTurn[] {
  return turns
    .filter((t) => t.role !== "assistant" || t.content || t.error || t.stopped)
    .map((t) =>
      t.toolActivity
        ? {
            ...t,
            toolActivity: t.toolActivity.map((a) =>
              a.kind === "result" && a.data.content.length > MAX_RESULT_CHARS
                ? {
                    ...a,
                    data: {
                      ...a.data,
                      content: `${a.data.content.slice(0, MAX_RESULT_CHARS)}…[truncated]`,
                    },
                  }
                : a,
            ),
          }
        : t,
    );
}

function makeTitle(question: string): string {
  const oneLine = question.replace(/\s+/g, " ").trim();
  return oneLine.length > 80 ? `${oneLine.slice(0, 79)}…` : oneLine;
}

export function getChat(id: string | null): StoredChat | null {
  if (!id || typeof window === "undefined") return null;
  return readAll().find((c) => c.id === id) ?? null;
}

/** Saves a conversation and returns its id (a new one is created when `id` is null). */
export function saveChat(id: string | null, turns: ChatTurn[]): string | null {
  const cleaned = clean(turns);
  const firstQuestion = cleaned.find((t) => t.role === "user");
  if (!firstQuestion) return id;

  const chats = readAll();
  const chatId = id ?? newId();
  const existing = chats.find((c) => c.id === chatId);
  const now = Date.now();

  const next: StoredChat = {
    id: chatId,
    title: makeTitle(firstQuestion.content),
    createdAt: existing?.createdAt ?? now,
    updatedAt: now,
    pinned: existing?.pinned ?? false,
    turns: cleaned,
  };

  persist([next, ...chats.filter((c) => c.id !== chatId)]);
  return chatId;
}

export function deleteChat(id: string): void {
  persist(readAll().filter((c) => c.id !== id));
}

export function setPinned(id: string, pinned: boolean): void {
  persist(readAll().map((c) => (c.id === id ? { ...c, pinned } : c)));
}

export function chatStats(turns: ChatTurn[]): { questions: number; steps: number } {
  let questions = 0;
  let steps = 0;
  for (const t of turns) {
    if (t.role === "user") questions += 1;
    for (const a of t.toolActivity ?? []) if (a.kind === "call") steps += 1;
  }
  return { questions, steps };
}
