"use client";

import { useState } from "react";
import { ChevronLeft } from "lucide-react";
import { SidebarItem } from "./SidebarItem";
import {
    sidebarItems,
    sidebarBottomItems,
    newAnalysis,
} from "./sidebar-config";

export function Sidebar() {
    const [collapsed, setCollapsed] = useState(false);
    const NewIcon = newAnalysis.icon;

    return (
        <aside
            className={`flex h-screen shrink-0 flex-col border-r border-border
        bg-surface transition-[width] duration-200 ease-out
        ${collapsed ? "w-16" : "w-60"}`}
        >
            {/* Header */}
            <div
                className={`relative flex h-16 shrink-0 items-center border-b border-border
          ${collapsed ? "justify-center" : "px-4"}`}
            >
                {!collapsed && (
                    <span className="text-[17px] font-semibold tracking-tight text-text-primary">
                        Pandas
                    </span>
                )}

                {collapsed && (
                    <span
                        className="flex h-8 w-8 items-center justify-center rounded-lg
              bg-surface-elevated text-sm font-bold text-accent"
                    >
                        P
                    </span>
                )}

                <button
                    onClick={() => setCollapsed((value) => !value)}
                    className={`absolute rounded-md p-1.5 text-text-muted
            transition-colors hover:bg-surface-hover hover:text-text-primary
            focus:outline-none focus:ring-1 focus:ring-accent/40
            ${collapsed ? "right-1/2 translate-x-1/2" : "right-3"}`}
                    title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                    aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                >
                    <ChevronLeft
                        size={17}
                        strokeWidth={1.8}
                        className={`transition-transform duration-200 ${collapsed ? "rotate-180" : ""
                            }`}
                    />
                </button>
            </div>

            {/* Main navigation */}
            <nav className="flex flex-1 flex-col gap-2 overflow-hidden p-3">
                <button
                    className={`group flex w-full shrink-0 items-center rounded-lg
            bg-accent px-3 py-2.5 text-sm font-medium
            text-accent-foreground shadow-sm
            transition-all duration-150
            hover:brightness-105 active:scale-[0.98]
            focus:outline-none focus:ring-2 focus:ring-accent/30
            ${collapsed ? "justify-center" : "gap-3"}`}
                    title={collapsed ? newAnalysis.label : undefined}
                >
                    <NewIcon size={18} strokeWidth={2} />
                    {!collapsed && <span>{newAnalysis.label}</span>}
                </button>

                <div className="mt-1 space-y-1">
                    {sidebarItems.map((item) => (
                        <SidebarItem
                            key={item.label}
                            {...item}
                            collapsed={collapsed}
                        />
                    ))}
                </div>
            </nav>

            {/* Bottom navigation */}
            <div className="shrink-0 space-y-1 border-t border-border p-3">
                {sidebarBottomItems.map((item) => (
                    <SidebarItem
                        key={item.label}
                        {...item}
                        collapsed={collapsed}
                    />
                ))}
            </div>
        </aside>
    );
}