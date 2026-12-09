last updated: 2026-12-09

# landing-page (website) -- Progress

- 2026-12-09: A first static HTML version was dropped. Rebuilt as a Next.js 16 app in website/ with Fumadocs for the docs. Landing page and 11 docs pages written, themed like the desktop app.
- Verified locally: `npm run types:check`, `npm run lint` and `npm run build` pass (39 static pages generated).
- Size check: website/ is 45 tracked files, about 0.9 MB including a 382 KB lockfile. node_modules (about 680 MB) is local only and gitignored. It is not in the installer: Tauri packages desktop-app/out and the runtime sidecar only.
- Later 2026-12-09: hero shortened to fit one screen on desktop (shorter demo copy, tighter spacing). Added the brand mark (nav logo, icon.svg, apple icon) and a generated social cover image (opengraph-image). Needs Kumar's approval of the mark.
- Not done: nobody has looked at it in a browser yet, CI has not run for the website job, not deployed, docs not yet checked against the real app UI.
