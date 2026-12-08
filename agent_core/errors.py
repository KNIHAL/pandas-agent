"""Classifying LLM provider failures: what is worth retrying, and what to tell the user.

Every provider adapter wraps SDK errors as `LLMProviderError(...) from e`, so the
original SDK exception is `__cause__`. SDKs differ (openai/groq/anthropic expose
`status_code`, google-genai exposes `code`), so classification reads whichever
attribute is there and falls back to well-known phrases in the message.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Literal

from .llm_provider import LLMProviderError

Kind = Literal["rate_limit", "transient", "auth", "other"]


@dataclass(frozen=True)
class ProviderErrorInfo:
    kind: Kind
    #: Seconds the provider asked us to wait before retrying, if it said.
    retry_after: float | None = None


_UNIT_SECONDS = {"h": 3600.0, "m": 60.0, "s": 1.0, "ms": 0.001}
_PART = re.compile(r"(\d+(?:\.\d+)?)\s*(ms|h|m|s)")
# "Please try again in 7m12.5s", "Please retry in 35.2s"
_WAIT_PHRASE = re.compile(
    r"(?:try again|retry) in\s+((?:\d+(?:\.\d+)?\s*(?:ms|h|m|s)\s*)+)", re.IGNORECASE
)
# google-genai: retryDelay: '35s'
_RETRY_DELAY = re.compile(r"retryDelay['\"]?\s*:\s*['\"]?(\d+(?:\.\d+)?)s", re.IGNORECASE)

_NETWORK_NAMES = ("timeout", "connecterror", "connectionerror", "remoteprotocolerror")


def _seconds_from_text(text: str) -> float | None:
    match = _WAIT_PHRASE.search(text)
    if match:
        return sum(float(n) * _UNIT_SECONDS[u] for n, u in _PART.findall(match.group(1).lower()))
    match = _RETRY_DELAY.search(text)
    return float(match.group(1)) if match else None


def _status_code(exc: BaseException) -> int | None:
    for attr in ("status_code", "code", "http_status"):
        value = getattr(exc, attr, None)
        if isinstance(value, int) and 100 <= value <= 599:
            return value
    return None


def _retry_after(cause: BaseException, text: str) -> float | None:
    headers = getattr(getattr(cause, "response", None), "headers", None)
    if headers is not None:
        try:
            return float(headers.get("retry-after"))
        except (TypeError, ValueError):
            pass
    return _seconds_from_text(text)


def _is_network_error(cause: BaseException) -> bool:
    if isinstance(cause, (TimeoutError, ConnectionError)):
        return True
    return any(name in type(cause).__name__.lower() for name in _NETWORK_NAMES)


def classify_provider_error(exc: BaseException) -> ProviderErrorInfo:
    cause = exc.__cause__ or exc
    text = f"{exc} | {cause}"
    lowered = text.lower()
    status = _status_code(cause)
    retry_after = _retry_after(cause, text)

    if (
        status == 429
        or "rate limit" in lowered
        or "rate_limit" in lowered
        or "resource_exhausted" in lowered
        or "too many requests" in lowered
    ):
        return ProviderErrorInfo("rate_limit", retry_after)

    if (
        status in (401, 403)
        or "invalid api key" in lowered
        or "api key not valid" in lowered
        or "incorrect api key" in lowered
        or "permission_denied" in lowered
    ):
        return ProviderErrorInfo("auth")

    if (
        (status is not None and status >= 500)
        or "overloaded" in lowered
        or "temporarily unavailable" in lowered
        or _is_network_error(cause)
    ):
        return ProviderErrorInfo("transient", retry_after)

    return ProviderErrorInfo("other")


def _describe_wait(seconds: float) -> str:
    if seconds < 90:
        return f"{max(1, math.ceil(seconds))} seconds"
    if seconds < 90 * 60:
        return f"{math.ceil(seconds / 60)} minutes"
    return f"{seconds / 3600:.1f} hours"


def friendly_error_message(exc: BaseException) -> str:
    """A message fit for the UI. Non-provider errors keep their own text."""
    if not isinstance(exc, LLMProviderError):
        return str(exc)

    info = classify_provider_error(exc)

    if info.kind == "rate_limit":
        wait = (
            f" Try again in about {_describe_wait(info.retry_after)}."
            if info.retry_after is not None
            else " Wait a moment and try again."
        )
        return f"The model provider is rate-limiting requests.{wait} You can also pick another model in the composer."
    if info.kind == "auth":
        return "The provider rejected the API key. Check the key for this model in Settings."
    if info.kind == "transient":
        return "The model provider is temporarily unavailable. Please try again in a moment."
    return str(exc)


def error_code(exc: BaseException) -> str:
    """Short machine-readable code for the SSE error event."""
    if isinstance(exc, LLMProviderError):
        kind = classify_provider_error(exc).kind
        if kind != "other":
            return kind
    return "error"
