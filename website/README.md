# Causly Analyst website

The public website: the landing page (`src/app/(home)`) and the user docs (`content/docs`, served at `/docs`). Built with Next.js, Tailwind CSS and [Fumadocs](https://fumadocs.dev).

**This is not part of the product.** It has its own `package.json` and is not bundled into the desktop installer, the sidecar, or anything a user installs. The Tauri build only packages `desktop-app/out` and the runtime binary, and `.gitattributes` keeps `website/` out of `git archive` exports.

## Run it

```bash
cd website
npm install
npm run dev          # http://localhost:3000
```

## Checks

```bash
npm run types:check  # next typegen + tsc
npm run lint
npm run build
```

CI runs the same three commands (the `website` job in `.github/workflows/ci.yml`).

## Where things are

| Path | What |
|---|---|
| `src/app/(home)/page.tsx` | Landing page |
| `src/components/landing/` | The example investigation (client component) and the footer |
| `content/docs/**/*.mdx` | Docs pages; each folder has a `meta.json` that sets the order |
| `src/app/global.css` | Paper (light) and ink (dark) theme, same as the desktop app |
| `src/lib/shared.ts` | Site name, repository and Releases URLs |

The internal project docs (status, decisions, per-module specs) are in the repository's `docs/` folder, not here.

## Deploying

Any host that runs Next.js works. For Vercel, set the root directory to `website`. Set `NEXT_PUBLIC_SITE_URL` to the public address so the metadata and social links are correct.

## Before the first release

- Landing page, Windows installer row: it says the installer is still being tested. Change it, and the same text in `content/docs/getting-started/installation.mdx`, once v0.1.0 is published.
- Replace or add to the scripted example with a real screenshot or GIF of the app after the manual test pass.
