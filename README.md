# Panda Agent

**An open-source desktop AI data analyst.** Connect your real data sources, ask a question, and Panda Agent investigates it like a human analyst: form a hypothesis, test it, collect evidence, and report a finding with charts and reports.

> **Status: in active development.** The backend is built and tested. The desktop app (Tauri + Next.js) is being built page by page. See [docs/STATUS.md](docs/STATUS.md) for the live per-module status.

## Why Panda Agent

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

## Modules

| Module | What it does | Status |
|---|---|---|
| `agent_core` | From-scratch agent loop, context handling, Gemini / Claude / Groq providers | Done |
| `tool_gateway` | Tool contracts, permissions, limits, audit | Done |
| `execution_backend` | Sandboxed code execution: AST validation, restricted builtins, subprocess with timeout and memory limits | Done |
| `data_catalog` | SQLite semantic map of where company data lives | Done |
| `connectors` | 17 connectors plus 8 data-quality checks | Done |
| `investigation_engine` | Hypothesis → test → evidence → finding, with a bounded loop | Done |
| `artifacts_visualization` | Charts, CSV / Excel / PDF export, reports, saved artifacts | Done |
| `settings` | Providers, system prompt, data-source mapping | In review |
| `desktop_runtime` | FastAPI sidecar that wires everything together (29 tools) | Done |
| `desktop-app` | Tauri v2 + Next.js UI | In progress |

**Connectors:** CSV, Excel, PostgreSQL, MySQL, Snowflake, BigQuery, GA4, Mixpanel, Stripe, Shopify, WooCommerce, Salesforce, HubSpot, QuickBooks, Notion, Slack, Google Drive, Microsoft Teams. Several of these are tested against mocked APIs only and still need live-account verification.

## Safety model

Code that the agent writes runs in the execution backend, not in your process.

- Allowed imports are limited to pandas, numpy, matplotlib and DuckDB.
- Shell, subprocess, network access, secrets and package installs are blocked.
- Code is checked by an AST validator, then run in a subprocess with a timeout and a memory limit.
- Your API key stays on your machine.

## Quick start (backend)

Requires Python 3.12 or newer.

```bash
git clone https://github.com/KNIHAL/pandas-agent.git
cd pandas-agent
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest
```

Run the local runtime (the desktop app starts this automatically as a sidecar):

```bash
python -m desktop_runtime.main   # http://127.0.0.1:8765, GET /health
```

Add your LLM key (Gemini, Claude or Groq) in the app's Settings page. The runtime exposes `POST /chat` (streamed events), `POST /investigations`, and `GET /artifacts`.

## Tests

454 tests pass. 16 are skipped because they need live database containers.

## Project docs

Everything is documented per module in [docs/](docs/): `OVERVIEW.md`, `STATUS.md`, `DECISIONS.md`, and `modules/<name>/{spec,tasks,progress}.md`.

## Not in V1

Multi-agent systems, an autonomous operator, a local LLM, a local vector database, a CLI-first product, unrestricted Python execution, and a hosted SaaS.

## License

MIT
