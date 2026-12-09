# Contributing to Causly Analyst

Thanks for helping. Small, focused pull requests are easiest to review.

## Setup

- Runtime (Python 3.12): `pip install -r requirements.txt`, then `python -m pytest`
- Desktop app: `cd desktop-app; npm ci; npm run dev`
- Website and docs: `cd website; npm ci; npm run dev`

Full details are in the [development docs](website/content/docs/contributing/development.mdx).

## Workflow

- One branch per module or change. Branch from `main`.
- Stage specific files. Do not use `git add .`.
- Keep CI green: pytest for the runtime; `tsc`, `eslint`, and `build` for the desktop app and website.
- Docs-driven: for a module, update `docs/modules/<name>/` (spec, tasks, progress). Record decisions in `docs/DECISIONS.md` (append only).
- Add tests for behavior changes. Connector changes should say whether they were tested on real data or only mocks.

## Pull requests

Use a clear title and explain what changed and why. The PR template will guide you.

## Conduct

Be kind. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Security

Report vulnerabilities privately. See [SECURITY.md](SECURITY.md).
