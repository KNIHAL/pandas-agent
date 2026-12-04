"use client";

import { useState } from "react";
import { Check, ChevronRight } from "lucide-react";
import { prettyJson, type ToolStepData } from "@/lib/toolSteps";
import ResultTable, { tryParseRows } from "./ResultTable";

function Code({ children }: { children: string }) {
  return (
    <pre className="max-h-64 overflow-auto rounded-md border border-border-subtle bg-background px-3 py-2 font-mono text-[11px] leading-relaxed text-text-secondary">
      {children}
    </pre>
  );
}

function Label({ children }: { children: string }) {
  return (
    <div className="mb-1 font-mono text-[10px] uppercase tracking-widest text-text-muted">
      {children}
    </div>
  );
}

export default function ToolStep({
  step,
  index,
  running,
}: {
  step: ToolStepData;
  index: number;
  running?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const done = !!step.result;
  const rows = step.result ? tryParseRows(step.result.content) : null;

  return (
    <div
      className="animate-rise border-b border-border-subtle last:border-b-0"
      style={{ animationDelay: `${index * 70}ms` }}
    >
      <button
        onClick={() => setOpen((o) => !o)}
        className="group flex w-full items-center gap-3 px-3 py-2.5 text-left transition-colors hover:bg-surface-hover"
      >
        <span className="font-mono text-[11px] tabular-nums text-text-muted">
          {String(index + 1).padStart(2, "0")}
        </span>
        <span className="font-mono text-xs font-medium text-text-primary">
          {step.call.name}
        </span>
        <span className="min-w-0 flex-1 truncate font-mono text-[11px] text-text-muted">
          {JSON.stringify(step.call.arguments)}
        </span>
        {done ? (
          <Check size={13} className="shrink-0 text-success" />
        ) : running ? (
          <span className="pulse-ring h-2 w-2 shrink-0 rounded-full bg-accent" />
        ) : null}
        <ChevronRight
          size={13}
          className={`shrink-0 text-text-muted transition-transform duration-200 ${open ? "rotate-90" : ""}`}
        />
      </button>

      {open && (
        <div className="animate-rise space-y-3 px-3 pb-3 pl-10">
          <div>
            <Label>Arguments</Label>
            <Code>{prettyJson(step.call.arguments)}</Code>
          </div>
          {step.result && (
            <div>
              <Label>Result</Label>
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
