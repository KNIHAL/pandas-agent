last updated: 2026-12-04

Current active module: desktop-app

- Project name: causly-analyst (formerly Panda Agent, renamed 2026-12-01). Repo folder is still D:\pandas-agent.

# Module status
- agent-core -- done, on main
- tool-gateway -- done, on main
- execution-backend -- done, on main
- data-catalog -- done, on main
- connectors -- done, on main (17 connectors; 14 verified on mocks only, see Remaining)
- investigation-engine -- done, on main
- artifacts-visualization -- done, on main (9 chart types, GET /charts/{file})
- settings -- done, on main (providers, system prompt, data-source mapping, /settings/*)
- desktop-app -- in-progress (web UI mostly built, Tauri/packaging not started beyond scaffold)
- landing-page -- pending

# Verified (2026-12-04)
- Full pytest suite: 592 passed, 16 skipped (run with .venv python; system python lacks deps)
- Real-data e2e on Olist (realdata-test/e2e_new.log): 8/8 questions passed

# desktop-app: what is built
- On main: Next.js 16 + Tailwind v4 UI, paper/ink themes, icon-rail sidebar, Chat (tool timeline, inline chart iframe from /charts/<file>, error block), Settings page, UI renamed to Causly Analyst
- Local branches, NOT pushed/merged yet, stacked in this order:
  - feat/redesign-paper (+1 commit: sidebar wordmark removed)
  - feat/data-page -- /data (folder path input, file list, "Ask" button) + chat folder chip
  - feat/artifacts-page -- /artifacts gallery + viewer (only shows agent-finalized artifacts)
  - feat/chats-page -- /chats (localStorage history, search/pin/delete), New Analysis works from any page, Help item removed
  - feat/composer-model-picker -- model picker inside composer (sets default provider)
- Not yet eyeballed in a browser by Kumar: /chats and the composer model picker
- Sidebar: New Analysis, Chats, Data, Artifacts, Settings

# Remaining -- backend (small)
- File upload endpoint + storage + register into data folder/catalog (needed for the composer "+" button)
- /data-folder only lists CSV names: add Excel, size, rows/columns, and a preview endpoint (first N rows)
- Stop/cancel generation (no server-side cancel, so no stop button in UI)
- Token-level streaming (answer arrives in one piece)
- Data source connection management API (add/test/remove connection + credentials)
- Auto-register generate_chart output as an artifact (today only if agent calls finalize_artifact)
- LLM error handling: retry/backoff on rate limits (429) and tool-call schema failures seen in e2e logs
- Rename leftovers: ~/.panda-agent/ paths in desktop_runtime/main.py and settings/db.py (migrate existing settings.db so saved providers/keys survive)
- Server-side chat history (optional; today localStorage only)

# Remaining -- frontend
- Push + merge the 5 stacked branches above
- Composer "+" upload, stop button, file preview, Data Source connections page (each blocked on the backend item above)
- Browser QA pass over every page in light and dark

# Remaining -- Tauri / packaging
- Native folder dialog (@tauri-apps/plugin-dialog + Rust plugin + capability); web path input stays as fallback
- Rename tauri.conf.json (productName, identifier com.pandaagent.app, window title) and sidecar panda-agent-runtime
- Rebuild sidecar exe with pyinstaller and re-verify `npx tauri dev`
- `npx tauri build` installer test on Windows; then mac/linux

# Remaining -- hardening / future
- Security (not yet reviewed): CORS is allow_origins=["*"], runtime on fixed port 8765 with no auth token, API keys storage at rest
- Deferred in DECISIONS.md: Qdrant, DuckDB, large-data safeguards, access control, concurrent investigations (planned for live E2E phase)
- Connectors: 14 of 17 verified on mocked HTTP only; Stripe (no Indian signup) and BigQuery (billing deleted) blocked on live accounts
- CI (pytest + tsc + eslint + build), UI e2e tests, auto-update, code signing
- pandasbench, landing-page

# Housekeeping
- README.md still says "Panda Agent"; rename
- Stale branches to delete: fix/agent-core-resilience, fix/backend-hardening
- Legacy root files to review/remove: agent.py, server.py, core/, insiderone.txt, csv_metadata_format.md
