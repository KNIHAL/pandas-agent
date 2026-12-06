"use client";

import { useEffect, useState } from "react";
import { setRuntimeToken } from "@/lib/runtime";
import { fetchRuntimeToken, isTauri } from "@/lib/tauri";

/**
 * Holds the app back until it can talk to the runtime. In the desktop app that means
 * fetching this launch's access token from the shell; in a browser there is nothing to
 * wait for. Every request needs the token, so nothing may render (and fetch) before it.
 */
export default function RuntimeBoot({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<"booting" | "ready" | "failed">("booting");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        if (isTauri()) setRuntimeToken(await fetchRuntimeToken());
        if (!cancelled) setState("ready");
      } catch {
        if (!cancelled) setState("failed");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (state === "ready") return <>{children}</>;

  return (
    <div className="grid h-full w-full place-items-center bg-background">
      <div className="text-center">
        <span
          className={`mx-auto grid h-12 w-12 place-items-center rounded-xl bg-text-primary font-display text-2xl leading-none text-background ${
            state === "booting" ? "pulse-ring" : ""
          }`}
        >
          C
        </span>
        {state === "failed" && (
          <p role="alert" className="mt-4 max-w-xs text-sm text-text-secondary">
            Couldn’t start the analysis engine. Close the app and open it again.
          </p>
        )}
      </div>
    </div>
  );
}
