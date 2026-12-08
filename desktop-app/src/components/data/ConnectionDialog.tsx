"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertCircle, ArrowLeft, Search, X } from "lucide-react";
import {
  saveConnection,
  type Connection,
  type ConnectionField,
  type ConnectionTypeInfo,
} from "@/lib/connectionsApi";
import { describeError } from "@/lib/dataApi";

const inputClass =
  "w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-text-primary outline-none transition-colors placeholder:text-text-muted focus:border-accent disabled:opacity-50";

function initialValues(type: ConnectionTypeInfo, saved?: Connection): Record<string, string> {
  return Object.fromEntries(
    type.fields.map((f) => [f.name, saved?.params[f.name] ?? f.default ?? ""]),
  );
}

function FieldInput({
  field,
  value,
  disabled,
  onChange,
}: {
  field: ConnectionField;
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
}) {
  const id = `conn-${field.name}`;

  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs font-medium text-text-secondary">
        {field.label}
        {field.required && <span className="text-accent"> *</span>}
      </label>
      {field.kind === "select" ? (
        <select
          id={id}
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          className={inputClass}
        >
          {(field.options ?? []).map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </select>
      ) : (
        <input
          id={id}
          type={field.kind === "secret" ? "password" : "text"}
          value={value}
          disabled={disabled}
          autoComplete="off"
          spellCheck={false}
          onChange={(e) => onChange(e.target.value)}
          className={`${inputClass} ${field.kind !== "text" ? "font-mono text-xs" : ""}`}
        />
      )}
      {field.help && <p className="mt-1 text-[11px] text-text-muted">{field.help}</p>}
    </div>
  );
}

export default function ConnectionDialog({
  types,
  editing,
  onClose,
  onSaved,
}: {
  types: ConnectionTypeInfo[];
  /** A saved connection to edit; omit to add a new one. */
  editing?: Connection;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [typeId, setTypeId] = useState<string | null>(editing?.type ?? null);
  const [values, setValues] = useState<Record<string, string>>(() => {
    const type = types.find((t) => t.id === editing?.type);
    return type ? initialValues(type, editing) : {};
  });
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onClose]);

  const type = types.find((t) => t.id === typeId) ?? null;
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q
      ? types.filter((t) => `${t.label} ${t.description}`.toLowerCase().includes(q))
      : types;
  }, [types, query]);

  async function submit() {
    if (!type || busy) return;
    setBusy(true);
    setError(null);
    try {
      await saveConnection(type.id, values);
      onSaved();
      onClose();
    } catch (e) {
      setError(describeError(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-40 grid place-items-center bg-black/50 p-6 backdrop-blur-sm"
      onClick={() => !busy && onClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={type ? `Connect ${type.label}` : "Add a connection"}
        onClick={(e) => e.stopPropagation()}
        className="animate-rise flex max-h-full w-full max-w-lg flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-2xl"
      >
        <div className="flex items-center gap-2 border-b border-border-subtle px-4 py-3">
          {type && !editing && (
            <button
              onClick={() => {
                setTypeId(null);
                setError(null);
              }}
              disabled={busy}
              aria-label="Back"
              className="grid h-7 w-7 place-items-center rounded-md text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary disabled:opacity-40"
            >
              <ArrowLeft size={15} />
            </button>
          )}
          <div className="min-w-0 flex-1 text-sm font-medium text-text-primary">
            {type ? (editing ? `Edit ${type.label}` : `Connect ${type.label}`) : "Add a connection"}
          </div>
          <button
            onClick={onClose}
            disabled={busy}
            aria-label="Close"
            className="grid h-7 w-7 place-items-center rounded-md text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary disabled:opacity-40"
          >
            <X size={15} />
          </button>
        </div>

        {!type && (
          <div className="overflow-y-auto p-4">
            <div className="relative">
              <Search
                size={14}
                className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-text-muted"
              />
              <input
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search databases and apps"
                aria-label="Search connection types"
                className={`${inputClass} pl-9`}
              />
            </div>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {filtered.map((t) => (
                <button
                  key={t.id}
                  onClick={() => {
                    setTypeId(t.id);
                    setValues(initialValues(t));
                  }}
                  className="rounded-xl border border-border bg-background px-3 py-2.5 text-left transition-colors hover:border-accent"
                >
                  <div className="text-sm font-medium text-text-primary">{t.label}</div>
                  <div className="mt-0.5 text-[11px] text-text-muted">{t.description}</div>
                </button>
              ))}
              {filtered.length === 0 && (
                <div className="col-span-full py-6 text-center text-xs text-text-secondary">
                  Nothing matches “{query}”.
                </div>
              )}
            </div>
          </div>
        )}

        {type && (
          <form
            className="flex min-h-0 flex-col"
            onSubmit={(e) => {
              e.preventDefault();
              submit();
            }}
          >
            <div className="space-y-3 overflow-y-auto p-4">
              {type.fields.map((f) => (
                <FieldInput
                  key={f.name}
                  field={f}
                  value={values[f.name] ?? ""}
                  disabled={busy}
                  onChange={(v) => setValues((cur) => ({ ...cur, [f.name]: v }))}
                />
              ))}
              {error && (
                <div
                  role="alert"
                  className="flex items-start gap-2 rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger"
                >
                  <AlertCircle size={13} className="mt-0.5 shrink-0" />
                  <span className="min-w-0 break-words">{error}</span>
                </div>
              )}
            </div>
            <div className="flex items-center justify-between gap-3 border-t border-border-subtle px-4 py-3">
              <p className="text-[11px] text-text-muted">
                Details are tested before they are saved, and stay on this computer.
              </p>
              <div className="flex shrink-0 gap-2">
                <button
                  type="button"
                  onClick={onClose}
                  disabled={busy}
                  className="rounded-lg border border-border px-3 py-2 text-xs text-text-secondary transition-colors hover:text-text-primary disabled:opacity-40"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={busy}
                  className="rounded-lg bg-accent px-4 py-2 text-xs font-medium text-accent-foreground transition-all hover:brightness-110 active:scale-95 disabled:opacity-60"
                >
                  {busy ? "Connecting…" : editing ? "Save" : "Connect"}
                </button>
              </div>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
