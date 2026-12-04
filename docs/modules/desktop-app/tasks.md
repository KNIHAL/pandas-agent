last updated: 2026-12-04

# desktop-app -- Tasks
- Page-based tracking. A page is done only when its frontend AND backend are both done.
- See docs/STATUS.md for the full remaining list.

## Pages
- [x] New Analysis / Chat -- /chat SSE, tool timeline, chart iframe, error block, composer model picker (branch)
- [ ] New Analysis -- file upload ("+" button): backend endpoint missing
- [x] Chats -- localStorage history, search/pin/delete (branch feat/chats-page, not merged)
- [ ] Chats -- server-side persistence (optional, later)
- [x] Data -- folder path input, file list, Ask button, chat folder chip (branch feat/data-page, not merged)
- [ ] Data -- file preview + Excel + metadata: backend endpoint missing
- [ ] Data -- connection management page: backend management API missing
- [x] Artifacts -- gallery + viewer (branch feat/artifacts-page, not merged)
- [x] Settings -- providers, system prompt, data sources (on main)
- [x] Help Center -- dropped (no value without content); Help item removed from sidebar

## Cross-cutting
- [x] Visual identity: paper/ink themes, icon-rail sidebar, motion (on main)
- [x] Rename UI strings to Causly Analyst (on main)
- [ ] Push + merge stacked branches
- [ ] Browser QA pass (light + dark, every page)
- [ ] Stop button (needs backend cancel)
- [ ] Token streaming (needs backend)

## Tauri / packaging
- [x] Tauri + Next.js scaffold, sidecar wired (old build)
- [ ] Native folder dialog (@tauri-apps/plugin-dialog)
- [ ] Rename tauri.conf.json + sidecar from panda-agent-runtime
- [ ] Rebuild sidecar exe, re-verify `npx tauri dev`
- [ ] `npx tauri build` installer (Windows), then mac/linux
