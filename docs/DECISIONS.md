last updated: 2026-09-23

# Decisions Log (append-only, dated, short)

- 2026-09-20 -- Dropping CrewAI, building agent loop from scratch in Python. Why: no dependency on any agentic framework, full control over reasoning/tool-selection loop.
- 2026-09-20 -- Adopted docs/ structure (OVERVIEW, HOW_TO_WORK, STATUS, DECISIONS, modules/*) for per-module dedicated chats. Why: avoid re-feeding full spec every chat, save tokens, keep each module self-contained.
- 2026-09-20 -- Reuse `core/chart_generators/*` as-is (no CrewAI/MCP coupling in that code). Why: clean OOP, framework-independent already.
- 2026-09-20 -- Module code directories use snake_case (e.g. `tool_gateway/`), not the kebab-case used by `docs/modules/<name>/`. Why: Python can't import a hyphenated package name; snake_case is the only workable choice for every future module's code dir.
- 2026-09-20 -- `ToolGateway.get_contract(name)` added after tool-gateway was marked done, while building agent-core's Tool Gateway hook-up. Why: agent-core needs the full `ToolContract` (not just names from `list_tools()`) to build LLM-facing `ToolSpec`s.
- 2026-09-21 -- data-catalog storage: SQLite via SQLAlchemy, not Postgres (tasks.md's original guess). Why: catalog entries are metadata about data sources, not the data itself; app is a bundled desktop app with no external services and won't be touched after initial build -- zero-ops storage fits, enterprise adoption shouldn't require standing up a DB just for catalog metadata.
- 2026-09-21 -- data-catalog authority resolution uses a normalized `metric_authority` table (unique on metric_name) instead of a boolean flag scanned across JSON blobs. Why: DB-level guarantee of exactly one authoritative entry per metric, not just convention; conflicting claims raise `AuthorityConflictError` unless explicitly forced.
- 2026-09-22 -- Deferred Qdrant (semantic retrieval connector) and DuckDB (execution-backend allowed lib) out of V1 builds entirely. Why: both need real data + real end-to-end flow to build/test meaningfully; building them isolated now risks guesswork and rework. Will implement during live end-to-end testing phase, not as part of any single module's build.
- 2026-09-23 -- Deferred 3 enterprise-hardening gaps found during investigation-engine build, to be implemented together at live E2E testing phase (alongside Qdrant/DuckDB above). Why: each needs a real cross-module contract, not a guess made in isolation.
  - Large-data safeguards (sampling/row-limits for big tables): touches investigation-engine's analytical engine + execution-backend (query execution) + connectors (source-level limits).
  - Access control (row/column-level permission checks): touches data-catalog + connectors, not just investigation-engine.
  - Concurrent investigations (resource contention when multiple users/questions run at once): investigation-engine loop controller, needs real concurrency load to size correctly.
- 2026-09-23 -- investigation-engine's compare_segments/drill_down gateway tools take `data: list[dict]` (records already fetched by the caller) instead of a dataset_id + live source fetch. Why: fetching real data by id is a connectors/execution-backend integration this module doesn't own; wiring that now would be guessing at a contract instead of confirming one. Revisit when those modules' data-fetch contracts are confirmed, likely at E2E phase.
- 2026-12-01 -- Renamed Panda Agent to causly-analyst. Why: "pandas" is already heavily taken as a name. Repo folder and a few internal names (~/.panda-agent/, sidecar panda-agent-runtime) still carry the old name; migrate with the Tauri rebuild.
- 2026-12-04 -- Web-first frontend: build and test the Next.js UI in the browser, wrap in Tauri only once stable. Why: hot reload and devtools make iteration fast; keeps the UI free of server-only Next features so static export still works.
- 2026-12-04 -- New visual identity (paper/ink themes, one vermilion accent, icon-rail sidebar, no chat bubbles). Why: avoid the generic dark-navy AI-chat look; enterprise feel for an analyst tool.
- 2026-12-04 -- Chat history lives in browser localStorage for now. Why: runtime is stateless and server-side history needs a new table + endpoints; revisit when the Tauri app needs history to survive a data wipe.
- 2026-12-04 -- Composer model picker switches the default provider (PATCH is_default) instead of passing a provider per request. Why: the frontend only ever has a masked API key, so per-request provider override cannot work without a backend change.
- 2026-12-04 -- Dropped the Help Center page and sidebar item. Why: no content to show; shortcuts can live in Settings if ever needed.
- 2026-12-07 -- Everything the agent produces (chart, export, report) is registered as an artifact automatically; finalize_artifact stays and is idempotent per file. Why: the Artifacts page was empty unless the agent remembered to call it. Cost: iterating on a chart adds an entry each time, so artifact delete is a follow-up.
- 2026-12-07 -- /chat sends events live through a queue (token, retry, tool_call, tool_result, final) instead of after the whole run, and closing the request cancels the run cooperatively (checked between model calls and tool calls). Why: steps appear as they happen and Stop actually stops the work. A model call already in flight still finishes.
- 2026-12-07 -- Token streaming is an optional LLMProvider.complete_stream with a safe default (whole text at once); Groq, Claude and Gemini override it and reuse the existing response parsers. Only tested with fake SDK chunks so far.
- 2026-12-07 -- Rate limits (429) and transient provider errors are retried with backoff, using the provider's own wait time up to 30 seconds; longer waits are shown to the user with the time. Why: one 429 should not end an analysis.
- 2026-12-07 -- App data moved to ~/.causly-analyst; an existing ~/.panda-agent is moved over once at startup (kept in place if the move fails). The test suite uses a temporary app folder and key so it never touches the real home or credential store.
- 2026-12-07 -- Data-source connections: one connection per connector type, form fields come from a catalog, nothing is saved unless the connection works, secrets never leave the runtime (masked in the API, redacted in error messages). Lives on the Data page, not a new sidebar item.
- 2026-12-07 -- Runtime access control: CORS allowlist instead of "*", Host check against DNS rebinding, and an optional per-launch access token (unset in plain web development). Secrets in the settings DB are encrypted (Fernet); the key is in the OS credential store, with a key file as fallback.
- 2026-12-07 -- The runtime exits when the process in CAUSLY_PARENT_PID exits, and the shell kills the sidecar's whole process tree. Why: a PyInstaller one-file sidecar is two processes and killing one left the runtime holding port 8765 with a stale token.
- 2026-12-08 -- The GitHub repository was renamed from pandas-agent to causly-analyst (old URLs redirect). README, docs titles and the connectors docstring now use Causly Analyst; the ~/.panda-agent migration code and its tests keep the old name on purpose.
- 2026-12-09 -- The public website is a separate Next.js 16 app in website/ (landing page plus user docs with Fumadocs), not a static page and not part of the desktop app. Why: a proper docs site and landing page need a real app, and users must never download its weight. Guards: its own package.json, Tauri bundles only desktop-app/out and the sidecar, .gitattributes has website/ export-ignore, node_modules and .next are gitignored.
- 2026-12-09 -- First brand mark: a dot leading to a ring on the vermilion accent (cause to effect). Used for the website icon, apple icon and social cover image. Desktop app icons not changed yet.

## 2026-12-09: domain, launch order, release deferred
- domain: analyst.causly.in (site SEO, sitemap, robots, JSON-LD done)
- logo approved for now; used in website and desktop app (may change later)
- launch order: commit/PRs -> full E2E test day -> fixes/features -> pandasbench -> installer/signing/notices -> v0.1.0 + public launch
- GitHub release deferred; GIF/demo video only after full testing and release
- install command name decided at release phase (reserve npm/PyPI names causly-analyst early)

