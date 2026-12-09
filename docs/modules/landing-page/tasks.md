last updated: 2026-12-09

# landing-page (website) -- Tasks

- [x] Spec updated: Next.js app with docs, not a static page
- [x] Scaffold website/ with Fumadocs (Next 16)
- [x] Paper/ink theme, fonts and navigation matching the app
- [x] Landing page (hero demo, privacy, connectors, sandbox, get it)
- [x] Docs content (11 pages)
- [x] Keep it out of installers: separate package.json, .gitattributes export-ignore, gitignored node_modules
- [x] CI job for the website (types, lint, build)
- [x] types:check, lint and build pass locally
- [ ] Open it in a browser (npm run dev) and read the landing page and docs once
- [ ] Push and see the website CI job pass on Linux (the lockfile has @emnapi/core pinned to avoid the earlier npm ci failure)
- [ ] Deploy (for example Vercel with root directory website) and set NEXT_PUBLIC_SITE_URL
- [ ] Re-read the docs against the real app after the manual test pass (docs/TEST_CHECKLIST.md) and fix any UI detail that is wrong
- [ ] Add a real screenshot or GIF of the app to the landing page
- [ ] When v0.1.0 is published: update the Windows installer row and docs/getting-started/installation.mdx
- [ ] Docs still to write: Data page and Connections walkthrough with screenshots, Artifacts, troubleshooting, changelog
- [ ] Later: custom domain, OG image for the landing page, versioned docs
