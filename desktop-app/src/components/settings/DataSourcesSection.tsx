"use client";

import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import {
  createDataSource,
  deleteDataSource,
  listDataSources,
  type DataSourceMapping,
} from "@/lib/settingsApi";

export default function DataSourcesSection() {
  const [mappings, setMappings] = useState<DataSourceMapping[]>([]);
  const [loading, setLoading] = useState(true);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [source, setSource] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [dataTypeLabel, setDataTypeLabel] = useState("");
  const [description, setDescription] = useState("");

  async function refresh() {
    try {
      setMappings(await listDataSources());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load data sources");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    listDataSources()
      .then((data) => {
        if (active) {
          setMappings(data);
          setError(null);
        }
      })
      .catch((e) => {
        if (active) setError(e instanceof Error ? e.message : "Failed to load data sources");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleAdd() {
    if (!source.trim() || !displayName.trim() || !dataTypeLabel.trim()) return;
    try {
      await createDataSource({
        source: source.trim(),
        display_name: displayName.trim(),
        data_type_label: dataTypeLabel.trim(),
        description: description.trim() || undefined,
      });
      setSource("");
      setDisplayName("");
      setDataTypeLabel("");
      setDescription("");
      setAdding(false);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to add data source");
    }
  }

  async function handleDelete(id: number) {
    await deleteDataSource(id);
    await refresh();
  }

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-sm font-semibold text-text-primary">Data source mapping</h2>
        <p className="mt-1 text-xs text-text-muted">
          Tell the agent what each connected data source means, so it knows where to look
          when you ask about a topic — e.g. Shopify → revenue, Postgres-main → churn.
        </p>
      </div>

      {error && <p className="text-xs text-red-400">{error}</p>}

      {loading ? (
        <p className="text-xs text-text-muted">Loading…</p>
      ) : (
        <div className="space-y-2">
          {mappings.length === 0 && (
            <p className="text-xs text-text-muted">No data sources mapped yet.</p>
          )}

          {mappings.map((m) => (
            <div
              key={m.id}
              className="flex items-center justify-between rounded-lg border border-border bg-surface px-3 py-2.5"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="truncate text-sm font-medium text-text-primary">
                    {m.display_name}
                  </span>
                  <span className="rounded-full bg-accent/15 px-2 py-0.5 text-[10px] font-medium text-accent">
                    {m.data_type_label}
                  </span>
                </div>
                <div className="mt-0.5 text-xs text-text-muted">
                  source: {m.source}
                  {m.description ? ` · ${m.description}` : ""}
                </div>
              </div>

              <button
                onClick={() => handleDelete(m.id)}
                title="Remove"
                className="shrink-0 rounded-md p-1.5 text-text-muted hover:bg-surface-hover hover:text-red-400"
              >
                <Trash2 size={15} strokeWidth={1.8} />
              </button>
            </div>
          ))}
        </div>
      )}

      {!adding ? (
        <button
          onClick={() => setAdding(true)}
          className="flex items-center gap-2 rounded-lg border border-dashed border-border px-3 py-2 text-xs font-medium text-text-secondary hover:border-accent/40 hover:text-accent"
        >
          <Plus size={14} strokeWidth={2} />
          Map a data source
        </button>
      ) : (
        <div className="space-y-3 rounded-lg border border-border bg-surface p-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-text-muted">
              Connector source name <span className="text-text-muted/70">(as registered, e.g. &quot;shopify&quot;)</span>
            </label>
            <input
              value={source}
              onChange={(e) => setSource(e.target.value)}
              placeholder="shopify"
              className="w-full rounded-md border border-border bg-transparent px-2 py-1.5 text-sm text-text-primary"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-text-muted">Display name</label>
            <input
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Shopify Store"
              className="w-full rounded-md border border-border bg-transparent px-2 py-1.5 text-sm text-text-primary"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-text-muted">
              Data type label <span className="text-text-muted/70">(what this represents)</span>
            </label>
            <input
              value={dataTypeLabel}
              onChange={(e) => setDataTypeLabel(e.target.value)}
              placeholder="revenue"
              className="w-full rounded-md border border-border bg-transparent px-2 py-1.5 text-sm text-text-primary"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-text-muted">
              Description <span className="text-text-muted/70">(optional)</span>
            </label>
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Order-level revenue from the Shopify storefront"
              className="w-full rounded-md border border-border bg-transparent px-2 py-1.5 text-sm text-text-primary"
            />
          </div>

          <div className="flex justify-end gap-2 pt-1">
            <button
              onClick={() => setAdding(false)}
              className="rounded-md px-3 py-1.5 text-sm text-text-secondary hover:bg-surface-hover"
            >
              Cancel
            </button>
            <button
              onClick={handleAdd}
              disabled={!source.trim() || !displayName.trim() || !dataTypeLabel.trim()}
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
