"""desktop_runtime: the local backend process the desktop app talks to.

Wires every backend module's ToolContracts into one ToolGateway and serves
an AgentLoop over HTTP+SSE for the Tauri frontend to consume.
"""
from __future__ import annotations

from .main import app, build_runtime

__all__ = ["app", "build_runtime"]
