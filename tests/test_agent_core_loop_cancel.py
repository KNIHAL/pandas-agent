"""Cooperative cancellation of AgentLoop.run via `should_cancel`."""

from types import SimpleNamespace

import pytest

from agent_core import AgentCancelled, AgentLoop, ConversationContext
from agent_core.llm_provider import LLMProvider
from agent_core.messages import LLMResponse, ToolCallRequest


def tool_response(*names: str) -> LLMResponse:
    return LLMResponse(
        tool_calls=[ToolCallRequest(id=f"call-{i}", name=n, arguments={}) for i, n in enumerate(names)],
        stop_reason="tool_use",
    )


class ScriptedProvider(LLMProvider):
    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def complete(self, messages, tools=None, *, system=None, max_tokens=4096, temperature=0.0):
        self.calls += 1
        return self._responses.pop(0)


class RecordingExecutor:
    """Runs a hook on every call so a test can flip the cancel flag mid-run."""

    def __init__(self, on_call=None) -> None:
        self.calls: list[str] = []
        self._on_call = on_call

    def invoke(self, tool_name, raw_input):
        self.calls.append(tool_name)
        if self._on_call:
            self._on_call()
        return SimpleNamespace(success=True, data="ok", error=None)


def make_context() -> ConversationContext:
    context = ConversationContext(system="sys")
    context.add_user("hello")
    return context


def test_cancelled_before_start_makes_no_model_call():
    provider = ScriptedProvider([LLMResponse(content="never")])
    loop = AgentLoop(provider=provider, tool_executor=RecordingExecutor())

    with pytest.raises(AgentCancelled):
        loop.run(make_context(), should_cancel=lambda: True)

    assert provider.calls == 0


def test_cancel_after_a_tool_call_stops_before_the_next_model_call():
    flag = {"cancel": False}
    executor = RecordingExecutor(on_call=lambda: flag.update(cancel=True))
    provider = ScriptedProvider([tool_response("a"), LLMResponse(content="final")])
    loop = AgentLoop(provider=provider, tool_executor=executor)

    with pytest.raises(AgentCancelled):
        loop.run(make_context(), should_cancel=lambda: flag["cancel"])

    assert executor.calls == ["a"]
    assert provider.calls == 1


def test_cancel_between_tool_calls_of_one_response_skips_the_rest():
    flag = {"cancel": False}
    executor = RecordingExecutor(on_call=lambda: flag.update(cancel=True))
    provider = ScriptedProvider([tool_response("a", "b", "c")])
    loop = AgentLoop(provider=provider, tool_executor=executor)

    with pytest.raises(AgentCancelled):
        loop.run(make_context(), should_cancel=lambda: flag["cancel"])

    assert executor.calls == ["a"]


def test_without_should_cancel_the_run_completes_normally():
    provider = ScriptedProvider([tool_response("a"), LLMResponse(content="final")])
    loop = AgentLoop(provider=provider, tool_executor=RecordingExecutor())

    result = loop.run(make_context())

    assert result.content == "final"
    assert provider.calls == 2


def test_agent_cancelled_is_an_agent_loop_error():
    from agent_core import AgentLoopError

    assert issubclass(AgentCancelled, AgentLoopError)
