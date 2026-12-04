last updated: 2026-12-04

# desktop-app -- Progress

## Latest state
- Backend complete on main; frontend runs against it in the browser (next dev, port 3000 -> runtime port 8765). Tauri wrap comes after the web UI is final.
- Web-first rule: nothing server-side in Next (output: "export"), runtime URL in one place (lib/api.ts RUNTIME_URL).
- Theme: CSS variables in globals.css, light "paper" default and dark "ink", toggled via data-theme (localStorage key causly-theme). Tailwind tokens: surface, border, text-*, accent, success, danger.
- Layout: icon-rail sidebar (expands on hover over content), pages under src/app: / (chat), /settings, /data, /artifacts, /chats.

## Last milestones
- 2026-12-04: workbench chat (PR #19) and paper/ink redesign + rename to Causly Analyst (PR #20) merged.
- 2026-12-04: Data, Artifacts, Chats pages and composer model picker built on local stacked branches (not pushed).
- 2026-12-04: runtime tests 592 passed; Olist real-data e2e 8/8.

## Runtime contract the UI relies on
- POST /chat: body {message, history?, provider?, api_key?, model?, system?}; SSE events tool_call, tool_result, final, error (full answer at once, no token streaming).
- GET /charts/{filename}: chart HTML (from generate_chart tool_result html_path, basename only).
- GET/PUT /data-folder: {path, csv_files[]} (CSV connector entities only); 400 {detail} on bad path.
- GET /artifacts, /artifacts/{id}, /artifacts/{id}/download: finalized artifacts only.
- /settings/providers (PATCH is_default switches the active model), /settings/system-prompt, /settings/data-sources, GET /health.

## Chat history
- localStorage key causly-chats-v1; saved after each finished answer; tool results truncated at 20k chars; oldest unpinned chats dropped if storage is full.

## Sidecar / Tauri (old, needs redo)
- pyinstaller --onefile sidecar wired in src-tauri/src/lib.rs (tauri-plugin-shell); spawned on setup, killed on exit.
- The bundled exe is stale: rebuild before `npx tauri dev`.
- Still named panda-agent-runtime / com.pandaagent.app / "Panda Agent"; rename with the rebuild.
