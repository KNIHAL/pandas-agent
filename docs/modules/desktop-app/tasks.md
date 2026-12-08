last updated: 2026-12-07

# desktop-app -- Tasks
- A page is done only when its frontend AND backend are both done. "branch" means built and committed locally, not pushed or merged. See docs/STATUS.md for branches, verification and what is left.

## Pages
- [x] Chat -- live tool steps, streamed answer, Stop button, error block, model picker in the composer (branches)
- [x] Chat -- upload with "+" (branch)
- [x] Chats -- localStorage history, search/pin/delete (branch)
- [ ] Chats -- server-side history (later)
- [x] Data -- folder path input, file list with size/type/modified, Excel sheets, preview, upload, drag and drop, Ask (branch)
- [x] Data -- Connections: add / test / edit / remove for 16 connector types (branch)
- [x] Artifacts -- gallery + viewer; charts/exports/reports appear automatically (branch)
- [ ] Artifacts -- delete
- [x] Settings -- providers, system prompt, data sources (on main)
- [x] Help -- dropped; item removed from the sidebar

## Cross-cutting
- [x] Visual identity, rename to Causly Analyst (on main)
- [x] Access token on every request, header and query (branch)
- [ ] Browse every page in a browser, light and dark (nobody has looked at the newest pages yet)
- [ ] Push and merge the stacked branches

## Tauri / packaging
- [x] Rename (productName, identifier, window title, sidecar name)
- [x] Native folder dialog (@tauri-apps/plugin-dialog), web path input stays as fallback
- [x] Per-launch runtime token, exit-with-parent, kill the whole sidecar tree on exit
- [x] scripts/build-sidecar.ps1 (PyInstaller, work files in temp)
- [x] `tauri build --bundles nsis` works (with the old sidecar)
- [ ] Rebuild the sidecar from the merged code, build the installer again
- [ ] Open the installed app and check: splash, token, folder dialog, Stop, upload
- [ ] Content-Security-Policy, code signing, auto-update, macOS/Linux
