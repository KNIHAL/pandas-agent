/**
 * Bridge to the Tauri shell. Everything here is a no-op or unreachable in a plain browser
 * (`npm run dev`), where isTauri() is false; the Tauri packages are imported lazily so the
 * web build never loads them.
 */

export function isTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

/** The access token the shell gave the runtime when it started it (see src-tauri/src/lib.rs). */
export async function fetchRuntimeToken(): Promise<string> {
  const { invoke } = await import("@tauri-apps/api/core");
  return invoke<string>("runtime_token");
}

/** Native "choose a folder" dialog. Resolves to null when the user cancels. */
export async function pickFolder(): Promise<string | null> {
  const { open } = await import("@tauri-apps/plugin-dialog");
  const picked = await open({
    directory: true,
    multiple: false,
    title: "Choose your data folder",
  });
  return typeof picked === "string" ? picked : null;
}
