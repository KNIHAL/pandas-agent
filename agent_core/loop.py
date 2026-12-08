"""Core agent loop: plan -> select tool -> execute -> observe -> repeat.

AgentLoop is provider-agnostic (any LLMProvider) and tool-executor-agnostic
(anything shaped like ToolExecutor below) — it does not import tool_gateway.
Hooking a real ToolGateway in is the next task; ToolGateway.invoke already
matches the ToolExecutor.invoke signature structurally, so that hook-up is
expected to be thin glue code, not a new abstraction.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel

from .context import ConversationContext
from .errors import classify_provider_error
from .llm_provider import LLMProvider, LLMProviderError
from .messages import LLMResponse, Message, Role, ToolCallRequest, ToolSpec, Usage

# Provider errors that mean "the model produced an unusable tool call" (e.g.
# Groq's 400 tool_use_failed for malformed JSON arguments). These are worth
# telling the model about and retrying; auth/network/quota errors are not.
_RECOVERABLE_MARKERS = ("tool_use_failed", "failed to parse tool call", "invalid tool call")
_RETRY_NOTE = (
    "Your previous tool call could not be parsed (invalid JSON arguments). "
    "Call the tool again with strictly valid JSON arguments; keep code strings short and escape newlines and quotes."
)


class AgentLoopError(Exception):
    """Raised when the loop can't reach a final answer (e.g. max_iterations)."""


class AgentCancelled(AgentLoopError):
    """Raised when a run is stopped on request (`should_cancel` returned True)."""


class TokenBudgetExceeded(AgentLoopError):
    """Raised when a run has used more than `max_total_tokens` and still wants to call tools."""


@runtime_checkable
class ToolExecutor(Protocol):
    """Anything that can execute a tool call by name.

    tool_gateway.ToolGateway.invoke(tool_name, raw_input) matches this
    signature, and its ToolResult (success/data/error) matches the
    structural shape AgentLoop expects back — no adapter needed.
    """

    def invoke(self, tool_name: str, raw_input: dict[str, Any]) -> Any: ...


