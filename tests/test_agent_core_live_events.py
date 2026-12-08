"""AgentLoop.run(on_event=...) reports progress live: token, retry, tool_call, tool_result."""

from types import SimpleNamespace

from agent_core import AgentLoop, ConversationContext, LLMProviderError
from agent_core.llm_provider import LLMProvider
from agent_core.messages import LLMResponse, ToolCallRequest


def tool_response(name="lookup", args=None, content=None) -> LLMResponse:
    return LLMResponse(
        content=content,
        tool_calls=[ToolCallRequest(id="c1", name=name, arguments=args or {})],
        stop_reason="tool_use",
    )


class StreamingProvider(LLMProvider):
    """Streams scripted chunks per model call and returns the assembled response."""

    def __init__(self, turns: list[tuple[list[str], LLMResponse]]) -> None:
        self._turns = list(turns)

    def complete(self, *args, **kwargs):
        raise AssertionError("complete() must not be used when streaming")

    def complete_stream(self, messages, tools=None, *, system=None, max_tokens=4096, temperature=0.0, on_text):
        chunks, response = self._turns.pop(0)
        for chunk in chunks:
            on_text(chunk)
        return response


class PlainProvider(LLMProvider):
    """Only implements complete(): streaming falls back to the base-class default."""

    def __init__(self, response: LLMResponse) -> None:
        self._response = response

    def complete(self, messages, tools=None, *, system=None, max_tokens=4096, temperature=0.0):
        return self._response


class Executor:
    def __init__(self, data="42") -> None:
        self._data = data

    def invoke(self, tool_name, raw_input):
        return SimpleNamespace(success=True, data=self._data, error=None)


def run(provider, executor=None, *, on_event=None, **loop_kwargs):
    loop = AgentLoop(provider=provider, tool_executor=executor or Executor(), **loop_kwargs)
    context = ConversationContext(system="sys")
    context.add_user("hi")
    return loop.run(context, on_event=on_event)


def collect(provider, executor=None, **loop_kwargs):
    events: list[tuple[str, dict]] = []
    result = run(provider, executor, on_event=lambda kind, data: events.append((kind, data)), **loop_kwargs)
    return result, events


def test_events_arrive_in_order_across_a_tool_call():
    provider = StreamingProvider(
        [
            (["Let me ", "check."], tool_response("lookup", {"q": "x"}, content="Let me check.")),
            (["The answer ", "is 42."], LLMResponse(content="The answer is 42.")),
        ]
    )

    result, events = collect(provider)

    assert result.content == "The answer is 42."
    assert events == [
        ("token", {"text": "Let me "}),
        ("token", {"text": "check."}),
        ("tool_call", {"name": "lookup", "arguments": {"q": "x"}}),
        ("tool_result", {"name": "lookup", "content": "42"}),
        ("token", {"text": "The answer "}),
        ("token", {"text": "is 42."}),
    ]


def test_tool_result_event_carries_the_truncated_content_the_model_sees():
    provider = StreamingProvider([([], tool_response()), (["ok"], LLMResponse(content="ok"))])

    _, events = collect(provider, Executor(data="x" * 100), max_tool_result_chars=10)

    [(_, result)] = [e for e in events if e[0] == "tool_result"]
    assert result["content"].startswith("x" * 10)
    assert "truncated" in result["content"]


def test_providers_without_streaming_report_their_whole_text_once():
    provider = PlainProvider(LLMResponse(content="all at once"))

    _, events = collect(provider)

    assert events == [("token", {"text": "all at once"})]


def test_a_response_without_text_emits_no_token():
    provider = PlainProvider(LLMResponse(content=None))

    _, events = collect(provider)

    assert events == []


def test_without_on_event_the_plain_complete_path_is_used():
    class Strict(PlainProvider):
        def complete_stream(self, *args, **kwargs):
            raise AssertionError("complete_stream must not be used without on_event")

    result = run(Strict(LLMResponse(content="fine")))

    assert result.content == "fine"


class Flaky(LLMProvider):
    """Fails once with the given error, streaming a partial answer first."""

    def __init__(self, error: LLMProviderError) -> None:
        self._error = error
        self._failed = False

    def complete(self, *args, **kwargs):
        raise AssertionError("not used")

    def complete_stream(self, messages, tools=None, *, system=None, max_tokens=4096, temperature=0.0, on_text):
        if not self._failed:
            self._failed = True
            on_text("partial ans")
            raise self._error
        on_text("full answer")
        return LLMResponse(content="full answer")


def provider_error(message: str, status_code: int) -> LLMProviderError:
    class SDKError(Exception):
        pass

    cause = SDKError(message)
    cause.status_code = status_code
    try:
        raise LLMProviderError(message) from cause
    except LLMProviderError as e:
        return e


def test_retry_event_tells_listeners_to_discard_streamed_text_after_a_rate_limit():
    provider = Flaky(provider_error("slow down", 429))

    result, events = collect(provider, sleep=lambda s: None)

    assert result.content == "full answer"
    assert [kind for kind, _ in events] == ["token", "retry", "token"]


def test_retry_event_is_also_sent_when_the_model_made_a_malformed_tool_call():
    provider = Flaky(provider_error("tool_use_failed: bad json", 400))

    result, events = collect(provider)

    assert result.content == "full answer"
    assert [kind for kind, _ in events] == ["token", "retry", "token"]
