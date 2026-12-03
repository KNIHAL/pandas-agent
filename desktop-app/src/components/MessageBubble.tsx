"use client";

import { useState } from "react";
import type { ChatTurn } from "@/lib/types";

function tryParseRows(content: string): Record<string, unknown>[] | null {
  try {
    const parsed = JSON.parse(content);
    if (Array.isArray(parsed?.rows) && parsed.rows.length > 0) return parsed.rows;
    if (Array.isArray(parsed) && parsed.length > 0 && typeof parsed[0] === "object") return parsed;
  } catch {
    /* not JSON, render as plain text below */
  }
  return null;
}

function ResultTable({ rows }: { rows: Record<string, unknown>[] }) {
  const columns = Object.keys(rows[0]);
  const shown = rows.slice(0, 20);
  return (
    <div className="overflow-x-auto rounded-md border border-zinc-200 dark:border-zinc-800">
      <table className="w-full text-xs">
        <thead className="bg-zinc-50 dark:bg-zinc-900">
          <tr>
            {columns.map((c) => (
              <th key={c} className="px-2 py-1 text-left font-medium text-zinc-500">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {shown.map((row, i) => (
            <tr key={i} className="border-t border-zinc-100 dark:border-zinc-800">
              {columns.map((c) => (
                <td key={c} className="px-2 py-1 text-zinc-700 dark:text-zinc-300">
                  {String(row[c])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > shown.length && (
        <div className="px-2 py-1 text-[11px] text-zinc-400">
          +{rows.length - shown.length} more rows
        </div>
      )}
    </div>
  );
}

function ToolActivityLog({ activity }: { activity: NonNullable<ChatTurn["toolActivity"]> }) {
  const [open, setOpen] = useState(false);
  if (activity.length === 0) return null;

  return (
    <div className="mt-2 text-xs">
      <button
        onClick={() => setOpen((o) => !o)}
        className="text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-300"
      >
        {open ? "Hide" : "Show"} {activity.filter((a) => a.kind === "call").length} tool step
        {activity.filter((a) => a.kind === "call").length === 1 ? "" : "s"}
      </button>
      {open && (
        <div className="mt-1 space-y-1.5">
          {activity.map((a, i) =>
            a.kind === "call" ? (
              <div key={i} className="rounded-md bg-zinc-50 px-2 py-1 font-mono text-[11px] text-zinc-500 dark:bg-zinc-900">
                → {a.data.name}({JSON.stringify(a.data.arguments)})
              </div>
            ) : (
              <div key={i} className="pl-2">
                {(() => {
                  const rows = tryParseRows(a.data.content);
                  return rows ? (
                    <ResultTable rows={rows} />
                  ) : (
                    <div className="rounded-md bg-zinc-50 px-2 py-1 font-mono text-[11px] text-zinc-500 dark:bg-zinc-900">
                      {a.data.content.length > 400 ? a.data.content.slice(0, 400) + "…" : a.data.content}
                    </div>
                  );
                })()}
              </div>
            ),
          )}
        </div>
      )}
    </div>
  );
}

export default function MessageBubble({ turn }: { turn: ChatTurn }) {
  const isUser = turn.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[75%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
          isUser
            ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
            : "bg-zinc-100 text-zinc-900 dark:bg-zinc-800 dark:text-zinc-100"
        }`}
      >
        <div className="whitespace-pre-wrap">{turn.content}</div>
        {!isUser && turn.toolActivity && <ToolActivityLog activity={turn.toolActivity} />}
      </div>
    </div>
  );
}
