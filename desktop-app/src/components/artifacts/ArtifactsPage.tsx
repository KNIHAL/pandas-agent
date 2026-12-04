"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AlertCircle, PackageOpen, RefreshCw } from "lucide-react";
import {
  formatCreated,
  listArtifacts,
  viewUrl,
  type Artifact,
} from "@/lib/artifactsApi";
import { describeError } from "@/lib/dataApi";
import ArtifactViewer from "./ArtifactViewer";
import TypeIcon from "./TypeIcon";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; items: Artifact[] };

function Thumb({ artifact }: { artifact: Artifact }) {
  const url = viewUrl(artifact);

  return (
    <div className="relative h-40 overflow-hidden border-b border-border-subtle bg-background">
      {url ? (
        // Rendered at 200% and scaled to 50% so the whole chart fits the card.
        <iframe
          src={url}
          title={artifact.title}
          loading="lazy"
          sandbox="allow-scripts"
          tabIndex={-1}
          aria-hidden
          className="pointer-events-none absolute top-0 left-0 h-[320px] w-[200%] origin-top-left scale-50 border-0 bg-white"
        />
      ) : (
        <div className="grid h-full place-items-center">
          <TypeIcon
            type={artifact.artifact_type}
            size={30}
            strokeWidth={1.4}
            className="text-text-muted"
          />
        </div>
      )}
    </div>
  );
}

export default function ArtifactsPage() {
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [filter, setFilter] = useState("all");
  const [open, setOpen] = useState<Artifact | null>(null);

  const load = useCallback(() => {
    listArtifacts()
      .then((items) => setState({ status: "ready", items }))
      .catch((e) => setState({ status: "error", message: describeError(e) }));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const items = useMemo(
    () => (state.status === "ready" ? state.items : []),
    [state],
  );

  const types = useMemo(() => {
    const counts = new Map<string, number>();
    for (const a of items) counts.set(a.artifact_type, (counts.get(a.artifact_type) ?? 0) + 1);
    return [...counts.entries()];
  }, [items]);

  const visible = filter === "all" ? items : items.filter((a) => a.artifact_type === filter);
  const closeViewer = useCallback(() => setOpen(null), []);

  return (
    <div className="h-full overflow-y-auto bg-background">
      <div className="mx-auto w-full max-w-4xl px-6 py-10">
        <div className="animate-rise flex items-end justify-between gap-4">
          <div>
            <h1 className="font-display text-4xl text-text-primary">Artifacts</h1>
            <p className="mt-2 text-sm text-text-secondary">
              Charts, exports and reports the analyst has finalized.
            </p>
          </div>
          <button
            onClick={() => {
              setState({ status: "loading" });
              load();
            }}
            aria-label="Refresh"
            title="Refresh"
            className="grid h-8 w-8 place-items-center rounded-md border border-border bg-surface text-text-secondary transition-colors hover:border-accent hover:text-text-primary"
          >
            <RefreshCw size={14} className={state.status === "loading" ? "animate-spin" : ""} />
          </button>
        </div>

        {state.status === "error" && (
          <div className="animate-rise mt-8 flex items-start gap-3 rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            <div className="min-w-0 flex-1">
              <div className="font-medium">Couldn’t load artifacts</div>
              <div className="mt-0.5 text-danger/90">{state.message}</div>
            </div>
            <button
              onClick={() => {
                setState({ status: "loading" });
                load();
              }}
              className="rounded-md border border-danger/40 px-2.5 py-1 text-xs font-medium transition-colors hover:bg-danger/10"
            >
              Retry
            </button>
          </div>
        )}

        {state.status === "ready" && types.length > 1 && (
          <div className="animate-rise mt-6 flex flex-wrap gap-1.5" role="tablist">
            {[["all", items.length] as const, ...types].map(([type, count]) => (
              <button
                key={type}
                role="tab"
                aria-selected={filter === type}
                onClick={() => setFilter(type)}
                className={`rounded-full border px-3 py-1 font-mono text-[11px] capitalize transition-colors ${
                  filter === type
                    ? "border-accent bg-accent text-accent-foreground"
                    : "border-border bg-surface text-text-secondary hover:border-accent hover:text-text-primary"
                }`}
              >
                {type} · {count}
              </button>
            ))}
          </div>
        )}

        {state.status === "loading" && (
          <div className="mt-8 grid gap-4 sm:grid-cols-2">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="overflow-hidden rounded-xl border border-border bg-surface">
                <div className="h-40 animate-pulse bg-surface-hover" />
                <div className="space-y-2 p-3">
                  <div className="h-3 w-40 animate-pulse rounded bg-surface-hover" />
                  <div className="h-2.5 w-24 animate-pulse rounded bg-surface-hover" />
                </div>
              </div>
            ))}
          </div>
        )}

        {state.status === "ready" && items.length === 0 && (
          <div className="animate-rise mt-8 flex flex-col items-center rounded-xl border border-dashed border-border px-6 py-16 text-center">
            <PackageOpen size={26} strokeWidth={1.5} className="text-text-muted" />
            <div className="mt-3 text-sm font-medium text-text-primary">No artifacts yet</div>
            <p className="mt-1 max-w-sm text-xs text-text-secondary">
              When the analyst finalizes a chart, export or report, it shows up here. Ask it to
              save the result of an analysis to get started.
            </p>
            <Link
              href="/"
              className="mt-5 rounded-lg bg-accent px-4 py-2 text-xs font-medium text-accent-foreground transition-all hover:brightness-110 active:scale-95"
            >
              Start an analysis
            </Link>
          </div>
        )}

        {state.status === "ready" && visible.length > 0 && (
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            {visible.map((a, i) => (
              <div
                key={a.id}
                role="button"
                tabIndex={0}
                onClick={() => setOpen(a)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setOpen(a);
                  }
                }}
                className="animate-rise group cursor-pointer overflow-hidden rounded-xl border border-border bg-surface text-left transition-all duration-200 hover:-translate-y-0.5 hover:border-accent focus-visible:border-accent focus-visible:outline-none"
                style={{ animationDelay: `${Math.min(i, 8) * 50}ms` }}
              >
                <Thumb artifact={a} />
                <div className="p-3">
                  <div className="truncate text-sm font-medium text-text-primary">{a.title}</div>
                  <div className="mt-1 flex items-center gap-2 font-mono text-[11px] text-text-muted">
                    <span className="rounded border border-border px-1.5 py-0.5 text-text-secondary">
                      {a.artifact_type}
                    </span>
                    {formatCreated(a.created_at)}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {open && <ArtifactViewer artifact={open} onClose={closeViewer} />}
    </div>
  );
}
