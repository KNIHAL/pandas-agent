last updated: 2026-12-09

Current active module: desktop-app (testing and release)

- Project name: Causly Analyst (formerly Panda Agent, renamed 2026-12-01). The GitHub repository is KNIHAL/causly-analyst (old URLs redirect); the local folder is still called pandas-agent.

# Module status
- agent-core -- done (streaming, retry/backoff, cancellation, friendly errors)
- tool-gateway -- done
- execution-backend -- done
- data-catalog -- done
- connectors -- done (17 connectors; 14 verified on mocks only, see Remaining)
- investigation-engine -- done
- artifacts-visualization -- done (charts, exports and reports are saved as artifacts automatically)
- settings -- done (providers, system prompt, data-source mapping, saved connections, secrets encrypted at rest)
- desktop-runtime -- done (files/preview/upload, live events, stop, connections, security)
- desktop-app -- UI built, packaging pipeline works, final installer not built yet
- landing-page (website) -- built as a Next.js 16 + Fumadocs app in website/ (landing page + 11 docs pages); types, lint and build pass locally; not looked at in a browser, CI not run yet, not deployed, no real app screenshot yet. Not part of the installer.

# Branches
- Everything is merged into main (PR #36, chore/readme-ci, was the last one, 2026-12-09).
- Old merged branches are being deleted; see Housekeeping.

# Verified
- CI is green on main-bound PR #36 (2026-12-09): backend tests on windows-latest with Python 3.12, frontend `npm ci`, tsc, eslint and `next build` on ubuntu-latest
- Backend: 798 tests pass, 16 skipped (2026-12-07, .venv python)
- Rust: cargo check passes; `tauri build --bundles nsis` produced "Causly Analyst_0.1.0_x64-setup.exe" (about 159 MB)
- Frozen sidecar (PyInstaller exe), run headless with a temporary app folder: 401 without token, 200 with it, ?token= works for GET, 16 connection types listed, connectors import inside the exe, encryption at rest works through the Windows credential store
- Runtime exits within about a second when the process named in CAUSLY_PARENT_PID dies (checked with a real runtime process)
- Real-data e2e on Olist from earlier (8/8) was run before these changes and was not repeated

# NOT verified
- No one has opened the Tauri window with these changes: token handover, native folder dialog, splash screen, installer on a clean machine
- /chats, composer model picker, Data page preview/upload, Connections section, Stop button and live streaming were not looked at in a browser by the author of the code (use docs/TEST_CHECKLIST.md)
- Provider streaming (Groq, Claude, Gemini) is tested with fake SDK chunks only, never against the real APIs
- The sidecar in the installer was built before the exit-with-parent fix; rebuild it (build-sidecar.ps1 took about 3.5 hours last time) and run `npx tauri build` again before shipping
- macOS and Linux: the sidecar script is PowerShell/Windows only
- .xls (old Excel) files need xlrd, which is not in requirements.txt

# Next steps (in this order)
1. Pull main, run backend + app in dev mode, go through docs/TEST_CHECKLIST.md, fix what breaks
2. Live check of provider streaming (Groq free key first) and the Olist e2e again
3. Rebuild the sidecar (overnight), run `npx tauri build`
4. Test the installer on a clean machine, then publish the GitHub release v0.1.0
5. Website: open `npm run dev` in website/, push and check the website CI job, deploy; after the test pass re-check the docs against the real UI; after release update the installer row and add a real demo GIF. Then pandasbench

# Before the public launch (must)
- Manual test pass in the browser and the Tauri window (docs/TEST_CHECKLIST.md); fix what breaks
- Provider streaming against the real Groq, Gemini and Claude APIs
- Re-run the Olist real-data e2e on the merged code
- Rebuild the sidecar and installer, install on a clean Windows machine
- Windows SmartScreen: an unsigned installer shows a warning. Either get code signing or explain the warning on the download page
- Real screenshots or a demo GIF of the app, replacing the scripted example on the landing page
- Publish v0.1.0 on GitHub Releases with notes; update the installer row on the website and in the docs
- Decide for V1: the three enterprise-hardening gaps deferred on 2026-09-23 (large-data safeguards, row/column access control, concurrent investigations). Write the answer in README "Not in V1" or build them
- Decide and document privacy: what leaves the machine (README says keys and data stay local; the model provider gets schemas and small results) and whether the app or website collects any telemetry or analytics

# Missing project files (write these)
- SECURITY.md: how to report a vulnerability (the app runs model-written code, so this matters)
- CONTRIBUTING.md and CODE_OF_CONDUCT.md
- CHANGELOG.md or release-notes habit
- .github issue templates (bug, feature, connector report) and a pull request template (title and what/why)
- pandasbench: no spec, tasks or progress folder yet; define it or drop it
- Docs pages still to write: Data page and Connections walkthrough, Artifacts, troubleshooting, known limitations

# Open questions (not decided)
- Web or self-hosted mode: the desktop UI is a static export that talks to a local runtime on 127.0.0.1 (single-user, all permissions granted on purpose). A hosted UI cannot run the runtime on Vercel. A self-hosted server mode would need a configurable runtime URL, real login and per-user data, a container-grade sandbox, and secrets without the OS credential store. Not in V1 (README). Decide after launch.
- Brand mark (dot leading to a ring, vermilion) is a first version used on the website; desktop app icons are still the default ones. Approve, then run `npx tauri icon` with the SVG.

# Remaining (later)
- Live check of the connectors against real accounts (14 of 17 are mock-only; Stripe: no Indian signup; BigQuery: billing deleted)
- A stale runtime from an older version can still hold port 8765 (it has no parent watch); closing it fixes it
- Content-Security-Policy for the Tauri webview (csp is null)
- Code signing, auto-update, macOS/Linux builds
- Delete for artifacts (auto-registration makes the list grow), server-side chat history, Excel (.xls) support

# Housekeeping
- Merged local and remote branches deleted on 2026-12-09. Left alone on purpose (not merged into main): local docs/project-setup, feature/desktop-app, feature/settings; remote fix/agent-core-resilience, fix/backend-hardening (STATUS used to call them superseded). Review, then delete or merge.
- Local feat/redesign-paper and chore/readme-ci still exist (git refused `-d`/current branch). After `git checkout main; git pull`, delete them with `git branch -D`.
- Legacy root files to review before removing: agent.py, server.py, core/, insiderone.txt, csv_metadata_format.md
- Known leftover name: the local repo folder is still pandas-agent

## Launch plan (2026-12-09)
- 1. commit everything, open PRs
- 2. one full E2E testing day (docs/TEST_CHECKLIST.md): list bugs and gaps
- 3. fix and build the gaps one by one
- 4. pandasbench (after agent is stable)
- 5. installer, code signing, updater key, third-party notices, install command
- 6. GIFs/demo video, release v0.1.0, public launch
- Done now: website SEO, logo in desktop app, community files (SECURITY, CONTRIBUTING, CODE_OF_CONDUCT, SUPPORT, CHANGELOG, templates, dependabot)
- Later: ROADMAP, privacy policy page, THIRD_PARTY_NOTICES, THREAT_MODEL, pandasbench spec

