"use client";

import { useEffect } from "react";
import { Download, ExternalLink, X } from "lucide-react";
import {
  downloadUrl,
  formatCreated,
  viewUrl,
  type Artifact,
} from "@/lib/artifactsApi";
import TypeIcon from "./TypeIcon";

const actionClass =
  "flex items-center gap-1.5 rounded-md border border-border px-2.5 py-1.5 text-xs text-text-secondary transition-colors hover:border-accent hover:text-text-primary";

export default function ArtifactViewer({
  artifact,
  onClose,
}: {
  artifact: Artifact;
  onClose: () => void;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const url = viewUrl(artifact);

  return (
    <div
      className="fixed inset-0 z-40 grid place-items-center bg-black/50 p-6 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={artifact.title}
        onClick={(e) => e.stopPropagation()}
        className="animate-rise flex max-h-full w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-2xl"
      >
        <div className="flex items-center gap-3 border-b border-border-subtle px-4 py-3">
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-medium text-text-primary">
              {artifact.title}
            </div>
            <div className="mt-0.5 font-mono text-[11px] text-text-muted">
              {artifact.artifact_type} · {formatCreated(artifact.created_at)}
            </div>
          </div>

          {url && (
            <a href={url} target="_blank" rel="noreferrer" className={actionClass}>
              Open <ExternalLink size={12} />
            </a>
          )}
          <a href={downloadUrl(artifact.id)} className={actionClass}>
            Download <Download size={12} />
          </a>
          <button
            onClick={onClose}
            autoFocus
            aria-label="Close"
            className="grid h-8 w-8 place-items-center rounded-md text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
          >
            <X size={16} />
          </button>
        </div>

        {url ? (
          <iframe
            src={url}
            title={artifact.title}
            sandbox="allow-scripts"
            className="h-[70vh] w-full bg-white"
          />
        ) : (
          <div className="flex flex-col items-center gap-3 px-6 py-14 text-center">
            <TypeIcon
              type={artifact.artifact_type}
              size={28}
              strokeWidth={1.6}
              className="text-text-muted"
            />
            <div className="text-sm text-text-secondary">
              This file type can’t be previewed. Download it to open it.
            </div>
            <div className="max-w-full truncate font-mono text-[11px] text-text-muted">
              {artifact.file_path}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
