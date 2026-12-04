"use client";

import { AlertCircle } from "lucide-react";
import type { ChatTurn } from "@/lib/types";
import { chartUrlFromResult, pairToolSteps } from "@/lib/toolSteps";
import ChartCard from "./chat/ChartCard";
import ToolStep from "./chat/ToolStep";

export default function MessageBubble({
  turn,
  pending = false,
}: {
  turn: ChatTurn;
  pending?: boolean;
}) {
  if (turn.role === "user") {
    return (
      <section className="py-4">
        <div className="mb-1 text-[10px] font-medium uppercase tracking-wide text-text-muted">
          You
        </div>
        <p className="whitespace-pre-wrap text-sm leading-relaxed text-text-primary">
          {turn.content}
        </p>
      </section>
    );
  }

  const steps = pairToolSteps(turn.toolActivity ?? []);
  const charts = steps
    .map((s) => (s.result ? chartUrlFromResult(s.result.content) : null))
    .filter((u): u is string => !!u);

  return (
    <section className="space-y-3 border-t border-border-subtle py-4">
      <div className="text-[10px] font-medium uppercase tracking-wide text-text-muted">
        Analysis
      </div>

      {steps.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-border bg-surface">
          <div className="border-b border-border-subtle px-3 py-1.5 text-[11px] text-text-muted">
            {steps.length} step{steps.length === 1 ? "" : "s"}
          </div>
          {steps.map((s, i) => (
            <ToolStep key={i} step={s} running={pending && !s.result} />
          ))}
        </div>
      )}

      {charts.map((url) => (
        <ChartCard key={url} url={url} />
      ))}

      {turn.error ? (
        <div className="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300">
          <AlertCircle size={14} className="mt-0.5 shrink-0" />
          <span className="whitespace-pre-wrap">{turn.content}</span>
        </div>
      ) : turn.content ? (
        <p className="whitespace-pre-wrap text-sm leading-relaxed text-text-primary">
          {turn.content}
        </p>
      ) : pending ? (
        <div className="flex items-center gap-2 text-xs text-text-muted">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" />
          Working on it…
        </div>
      ) : null}
    </section>
  );
}
