"""Desktop runtime: wires every backend module into one FastAPI app.

This is the process Tauri spawns as a sidecar for the desktop app. It:
  - builds one ToolGateway with every module's contracts registered
  - builds an AgentLoop per request (provider chosen by the frontend, BYOK)
  - exposes POST /chat as an SSE stream (tool-call/tool-result/final events)
  - exposes GET /health so the Tauri shell knows the sidecar is ready

BYOK: the frontend sends the user's own API key + provider + model on each
request. Nothing is persisted server-side except the local SQLite catalogs
under ~/.causly-analyst and whatever the investigation store / dataset
registry hold in-memory for the life of the process.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from agent_core import (
    AgentCancelled,
    AgentLoop,
    ConversationContext,
    error_code,
    friendly_error_message,
    tool_specs_from_gateway,
)
from agent_core.providers import ClaudeProvider, GeminiProvider, GroqProvider
from artifacts_visualization.chart_html import CHARTS_DIR
from artifacts_visualization.gateway_adapter import make_artifacts_visualization_contracts
from artifacts_visualization.repository import ArtifactRepository
from connectors.csv_connector import CSVConnector
from connectors.errors import EntityNotFoundError
from connectors.excel_connector import ExcelConnector
from connectors.gateway_adapter import make_connector_contracts
from connectors.registry import DatasetRegistry
from desktop_runtime import data_files
from desktop_runtime.app_paths import resolve_app_data_dir
from desktop_runtime.connections import ConnectionManager, ConnectionSetupError
from data_catalog import CatalogRepository, make_data_catalog_contracts
from data_catalog import make_engine as make_catalog_engine
from data_catalog import make_session_factory as make_catalog_session_factory
from artifacts_visualization.db import make_engine as make_artifacts_engine
from artifacts_visualization.db import make_session_factory as make_artifacts_session_factory
from execution_backend import LocalExecutor, make_execute_code_contract
from investigation_engine.gateway_adapter import make_investigation_engine_contracts
from investigation_engine.loop_controller import InvestigationLoopController
from investigation_engine.persistence import get_default_store
from settings import ProviderNotFoundError, MappingNotFoundError, SettingsRepository
from settings import make_engine as make_settings_engine
from settings import make_session_factory as make_settings_session_factory
from settings.contracts import (
    DataSourceMappingIn,
    DataSourceMappingOut,
    DataSourceMappingUpdate,
    ProviderIn,
    ProviderOut,
    ProviderUpdate,
    SystemPromptIn,
    SystemPromptOut,
)
from tool_gateway import AuditLogger, ToolGateway
from tool_gateway.contracts import Permission

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("desktop_runtime")

APP_DATA_DIR = resolve_app_data_dir()


DATA_DIR_FILE = APP_DATA_DIR / "data_dir.txt"


def load_data_folder() -> Path:
    """The folder CSV/Excel files are read from: $CAUSLY_DATA_DIR, else the last folder the
    user picked (saved in data_dir.txt), else ~/.causly-analyst/data."""
    env = os.environ.get("CAUSLY_DATA_DIR")
    if env:
        return Path(env).expanduser()
    try:
        saved = DATA_DIR_FILE.read_text(encoding="utf-8").strip()
        if saved and Path(saved).is_dir():
            return Path(saved)
    except OSError:
        pass
    default = APP_DATA_DIR / "data"
    default.mkdir(parents=True, exist_ok=True)
    return default


def attach_data_folder(registry: DatasetRegistry, roots: list[Path], folder: Path) -> None:
    """Point the CSV and Excel connectors at `folder` and make it the only place
    execute_code may read `file_path` from. Mutates `roots` in place (execute_code holds it)."""
    folder = Path(folder).resolve()
    registry.register_connector(CSVConnector(folder))
    registry.register_connector(ExcelConnector(folder))
    roots[:] = [folder]


@dataclass
class Runtime:
    """Every shared, stateful object the HTTP layer needs.

    Built once at process start. The same investigation store and
    artifacts repo back both the agent-facing tools (via ToolGateway) and
    the desktop app's own status/artifact-browsing endpoints below, so
    what the agent does and what the UI shows are always the same data.
    """

    gateway: ToolGateway
    investigations: InvestigationLoopController
    artifacts: ArtifactRepository
    settings: SettingsRepository
    datasets: DatasetRegistry
    data_roots: list[Path]
    connections: ConnectionManager


def build_runtime() -> Runtime:
    """Wire every module's ToolContracts into one ToolGateway, and keep
    direct handles to the investigation store / artifacts repo for the
    desktop app's own REST endpoints (status display, artifact download).

    Fully permissive on purpose: the desktop app is single-user/local (the
    user's own machine, their own BYOK key), so every Permission is granted
    at startup rather than negotiated per tool call. Revisit if a future
    "review tool calls before they run" setting needs finer control.
    """
    gateway = ToolGateway(granted_permissions=set(Permission), audit_logger=AuditLogger())

    catalog_repo = CatalogRepository(make_catalog_session_factory(make_catalog_engine(APP_DATA_DIR / "catalog.db")))
    for contract in make_data_catalog_contracts(catalog_repo):
        gateway.register(contract)

    # One registry is shared by connectors, execute_code, investigations and charts, so a
    # dataset_id returned by any tool is valid in every other tool.
    dataset_registry = DatasetRegistry()
    data_roots: list[Path] = []  # folders execute_code's `file_path` may point into
    attach_data_folder(dataset_registry, data_roots, load_data_folder())
    for contract in make_connector_contracts(dataset_registry):
        gateway.register(contract)

    def resolve_dataset(dataset_id: str):
        return dataset_registry.get_dataset(dataset_id).df

    def register_result(df) -> str:
        return dataset_registry.register_dataframe(df, source="execute_code", entity="result").dataset_id

    gateway.register(
        make_execute_code_contract(
            LocalExecutor(),
            dataset_resolver=resolve_dataset,
            dataset_registrar=register_result,
            allowed_file_roots=data_roots,
        )
    )

    investigation_store = get_default_store()
    for contract in make_investigation_engine_contracts(investigation_store, dataset_resolver=resolve_dataset):
        gateway.register(contract)

    artifacts_repo = ArtifactRepository(
        make_artifacts_session_factory(make_artifacts_engine(APP_DATA_DIR / "artifacts.db"))
    )
    for contract in make_artifacts_visualization_contracts(artifacts_repo, dataset_resolver=resolve_dataset):
        gateway.register(contract)

    settings_repo = SettingsRepository(make_settings_session_factory(make_settings_engine(APP_DATA_DIR / "settings.db")))

    return Runtime(
        gateway=gateway,
        investigations=InvestigationLoopController(store=investigation_store),
        artifacts=artifacts_repo,
        settings=settings_repo,
        datasets=dataset_registry,
        data_roots=data_roots,
        connections=ConnectionManager(dataset_registry, settings_repo),
    )


RUNTIME = build_runtime()
GATEWAY = RUNTIME.gateway

# Saved connections reconnect in the background: some connectors talk to the network
# while they are created, and the server must not wait for that before it can answer.
threading.Thread(target=RUNTIME.connections.load_saved, name="load-connections", daemon=True).start()

PROVIDERS = {
    "claude": ClaudeProvider,
    "gemini": GeminiProvider,
    "groq": GroqProvider,
}

app = FastAPI(title="Panda Agent Runtime")
app.add_middleware(
    CORSMiddleware,
    # Local-only sidecar bound to 127.0.0.1 and only ever reached from the
    # app's own Tauri webview â€” not exposed to the wider network.
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "tool"]
    content: str | None = None


class ChatRequest(BaseModel):
    # provider/api_key/model are optional now: if omitted, the default
    # provider saved in Settings is used. Still overridable per-request so
    # the frontend's "pick a connected model for this message" affordance
    # keeps working without a Settings round-trip.
    provider: Literal["claude", "gemini", "groq"] | None = None
    api_key: str | None = None
    model: str | None = None
    system: str | None = None
    history: list[ChatMessage] = []
    message: str


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "tools": GATEWAY.list_tools()}


# -- investigation status -----------------------------------------------


class StartInvestigationRequest(BaseModel):
    question: str


@app.post("/investigations")
def start_investigation(req: StartInvestigationRequest) -> dict[str, Any]:
    """Create a new investigation and return its id + initial state.

    Not a ToolContract on purpose: starting an investigation is a desktop-
    app-level action (the UI's "Investigate" affordance), while the agent's
    tools (create_hypothesis/test_hypothesis/...) all operate on an
    investigation_id the app hands it after this call.
    """
    state = RUNTIME.investigations.start(req.question)
    return state.to_dict()


@app.get("/investigations/{investigation_id}")
def get_investigation(investigation_id: str) -> dict[str, Any]:
    state = RUNTIME.investigations.load(investigation_id)
    if state is None:
        raise HTTPException(status_code=404, detail=f"No investigation with id {investigation_id}")
    return state.to_dict()


# -- artifacts -------------------------------------------------------------


@app.get("/artifacts")
def list_artifacts(artifact_type: str | None = None) -> dict[str, Any]:
    return {"artifacts": RUNTIME.artifacts.list(artifact_type)}


@app.get("/artifacts/{artifact_id}")
def get_artifact(artifact_id: int) -> dict[str, Any]:
    try:
        return RUNTIME.artifacts.get(artifact_id)
    except Exception as e:  # noqa: BLE001 - ArtifactNotFoundError from the repo
        raise HTTPException(status_code=404, detail=str(e)) from e


_CHART_FILE = re.compile(r"^chart_[a-z_]+_\d+_[0-9a-f]{8}\.html$")


@app.get("/charts/{filename}")
def get_chart(filename: str) -> FileResponse:
    """Serve a chart HTML that generate_chart just wrote (the UI shows it in an iframe).

    Only files in the charts dir that match the generated-name pattern are served, so the
    filename can never reach anything else on disk.
    """
    if not _CHART_FILE.match(filename):
        raise HTTPException(status_code=404, detail="No such chart.")
    path = CHARTS_DIR / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="No such chart.")
    return FileResponse(path, media_type="text/html")


@app.get("/artifacts/{artifact_id}/download")
def download_artifact(artifact_id: int) -> FileResponse:
    try:
        record = RUNTIME.artifacts.get(artifact_id)
    except Exception as e:  # noqa: BLE001 - ArtifactNotFoundError from the repo
        raise HTTPException(status_code=404, detail=str(e)) from e

    file_path = Path(record["file_path"])
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"Artifact file missing on disk: {file_path}")
    return FileResponse(file_path, filename=file_path.name)


BASE_SYSTEM = (
    "You are Causly, a careful data analyst. Never guess numbers: compute them with tools. "
    "Load data with fetch_dataset(source, entity) to get a dataset_id, then pass that dataset_id to "
    "execute_code (it appears as `df`, or use datasets={'name': id} for several tables), drill_down, "
    "compare_segments and generate_chart instead of retyping data. In execute_code assign the final "
    "answer to `result`; a DataFrame result comes back as a new dataset_id. Answer concisely with the exact numbers."
)
MAX_LISTED_ENTITIES = 50


def data_sources_block(registry: DatasetRegistry) -> str:
    """What is actually loadable right now, so the agent doesn't have to guess (or search an empty catalog)."""
    lines = []
    for source in registry.list_sources():
        try:
            entities = registry.get_connector(source).list_entities()
        except Exception:  # noqa: BLE001 - one broken connector must not break chat
            continue
        if entities:
            shown = ", ".join(entities[:MAX_LISTED_ENTITIES])
            more = f" (+{len(entities) - MAX_LISTED_ENTITIES} more)" if len(entities) > MAX_LISTED_ENTITIES else ""
            lines.append(f"- source '{source}': {shown}{more}")
    if not lines:
        return "No data files are connected yet. Ask the user to choose a data folder."
    return "Loadable data (use fetch_dataset(source, entity)):\n" + "\n".join(lines)


def build_chat_system() -> str:
    parts = [BASE_SYSTEM, RUNTIME.settings.build_resolved_system_prompt(), data_sources_block(RUNTIME.datasets)]
    return "\n\n".join(p for p in parts if p)


# -- data folder --------------------------------------------------------------


class DataFolderIn(BaseModel):
    path: str


@app.get("/data-folder")
def get_data_folder() -> dict[str, Any]:
    folder = RUNTIME.data_roots[0] if RUNTIME.data_roots else None
    files = RUNTIME.datasets.get_connector("csv").list_entities() if folder else []
    return {"path": str(folder) if folder else None, "csv_files": files}


@app.put("/data-folder")
def set_data_folder(body: DataFolderIn) -> dict[str, Any]:
    """Choose the folder CSV/Excel files are loaded from (the UI's folder picker)."""
    folder = Path(body.path).expanduser()
    if not folder.is_dir():
        raise HTTPException(status_code=400, detail=f"Not a folder: {folder}")
    attach_data_folder(RUNTIME.datasets, RUNTIME.data_roots, folder)
    try:
        DATA_DIR_FILE.write_text(str(folder.resolve()), encoding="utf-8")
    except OSError:
        logger.warning("could not persist data folder choice")
    return get_data_folder()


def _data_root() -> Path:
    if not RUNTIME.data_roots:
        raise HTTPException(status_code=400, detail="No data folder is selected.")
    return RUNTIME.data_roots[0]


@app.get("/data-folder/files")
def list_data_files() -> dict[str, Any]:
    """Every CSV file and Excel sheet in the data folder, with size and modified time."""
    root = _data_root()
    csv_entities = RUNTIME.datasets.get_connector("csv").list_entities()
    excel_entities = RUNTIME.datasets.get_connector("excel").list_entities()
    return {"path": str(root), "files": data_files.describe_files(root, csv_entities, excel_entities)}


@app.get("/data-folder/preview")
def preview_data_file(entity: str, limit: int = 20) -> dict[str, Any]:
    """First rows of a file: `entity` is `file.csv` or `file.xlsx#Sheet` (as listed above)."""
    root = _data_root()
    try:
        return data_files.preview(root, entity, limit)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read '{entity}': {exc}")


@app.put("/data-folder/files/{filename}")
async def upload_data_file(
    filename: str, request: Request, overwrite: bool = False
) -> dict[str, Any]:
    """Save the request body (raw bytes, not multipart) as `filename` in the data folder.

    Answers 409 if the file exists and `overwrite` is not set, 415 for an unsupported
    extension, 413 above the size cap. The updated file list comes back with it.
    """
    root = _data_root()
    try:
        writer = data_files.UploadWriter(root, filename, overwrite=overwrite)
    except data_files.UploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    try:
        async for chunk in request.stream():
            writer.write(chunk)
        saved = writer.commit()
    except data_files.UploadError as exc:
        writer.abort()
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except BaseException:
        writer.abort()
        raise
    return {"saved": saved.name, **list_data_files()}


class ConnectionIn(BaseModel):
    params: dict[str, Any] = {}


@app.get("/connections/types")
def connection_types() -> dict[str, Any]:
    """What can be connected and the fields each type needs (the UI builds its forms from this)."""
    return {"types": RUNTIME.connections.types()}


@app.get("/connections")
def list_connections() -> dict[str, Any]:
    """Saved connections. Secret fields come back masked, never in clear."""
    return {"connections": RUNTIME.connections.list()}


@app.put("/connections/{type_id}")
def save_connection(type_id: str, body: ConnectionIn) -> dict[str, Any]:
    """Validate, test and save a connection, replacing the saved one of this type.

    A secret sent back empty or masked keeps its stored value. Nothing is saved
    unless the connection actually works.
    """
    try:
        return RUNTIME.connections.save(type_id, body.params)
    except ConnectionSetupError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@app.post("/connections/{type_id}/test")
def test_saved_connection(type_id: str) -> dict[str, Any]:
    """Re-check a saved connection: {ok, message}."""
    try:
        return RUNTIME.connections.test(type_id)
    except ConnectionSetupError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@app.delete("/connections/{type_id}", status_code=204)
def delete_connection(type_id: str) -> None:
    try:
        RUNTIME.connections.remove(type_id)
    except ConnectionSetupError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


def _resolve_provider_choice(req: ChatRequest) -> tuple[str, str, str | None]:
    """Returns (provider_name, api_key, model). Falls back to the default
    Provider saved in Settings when the request doesn't specify one."""
    if req.provider and req.api_key:
        return req.provider, req.api_key, req.model

    default = RUNTIME.settings.get_default_provider(reveal_key=True)
    if default is None:
        raise HTTPException(
            status_code=400,
            detail="No provider/api_key given and no default provider configured in Settings.",
        )
    return default["provider_name"], default["api_key"], req.model or default["model_name"]


# -- settings: providers ---------------------------------------------------


@app.get("/settings/providers")
def list_providers() -> dict[str, Any]:
    return {"providers": RUNTIME.settings.list_providers()}


@app.post("/settings/providers", status_code=201)
def create_provider(body: ProviderIn) -> ProviderOut:
    return RUNTIME.settings.create_provider(**body.model_dump())


@app.patch("/settings/providers/{provider_id}")
def update_provider(provider_id: int, body: ProviderUpdate) -> ProviderOut:
    try:
        return RUNTIME.settings.update_provider(provider_id, **body.model_dump(exclude_unset=True))
    except ProviderNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@app.delete("/settings/providers/{provider_id}", status_code=204)
def delete_provider(provider_id: int) -> None:
    try:
        RUNTIME.settings.delete_provider(provider_id)
    except ProviderNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


# -- settings: system prompt ------------------------------------------------


@app.get("/settings/system-prompt")
def get_system_prompt() -> SystemPromptOut:
    custom = RUNTIME.settings.get_system_prompt()
    return SystemPromptOut(custom_instructions=custom, resolved_preview=RUNTIME.settings.build_resolved_system_prompt())


@app.put("/settings/system-prompt")
def update_system_prompt(body: SystemPromptIn) -> SystemPromptOut:
    RUNTIME.settings.update_system_prompt(body.custom_instructions)
    return SystemPromptOut(
        custom_instructions=body.custom_instructions,
        resolved_preview=RUNTIME.settings.build_resolved_system_prompt(),
    )


# -- settings: data source mapping ------------------------------------------


@app.get("/settings/data-sources")
def list_data_sources() -> dict[str, Any]:
    return {"data_sources": RUNTIME.settings.list_data_source_mappings()}


@app.post("/settings/data-sources", status_code=201)
def create_data_source(body: DataSourceMappingIn) -> DataSourceMappingOut:
    return RUNTIME.settings.create_data_source_mapping(**body.model_dump())


@app.patch("/settings/data-sources/{mapping_id}")
def update_data_source(mapping_id: int, body: DataSourceMappingUpdate) -> DataSourceMappingOut:
    try:
        return RUNTIME.settings.update_data_source_mapping(mapping_id, **body.model_dump(exclude_unset=True))
    except MappingNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@app.delete("/settings/data-sources/{mapping_id}", status_code=204)
def delete_data_source(mapping_id: int) -> None:
    try:
        RUNTIME.settings.delete_data_source_mapping(mapping_id)
    except MappingNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


def _make_provider(req: ChatRequest):
    provider_name, api_key, model = _resolve_provider_choice(req)
    provider_cls = PROVIDERS[provider_name]
    kwargs: dict[str, Any] = {"api_key": api_key}
    if model:
        kwargs["model"] = model
    return provider_cls(**kwargs)


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _swallow_task_result(task: "asyncio.Future[Any]") -> None:
    """Mark a worker's outcome as retrieved so an abandoned run doesn't log noise."""
    if not task.cancelled():
        task.exception()


@app.post("/chat")
async def chat(req: ChatRequest, request: Request) -> StreamingResponse:
    try:
        provider = _make_provider(req)
    except Exception as e:  # noqa: BLE001 - surfaced to the frontend as a normal HTTP error
        raise HTTPException(status_code=400, detail=f"Could not initialize provider: {e}") from e

    # req.system, if given, is a one-off override for this message; the
    # normal path is no system override from the frontend at all â€” the
    # agent always gets the user's saved custom instructions plus a fresh
    # data-source-mapping block built from what's registered right now.
    resolved_system = req.system if req.system is not None else build_chat_system()
    context = ConversationContext(system=resolved_system)
    for m in req.history:
        if m.role == "user":
            context.add_user(m.content or "")
        elif m.role == "assistant":
            context.add_assistant(content=m.content)
    context.add_user(req.message)

    tools = tool_specs_from_gateway(GATEWAY)
    loop = AgentLoop(provider=provider, tool_executor=GATEWAY, tools=tools)

    cancel = threading.Event()

    async def stream():
        # The agent loop blocks (model calls + tool runs), so it runs in a worker thread
        # and hands events to this coroutine through a queue. They are forwarded as SSE the
        # moment they happen: token (model text), retry (discard streamed text), tool_call,
        # tool_result, then final (or error). While idle this also watches for the client
        # going away: the UI's Stop button aborts the request. Cancellation is cooperative:
        # the loop checks the flag between model calls and tool calls, so no further work
        # starts (a model call already in flight still finishes).
        events: asyncio.Queue[tuple[str, dict[str, Any] | None]] = asyncio.Queue()
        main_loop = asyncio.get_running_loop()

        def emit(kind: str, data: dict[str, Any] | None) -> None:
            main_loop.call_soon_threadsafe(events.put_nowait, (kind, data))

        def work() -> None:
            try:
                final = loop.run(context, should_cancel=cancel.is_set, on_event=emit)
                emit("final", {"content": final.content})
            except AgentCancelled:
                pass
            except Exception as e:  # noqa: BLE001 - boundary: never let the SSE stream die silently
                logger.exception("chat stream failed")
                emit("error", {"message": friendly_error_message(e), "code": error_code(e)})
            finally:
                emit("done", None)

        worker = asyncio.ensure_future(asyncio.to_thread(work))
        worker.add_done_callback(_swallow_task_result)
        try:
            last_poll = time.monotonic()
            while True:
                try:
                    kind, data = await asyncio.wait_for(events.get(), timeout=0.25)
                except asyncio.TimeoutError:
                    kind, data = "", None
                # Poll on a clock, not only when idle: a steady stream of events must not
                # hide a client that has gone away.
                if time.monotonic() - last_poll >= 0.25:
                    last_poll = time.monotonic()
                    if await request.is_disconnected():
                        return
                if kind == "done":
                    return
                if kind:
                    yield _sse(kind, data or {})
        finally:
            cancel.set()

    return StreamingResponse(stream(), media_type="text/event-stream")


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="info")


if __name__ == "__main__":
    main()
