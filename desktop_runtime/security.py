"""Who may talk to the local runtime.

The runtime listens on 127.0.0.1 only, but "local" is not "private": any web page open in
the user's browser can send requests to localhost, and other programs on the machine can too.
Three layers close that:

1. CORS allowlist: only the app's own origins (the Next.js dev server and the Tauri
   webview) may read responses, instead of `*`.
2. Host check: only 127.0.0.1 / localhost are accepted as the Host header, which stops
   DNS-rebinding (a hostile site resolving its own name to 127.0.0.1).
3. Access token: when CAUSLY_RUNTIME_TOKEN is set, every request must carry it. The
   desktop app generates one per launch; it is unset in plain development, so
   `npm run dev` against `python -m desktop_runtime.main` keeps working unchanged.
"""
from __future__ import annotations

import hmac
import os
from urllib.parse import parse_qs

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

TOKEN_ENV = "CAUSLY_RUNTIME_TOKEN"
EXTRA_ORIGINS_ENV = "CAUSLY_ALLOWED_ORIGINS"
EXTRA_HOSTS_ENV = "CAUSLY_ALLOWED_HOSTS"

DEFAULT_ORIGINS = (
    "http://localhost:3000",  # next dev
    "http://127.0.0.1:3000",
    "tauri://localhost",  # Tauri webview on macOS / Linux
    "http://tauri.localhost",  # Tauri webview on Windows
    "https://tauri.localhost",
)
DEFAULT_HOSTS = ("127.0.0.1", "localhost")

#: No token needed: lets the desktop shell and the UI check that the runtime is up.
TOKEN_EXEMPT_PATHS = frozenset({"/health"})


def _csv_env(name: str) -> list[str]:
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


def allowed_origins() -> list[str]:
    return [*DEFAULT_ORIGINS, *_csv_env(EXTRA_ORIGINS_ENV)]


def allowed_hosts() -> list[str]:
    return [*DEFAULT_HOSTS, *_csv_env(EXTRA_HOSTS_ENV)]


def runtime_token() -> str | None:
    return os.environ.get(TOKEN_ENV) or None


class TokenAuthMiddleware:
    """Pure ASGI (not BaseHTTPMiddleware) so streaming responses and disconnects behave.

    Accepts `Authorization: Bearer <token>`. GET/HEAD may also pass `?token=<token>`,
    because iframes and download links cannot set headers. CORS preflights are exempt
    (browsers never attach credentials to them).
    """

    def __init__(self, app: ASGIApp, token: str | None, exempt_paths: frozenset[str] = TOKEN_EXEMPT_PATHS) -> None:
        self.app = app
        self.token = token
        self.exempt_paths = exempt_paths

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or not self.token
            or scope["method"] == "OPTIONS"
            or scope["path"] in self.exempt_paths
        ):
            await self.app(scope, receive, send)
            return

        supplied = self._supplied_token(scope)
        if supplied is not None and hmac.compare_digest(supplied.encode(), self.token.encode()):
            await self.app(scope, receive, send)
            return

        response = JSONResponse(
            {"detail": "Missing or invalid runtime token."},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
        await response(scope, receive, send)

    @staticmethod
    def _supplied_token(scope: Scope) -> str | None:
        for name, value in scope["headers"]:
            if name == b"authorization":
                scheme, _, credentials = value.decode("latin-1").partition(" ")
                if scheme.lower() == "bearer" and credentials:
                    return credentials.strip()
        if scope["method"] in ("GET", "HEAD"):
            values = parse_qs(scope["query_string"].decode("latin-1")).get("token")
            if values:
                return values[0]
        return None


def install_security(app: FastAPI, *, token: str | None = None) -> None:
    """Add the three layers. add_middleware puts the last one added outermost, so CORS
    wraps everything: it answers preflights and decorates the 400/401 responses too."""
    app.add_middleware(TokenAuthMiddleware, token=token)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts())
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins(),
        allow_methods=["*"],
        allow_headers=["*"],
    )
