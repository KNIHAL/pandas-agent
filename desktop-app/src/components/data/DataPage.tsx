"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowUpRight,
  FileSpreadsheet,
  FolderOpen,
  RefreshCw,
  Search,
} from "lucide-react";
import {
  askAboutFilePrompt,
  describeError,
  getDataFolder,
  setDataFolder,
  type DataFolder,
} from "@/lib/dataApi";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; folder: DataFolder };

function fileType(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot > 0 ? name.slice(dot + 1).toUpperCase() : "CSV";
}

function Label({ children }: { children: string }) {
  return (
    <div className="font-mono text-[10px] uppercase tracking-widest text-text-muted">
      {children}
    </div>
  );
}

export default function DataPage() {
  const router = useRouter();
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [query, setQuery] = useState("");

  const load = useCallback(() => {
    getDataFolder()
      .then((folder) => {
        setState({ status: "ready", folder });
        setDraft(folder.path ?? "");
      })
      .catch((e) => setState({ status: "error", message: describeError(e) }));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const folder = state.status === "ready" ? state.folder : null;
  const files = useMemo(() => folder?.csv_files ?? [], [folder]);
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? files.filter((f) => f.toLowerCase().includes(q)) : files;
  }, [files, query]);

  const dirty = draft.trim() !== (folder?.path ?? "");

  async function apply() {
    const path = draft.trim();
    if (!path || saving || !dirty) return;
    setSaving(true);
    setSaveError(null);
    try {
      const next = await setDataFolder(path);
      setState({ status: "ready", folder: next });
      setDraft(next.path ?? path);
      setQuery("");
    } catch (e) {
      setSaveError(describeError(e));
    } finally {
      setSaving(false);
    }
  }

  function ask(name: string) {
    router.push(`/?ask=${encodeURIComponent(askAboutFilePrompt(name))}`);
  }

  return (
    <div className="h-full overflow-y-auto bg-background">
      <div className="mx-auto w-full max-w-3xl px-6 py-10">
        <div className="animate-rise">
          <h1 className="font-display text-4xl text-text-primary">Data</h1>
          <p className="mt-2 text-sm text-text-secondary">
            The analyst can only read files inside this folder.
          </p>
        </div>

        {state.status === "error" && (
          <div className="animate-rise mt-8 flex items-start gap-3 rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            <div className="min-w-0 flex-1">
              <div className="font-medium">Couldn’t load data folder</div>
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

        {state.status !== "error" && (
          <>
            {/* Folder */}
            <section
              className="animate-rise mt-8 rounded-xl border border-border bg-surface p-4"
              style={{ animationDelay: "60ms" }}
            >
              <Label>Data folder</Label>
              <form
                className="mt-2 flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  apply();
                }}
              >
                <div className="relative min-w-0 flex-1">
                  <FolderOpen
                    size={15}
                    className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-text-muted"
                  />
                  <input
                    value={draft}
                    onChange={(e) => {
                      setDraft(e.target.value);
                      setSaveError(null);
                    }}
                    disabled={state.status === "loading"}
                    spellCheck={false}
                    placeholder="C:\data\reports"
                    aria-label="Data folder path"
                    className="w-full rounded-lg border border-border bg-background py-2 pr-3 pl-9 font-mono text-xs text-text-primary outline-none transition-colors placeholder:text-text-muted focus:border-accent disabled:opacity-50"
                  />
                </div>
                <button
                  type="submit"
                  disabled={!dirty || !draft.trim() || saving}
                  className="rounded-lg bg-accent px-4 py-2 text-xs font-medium text-accent-foreground transition-all hover:brightness-110 active:scale-95 disabled:opacity-30 disabled:hover:brightness-100"
                >
                  {saving ? "Applying…" : "Apply"}
                </button>
              </form>
              {saveError && (
                <p className="mt-2 flex items-center gap-1.5 text-xs text-danger">
                  <AlertCircle size={13} className="shrink-0" />
                  {saveError}
                </p>
              )}
            </section>

            {/* Files */}
            <section
              className="animate-rise mt-6"
              style={{ animationDelay: "120ms" }}
            >
              <div className="mb-2 flex items-center justify-between gap-3">
                <div className="flex items-baseline gap-2">
                  <Label>Files</Label>
                  {folder && (
                    <span className="font-mono text-[10px] text-text-muted">
                      {files.length}
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  {files.length > 6 && (
                    <div className="relative">
                      <Search
                        size={13}
                        className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-text-muted"
                      />
                      <input
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                        placeholder="Filter files"
                        aria-label="Filter files"
                        className="w-44 rounded-md border border-border bg-surface py-1 pr-2 pl-7 text-xs text-text-primary outline-none transition-colors placeholder:text-text-muted focus:border-accent"
                      />
                    </div>
                  )}
                  <button
                    onClick={() => {
                      setState({ status: "loading" });
                      load();
                    }}
                    aria-label="Rescan folder"
                    title="Rescan folder"
                    className="grid h-7 w-7 place-items-center rounded-md border border-border bg-surface text-text-secondary transition-colors hover:border-accent hover:text-text-primary"
                  >
                    <RefreshCw
                      size={13}
                      className={state.status === "loading" ? "animate-spin" : ""}
                    />
                  </button>
                </div>
              </div>

              <div className="overflow-hidden rounded-xl border border-border bg-surface">
                {state.status === "loading" &&
                  [0, 1, 2].map((i) => (
                    <div
                      key={i}
                      className="flex items-center gap-3 border-b border-border-subtle px-4 py-3 last:border-b-0"
                    >
                      <div className="h-4 w-4 animate-pulse rounded bg-surface-hover" />
                      <div className="h-3 w-48 animate-pulse rounded bg-surface-hover" />
                    </div>
                  ))}

                {folder && files.length === 0 && (
                  <div className="flex flex-col items-center px-6 py-12 text-center">
                    <FileSpreadsheet size={22} className="text-text-muted" />
                    <div className="mt-3 text-sm font-medium text-text-primary">
                      No CSV files in this folder
                    </div>
                    <p className="mt-1 max-w-sm text-xs text-text-secondary">
                      Add CSV files to{" "}
                      <span className="font-mono">{folder.path ?? "the folder"}</span>{" "}
                      or point to a different folder, then rescan.
                    </p>
                  </div>
                )}

                {folder && files.length > 0 && filtered.length === 0 && (
                  <div className="px-4 py-8 text-center text-xs text-text-secondary">
                    No files match “{query}”.
                  </div>
                )}

                {filtered.map((name) => (
                  <div
                    key={name}
                    className="group flex items-center gap-3 border-b border-border-subtle px-4 py-2.5 transition-colors last:border-b-0 hover:bg-surface-hover"
                  >
                    <FileSpreadsheet
                      size={16}
                      strokeWidth={1.8}
                      className="shrink-0 text-text-muted transition-colors group-hover:text-accent"
                    />
                    <span className="min-w-0 flex-1 truncate font-mono text-xs text-text-primary">
                      {name}
                    </span>
                    <span className="rounded border border-border px-1.5 py-0.5 font-mono text-[10px] text-text-secondary">
                      {fileType(name)}
                    </span>
                    <button
                      onClick={() => ask(name)}
                      className="flex items-center gap-1 rounded-md px-2 py-1 text-xs text-text-secondary transition-colors hover:bg-background hover:text-accent focus-visible:ring-1 focus-visible:ring-accent focus-visible:outline-none"
                    >
                      Ask <ArrowUpRight size={12} />
                    </button>
                  </div>
                ))}
              </div>
            </section>
          </>
        )}
      </div>
    </div>
  );
}
