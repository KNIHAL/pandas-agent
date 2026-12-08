"""Real token streaming in the Groq, Claude and Gemini adapters, using fake SDK clients/chunks."""

from types import SimpleNamespace as NS

import pytest

from agent_core import LLMProviderError
from agent_core.messages import Message, Role, ToolSpec
from agent_core.providers.claude import ClaudeProvider
from agent_core.providers.gemini import GeminiProvider
from agent_core.providers.groq_provider import GroqProvider

MESSAGES = [Message(role=Role.USER, content="hello")]
TOOLS = [ToolSpec(name="lookup", description="Look something up", parameters={"type": "object", "properties": {}})]


def stream(provider, tools=None, **kwargs):
    texts: list[str] = []
    response = provider.complete_stream(MESSAGES, tools, on_text=texts.append, **kwargs)
    return response, texts


# =============================================================== Groq


def gchunk(content=None, tool_calls=None, finish=None, usage=None, *, with_choice=True):
    choices = (
        [NS(delta=NS(content=content, tool_calls=tool_calls), finish_reason=finish)] if with_choice else []
    )
    return NS(id="req-1", model="groq-model", choices=choices, x_groq=NS(usage=usage) if usage else None)


def gcall(index, *, id=None, name=None, args=None):
    return NS(index=index, id=id, function=NS(name=name, arguments=args))


class FakeGroqClient:
    """Streams `chunks` when called with stream=True, otherwise returns a plain response."""

    def __init__(self, chunks=None, error=None):
        self.requests: list[dict] = []
        self._chunks = chunks or []
        self._error = error
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        if self._error:
            raise self._error
        if kwargs.get("stream"):
            return iter(self._chunks)
        return NS(choices=[NS(message=NS(content="x", tool_calls=None), finish_reason="stop")], usage=None)


def test_groq_streams_text_and_returns_the_full_response():
    client = FakeGroqClient(
        [
            gchunk("Hel"),
            gchunk("lo"),
            gchunk(finish="stop", usage=NS(prompt_tokens=11, completion_tokens=2)),
        ]
    )

    response, texts = stream(GroqProvider(client=client, model="m"))

    assert texts == ["Hel", "lo"]
    assert response.content == "Hello"
    assert response.stop_reason == "end_turn"
    assert (response.usage.input_tokens, response.usage.output_tokens) == (11, 2)


def test_groq_assembles_a_tool_call_from_fragments():
    client = FakeGroqClient(
        [
            gchunk(tool_calls=[gcall(0, id="call-1", name="lookup", args='{"q"')]),
            gchunk(tool_calls=[gcall(0, args=': "revenue", ')]),
            gchunk(tool_calls=[gcall(0, args='"n": 3}')]),
            gchunk(finish="tool_calls"),
        ]
    )

    response, texts = stream(GroqProvider(client=client, model="m"), TOOLS)

    assert texts == []
    assert response.stop_reason == "tool_use"
    [call] = response.tool_calls
    assert (call.id, call.name, call.arguments) == ("call-1", "lookup", {"q": "revenue", "n": 3})


def test_groq_keeps_parallel_tool_calls_apart_and_in_order():
    client = FakeGroqClient(
        [
            gchunk(tool_calls=[gcall(1, id="b", name="second", args="{}")]),
            gchunk(tool_calls=[gcall(0, id="a", name="first", args="{}")]),
            gchunk(finish="tool_calls"),
        ]
    )

    response, _ = stream(GroqProvider(client=client, model="m"))

    assert [c.name for c in response.tool_calls] == ["first", "second"]


def test_groq_text_before_a_tool_call_is_streamed_and_kept():
    client = FakeGroqClient(
        [
            gchunk("Checking. "),
            gchunk(tool_calls=[gcall(0, id="c", name="lookup", args="{}")]),
            gchunk(finish="tool_calls"),
        ]
    )

    response, texts = stream(GroqProvider(client=client, model="m"))

    assert texts == ["Checking. "]
    assert response.content == "Checking. "
    assert response.stop_reason == "tool_use"


def test_groq_invalid_tool_arguments_become_empty_like_the_non_streaming_path():
    client = FakeGroqClient(
        [gchunk(tool_calls=[gcall(0, id="c", name="lookup", args='{"broken"')]), gchunk(finish="tool_calls")]
    )

    response, _ = stream(GroqProvider(client=client, model="m"))

    assert response.tool_calls[0].arguments == {}


def test_groq_tolerates_chunks_without_choices_and_reads_openai_style_usage():
    client = FakeGroqClient(
        [
            gchunk("ok"),
            gchunk(finish="stop"),
            NS(id="req-1", model="m", choices=[], usage=NS(prompt_tokens=5, completion_tokens=1), x_groq=None),
        ]
    )

    response, _ = stream(GroqProvider(client=client, model="m"))

    assert response.content == "ok"
    assert response.usage.input_tokens == 5


def test_groq_sends_the_same_request_with_stream_enabled():
    client = FakeGroqClient([gchunk("x", finish="stop")])
    provider = GroqProvider(client=client, model="m")

    provider.complete_stream(MESSAGES, TOOLS, system="be brief", on_text=lambda t: None)
    provider.complete(MESSAGES, TOOLS, system="be brief")

    streamed, plain = client.requests
    assert streamed.pop("stream") is True
    assert "stream" not in plain
    assert streamed == plain


def test_groq_errors_are_wrapped_with_their_cause():
    boom = RuntimeError("connection reset")
    provider = GroqProvider(client=FakeGroqClient(error=boom), model="m")

    with pytest.raises(LLMProviderError, match="Groq call failed") as info:
        provider.complete_stream(MESSAGES, on_text=lambda t: None)

    assert info.value.__cause__ is boom


