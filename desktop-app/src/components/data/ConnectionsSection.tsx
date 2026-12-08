"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Pencil, Plug, Plus, RefreshCw, Trash2 } from "lucide-react";
import {
  deleteConnection,
  listConnectionTypes,
  listConnections,
  testConnection,
  type Connection,
  type ConnectionTypeInfo,
} from "@/lib/connectionsApi";
import { describeError } from "@/lib/dataApi";
import ConnectionDialog from "./ConnectionDialog";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; types: ConnectionTypeInfo[]; connections: Connection[] };

const iconButton =
  "grid h-7 w-7 place-items-center rounded-md text-text-muted transition-colors hover:bg-background hover:text-text-primary focus-visible:ring-1 focus-visible:ring-accent focus-visible:outline-none disabled:opacity-40";

function StatusDot({ status }: { status: Connection["status"] }) {
  if (status === "connected") {
    return (
      <span className="flex items-center gap-1.5 font-mono text-[11px] text-text-secondary">
        <span className="h-1.5 w-1.5 rounded-full bg-success" /> Connected
      </span>
    );
  }
  if (status === "error") {
    return (
      <span className="flex items-center gap-1.5 font-mono text-[11px] text-danger">
        <span className="h-1.5 w-1.5 rounded-full bg-danger" /> Not connected
      </span>
    );
  }
  return (
    <span className="flex items-center gap-1.5 font-mono text-[11px] text-text-muted">
      <span className="pulse-ring h-1.5 w-1.5 rounded-full bg-accent" /> Connecting…
    </span>
  );
}

export default function ConnectionsSection() {
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [dialog, setDialog] = useState<{ editing?: Connection } | null>(null);
  const [confirmType, setConfirmType] = useState<string | null>(null);
  const [busyType, setBusyType] = useState<string | null>(null);
  const [rowError, setRowError] = useState<{ type: string; message: string } | null>(null);

  const load = useCallback(() => {
    Promise.all([listConnectionTypes(), listConnections()])
      .then(([types, connections]) => setState({ status: "ready", types, connections }))
      .catch((e) => setState({ status: "error", message: describeError(e) }));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // The runtime reconnects saved connections in the background after it starts.
  const waiting = state.status === "ready" && state.connections.some((c) => c.status === "connecting");
  useEffect(() => {
    if (!waiting) return;
    const id = setTimeout(load, 1500);
    return () => clearTimeout(id);
  }, [waiting, state, load]);

  async function runTest(type: string) {
    setBusyType(type);
    setRowError(null);
    try {
      await testConnection(type);
      load();
    } catch (e) {
      setRowError({ type, message: describeError(e) });
    } finally {
      setBusyType(null);
    }
  }

  async function remove(type: string) {
    setBusyType(type);
    setRowError(null);
    try {
      await deleteConnection(type);
      setConfirmType(null);
      load();
    } catch (e) {
      setRowError({ type, message: describeError(e) });
    } finally {
      setBusyType(null);
    }
  }

  const connections = state.status === "ready" ? state.connections : [];

  return (
    <section className="animate-rise mt-10 mb-4" style={{ animationDelay: "180ms" }}>
      <div className="mb-2 flex items-center justify-between gap-3">
        <div className="flex items-baseline gap-2">
          <div className="font-mono text-[10px] uppercase tracking-widest text-text-muted">
            Connections
          </div>
          {state.status === "ready" && (
            <span className="font-mono text-[10px] text-text-muted">{connections.length}</span>
          )}
        </div>
        <button
          onClick={() => setDialog({})}
          disabled={state.status !== "ready"}
          className="flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-text-primary transition-colors hover:border-accent disabled:opacity-40 disabled:hover:border-border"
        >
          <Plus size={13} /> Add connection
        </button>
      </div>

      <div className="overflow-hidden rounded-xl border border-border bg-surface">
        {state.status === "loading" &&
          [0, 1].map((i) => (
            <div
              key={i}
              className="flex items-center gap-3 border-b border-border-subtle px-4 py-3 last:border-b-0"
            >
              <div className="h-4 w-4 animate-pulse rounded bg-surface-hover" />
              <div className="h-3 w-40 animate-pulse rounded bg-surface-hover" />
            </div>
          ))}

        {state.status === "error" && (
          <div className="flex items-start gap-3 px-4 py-3 text-sm text-danger">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            <div className="min-w-0 flex-1">
              <div className="font-medium">Couldn’t load connections</div>
              <div className="mt-0.5 text-xs">{state.message}</div>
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

        {state.status === "ready" && connections.length === 0 && (
          <div className="flex flex-col items-center px-6 py-10 text-center">
            <Plug size={22} strokeWidth={1.6} className="text-text-muted" />
            <div className="mt-3 text-sm font-medium text-text-primary">No connections yet</div>
            <p className="mt-1 max-w-sm text-xs text-text-secondary">
              Connect a database or an app such as Postgres, Stripe or Notion, and the analyst can
              query it like your files.
            </p>
          </div>
        )}

        {connections.map((c) => {
          const confirming = confirmType === c.type;
          const busy = busyType === c.type;
          const message = rowError?.type === c.type ? rowError.message : c.status === "error" ? c.message : null;

          return (
            <div key={c.type} className="border-b border-border-subtle px-4 py-2.5 last:border-b-0">
              <div className="flex items-center gap-3">
                <Plug size={16} strokeWidth={1.8} className="shrink-0 text-text-muted" />
                <span className="min-w-0 flex-1 truncate text-sm text-text-primary">{c.label}</span>
                <StatusDot status={c.status} />

                {confirming ? (
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs text-text-secondary">Remove?</span>
                    <button
                      onClick={() => remove(c.type)}
                      disabled={busy}
                      className="rounded-md bg-danger px-2 py-1 text-xs font-medium text-background transition-all hover:brightness-110 disabled:opacity-60"
                    >
                      Remove
                    </button>
                    <button
                      onClick={() => setConfirmType(null)}
                      className="rounded-md border border-border px-2 py-1 text-xs text-text-secondary transition-colors hover:text-text-primary"
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <div className="flex items-center gap-0.5">
                    <button
                      onClick={() => runTest(c.type)}
                      disabled={busy}
                      aria-label={`Test ${c.label}`}
                      title="Test connection"
                      className={iconButton}
                    >
                      <RefreshCw size={13} className={busy ? "animate-spin" : ""} />
                    </button>
                    <button
                      onClick={() => setDialog({ editing: c })}
                      aria-label={`Edit ${c.label}`}
                      title="Edit"
                      className={iconButton}
                    >
                      <Pencil size={13} />
                    </button>
                    <button
                      onClick={() => setConfirmType(c.type)}
                      aria-label={`Remove ${c.label}`}
                      title="Remove"
                      className={`${iconButton} hover:text-danger`}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                )}
              </div>
              {message && (
                <p className="mt-1.5 pl-7 text-xs break-words text-danger">{message}</p>
              )}
            </div>
          );
        })}
      </div>

      {dialog && state.status === "ready" && (
        <ConnectionDialog
          types={state.types}
          editing={dialog.editing}
          onClose={() => setDialog(null)}
          onSaved={load}
        />
      )}
    </section>
  );
}