class AgentLoop:
    def __init__(
        self,
        provider: LLMProvider,
        tool_executor: ToolExecutor,
        tools: list[ToolSpec] | None = None,
        max_iterations: int = 10,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        max_provider_retries: int = 2,
        max_tool_result_chars: int | None = 8000,
        max_total_tokens: int | None = None,
        max_transient_retries: int = 3,
        max_backoff_seconds: float = 30.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        # Cost guards: tool output goes back into the prompt on every later
        # call, so one huge result is paid for repeatedly; and a run that keeps
        # calling tools should be stoppable by budget.
        self._max_tool_result_chars = max_tool_result_chars
        self._max_total_tokens = max_total_tokens
        self._max_transient_retries = max_transient_retries
        self._max_backoff_seconds = max_backoff_seconds
        self._sleep = sleep
        self.usage = Usage()
        self._max_provider_retries = max_provider_retries
        self._provider = provider
        self._tool_executor = tool_executor
        self._tools = tools
        self._max_iterations = max_iterations
        self._max_tokens = max_tokens
        self._temperature = temperature

    def run(
        self,
        context: ConversationContext,
        *,
        max_iterations: int | None = None,
        should_cancel: Callable[[], bool] | None = None,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> Message:
        """Run the loop until the LLM gives a final answer (no tool_calls).

        Appends every assistant/tool message it produces to `context` as it
        goes, then returns the final assistant Message.
        """
        limit = max_iterations if max_iterations is not None else self._max_iterations

        def check_cancel() -> None:
            # Cooperative stop: checked before every model call and tool call, so a
            # cancelled run starts no further work (a call already in flight finishes).
            if should_cancel is not None and should_cancel():
                raise AgentCancelled("Run was cancelled.")

        def emit(kind: str, data: dict[str, Any]) -> None:
            # Live progress for the caller: token / retry / tool_call / tool_result.
            if on_event is not None:
                on_event(kind, data)

        self.usage = Usage()

        for _ in range(limit):
            check_cancel()
            response = self._complete_with_recovery(context, check_cancel, on_event)

            response_usage = getattr(response, "usage", None)
            if response_usage is not None:
                self.usage = Usage(
                    input_tokens=self.usage.input_tokens + (response_usage.input_tokens or 0),
                    output_tokens=self.usage.output_tokens + (response_usage.output_tokens or 0),
                )

            assistant_msg = context.add_assistant(content=response.content, tool_calls=response.tool_calls)

            if not response.tool_calls:
                return assistant_msg

            used = self.usage.input_tokens + self.usage.output_tokens
            if self._max_total_tokens is not None and used > self._max_total_tokens:
                raise TokenBudgetExceeded(
                    f"Token budget exceeded: used {used} of {self._max_total_tokens} before reaching a final answer."
                )

            for tool_call in response.tool_calls:
                check_cancel()
                emit("tool_call", {"name": tool_call.name, "arguments": tool_call.arguments})
                result = self._tool_executor.invoke(tool_call.name, tool_call.arguments)
                content = self._truncate(self._result_to_content(result))
                context.add_tool_result(tool_call_id=tool_call.id, name=tool_call.name, content=content)
                emit("tool_result", {"name": tool_call.name, "content": content})

        raise AgentLoopError(f"Exceeded max_iterations ({limit}) without a final answer.")

    def _truncate(self, content: str) -> str:
        limit = self._max_tool_result_chars
        if limit is None or len(content) <= limit:
            return content
        omitted = len(content) - limit
        return (
            content[:limit]
            + f"\n[truncated: {omitted} more characters omitted. Aggregate, filter, or select fewer rows/columns "
            "instead of returning raw data.]"
        )

    def _call_provider(
        self,
        context: ConversationContext,
        on_event: Callable[[str, dict[str, Any]], None] | None,
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "tools": self._tools,
            "system": context.system,
            "max_tokens": self._max_tokens,
            "temperature": self._temperature,
        }
        if on_event is None:
            return self._provider.complete(context.history(), **kwargs)
        return self._provider.complete_stream(
            context.history(), on_text=lambda text: on_event("token", {"text": text}), **kwargs
        )

    def _complete_with_recovery(
        self,
        context: ConversationContext,
        check_cancel: Callable[[], None] | None = None,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> LLMResponse:
        """Call the provider with bounded recovery.

        - Malformed tool call: tell the model and retry.
        - Rate limit (429) or transient failure (5xx, overload, timeout): back off and
          retry, using the provider's own wait time when it gives one.
        Anything else, or running out of retries, is raised as-is. A "retry" event tells
        listeners to discard any text streamed by the failed attempt.
        """
        parse_retries = 0
        transient_retries = 0
        while True:
            try:
                return self._call_provider(context, on_event)
            except LLMProviderError as e:
                if any(marker in str(e).lower() for marker in _RECOVERABLE_MARKERS):
                    if parse_retries >= self._max_provider_retries:
                        raise
                    parse_retries += 1
                    context.add_user(_RETRY_NOTE)
                    if on_event is not None:
                        on_event("retry", {})
                    continue

                info = classify_provider_error(e)
                if info.kind not in ("rate_limit", "transient") or transient_retries >= self._max_transient_retries:
                    raise
                delay = (
                    info.retry_after
                    if info.retry_after is not None
                    else min(2.0**transient_retries, self._max_backoff_seconds)
                )
                if delay > self._max_backoff_seconds:
                    raise  # asked to wait too long; surface it (the message says how long)
                transient_retries += 1
                if on_event is not None:
                    on_event("retry", {})
                self._wait(delay, check_cancel)

    def _wait(self, seconds: float, check_cancel: Callable[[], None] | None) -> None:
        """Sleep in short slices so a Stop request is noticed during a backoff."""
        remaining = seconds
        while remaining > 0:
            step = min(0.25, remaining)
            self._sleep(step)
            remaining -= step
            if check_cancel is not None:
                check_cancel()

    @staticmethod
    def _result_to_content(result: Any) -> str:
        """Turn a ToolExecutor result into the string a TOOL message carries.

        Duck-typed against tool_gateway.ToolResult's shape (success/data/error)
        without importing it, per the module boundary described above.
        """
        success = getattr(result, "success", None)

        if success is False:
            error = getattr(result, "error", None)
            message = getattr(error, "message", None) or str(error) if error is not None else "Unknown error"
            return f"ERROR: {message}"

        data = getattr(result, "data", result)
        return AgentLoop._stringify(data)

    @staticmethod
    def _stringify(data: Any) -> str:
        if data is None:
            return ""
        if isinstance(data, str):
            return data
        if isinstance(data, BaseModel):
            return data.model_dump_json()
        if isinstance(data, (dict, list)):
            return json.dumps(data)
        return str(data)