# =============================================================== Claude


class FakeAnthropicStream:
    def __init__(self, texts, final, error_after=None):
        self._texts, self._final, self._error_after = texts, final, error_after

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    @property
    def text_stream(self):
        for i, t in enumerate(self._texts):
            if self._error_after is not None and i == self._error_after:
                raise RuntimeError("stream dropped")
            yield t

    def get_final_message(self):
        return self._final


class FakeAnthropicClient:
    def __init__(self, texts=(), final=None, error_after=None):
        self.requests: list[dict] = []
        self._make = lambda: FakeAnthropicStream(list(texts), final, error_after)
        self.messages = NS(stream=self._stream)

    def _stream(self, **kwargs):
        self.requests.append(kwargs)
        return self._make()


def anthropic_final(content, stop_reason="end_turn"):
    return NS(
        content=content,
        stop_reason=stop_reason,
        usage=NS(input_tokens=7, output_tokens=3),
        id="msg-1",
        model="claude-x",
    )


def test_claude_streams_text_and_parses_the_final_message():
    final = anthropic_final([NS(type="text", text="Hello there")])
    client = FakeAnthropicClient(["Hello", " there"], final)

    response, texts = stream(ClaudeProvider(client=client, model="m"), system="sys")

    assert texts == ["Hello", " there"]
    assert response.content == "Hello there"
    assert (response.usage.input_tokens, response.usage.output_tokens) == (7, 3)
    assert client.requests[0]["system"] == "sys"
    assert client.requests[0]["model"] == "m"


def test_claude_tool_use_comes_from_the_final_message():
    final = anthropic_final(
        [NS(type="text", text="One sec"), NS(type="tool_use", id="t1", name="lookup", input={"q": 1})],
        stop_reason="tool_use",
    )
    client = FakeAnthropicClient(["One sec"], final)

    response, texts = stream(ClaudeProvider(client=client, model="m"), TOOLS)

    assert texts == ["One sec"]
    assert response.stop_reason == "tool_use"
    assert [(c.id, c.name, c.arguments) for c in response.tool_calls] == [("t1", "lookup", {"q": 1})]
    assert client.requests[0]["tools"][0]["name"] == "lookup"


def test_claude_stream_errors_are_wrapped():
    client = FakeAnthropicClient(["a", "b"], anthropic_final([]), error_after=1)

    with pytest.raises(LLMProviderError, match="Claude call failed"):
        ClaudeProvider(client=client, model="m").complete_stream(MESSAGES, on_text=lambda t: None)


# =============================================================== Gemini


def gtext(text):
    return NS(text=text, function_call=None)


def gfunc(name, args):
    return NS(text=None, function_call=NS(name=name, args=args))


def gemini_chunk(parts=(), finish=None, usage=None):
    candidate = NS(content=NS(parts=list(parts)), finish_reason=finish)
    return NS(candidates=[candidate], usage_metadata=usage, model_version="gem-1")


class FakeGeminiClient:
    def __init__(self, chunks=None, error=None):
        self.requests: list[dict] = []
        self._chunks, self._error = chunks or [], error
        self.models = NS(generate_content_stream=self._stream)

    def _stream(self, **kwargs):
        self.requests.append(kwargs)
        if self._error:
            raise self._error
        return iter(self._chunks)


def test_gemini_merges_text_fragments_without_inserting_newlines():
    client = FakeGeminiClient(
        [
            gemini_chunk([gtext("Hello ")]),
            gemini_chunk([gtext("wor")]),
            gemini_chunk(
                [gtext("ld")],
                finish="STOP",
                usage=NS(prompt_token_count=9, candidates_token_count=4),
            ),
        ]
    )

    response, texts = stream(GeminiProvider(client=client, model="m"))

    assert texts == ["Hello ", "wor", "ld"]
    assert response.content == "Hello world"
    assert response.stop_reason == "end_turn"
    assert (response.usage.input_tokens, response.usage.output_tokens) == (9, 4)


def test_gemini_function_calls_are_collected_in_order():
    client = FakeGeminiClient(
        [
            gemini_chunk([gtext("Looking up. ")]),
            gemini_chunk([gfunc("lookup", {"q": "a"})]),
            gemini_chunk([gfunc("other", {"n": 2})], finish="STOP"),
        ]
    )

    response, texts = stream(GeminiProvider(client=client, model="m"), TOOLS)

    assert texts == ["Looking up. "]
    assert response.content == "Looking up. "
    assert response.stop_reason == "tool_use"
    assert [(c.name, c.arguments) for c in response.tool_calls] == [("lookup", {"q": "a"}), ("other", {"n": 2})]
    assert len({c.id for c in response.tool_calls}) == 2


def test_gemini_tolerates_chunks_without_candidates():
    client = FakeGeminiClient(
        [NS(candidates=None, usage_metadata=None, model_version=None), gemini_chunk([gtext("fine")], finish="STOP")]
    )

    response, _ = stream(GeminiProvider(client=client, model="m"))

    assert response.content == "fine"


def test_gemini_empty_stream_gives_an_empty_response_instead_of_crashing():
    response, texts = stream(GeminiProvider(client=FakeGeminiClient([]), model="m"))

    assert texts == []
    assert response.content is None
    assert response.tool_calls == []


def test_gemini_errors_are_wrapped_with_their_cause():
    boom = RuntimeError("quota exceeded")
    provider = GeminiProvider(client=FakeGeminiClient(error=boom), model="m")

    with pytest.raises(LLMProviderError, match="Gemini call failed") as info:
        provider.complete_stream(MESSAGES, on_text=lambda t: None)

    assert info.value.__cause__ is boom
