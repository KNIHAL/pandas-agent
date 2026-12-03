"use client";

import { useEffect, useState } from "react";
import { getSystemPrompt, updateSystemPrompt } from "@/lib/settingsApi";

export default function SystemPromptSection() {
  const [customInstructions, setCustomInstructions] = useState("");
  const [preview, setPreview] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    getSystemPrompt()
      .then((data) => {
        setCustomInstructions(data.custom_instructions);
        setPreview(data.resolved_preview);
      })
      .finally(() => setLoading(false));
  }, []);

  async function handleSave() {
    setSaving(true);
    try {
      const data = await updateSystemPrompt(customInstructions);
      setPreview(data.resolved_preview);
      setSaved(true);
      setTimeout(() => setSaved(false), 1500);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-sm font-semibold text-text-primary">System prompt</h2>
        <p className="mt-1 text-xs text-text-muted">
          Custom instructions for the agent&apos;s tone/behavior/rules. The list of your data
          sources (from the Data Sources tab) is appended automatically — you don&apos;t need
          to mention them here.
        </p>
      </div>

      {loading ? (
        <p className="text-xs text-text-muted">Loading…</p>
      ) : (
        <>
          <textarea
            value={customInstructions}
            onChange={(e) => setCustomInstructions(e.target.value)}
            rows={6}
            placeholder="e.g. Always show your reasoning before a conclusion. Prefer charts over tables."
            className="w-full resize-none rounded-lg border border-border bg-surface px-3 py-2 text-sm text-text-primary outline-none focus:border-accent/50"
          />

          <div className="flex items-center gap-3">
            <button
              onClick={handleSave}
              disabled={saving}
              className="rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-accent-foreground disabled:opacity-40"
            >
              {saving ? "Saving…" : "Save"}
            </button>
            {saved && <span className="text-xs text-accent">Saved</span>}
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-text-muted">
              Preview — what the agent actually receives
            </label>
            <pre className="whitespace-pre-wrap rounded-lg border border-border-subtle bg-surface-elevated px-3 py-2 text-xs text-text-secondary">
              {preview || "(empty)"}
            </pre>
          </div>
        </>
      )}
    </div>
  );
}
