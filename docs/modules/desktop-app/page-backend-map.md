last updated: 2026-12-04

- NOTE: partly stale. Settings backend now exists, Help Center page was dropped, History is localStorage-only. Current state: docs/STATUS.md.

# desktop-app — Sidebar Pages → Backend Map

Each sidebar page is one module. A module is only "complete" when both its
frontend AND its backend piece are done — tracked together, not separately.
This doc lists, per page, the backend only: which folders/files it relates
to, what already exists there, what's missing.

---

## 1. New Analysis (chat + file upload)

**Related backend:**
- `desktop_runtime/main.py` — `POST /chat` (SSE: tool_call/tool_result/final/error events)
- `agent_core/` — `loop.py` (AgentLoop), `gateway_adapter.py`, `providers/` (claude.py, gemini.py, groq.py)
- `tool_gateway/` — `gateway.py` (ToolGateway), `contracts.py`

**Status:** Chat itself built and working (BYOK provider/key/model per request,
runs full AgentLoop, streams tool activity + final answer).

**Missing:**
- File upload endpoint — nothing exists yet. Needs: an upload route in
  `desktop_runtime/main.py`, a storage location (likely `~/.panda-agent/files/`),
  and a decision on whether an uploaded file auto-registers into `data_catalog`
  as a source so the agent's tools (`inspect_source`, `query_data`, etc.) can see it.

---

## 2. History (previous chats)

**Related backend:** none yet.

**Status:** Nothing exists. Chat is currently stateless per-request (history
is passed in from the frontend each call, never persisted server-side).

**Missing:** everything — a place to persist conversations (new SQLite table/
module, similar pattern to `data_catalog/db.py` or `artifacts_visualization/db.py`),
plus list/get/delete endpoints in `desktop_runtime`.

---

## 3. Data Source (connectors)

**Related backend:**
- `connectors/` — `registry.py` (DatasetRegistry), `gateway_adapter.py`, `quality.py`,
  and 17 individual connector files (csv, excel, mysql, postgres, notion, slack,
  google_drive, stripe, bigquery, ga4, mixpanel, woocommerce, salesforce, hubspot,
  quickbooks, teams, shopify, snowflake)
- `data_catalog/` — `repository.py`, `db.py`, `models.py` (source registration/catalog)

**Status:** All 17 connectors + data-quality checks exist and are wired as
agent-facing tools (`query_data`, `fetch_dataset`, `profile_dataset`,
`check_*`, `assess_data_quality`, `list_sources`, `inspect_source`,
`inspect_schema`, `find_data`).

**Missing:** a *management* API — nothing lets the app add/configure/list
connector connections (credentials, connection settings) from outside the
agent's own tool calls. Needs new endpoints in `desktop_runtime` for
add/list/test/remove a data-source connection, backed by `data_catalog`.

---

## 4. Files (locally uploaded files)

**Related backend:** none yet — same gap as New Analysis's upload button.

**Status:** Nothing exists.

**Missing:** storage + listing + delete for uploaded files, and how they relate
to `data_catalog` (probably: an uploaded file becomes a `data_catalog` source,
same as a connector would be, so this page and Data Source share a repository).

---

## 5. Artifacts (charts/reports from chat results)

**Related backend:**
- `artifacts_visualization/` — `models.py`, `db.py`, `repository.py`, `gateway_adapter.py`,
  chart generators
- `desktop_runtime/main.py` — `GET /artifacts[?artifact_type=]`, `GET /artifacts/{id}`,
  `GET /artifacts/{id}/download`

**Status:** Built and tested (list/get/download all working, backed by
`ArtifactRepository`; `generate_chart`/`export_dataset`/`generate_report`/
`finalize_artifact`/`regenerate_artifact` tools populate it during a chat).

**Missing:** nothing backend-side. Ready to wire into a UI directly.

---

## 6. Settings

**Related backend:** none yet.

**Status:** Nothing exists server-side. (The old Chat.tsx prototype stored
provider/API key in browser localStorage — wrong per the plan; this page owns
that data instead.)

**Missing:** everything —
- Provider/model/API key storage (multiple providers, one marked default)
- System prompt storage (fed into `/chat`'s `system` field)
- Connector-type → data-type mapping config (e.g. "Shopify → revenue",
  "the SQL source → churn") — relates to `data_catalog`/`connectors` but the
  config itself needs a new home
- New endpoints in `desktop_runtime` (or a small new `settings` module) for
  get/update of all of the above

---

## 7. Help Center

**Related backend:** none needed — static content / external links
(docs, GitHub, support request) only.
