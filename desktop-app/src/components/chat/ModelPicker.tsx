"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Check, ChevronUp, Cpu } from "lucide-react";
import type { ProviderConfig } from "@/lib/settingsApi";

/**
 * Lists the models configured in Settings. Picking one makes it the default
 * provider, which is what the runtime uses for the next question.
 */
export default function ModelPicker({
  providers,
  onSelect,
  disabled,
}: {
  providers: ProviderConfig[];
  onSelect: (id: number) => void;
  disabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (providers.length === 0) {
    return (
      <Link
        href="/settings"
        className="rounded-lg px-2 py-1.5 font-mono text-[11px] text-accent transition-colors hover:bg-surface-hover"
      >
        Connect a model
      </Link>
    );
  }

  const active = providers.find((p) => p.is_default);

  return (
    <div ref={rootRef} className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="flex items-center gap-1.5 rounded-lg px-2 py-1.5 font-mono text-[11px] text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary focus-visible:ring-1 focus-visible:ring-accent focus-visible:outline-none disabled:opacity-50"
      >
        <Cpu size={13} />
        <span className="max-w-[180px] truncate">
          {active ? active.display_label : "Select model"}
        </span>
        <ChevronUp
          size={12}
          className={`transition-transform duration-200 ${open ? "" : "rotate-180"}`}
        />
      </button>

      {open && (
        <div
          role="listbox"
          className="animate-rise absolute bottom-full left-0 z-20 mb-2 w-72 overflow-hidden rounded-xl border border-border bg-surface-elevated shadow-lg"
        >
          {providers.map((p) => (
            <button
              key={p.id}
              role="option"
              aria-selected={p.is_default}
              onClick={() => {
                setOpen(false);
                if (!p.is_default) onSelect(p.id);
              }}
              className="flex w-full items-center gap-2 px-3 py-2 text-left transition-colors hover:bg-surface-hover"
            >
              <div className="min-w-0 flex-1">
                <div className="truncate text-xs text-text-primary">{p.display_label}</div>
                <div className="truncate font-mono text-[10px] text-text-muted">
                  {p.provider_name} · {p.model_name}
                </div>
              </div>
              {p.is_default && <Check size={13} className="shrink-0 text-accent" />}
            </button>
          ))}
          <Link
            href="/settings"
            className="block border-t border-border-subtle px-3 py-2 text-[11px] text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary"
          >
            Manage models…
          </Link>
        </div>
      )}
    </div>
  );
}
