"use client";

import { useState } from "react";
import ProvidersSection from "@/components/settings/ProvidersSection";
import SystemPromptSection from "@/components/settings/SystemPromptSection";
import DataSourcesSection from "@/components/settings/DataSourcesSection";

const TABS = [
  { id: "providers", label: "Providers" },
  { id: "system-prompt", label: "System Prompt" },
  { id: "data-sources", label: "Data Sources" },
] as const;

type TabId = (typeof TABS)[number]["id"];

export default function SettingsPage() {
  const [active, setActive] = useState<TabId>("providers");

  return (
    <div className="flex h-full flex-col bg-background">
      <header className="border-b border-border px-6 py-4">
        <h1 className="text-lg font-semibold text-text-primary">Settings</h1>
      </header>

      <div className="flex flex-1 overflow-hidden">
        <nav className="w-48 shrink-0 border-r border-border p-3">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActive(tab.id)}
              className={`mb-1 w-full rounded-lg px-3 py-2 text-left text-sm transition-colors ${
                active === tab.id
                  ? "bg-surface-elevated text-text-primary"
                  : "text-text-secondary hover:bg-surface-hover hover:text-text-primary"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>

        <div className="flex-1 overflow-y-auto px-6 py-6">
          <div className="mx-auto max-w-xl">
            {active === "providers" && <ProvidersSection />}
            {active === "system-prompt" && <SystemPromptSection />}
            {active === "data-sources" && <DataSourcesSection />}
          </div>
        </div>
      </div>
    </div>
  );
}
