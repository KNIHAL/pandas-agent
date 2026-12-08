"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowUpRight,
  ChevronRight,
  FileSpreadsheet,
  FolderOpen,
  RefreshCw,
  Search,
  Upload,
} from "lucide-react";
import {
  askAboutFilePrompt,
  describeError,
  listDataFiles,
  previewFile,
  setDataFolder,
  type DataFileList,
  type FilePreview,
  type UploadResult,
} from "@/lib/dataApi";
import { formatBytes, formatModified } from "@/lib/format";
import { isTauri, pickFolder } from "@/lib/tauri";
import { useFileUpload } from "@/lib/useFileUpload";
import ConnectionsSection from "./ConnectionsSection";
import PreviewTable from "./PreviewTable";
import UploadStatus from "./UploadStatus";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; data: DataFileList };

type PreviewState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; data: FilePreview };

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
  const [openEntity, setOpenEntity] = useState<string | null>(null);
  const [previews, setPreviews] = useState<Record<string, PreviewState>>({});
  const [savedName, setSavedName] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const dragDepth = useRef(0);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const load = useCallback(() => {
    listDataFiles()
      .then((data) => {
        setState({ status: "ready", data });
        setDraft(data.path);
      })
      .catch((e) => setState({ status: "error", message: describeError(e) }));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleSaved = useCallback((r: UploadResult) => {
    setState({ status: "ready", data: { path: r.path, files: r.files } });
    setPreviews({});
    setOpenEntity(null);
    setQuery("");
    setSavedName(r.saved);
  }, []);

  const upload = useFileUpload(handleSaved);

  const data = state.status === "ready" ? state.data : null;
  const files = useMemo(() => data?.files ?? [], [data]);
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? files.filter((f) => f.entity.toLowerCase().includes(q)) : files;
  }, [files, query]);
  const fileCount = useMemo(() => new Set(files.map((f) => f.name)).size, [files]);

  const dirty = draft.trim() !== (data?.path ?? "");

  async function apply(chosen?: string) {
    const path = (chosen ?? draft).trim();
    if (!path || saving || path === (data?.path ?? "")) return;
    setSaving(true);
    setSaveError(null);
    try {
      await setDataFolder(path);
      const next = await listDataFiles();
      setState({ status: "ready", data: next });
      setDraft(next.path);
      setPreviews({});
      setOpenEntity(null);
      setQuery("");
      setSavedName(null);
    } catch (e) {
      setSaveError(describeError(e));
    } finally {
      setSaving(false);
    }
  }

  async function browse() {
    try {
      const picked = await pickFolder();
      if (picked) {
        setDraft(picked);
        await apply(picked);
      }
    } catch (e) {
      setSaveError(describeError(e));
    }
  }

  function togglePreview(entity: string) {
    if (openEntity === entity) {
      setOpenEntity(null);
      return;
    }
    setOpenEntity(entity);
    if (previews[entity]?.status === "ready") return;

    setPreviews((p) => ({ ...p, [entity]: { status: "loading" } }));
    previewFile(entity)
      .then((preview) =>
        setPreviews((p) => ({ ...p, [entity]: { status: "ready", data: preview } })),
      )
      .catch((e) =>
        setPreviews((p) => ({ ...p, [entity]: { status: "error", message: describeError(e) } })),
      );
  }

  function ask(entity: string) {
    router.push(`/?ask=${encodeURIComponent(askAboutFilePrompt(entity))}`);
  }

  const hasFiles = (e: React.DragEvent) => e.dataTransfer.types.includes("Files");

  return (
    <div
      className="relative h-full bg-background"
      onDragEnter={(e) => {
        if (!hasFiles(e)) return;
        dragDepth.current += 1;
        setDragging(true);
      }}
      onDragLeave={(e) => {
        if (!hasFiles(e)) return;
        dragDepth.current = Math.max(0, dragDepth.current - 1);
        if (dragDepth.current === 0) setDragging(false);
      }}
      onDragOver={(e) => {
        if (hasFiles(e)) e.preventDefault();
      }}
      onDrop={(e) => {
        if (!hasFiles(e)) return;
        e.preventDefault();
        dragDepth.current = 0;
        setDragging(false);
        const file = e.dataTransfer.files[0];
        if (file) upload.start(file);
      }}
    >
      <div className="h-full overflow-y-auto">
        <div className="mx-auto w-full max-w-3xl px-6 py-10">
          <div className="animate-rise flex items-end justify-between gap-4">
            <div>
              <h1 className="font-display text-4xl text-text-primary">Data</h1>
              <p className="mt-2 text-sm text-text-secondary">
                The analyst can only read files inside this folder.
              </p>
            </div>
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={upload.state.status === "uploading" || state.status !== "ready"}
              className="flex items-center gap-1.5 rounded-lg bg-accent px-3.5 py-2 text-xs font-medium text-accent-foreground transition-all hover:brightness-110 active:scale-95 disabled:opacity-30 disabled:hover:brightness-100"
            >
              <Upload size={14} /> Upload file
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,.xlsx,.xls"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) upload.start(file);
                e.target.value = "";
              }}
            />
          </div>

          {upload.state.status !== "idle" && (
            <div className="animate-rise mt-4 rounded-xl border border-border bg-surface">
              <UploadStatus
                state={upload.state}
                onReplace={upload.replace}
                onDismiss={upload.dismiss}
              />
            </div>
          )}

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
                  {isTauri() && (
                    <button
                      type="button"
                      onClick={browse}
                      disabled={saving || state.status === "loading"}
                      className="rounded-lg border border-border bg-surface-elevated px-4 py-2 text-xs font-medium text-text-primary transition-colors hover:border-accent disabled:opacity-30 disabled:hover:border-border"
                    >
                      Browse…
                    </button>
                  )}
                  <button
                    type="submit"
                    disabled={!dirty || !draft.trim() || saving}
                    className="rounded-lg border border-border bg-surface-elevated px-4 py-2 text-xs font-medium text-text-primary transition-colors hover:border-accent disabled:opacity-30 disabled:hover:border-border"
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
              <section className="animate-rise mt-6" style={{ animationDelay: "120ms" }}>
                <div className="mb-2 flex items-center justify-between gap-3">
                  <div className="flex items-baseline gap-2">
                    <Label>Files</Label>
                    {data && (
                      <span className="font-mono text-[10px] text-text-muted">{fileCount}</span>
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
                        setPreviews({});
                        setOpenEntity(null);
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

                  {data && files.length === 0 && (
                    <div className="flex flex-col items-center px-6 py-12 text-center">
                      <FileSpreadsheet size={22} className="text-text-muted" />
                      <div className="mt-3 text-sm font-medium text-text-primary">
                        No CSV or Excel files in this folder
                      </div>
                      <p className="mt-1 max-w-sm text-xs text-text-secondary">
                        Upload a file here, drop one onto this page, or point to a different
                        folder.
                      </p>
                    </div>
                  )}

                  {data && files.length > 0 && filtered.length === 0 && (
                    <div className="px-4 py-8 text-center text-xs text-text-secondary">
                      No files match “{query}”.
                    </div>
                  )}

                  {filtered.map((f) => {
                    const open = openEntity === f.entity;
                    const preview = previews[f.entity];
                    const fresh = savedName !== null && f.name === savedName;

                    return (
                      <div
                        key={f.entity}
                        className="border-b border-border-subtle last:border-b-0"
                      >
                        <div
                          className={`group flex items-center gap-3 px-4 py-2.5 transition-colors hover:bg-surface-hover ${
                            fresh ? "bg-accent/5" : ""
                          }`}
                        >
                          <button
                            onClick={() => togglePreview(f.entity)}
                            aria-expanded={open}
                            aria-label={`Preview ${f.entity}`}
                            className="flex min-w-0 flex-1 items-center gap-3 text-left focus-visible:outline-none"
                          >
                            <ChevronRight
                              size={13}
                              className={`shrink-0 text-text-muted transition-transform duration-200 ${open ? "rotate-90" : ""}`}
                            />
                            <FileSpreadsheet
                              size={16}
                              strokeWidth={1.8}
                              className="shrink-0 text-text-muted transition-colors group-hover:text-accent"
                            />
                            <span className="truncate font-mono text-xs text-text-primary">
                              {f.name}
                            </span>
                            {f.sheet && (
                              <span className="shrink-0 rounded bg-surface-hover px-1.5 py-0.5 font-mono text-[10px] text-text-secondary">
                                {f.sheet}
                              </span>
                            )}
                          </button>

                          <span className="shrink-0 rounded border border-border px-1.5 py-0.5 font-mono text-[10px] text-text-secondary uppercase">
                            {f.kind === "excel" ? "xlsx" : "csv"}
                          </span>
                          <span className="hidden w-16 shrink-0 text-right font-mono text-[11px] text-text-muted tabular-nums sm:block">
                            {formatBytes(f.size_bytes)}
                          </span>
                          <span className="hidden w-24 shrink-0 text-right font-mono text-[11px] text-text-muted md:block">
                            {formatModified(f.modified)}
                          </span>
                          <button
                            onClick={() => ask(f.entity)}
                            className="flex shrink-0 items-center gap-1 rounded-md px-2 py-1 text-xs text-text-secondary transition-colors hover:bg-background hover:text-accent focus-visible:ring-1 focus-visible:ring-accent focus-visible:outline-none"
                          >
                            Ask <ArrowUpRight size={12} />
                          </button>
                        </div>

                        {open && (
                          <div className="animate-rise border-t border-border-subtle bg-background px-4 py-3">
                            {(!preview || preview.status === "loading") && (
                              <div className="h-24 animate-pulse rounded-lg bg-surface-hover" />
                            )}
                            {preview?.status === "error" && (
                              <div className="flex items-start gap-2 text-xs text-danger">
                                <AlertCircle size={13} className="mt-0.5 shrink-0" />
                                {preview.message}
                              </div>
                            )}
                            {preview?.status === "ready" && <PreviewTable data={preview.data} />}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>
            </>
          )}

          <ConnectionsSection />
        </div>
      </div>

      {dragging && (
        <div className="pointer-events-none absolute inset-3 z-10 grid place-items-center rounded-2xl border-2 border-dashed border-accent bg-background/80 backdrop-blur-sm">
          <div className="text-center">
            <Upload size={26} className="mx-auto text-accent" />
            <div className="mt-2 text-sm font-medium text-text-primary">
              Drop to upload to the data folder
            </div>
            <div className="mt-1 font-mono text-[11px] text-text-muted">.csv · .xlsx · .xls</div>
          </div>
        </div>
      )}
    </div>
  );
}
