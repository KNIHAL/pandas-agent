import { AlertCircle, X } from "lucide-react";
import type { UploadState } from "@/lib/useFileUpload";

export default function UploadStatus({
  state,
  onReplace,
  onDismiss,
}: {
  state: UploadState;
  onReplace: () => void;
  onDismiss: () => void;
}) {
  if (state.status === "idle") return null;

  if (state.status === "uploading") {
    return (
      <div className="px-2 py-1.5" role="status">
        <div className="flex items-center justify-between font-mono text-[11px] text-text-secondary">
          <span className="truncate">Uploading {state.name}</span>
          <span className="tabular-nums">{state.percent}%</span>
        </div>
        <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-surface-hover">
          <div
            className="h-full rounded-full bg-accent transition-[width] duration-150"
            style={{ width: `${state.percent}%` }}
          />
        </div>
      </div>
    );
  }

  if (state.status === "conflict") {
    return (
      <div className="flex items-center gap-2 px-2 py-1.5 text-xs text-text-secondary" role="alert">
        <span className="min-w-0 flex-1 truncate">
          <span className="font-mono text-text-primary">{state.file.name}</span> already exists.
        </span>
        <button
          onClick={onReplace}
          className="rounded-md bg-accent px-2 py-1 font-medium text-accent-foreground transition-all hover:brightness-110"
        >
          Replace
        </button>
        <button
          onClick={onDismiss}
          className="rounded-md border border-border px-2 py-1 transition-colors hover:text-text-primary"
        >
          Cancel
        </button>
      </div>
    );
  }

  return (
    <div className="flex items-start gap-2 px-2 py-1.5 text-xs text-danger" role="alert">
      <AlertCircle size={13} className="mt-0.5 shrink-0" />
      <span className="min-w-0 flex-1">{state.message}</span>
      <button onClick={onDismiss} aria-label="Dismiss" className="shrink-0 hover:opacity-70">
        <X size={13} />
      </button>
    </div>
  );
}
