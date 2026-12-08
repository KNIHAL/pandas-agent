last updated: 2026-12-07

# desktop-app -- Progress

## Latest state
- Web UI runs in the browser (next dev on port 3000 against the runtime on 8765). The packaging pipeline works end to end with the old sidecar; the final installer still needs a sidecar rebuild (see docs/STATUS.md).
- Web-first rule still holds: nothing server-side in Next (output: "export"). All runtime calls go through src/lib/runtime.ts (runtimeFetch, runtimeUrl).
- Theme: CSS variables in globals.css, paper (light) default and ink (dark), data-theme attribute, localStorage key causly-theme.
- Pages: / (chat), /chats, /data (files + connections), /artifacts, /settings. Sidebar: New Analysis, Chats, Data, Artifacts, Settings.

## Runtime contract the UI relies on
- POST /chat: SSE events token, retry, tool_call, tool_result, final, error (error has code). Closing the request stops the run. A "retry" event means: discard text streamed so far. Text streamed before a tool_call is narration and is dropped by the UI.
- GET /data-folder/files, GET /data-folder/preview?entity=, PUT /data-folder/files/{name} (raw body, ?overwrite=true), plus the older GET/PUT /data-folder.
- GET /artifacts (+ /{id}/download), GET /charts/{file}; charts, exports and reports are registered automatically.
- GET /connections/types, GET /connections, PUT /connections/{type}, POST /connections/{type}/test, DELETE /connections/{type}. Secrets come back masked ("********"); sending the mask back keeps the stored value.
- /settings/providers (PATCH is_default switches the active model), /settings/system-prompt, /settings/data-sources, GET /health.
- Access token: when the runtime has CAUSLY_RUNTIME_TOKEN, every request except /health needs `Authorization: Bearer <token>` (GET may use ?token=). The Tauri shell generates the token per launch and the UI fetches it with the `runtime_token` command before it renders (components/RuntimeBoot.tsx).

## Tauri
- src-tauri/src/lib.rs: spawns the sidecar with CAUSLY_RUNTIME_TOKEN and CAUSLY_PARENT_PID, exposes `runtime_token`, registers the dialog plugin, stops the whole sidecar tree on exit (taskkill /T on Windows).
- Why the tree: the packaged runtime is a PyInstaller one-file exe, i.e. a bootloader plus the real runtime as its child. Killing only the bootloader left the runtime on port 8765 with an old token (seen during testing). The runtime now also exits by itself when CAUSLY_PARENT_PID is gone.
- npm @tauri-apps packages must match the minor version of the Rust crates (tauri build checks it); they are pinned with ~.
- Build: .\desktop-app\scripts\build-sidecar.ps1, then `npx tauri build --bundles nsis` or `npx tauri dev`. The sidecar build is slow (hours last time).

## Chat history
- localStorage key causly-chats-v1; saved after each finished answer; tool results truncated at 20k characters; oldest unpinned chats dropped if storage is full. Stopped and failed answers are not sent back to the model.
