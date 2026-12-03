last updated: 2026-09-24

# desktop-app — Progress

## Scaffold
- Next.js (TS, Tailwind, App Router, src-dir) + Tauri v2 wired via `npx tauri init`.
- next.config.ts: `output: "export"`, images unoptimized.
- tauri.conf.json: identifier `com.pandaagent.app`, window 1280x800 (min 900x600), frontendDist `../out`.

## Python runtime (desktop_runtime/)
- `desktop_runtime/main.py` wires every backend module into one ToolGateway + FastAPI app.
  All permissions granted at startup (single-user local app, BYOK key never leaves the
  process). `Runtime` dataclass holds the gateway + investigation controller + artifacts
  repo so both the agent's tools and the app's own REST endpoints share the same state.
- `GET /health` → `{status, tools}` (29 tools).
- `POST /chat` → SSE stream of `tool_call` / `tool_result` / `final` / `error` events.
  Runs the full AgentLoop server-side per request (no token-level streaming yet).
- `POST /investigations {question}` → starts an investigation, returns full state.
  `GET /investigations/{id}` → full state (hypotheses/tests/evidence/findings/status) for
  a status UI. Starting an investigation is app-level, not an agent tool — the agent's
  create_hypothesis/test_hypothesis/etc. all take an investigation_id the app hands them.
- `GET /artifacts[?artifact_type=]`, `GET /artifacts/{id}`, `GET /artifacts/{id}/download`
  (streams the file via FileResponse) for an artifact-browser UI.
- SQLite catalogs under `~/.panda-agent/` (catalog.db, artifacts.db).
- Fixed bug: artifacts_repo was built with `data_catalog`'s `make_engine` (wrong Base —
  created the catalog schema, not the artifacts table). Now imports
  `artifacts_visualization.db.make_engine`/`make_session_factory` under aliased names.
- Tests: `tests/test_desktop_runtime.py` (8 tests — gateway wiring, /health, /chat
  validation, investigation lifecycle + 404, artifacts list + 404). Full repo suite: 434
  passed, 16 skipped (unchanged, need live DB containers).
- Deps added to requirements.txt: fastapi, uvicorn.

## Sidecar packaging
- `pyinstaller --onefile --name panda-agent-runtime desktop_runtime/main.py` → exe verified
  standalone (curl /health returned all 29 tools).
- Installed Rust (via winget, user ran it) — target triple `x86_64-pc-windows-msvc`.
- Binary copied to `src-tauri/binaries/panda-agent-runtime-x86_64-pc-windows-msvc.exe`.
- tauri.conf.json: added `bundle.externalBin: ["binaries/panda-agent-runtime"]`.
- Cargo.toml: added `tauri-plugin-shell = "2"`.
- src-tauri/src/lib.rs: spawns the sidecar in `.setup()` via `app.shell().sidecar(...)`,
  logs its stdout/stderr, and kills it on `RunEvent::ExitRequested`/`Exit` so it never
  outlives the window. `cargo check` passes.
- **IMPORTANT: the bundled exe now needs a rebuild** — it was built before the
  investigations/artifacts endpoints and the make_engine bugfix above were added. Rebuild
  with the same pyinstaller command, re-copy over the binaries/ file, before `npx tauri dev`.
- `npx tauri dev` confirmed working: window opens, sidecar spawns, chat UI renders
  (user tested this before the endpoint additions above).

## Chat UI (src/)
- `lib/types.ts`, `lib/api.ts` (checkHealth/streamChat SSE parser against fixed
  `http://127.0.0.1:8765`), `components/SettingsDialog.tsx`, `components/MessageBubble.tsx`
  (tool activity log + table rendering for `{rows:[...]}` results), `components/Chat.tsx`.
- `npx tsc --noEmit` and `npm run build` both pass.

## UI direction (user feedback, not yet built)
User has seen the current placeholder UI and wants, before more screens get built:
- No "Connect model" button floating top-right — move model/tool config into a dedicated
  **settings/integrations page** (all providers + external tool connections in one place),
  not a modal triggered from the chat header.
- Composer should look like modern chat apps: a `+` button (file upload) and a model
  picker inline in the message box itself, next to Send. Model picker only lists models
  the user has actually configured (1 configured → shows 1, etc).
- Add a **left sidebar** for chat history (currently none). Remove the "Panda Agent"
  wordmark/branding from where it currently sits.
User explicitly asked to finish backend work first, then do a UI/UX pass together — do not
build more chat-page UI without checking in first.

## Structure switched to page-based tracking (2026-09-25)
Frontend and backend are now tracked together per sidebar page, not as separate
layers. See `page-backend-map.md` for the backend-only breakdown of each of the
7 pages (New Analysis, History, Data Source, Files, Artifacts, Settings, Help
Center) — what backend exists for each, what's missing. `tasks.md` mirrors this
as the checklist. Frontend for each page is decided when that page's work
starts, not written into docs ahead of time.

## Next
1. Rebuild the PyInstaller sidecar exe (see "IMPORTANT" above) and re-verify `npx tauri dev`.
2. Pick a page/module to build next (frontend+backend together) — see `page-backend-map.md`.
3. Platform packaging: `npx tauri build` full installer (needs NSIS/WiX on Windows) — not
   attempted yet, dev mode only so far.
4. Token-level streaming from LLMProvider (SSE currently emits tool events live but the
   final answer arrives as one chunk after the loop completes).
