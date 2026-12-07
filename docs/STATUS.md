last updated: 2026-12-07

Current active module: desktop-app (packaging and release)

- Project name: causly-analyst (formerly Panda Agent, renamed 2026-12-01). The GitHub repo and folder are still pandas-agent / D:\pandas-agent.

# Module status
- agent-core -- done (streaming, retry/backoff, cancellation, friendly errors); on branches, see below
- tool-gateway -- done, on main
- execution-backend -- done, on main
- data-catalog -- done, on main
- connectors -- done, on main (17 connectors; 14 verified on mocks only, see Remaining)
- investigation-engine -- done, on main
- artifacts-visualization -- done (charts, exports and reports are now saved as artifacts automatically); on branches
- settings -- done (providers, system prompt, data-source mapping, saved connections, secrets encrypted at rest); on branches
- desktop-runtime -- done (files/preview/upload, live events, stop, connections, security); on branches
- desktop-app -- UI built, packaging pipeline works, final installer not built yet
- landing-page -- pending

# What is on main and what is not
- main has the paper/ink redesign and the rename of the UI (PRs #19, #20 merged).
- Everything below exists only as local commits, NOTHING is pushed yet. Backend chain, each branch on top of the previous one, based on origin/main:
  - feat/data-files-api (list/preview/upload endpoints)
  - feat/chat-cancel (stop a run when the client disconnects)
  - feat/llm-errors (backoff on 429/5xx, friendly error messages)
  - feat/auto-artifacts (charts/exports/reports registered as artifacts)
  - feat/rename-migration (~/.panda-agent -> ~/.causly-analyst, tests isolated from the real home)
  - feat/live-events (tool_call/tool_result/token/retry sent live)
  - feat/provider-streaming (real token streaming for Groq, Claude, Gemini)
  - feat/connections-api (saved data-source connections)
  - feat/security (CORS allowlist, Host check, access token, encrypted secrets, exit with parent)
- Frontend chain, each on top of the previous one (feat/redesign-paper is pushed but has one newer local commit):
  - feat/redesign-paper -> feat/data-page -> feat/artifacts-page -> feat/chats-page -> feat/composer-model-picker -> feat/data-files-ui -> feat/tauri-desktop
  - data-files-ui also holds: Stop button, live steps and streamed text, Connections section, access-token plumbing
  - tauri-desktop: rename to Causly Analyst, per-launch runtime token, native folder dialog, sidecar build script, pinned @tauri-apps versions
- Separate: chore/readme-ci (README refresh + CI workflow), docs/status-update (this file).
- integration/all merges both chains and is only for verification: do not merge it.
- Merge order: backend chain first, then the frontend chain (the UI calls the new endpoints), then chore/readme-ci.

# Verified (2026-12-07)
- Backend: 798 tests pass, 16 skipped (union of the backend chain, run with the .venv python)
- Frontend: tsc, eslint and next build pass on every frontend branch
- Rust: cargo check passes; `tauri build --bundles nsis` produced "Causly Analyst_0.1.0_x64-setup.exe" (about 159 MB)
- Frozen sidecar (PyInstaller exe), run headless with a temporary app folder: 401 without token, 200 with it, ?token= works for GET, 16 connection types listed, connectors import inside the exe, encryption at rest works through the Windows credential store
- Runtime exits within about a second when the process named in CAUSLY_PARENT_PID dies (checked with a real runtime process)
- Real-data e2e on Olist from earlier (8/8) was run before these changes and was not repeated

# NOT verified
- No one has opened the Tauri window with these changes: token handover, native folder dialog, splash screen, installer on a clean machine
- /chats, composer model picker, Data page preview/upload, Connections section, Stop button and live streaming were not looked at in a browser by the author of the code
- Provider streaming (Groq, Claude, Gemini) is tested with fake SDK chunks only, never against the real APIs
- The sidecar in the installer was built before the exit-with-parent fix; rebuild it (build-sidecar.ps1 took about 3.5 hours last time) and run `npx tauri build` again before shipping
- CI (chore/readme-ci) has never run; it uses Python 3.12 which is not installed on the dev machine
- macOS and Linux: the sidecar script is PowerShell/Windows only
- .xls (old Excel) files need xlrd, which is not in requirements.txt

# Remaining
- Rebuild the sidecar and the installer from the merged code; open the app and click through every page
- Push and merge the branches above (about 16 branches), then delete the merged ones
- Live check of provider streaming and of the connectors against real accounts (14 of 17 are mock-only; Stripe: no Indian signup; BigQuery: billing deleted)
- A stale runtime from an older version can still hold port 8765 (it has no parent watch); closing it fixes it
- Content-Security-Policy for the Tauri webview (csp is null)
- Code signing, auto-update, macOS/Linux builds
- Delete for artifacts (auto-registration makes the list grow), server-side chat history, Excel (.xls) support
- landing-page, pandasbench

# Housekeeping
- Stale branches: fix/agent-core-resilience, fix/backend-hardening (already merged or superseded), plus old feature/* branches
- Legacy root files to review before removing: agent.py, server.py, core/, insiderone.txt, csv_metadata_format.md
- Known leftover name: sidecar and window titles are renamed, but the repo folder and GitHub URL are not
