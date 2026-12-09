last updated: 2026-12-09

# landing-page (website) -- Spec

## What
- The public website for Causly Analyst: a landing page plus user docs, in one Next.js app at `website/`.
- It is a proper app (App Router, MDX docs, search, OG images), not a hand-written static page. The old "static only, no web app" note no longer applies. The app can still be exported or hosted anywhere Next.js runs.
- Purpose: say what the project is, be the download/install entry point, and hold the public documentation.

## Stack
- Next.js 16, React 19, Tailwind CSS 4, TypeScript.
- Docs: Fumadocs (fumadocs-ui, fumadocs-core, fumadocs-mdx). Pages are MDX in `website/content/docs`, order set by `meta.json` per folder.
- Same brand as the desktop app: paper and ink themes, Instrument Serif, Geist, Geist Mono, accent #c23d12 (light) and #ff6a3d (dark).

## Must not ship to users
- `website/` has its own package.json and is separate from `desktop-app/`. Tauri bundles only `desktop-app/out` and the runtime sidecar, so the website is never in the installer.
- `.gitattributes` has `website/ export-ignore`, so `git archive` exports (used as the sidecar build source) leave it out.
- node_modules and .next are gitignored. Committed size is under 1 MB including the lockfile.
- Any future pip or npm package of the product must not include `website/` (check the package file list when one is added).

## Pages
- `/` landing: hero with a scripted example investigation (labelled illustrative), what the model sees, connectors, sandbox, get it
- `/docs`: Introduction; Getting started (installation, first question); Concepts (how it works, investigations, safety); Guides (connectors, providers, data and storage); Reference (runtime API); Contributing (development)

## Rules for copy
- Only claim what README.md and STATUS.md say is true.
- Do not give a connector count (README says 17, the list has 18 names).
- The Windows installer row says "still being tested" until v0.1.0 is published; then update it and docs/getting-started/installation.mdx.
- Do not describe UI details that nobody has checked in a browser yet; revisit the docs after the manual test pass.
