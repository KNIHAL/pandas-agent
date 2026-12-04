"use client";

import { useState } from "react";
import { Check, ChevronRight, Loader2 } from "lucide-react";
import { prettyJson, type ToolStepData } from "@/lib/toolSteps";
import ResultTable, { tryParseRows } from "./ResultTable";

function Code({ children }: { children: string }) {
  return (
    <pre className="max-h-64 overflow-auto rounded-md border border-border-subtle bg-background px-3 py-2 font-mono text-[11px] leading-relaxed text-text-secondary">
      {children}
    </pre>
  );
}

export default function ToolStep({
  step,
  running,
}: {
  step: ToolStepData;
  running?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const done = !!step.result;
  const rows = step.result ? tryParseRows(step.result.content) : null;

  return (
    <div className="border-b border-border-subtle last:border-b-0">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center gap-2 px-3 py-2 text-left hover:bg-surface-hover"
      >
        <ChevronRight
          size={12}
          className={`shrink-0 text-text-muted transition-transform ${open ? "rotate-90" : ""}`}
        />
        {done ? (
          <Check size={12} className="shrink-0 text-emerald-500" />
        ) : running ? (
          <Loader2 size={12} className="shrink-0 animate-spin text-accent" />
        ) : (
          <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-text-muted" />
        )}
        <span className="font-mono text-xs text-text-primary">{step.call.name}</span>
        <span className="truncate font-mono text-[11px] text-text-muted">
          {JSON.stringify(step.call.arguments)}
        </span>
      </button>

      {open && (
        <div className="space-y-2 px-3 pb-3 pl-8">
          <div>
            <div className="mb-1 text-[10px] font-medium uppercase tracking-wide text-text-muted">
              Arguments
            </div>
            <Code>{prettyJson(step.call.arguments)}</Code>
          </div>
          {step.result && (
            <div>
              <div className="mb-1 text-[10px] font-medium uppercase tracking-wide text-text-muted">
                Result
              </div>
              {rows ? (
                <ResultTable rows={rows} />
              ) : (
                <Code>{prettyJson(step.result.content)}</Code>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
