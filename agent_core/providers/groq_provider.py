"""Groq adapter for LLMProvider, backed by the `groq` SDK (OpenAI-compatible
chat completions API).

Translation logic (`_to_groq_messages` / `_to_groq_tools` /
`_from_groq_response`) is kept as standalone functions so it's
unit-testable without a real API call — only `complete()` touches the
network.

Unlike Gemini/Claude, Groq's wire format has a native "system" role, so
SYSTEM-role Messages are translated directly rather than dropped; the
`system` kwarg (if given) is additionally prepended as its own system
message.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from types import SimpleNamespace
from typing import Any

import groq

from ..llm_provider import LLMProvider, LLMProviderError
from ..messages import LLMResponse, Message, Role, ToolCallRequest, ToolSpec, Usage

# Groq retires models over time (llama-3.3-70b-versatile now returns 404), so
# callers should pass `model` explicitly; this is only the fallback.
DEFAULT_MODEL = "openai/gpt-oss-120b"

_FINISH_REASON_MAP = {
    "stop": "end_turn",
    "length": "max_tokens",
    "tool_calls": "tool_use",
}


def _to_groq_messages(messages: list[Message], system: str | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if system:
        out.append({"role": "system", "content": system})

    for msg in messages:
        if msg.role == Role.SYSTEM:
            out.append({"role": "system", "content": msg.content or ""})

        elif msg.role == Role.USER:
            out.append({"role": "user", "content": msg.content or ""})

        elif msg.role == Role.ASSISTANT:
            if msg.tool_calls:
                out.append({
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                        }
                        for tc in msg.tool_calls
                    ],
                })
            else:
                out.append({"role": "assistant", "content": msg.content or ""})

        elif msg.role == Role.TOOL:
            out.append({"role": "tool", "tool_call_id": msg.tool_call_id, "content": msg.content or ""})

    return out


def _to_groq_tools(tools: list[ToolSpec] | None) -> list[dict[str, Any]] | None:
    if not tools:
        return None
    return [
        {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
        for t in tools
    ]


def _from_groq_response(response: Any) -> LLMResponse:
    choice = response.choices[0]
    message = choice.message

    tool_calls: list[ToolCallRequest] = []
    for tc in (message.tool_calls or []):
        try:
            args = json.loads(tc.function.arguments) if tc.function.arguments else {}
        except json.JSONDecodeError:
            args = {}
        tool_calls.append(ToolCallRequest(id=tc.id, name=tc.function.name, arguments=args))

    if tool_calls:
        stop_reason = "tool_use"
    else:
        stop_reason = _FINISH_REASON_MAP.get(choice.finish_reason or "", "end_turn")

    usage_obj = getattr(response, "usage", None)
    usage = Usage(
        input_tokens=getattr(usage_obj, "prompt_tokens", 0) or 0,
        output_tokens=getattr(usage_obj, "completion_tokens", 0) or 0,
    )

    return LLMResponse(
        content=message.content,
        tool_calls=tool_calls,
        stop_reason=stop_reason,
        usage=usage,
        raw={"id": getattr(response, "id", None), "model": getattr(response, "model", None)},
    )


def _assemble_groq_stream(chunks: Iterable[Any], on_text: Callable[[str], None]) -> Any:
    """Fold streamed chunks into the shape of a non-streaming response, so
    `_from_groq_response` stays the single place that parses model output.

    Text is reported to `on_text` as it arrives; tool-call arguments arrive in
    fragments keyed by `index` and are only parsed once complete.
    """
    text_parts: list[str] = []
    calls: dict[int, dict[str, str]] = {}
    finish_reason = None
    usage = None
    response_id = None
    model = None

    for chunk in chunks:
        response_id = response_id or getattr(chunk, "id", None)
        model = model or getattr(chunk, "model", None)
        # Groq puts usage on the last chunk under x_groq; OpenAI-style APIs use chunk.usage.
        chunk_usage = getattr(chunk, "usage", None) or getattr(getattr(chunk, "x_groq", None), "usage", None)
        if chunk_usage is not None:
            usage = chunk_usage
        if not getattr(chunk, "choices", None):
            continue

        choice = chunk.choices[0]
        delta = choice.delta
        piece = getattr(delta, "content", None)
        if piece:
            text_parts.append(piece)
            on_text(piece)

        for tc in getattr(delta, "tool_calls", None) or []:
            slot = calls.setdefault(tc.index, {"id": "", "name": "", "arguments": ""})
            if getattr(tc, "id", None):
                slot["id"] = tc.id
            fn = getattr(tc, "function", None)
            if fn is not None:
                if getattr(fn, "name", None) and not slot["name"]:
                    slot["name"] = fn.name
                if getattr(fn, "arguments", None):
                    slot["arguments"] += fn.arguments

        if choice.finish_reason:
            finish_reason = choice.finish_reason

    tool_calls = [
        SimpleNamespace(id=c["id"], function=SimpleNamespace(name=c["name"], arguments=c["arguments"]))
        for _, c in sorted(calls.items())
    ]
    message = SimpleNamespace(content="".join(text_parts) or None, tool_calls=tool_calls or None)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message, finish_reason=finish_reason)],
        usage=usage,
        id=response_id,
        model=model,
    )


class GroqProvider(LLMProvider):
    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        client: groq.Groq | None = None,
    ) -> None:
        self._model = model
        self._client = client or groq.Groq(api_key=api_key)

    def complete(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        *,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResponse:
        kwargs = self._build_kwargs(messages, tools, system, max_tokens, temperature)

        try:
            response = self._client.chat.completions.create(**kwargs)
        except LLMProviderError:
            raise
        except Exception as e:  # noqa: BLE001 - adapter boundary, wrap everything
            raise LLMProviderError(f"Groq call failed: {e}") from e

        try:
            return _from_groq_response(response)
        except Exception as e:  # noqa: BLE001
            raise LLMProviderError(f"Failed to parse Groq response: {e}") from e

    def _build_kwargs(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None,
        system: str | None,
        max_tokens: int,
        temperature: float,
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": _to_groq_messages(messages, system=system),
        }
        tool_dicts = _to_groq_tools(tools)
        if tool_dicts:
            kwargs["tools"] = tool_dicts
        return kwargs

    def complete_stream(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        *,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        on_text: Callable[[str], None],
    ) -> LLMResponse:
        kwargs = self._build_kwargs(messages, tools, system, max_tokens, temperature)
        kwargs["stream"] = True

        try:
            stream = self._client.chat.completions.create(**kwargs)
            response = _assemble_groq_stream(stream, on_text)
        except LLMProviderError:
            raise
        except Exception as e:  # noqa: BLE001 - adapter boundary, wrap everything
            raise LLMProviderError(f"Groq call failed: {e}") from e

        try:
            return _from_groq_response(response)
        except Exception as e:  # noqa: BLE001
            raise LLMProviderError(f"Failed to parse Groq response: {e}") from e
