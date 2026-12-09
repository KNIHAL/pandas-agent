# Causly Analyst

**An open-source desktop AI data analyst.** Connect your real data sources, ask a question, and Causly Analyst investigates it like a human analyst: form a hypothesis, test it, collect evidence, and report a finding with charts and reports.

> **Status: in active development.** The backend is built and tested, and the desktop app (Tauri + Next.js) has its main pages. See [docs/STATUS.md](docs/STATUS.md) for the live per-module status and what is left.
>
> Causly Analyst was called Panda Agent until December 2026. Old links to the pandas-agent repository still redirect here.

## Why Causly Analyst

- **One brain, many hands.** A single agent reasons. Tools do the work. No multi-agent framework.
- **The LLM never sees raw datasets.** It sees schemas and small results, so private data stays out of the prompt.
- **Deterministic computation.** Numbers come from pandas, numpy and DuckDB, not from the model.
- **Bounded investigations.** A hypothesis → test → evidence → finding loop with limits, not an open-ended chat.
- **Bring your own key.** Gemini, Claude or Groq. No local LLM, no hosted service.
- **Built from scratch.** The agent loop is plain Python. There is no CrewAI or LangChain dependency.

## How it works

```
Question → Agent loop → Tool Gateway → Tools
                                        ├─ Connectors (17 data sources)
                                        ├─ Data Catalog (where data lives)
                                        ├─ Execution Backend (sandboxed pandas / numpy / DuckDB)
                                        ├─ Investigation Engine (hypotheses, tests, evidence, findings)
                                        └─ Artifacts (charts, CSV, Excel, PDF, reports)
```

Every tool call goes through the **Tool Gateway**, which enforces permissions, limits and an audit trail.

The desktop app shows the work as it happens: each tool call appears as a step the moment it starts, and the answer streams in. A Stop button ends a run, and the runtime stops calling the model.

## Modules

| Module | What it does | Status |
|---|---|---|
| `agent_core` | From-scratch agent loop, context handling, Gemini / Claude / Groq providers (streaming, retry with backoff, friendly errors, cancellation) | Done |
| `tool_gateway` | Tool contracts, permissions, limits, audit | Done |
| `execution_backend` | Sandboxed code execution: AST validation, restricted builtins, subprocess with timeout and memory limits | Done |
| `data_catalog` | SQLite semantic map of where company data lives | Done |
| `connectors` | 17 connectors plus 8 data-quality checks | Done |
| `investigation_engine` | Hypothesis → test → evidence → finding, with a bounded loop | Done |
| `artifacts_visualization` | Charts, CSV / Excel / PDF export, reports; everything the agent produces is saved as an artifact | Done |
| `settings` | Providers, system prompt, data-source mapping, saved connections; secrets encrypted at rest | Done |
| `desktop_runtime` | FastAPI sidecar that wires everything together | Done |
| `desktop-app` | Tauri v2 + Next.js UI: Chat, Chats, Data, Artifacts, Settings | In progress |

**Connectors:** CSV, Excel, PostgreSQL, MySQL, Snowflake, BigQuery, GA4, Mixpanel, Stripe, Shopify, WooCommerce, Salesforce, HubSpot, QuickBooks, Notion, Slack, Google Drive, Microsoft Teams. CSV and Excel files are read from your data folder; the others are added on the Data page under Connections. Several connectors are tested against mocked APIs only and still need live-account verification.

## Safety model

Code that the agent writes runs in the execution backend, not in your process.

- Allowed imports are limited to pandas, numpy, matplotlib and DuckDB.
- Shell, subprocess, network access, secrets and package installs are blocked.
- Code is checked by an AST validator, then run in a subprocess with a timeout and a memory limit.

The local runtime is protected too:

- It listens on `127.0.0.1` only, accepts only the app's own browser origins (CORS allowlist) and only `127.0.0.1` / `localhost` as the Host header, so a web page or a DNS-rebinding trick cannot use it.
- The desktop app starts the runtime with a random access token that changes on every launch; requests without it get `401`.
- Provider API keys and data-source credentials are encrypted in the settings database. The key lives in the operating system's credential store (a key file next to the database is the fallback). The API never returns a secret, only a masked placeholder.
- The runtime exits when the app that started it exits.
- Your keys and data stay on your machine.

## Quick start

Requires Python 3.12 or newer. The desktop app additionally needs Node.js 20.9 or newer, and Rust to build the Tauri shell.

```bash
git clone https://github.com/KNIHAL/causly-analyst.git
cd causly-analyst
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest
```

### Run in the browser (development)

```bash
python -m desktop_runtime.main     # terminal 1: http://127.0.0.1:8765, GET /health
cd desktop-app
npm install
npm run dev                        # terminal 2: http://localhost:3000
```

Add your LLM key (Gemini, Claude or Groq) on the Settings page, put CSV or Excel files in your data folder (or upload them on the Data page), and ask a question.

### Run or build the desktop app (Windows)

```powershell
.\desktop-app\scripts\build-sidecar.ps1   # packages the Python runtime as the Tauri sidecar (slow the first time)
cd desktop-app
npx tauri dev                              # or: npx tauri build --bundles nsis
```

Rebuild the sidecar whenever the Python code changes.

### Where things are stored

Settings, catalogs and the default data folder live in `~/.causly-analyst` (an existing `~/.panda-agent` is moved there on first start).

| Variable | Purpose |
|---|---|
| `CAUSLY_APP_DIR` | Use this folder instead of `~/.causly-analyst` |
| `CAUSLY_DATA_DIR` | Use this folder as the data folder |
| `CAUSLY_RUNTIME_TOKEN` | Require this access token on every request (the desktop app sets it itself) |
| `CAUSLY_ALLOWED_ORIGINS` | Extra browser origins allowed by CORS, comma separated |
| `CAUSLY_ALLOWED_HOSTS` | Extra Host header values accepted, comma separated |
| `CAUSLY_SECRET_KEY` | A Fernet key to encrypt secrets with, instead of the credential store |
| `CAUSLY_PARENT_PID` | Exit when this process exits (the desktop app sets it itself) |

### Runtime API

`POST /chat` streams Server-Sent Events: `token`, `retry`, `tool_call`, `tool_result`, `final` and `error`. Closing the request stops the run. Other endpoints cover the data folder (`/data-folder`, `/data-folder/files`, `/data-folder/preview`), saved artifacts (`/artifacts`), connections (`/connections`) and settings (`/settings/...`).

## Tests

798 backend tests pass; 16 are skipped because they need live database containers. The frontend is checked with `npx tsc --noEmit`, `npx eslint src` and `npm run build`; the same checks run in CI.

## Project docs

Everything is documented per module in [docs/](docs/): `OVERVIEW.md`, `STATUS.md`, `DECISIONS.md`, and `modules/<name>/{spec,tasks,progress}.md`.

The public website (landing page and user docs) is a separate Next.js app in [website/](website/). It is not part of the installer.

## Not in V1

Multi-agent systems, an autonomous operator, a local LLM, a local vector database, a CLI-first product, unrestricted Python execution, and a hosted SaaS.

## License

MIT
