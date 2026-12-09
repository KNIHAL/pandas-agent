# Causly Analyst: manual test checklist (dev mode)

Goal: click through everything nobody has looked at in a browser or the Tauri window yet. Note every failure with the page, what you did, and what happened.

## 0. Setup
- [ ] `git checkout main; git pull`
- [ ] Close any old runtime that holds port 8765 (Task Manager -> python / causly runtime)
- [ ] Backend: start the desktop runtime with the .venv python (`desktop_runtime/main.py`)
- [ ] Frontend: `cd desktop-app; npm ci; npm run dev`, open http://localhost:3000
- [ ] Settings dir is `~/.causly-analyst` (old `~/.panda-agent` migrated, nothing lost)

## 1. Security and boot
- [ ] App loads with no CORS or 401 errors in the browser console
- [ ] Requests without the access token are rejected (401), with the token they work
- [ ] Closing the app / killing the parent makes the runtime exit within a few seconds

## 2. Settings
- [ ] Providers tab: add Groq key, save, reload the page, it is still there (key shown masked)
- [ ] Set a default provider; edit and delete one
- [ ] System prompt tab: save custom instructions, they apply to the next chat
- [ ] Data Sources tab: mapping saves and persists
- [ ] Secrets are not readable in plain text in `~/.causly-analyst/settings.db`

## 3. Data page
- [ ] File list shows files from the data folder
- [ ] Upload a CSV and an .xlsx: both appear
- [ ] Preview opens for CSV and xlsx (first rows, column names)
- [ ] Upload an old .xls: note the result (xlrd is not installed, expected failure)
- [ ] Connections section: add Postgres (or CSV folder) connection, test, save, delete

## 4. Chat
- [ ] New chat with Olist data: ask a real question (e.g. top 5 product categories by revenue)
- [ ] Live steps appear (tool_call / tool_result) while it works
- [ ] Answer text streams token by token
- [ ] Stop button cancels a running chat; the runtime stops working (check logs)
- [ ] Bad API key shows a friendly error, not a stack trace
- [ ] Rate limit / 429 shows retry, then a friendly message
- [ ] Composer model picker switches provider/model and the next message uses it
- [ ] Chart request produces a chart that renders

## 5. Chats and Artifacts pages
- [ ] /chats lists previous chats; open one and continue it
- [ ] Charts, exports and reports from step 4 show up on the Artifacts page automatically
- [ ] Open and download an artifact; check the list does not duplicate entries

## 6. Provider streaming against real APIs
- [ ] Groq (free key): streams, tool calls work
- [ ] Gemini: streams, tool calls work
- [ ] Claude: streams, tool calls work

## 7. Tauri window (after dev mode is clean)
- [ ] `npm run tauri dev`: window opens, splash screen, no blank screen
- [ ] Token handover works (no 401s)
- [ ] Native folder dialog opens and the chosen folder is used
- [ ] Theme switch (light/dark) persists after restart
- [ ] Quit the app: runtime process is gone

## 8. Before shipping
- [ ] Rebuild sidecar (`build-sidecar.ps1`, ~3.5 h) and run `npx tauri build`
- [ ] Install `Causly Analyst_0.1.0_x64-setup.exe` on a clean machine, repeat sections 2, 4, 7
- [ ] Publish GitHub release v0.1.0

## Bug log
| Page | Steps | Expected | Actual |
|------|-------|----------|--------|
