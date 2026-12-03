last updated: 2026-09-25

# desktop-app — Tasks

Tracking switched to a page-based structure — see `page-backend-map.md` for the
backend breakdown per sidebar page. Each page/module is done only when its
frontend AND backend are both done together (not tracked separately).

- [x] New Analysis — backend: chat (`POST /chat`, SSE) done; file upload missing
- [ ] History — backend: nothing exists yet
- [ ] Data Source — backend: connectors/catalog exist; management API (add/list/test/remove connection) missing
- [ ] Files — backend: nothing exists yet
- [x] Artifacts — backend: fully done (list/get/download)
- [ ] Settings — backend: nothing exists yet (providers/keys, system prompt, connector-type mapping)
- [ ] Help Center — no backend needed

Superseded (old task list, kept for history — see progress.md for what was built under it):
- [x] Tauri + Next.js scaffold
- [x] Bundle Python runtime (desktop_runtime/, sidecar wired into Tauri)
- [x] Chat UI (streaming) — first pass, will be redone per new UI direction
- [x] Tables/charts/findings/evidence rendering — first pass
- [x] Investigation status display — backend done, no UI yet
- [ ] Platform packaging (exe/dmg/AppImage-deb)
