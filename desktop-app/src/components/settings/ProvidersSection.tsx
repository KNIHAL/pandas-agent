"use client";

import { useEffect, useState } from "react";
import { Plus, Star, Trash2 } from "lucide-react";
import {
  createProvider,
  deleteProvider,
  listProviders,
  updateProvider,
  type ProviderConfig,
} from "@/lib/settingsApi";

const PROVIDER_OPTIONS = [
  { value: "claude", label: "Claude (Anthropic)", defaultModel: "claude-sonnet-4-6" },
  { value: "gemini", label: "Gemini (Google)", defaultModel: "gemini-2.0-flash" },
  { value: "groq", label: "Groq", defaultModel: "openai/gpt-oss-120b" },
];

export default function ProvidersSection() {
  const [providers, setProviders] = useState<ProviderConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [providerName, setProviderName] = useState(PROVIDER_OPTIONS[0].value);
  const [apiKey, setApiKey] = useState("");
  const [modelName, setModelName] = useState(PROVIDER_OPTIONS[0].defaultModel);
  const [displayLabel, setDisplayLabel] = useState("");

  async function refresh() {
    try {
      setProviders(await listProviders());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load providers");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    listProviders()
      .then((data) => {
        if (active) {
          setProviders(data);
          setError(null);
        }
      })
      .catch((e) => {
        if (active) setError(e instanceof Error ? e.message : "Failed to load providers");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleAdd() {
    if (!apiKey.trim() || !displayLabel.trim()) return;
    try {
      await createProvider({
        provider_name: providerName,
        api_key: apiKey.trim(),
        model_name: modelName.trim(),
        display_label: displayLabel.trim(),
        is_default: providers.length === 0, // first one added becomes default automatically
      });
      setApiKey("");
      setDisplayLabel("");
      setAdding(false);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to add provider");
    }
  }

  async function handleSetDefault(id: number) {
    await updateProvider(id, { is_default: true });
    await refresh();
  }

  async function handleDelete(id: number) {
    await deleteProvider(id);
    await refresh();
  }

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-sm font-semibold text-text-primary">Providers &amp; models</h2>
        <p className="mt-1 text-xs text-text-muted">
          Add as many providers/models as you want. Pick one as default, or choose a
          different connected model per conversation from the chatbox.
        </p>
      </div>

      {error && <p className="text-xs text-danger">{error}</p>}

      {loading ? (
        <p className="text-xs text-text-muted">Loading…</p>
      ) : (
        <div className="space-y-2">
          {providers.length === 0 && (
            <p className="text-xs text-text-muted">No providers connected yet.</p>
          )}

          {providers.map((p) => (
            <div
              key={p.id}
              className="flex items-center justify-between rounded-lg border border-border bg-surface px-3 py-2.5"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="truncate text-sm font-medium text-text-primary">
                    {p.display_label}
                  </span>
                  {p.is_default && (
                    <span className="rounded-full bg-accent/55 px-2 py-0.5 text-[10px] font-medium text-accent">
                      Default
                    </span>
                  )}
                </div>
                <div className="mt-0.5 text-xs text-text-muted">
                  {p.provider_name} · {p.model_name} · {p.api_key}
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-1">
                {!p.is_default && (
                  <button
                    onClick={() => handleSetDefault(p.id)}
                    title="Make default"
                    className="rounded-md p-1.5 text-text-muted hover:bg-surface-hover hover:text-accent"
                  >
                    <Star size={15} strokeWidth={1.8} />
                  </button>
                )}
                <button
                  onClick={() => handleDelete(p.id)}
                  title="Remove"
                  className="rounded-md p-1.5 text-text-muted hover:bg-surface-hover hover:text-danger"
                >
                  <Trash2 size={15} strokeWidth={1.8} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {!adding ? (
        <button
          onClick={() => setAdding(true)}
          className="flex items-center gap-2 rounded-lg border border-dashed border-border px-3 py-2 text-xs font-medium text-text-secondary hover:border-accent/80 hover:text-accent"
        >
          <Plus size={14} strokeWidth={2} />
          Add provider
        </button>
      ) : (
        <div className="space-y-3 rounded-lg border border-border bg-surface p-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-text-muted">Provider</label>
            <select
              value={providerName}
              onChange={(e) => {
                const opt = PROVIDER_OPTIONS.find((o) => o.value === e.target.value)!;
                setProviderName(opt.value);
                setModelName(opt.defaultModel);
              }}
              className="w-full rounded-md border border-border bg-transparent px-2 py-1.5 text-sm text-text-primary"
            >
              {PROVIDER_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-text-muted">
              Label <span className="text-text-muted/70">(shown in chatbox, e.g. &quot;Fast&quot;)</span>
            </label>
            <input
              value={displayLabel}
              onChange={(e) => setDisplayLabel(e.target.value)}
              placeholder="e.g. Fast, Smart, Groq-70b"
              className="w-full rounded-md border border-border bg-transparent px-2 py-1.5 text-sm text-text-primary"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-text-muted">API key</label>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="sk-…"
              className="w-full rounded-md border border-border bg-transparent px-2 py-1.5 text-sm text-text-primary"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-text-muted">Model</label>
            <input
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
              className="w-full rounded-md border border-border bg-transparent px-2 py-1.5 text-sm text-text-primary"
            />
          </div>

          <p className="text-xs text-text-muted">
            Your key stays on this device and is sent only to your local Causly Analyst process.
          </p>

          <div className="flex justify-end gap-2 pt-1">
            <button
              onClick={() => setAdding(false)}
              className="rounded-md px-3 py-1.5 text-sm text-text-secondary hover:bg-surface-hover"
            >
              Cancel
            </button>
            <button
              onClick={handleAdd}
              disabled={!apiKey.trim() || !displayLabel.trim()}
              className="rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-accent-foreground disabled:opacity-40"
            >
              Save
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
