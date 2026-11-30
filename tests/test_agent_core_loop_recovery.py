"""Regression: the loop must survive malformed-tool-call provider errors (seen with
Groq's 400 tool_use_failed during real-data testing) instead of aborting the chat."""

from types import SimpleNamespace

import pytest

from agent_core.context import ConversationContext
from agent_core.llm_provider import LLMProvider, LLMProviderError
from agent_core.loop import AgentLoop
from agent_core.messages import LLMResponse, Role
from agent_core.providers.groq_provider import DEFAULT_MODEL, GroqProvider


class ScriptedProvider(LLMProvider):
    """Each script item is either an LLMResponse (returned) or an Exception (raised)."""

    def __init__(self, script):
        self._script = list(script)
        self.calls = 0

    def complete(self, messages, tools=None, *, system=None, max_tokens=4096, temperature=0.0):
        self.calls += 1
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class NoTools:
    def invoke(self, tool_name, raw_input):
        raise AssertionError("no tool call expected")


TOOL_FAIL = LLMProviderError(
    "Groq call failed: Error code: 400 - {'error': {'message': 'Failed to parse tool call arguments as JSON', 'code': 'tool_use_failed'}}"
)


def _ctx():
    ctx = ConversationContext(system="s")
    ctx.add_user("question")
    return ctx


def test_recovers_from_malformed_tool_call_and_tells_the_model():
    provider = ScriptedProvider([TOOL_FAIL, LLMResponse(content="answer")])
    ctx = _ctx()

    final = AgentLoop(provider, NoTools()).run(ctx)

    assert final.content == "answer"
    assert provider.calls == 2
    user_msgs = [m for m in ctx.history() if m.role == Role.USER]
    assert len(user_msgs) == 2
    assert "valid JSON" in user_msgs[1].content


def test_gives_up_after_bounded_retries():
    provider = ScriptedProvider([TOOL_FAIL, TOOL_FAIL, TOOL_FAIL, LLMResponse(content="never reached")])

    with pytest.raises(LLMProviderError):
        AgentLoop(provider, NoTools(), max_provider_retries=2).run(_ctx())

    assert provider.calls == 3


def test_non_recoverable_provider_error_is_not_retried():
    provider = ScriptedProvider([LLMProviderError("Groq call failed: Error code: 401 - invalid api key")])

    with pytest.raises(LLMProviderError):
        AgentLoop(provider, NoTools()).run(_ctx())

    assert provider.calls == 1


def test_groq_default_model_is_the_module_constant():
    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        message = SimpleNamespace(content="hi", tool_calls=None)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message, finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1),
            id="x",
            model=kwargs["model"],
        )

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    GroqProvider(client=client).complete(_ctx().history())

    assert captured["model"] == DEFAULT_MODEL
    assert DEFAULT_MODEL != "llama-3.3-70b-versatile"
