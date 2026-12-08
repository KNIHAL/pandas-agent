"""AgentLoop backs off and retries on rate limits / transient provider failures."""

from types import SimpleNamespace

import pytest

from agent_core import AgentCancelled, AgentLoop, ConversationContext, LLMProviderError
from agent_core.llm_provider import LLMProvider
from agent_core.messages import LLMResponse


class SDKError(Exception):
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


def provider_error(message: str, status_code: int | None = None) -> LLMProviderError:
    try:
        raise LLMProviderError(f"call failed: {message}") from SDKError(message, status_code)
    except LLMProviderError as e:
        return e


class FlakyProvider(LLMProvider):
    """Raises the scripted errors in order, then answers."""

    def __init__(self, errors: list[LLMProviderError], answer: str = "done") -> None:
        self._errors = list(errors)
        self._answer = answer
        self.calls = 0

    def complete(self, messages, tools=None, *, system=None, max_tokens=4096, temperature=0.0):
        self.calls += 1
        if self._errors:
            raise self._errors.pop(0)
        return LLMResponse(content=self._answer)


class Sleeps:
    """Records requested sleeps instead of waiting."""

    def __init__(self, on_sleep=None) -> None:
        self.slices: list[float] = []
        self._on_sleep = on_sleep

    def __call__(self, seconds: float) -> None:
        self.slices.append(seconds)
        if self._on_sleep:
            self._on_sleep()

    @property
    def total(self) -> float:
        return sum(self.slices)


def run_loop(provider, sleeps, should_cancel=None, **loop_kwargs):
    loop = AgentLoop(provider=provider, tool_executor=SimpleNamespace(), sleep=sleeps, **loop_kwargs)
    context = ConversationContext(system="sys")
    context.add_user("hi")
    return loop.run(context, should_cancel=should_cancel)


def test_rate_limit_is_retried_with_exponential_backoff_then_succeeds():
    provider = FlakyProvider([provider_error("slow", 429), provider_error("slow", 429)])
    sleeps = Sleeps()

    result = run_loop(provider, sleeps)

    assert result.content == "done"
    assert provider.calls == 3
    assert sleeps.total == pytest.approx(1.0 + 2.0)


def test_transient_server_error_is_retried():
    provider = FlakyProvider([provider_error("boom", 503)])

    result = run_loop(provider, Sleeps())

    assert result.content == "done"
    assert provider.calls == 2


def test_gives_up_after_max_transient_retries():
    provider = FlakyProvider([provider_error("slow", 429)] * 10)

    with pytest.raises(LLMProviderError):
        run_loop(provider, Sleeps(), max_transient_retries=3)

    assert provider.calls == 4  # first try + 3 retries


def test_provider_requested_wait_is_used():
    provider = FlakyProvider([provider_error("Rate limit reached. Please try again in 5s.", 429)])
    sleeps = Sleeps()

    run_loop(provider, sleeps)

    assert sleeps.total == pytest.approx(5.0)


def test_wait_longer_than_cap_is_not_retried():
    provider = FlakyProvider([provider_error("Rate limit reached. Please try again in 7m12.5s.", 429)])
    sleeps = Sleeps()

    with pytest.raises(LLMProviderError):
        run_loop(provider, sleeps, max_backoff_seconds=30.0)

    assert provider.calls == 1
    assert sleeps.slices == []


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_non_retryable_errors_are_raised_immediately(status):
    provider = FlakyProvider([provider_error("nope", status)])
    sleeps = Sleeps()

    with pytest.raises(LLMProviderError):
        run_loop(provider, sleeps)

    assert provider.calls == 1
    assert sleeps.slices == []


def test_cancel_during_backoff_stops_the_run():
    flag = {"cancel": False}
    provider = FlakyProvider([provider_error("slow", 429)] * 5)
    sleeps = Sleeps(on_sleep=lambda: flag.update(cancel=True))

    with pytest.raises(AgentCancelled):
        run_loop(provider, sleeps, should_cancel=lambda: flag["cancel"])

    assert provider.calls == 1  # no second attempt after the stop


def test_malformed_tool_call_recovery_still_works():
    provider = FlakyProvider([provider_error("tool_use_failed: bad json", 400)])
    sleeps = Sleeps()

    result = run_loop(provider, sleeps)

    assert result.content == "done"
    assert provider.calls == 2
    assert sleeps.slices == []  # no backoff for this path
