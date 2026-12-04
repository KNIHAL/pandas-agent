"use client";

import { Moon, Sun } from "lucide-react";

function toggleTheme() {
  const root = document.documentElement;
  const next = root.dataset.theme === "dark" ? "light" : "dark";
  root.dataset.theme = next;
  try {
    localStorage.setItem("causly-theme", next);
  } catch {
    /* storage unavailable: theme still applies for this session */
  }
}

export default function ThemeToggle() {
  return (
    <button
      onClick={toggleTheme}
      aria-label="Toggle theme"
      className="flex w-full items-center rounded-lg text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary focus:outline-none focus-visible:ring-1 focus-visible:ring-accent"
    >
      <span className="grid h-10 w-10 shrink-0 place-items-center">
        <Moon size={17} strokeWidth={1.8} className="block dark:hidden" />
        <Sun size={17} strokeWidth={1.8} className="hidden dark:block" />
      </span>
      <span className="whitespace-nowrap text-sm opacity-0 transition-opacity duration-200 group-hover/rail:opacity-100 group-hover/rail:delay-100">
        <span className="dark:hidden">Dark mode</span>
        <span className="hidden dark:inline">Light mode</span>
      </span>
    </button>
  );
}
