"""POST /chat: normal SSE output still works, and a client disconnect stops the run."""
from __future__ import annotations

import asyncio
import json
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from agent_core.llm_provider import LLMProvider
from agent_core.messages import LLMResponse, ToolCallRequest
from desktop_runtime import main


class FakeProvider(LLMProvider):
    def __init__(self, responses=None, *, delay=0.0, endless_tool_calls=False) -> None:
        self._responses = list(responses or [])
        self._delay = delay
        self._endless = endless_tool_calls
        self.calls = 0

    def complete(self, messages, tools=None, *, system=None, max_tokens=4096, temperature=0.0):
        self.calls += 1
        if self._delay:
            time.sleep(self._delay)
        if self._endless:
            return LLMResponse(
                tool_calls=[ToolCallRequest(id=f"c{self.calls}", name="noop", arguments={})],
                stop_reason="tool_use",
            )
        return self._responses.pop(0)


class FakeExecutor:
    def invoke(self, tool_name, raw_input):
        return SimpleNamespace(success=True, data="ok", error=None)


@pytest.fixture()
def fake_runtime(monkeypatch):
    """Replace the provider, tool gateway and system prompt with test doubles."""

    def install(provider):
        monkeypatch.setattr(main, "_make_provider", lambda req: provider)
        monkeypatch.setattr(main, "GATEWAY", FakeExecutor())
        monkeypatch.setattr(main, "tool_specs_from_gateway", lambda gateway: [])
        monkeypatch.setattr(main, "build_chat_system", lambda: "system")
        return provider

    return install


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_chat_streams_tool_events_then_final(fake_runtime):
    fake_runtime(
        FakeProvider(
            [
                LLMResponse(
                    tool_calls=[ToolCallRequest(id="c1", name="noop", arguments={"x": 1})],
                    stop_reason="tool_use",
                ),
                LLMResponse(content="all done"),
            ]
        )
    )

    resp = TestClient(main.app).post("/chat", json={"message": "hi"})

    assert resp.status_code == 200
    assert parse_sse(resp.text) == [
        ("tool_call", {"name": "noop", "arguments": {"x": 1}}),
        ("tool_result", {"name": "noop", "content": "ok"}),
        ("token", {"text": "all done"}),
        ("final", {"content": "all done"}),
    ]


def test_chat_reports_provider_failure_as_error_event(fake_runtime):
    class Broken(FakeProvider):
        def complete(self, *args, **kwargs):
            raise RuntimeError("model exploded")

    fake_runtime(Broken())

    resp = TestClient(main.app).post("/chat", json={"message": "hi"})

    assert parse_sse(resp.text) == [("error", {"message": "model exploded", "code": "error"})]


@pytest.mark.parametrize("spec_version", ["2.3", "2.4"])
def test_client_disconnect_stops_further_model_calls(fake_runtime, spec_version):
    provider = fake_runtime(FakeProvider(delay=0.2, endless_tool_calls=True))
    body = json.dumps({"message": "hi"}).encode()

    async def scenario() -> int:
        disconnect = asyncio.Event()
        pending = [{"type": "http.request", "body": body, "more_body": False}]

        async def receive():
            if pending:
                return pending.pop(0)
            await disconnect.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            pass

        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": spec_version},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/chat",
            "raw_path": b"/chat",
            "root_path": "",
            "query_string": b"",
            "headers": [
                (b"host", b"testserver"),
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
            "client": ("127.0.0.1", 1234),
            "server": ("testserver", 80),
        }

        app_task = asyncio.create_task(main.app(scope, receive, send))
        await asyncio.sleep(0.6)  # a few model calls in
        disconnect.set()
        await asyncio.wait_for(app_task, timeout=5)

        # The worker finishes the call already in flight, then must stop.
        await asyncio.sleep(0.8)
        settled = provider.calls
        await asyncio.sleep(0.8)
        assert provider.calls == settled
        return settled

    calls = asyncio.run(scenario())

    # Without cancellation the loop would run all 10 iterations (~2s).
    assert 1 <= calls < 10


def test_chat_error_event_is_friendly_and_has_a_code(fake_runtime):
    from agent_core import LLMProviderError

    class SDKError(Exception):
        status_code = 401

    class AuthFailure(FakeProvider):
        def complete(self, *args, **kwargs):
            try:
                raise SDKError("Invalid API Key")
            except SDKError as cause:
                raise LLMProviderError("Groq call failed: Invalid API Key") from cause

    fake_runtime(AuthFailure())

    resp = TestClient(main.app).post("/chat", json={"message": "hi"})

    [(event, data)] = parse_sse(resp.text)
    assert event == "error"
    assert data["code"] == "auth"
    assert "Settings" in data["message"]


def test_events_reach_the_client_while_the_run_is_still_going(fake_runtime, monkeypatch):
    """tool_call must be on the wire before the tool finishes, not after the whole run."""
    finished = {}

    class SlowExecutor:
        def invoke(self, tool_name, raw_input):
            time.sleep(0.6)
            finished["tool"] = time.monotonic()
            return SimpleNamespace(success=True, data="ok", error=None)

    fake_runtime(
        FakeProvider(
            [
                LLMResponse(
                    tool_calls=[ToolCallRequest(id="c1", name="slow", arguments={})],
                    stop_reason="tool_use",
                ),
                LLMResponse(content="done"),
            ]
        )
    )
    monkeypatch.setattr(main, "GATEWAY", SlowExecutor())
    body = json.dumps({"message": "hi"}).encode()

    async def scenario():
        pending = [{"type": "http.request", "body": body, "more_body": False}]
        sent: list[tuple[float, bytes]] = []

        async def receive():
            if pending:
                return pending.pop(0)
            await asyncio.sleep(3600)

        async def send(message):
            if message["type"] == "http.response.body" and message.get("body"):
                sent.append((time.monotonic(), message["body"]))

        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/chat",
            "raw_path": b"/chat",
            "root_path": "",
            "query_string": b"",
            "headers": [
                (b"host", b"testserver"),
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
            "client": ("127.0.0.1", 1234),
            "server": ("testserver", 80),
        }
        await asyncio.wait_for(main.app(scope, receive, send), timeout=10)
        return sent

    sent = asyncio.run(scenario())

    call_at = next(t for t, chunk in sent if b"event: tool_call" in chunk)
    result_at = next(t for t, chunk in sent if b"event: tool_result" in chunk)
    assert call_at < finished["tool"] <= result_at
