"use client";

import { usePathname, useRouter } from "next/navigation";
import { SidebarItem } from "./SidebarItem";
import ThemeToggle from "./ThemeToggle";
import {
  sidebarItems,
  sidebarBottomItems,
  newAnalysis,
} from "./sidebar-config";

export const NEW_ANALYSIS_EVENT = "causly:new-analysis";

/**
 * Slim icon rail that expands over the content on hover (the content
 * never shifts, so there is no layout jump).
 */
export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();

  // On other pages there is no chat mounted to clear: open a fresh one.
  const startNewAnalysis = () => {
    if (pathname === "/") window.dispatchEvent(new Event(NEW_ANALYSIS_EVENT));
    else router.push("/");
  };

  return (
    <div className="relative w-16 shrink-0">
      <aside
        className="group/rail absolute inset-y-0 left-0 z-30 flex w-16 flex-col overflow-hidden
          border-r border-border bg-surface
          transition-[width,box-shadow] duration-300 ease-[cubic-bezier(0.2,0.7,0.2,1)]
          hover:w-60 hover:shadow-[8px_0_32px_-12px_rgba(0,0,0,0.25)]"
      >
        {/* Brand */}
        <div className="flex h-16 shrink-0 items-center gap-3 px-3">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-text-primary font-display text-xl leading-none text-background">
            C
          </span>
        </div>

        <nav className="flex flex-1 flex-col gap-1 p-3">
          <SidebarItem
            primary
            label={newAnalysis.label}
            icon={newAnalysis.icon}
            onClick={startNewAnalysis}
          />

          <div className="mt-3 space-y-1">
            {sidebarItems.map((item) => (
              <SidebarItem key={item.label} {...item} />
            ))}
          </div>
        </nav>

        <div className="shrink-0 space-y-1 border-t border-border p-3">
          {sidebarBottomItems.map((item) => (
            <SidebarItem key={item.label} {...item} />
          ))}
          <ThemeToggle />
        </div>
      </aside>
    </div>
  );
}
