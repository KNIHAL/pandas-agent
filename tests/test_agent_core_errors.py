"""Classification and user-facing messages for LLM provider failures."""

import pytest

from agent_core import LLMProviderError, classify_provider_error, error_code, friendly_error_message
from agent_core.errors import _seconds_from_text


class FakeSDKError(Exception):
    """Stands in for an SDK exception (openai/groq/anthropic style: status_code + response)."""

    def __init__(self, message, status_code=None, headers=None):
        super().__init__(message)
        self.status_code = status_code
        if headers is not None:
            self.response = type("Resp", (), {"headers": headers})()


class FakeGoogleError(Exception):
    """google-genai style: integer `code` attribute."""

    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


def wrap(cause: Exception, label: str = "Provider call failed") -> LLMProviderError:
    try:
        raise LLMProviderError(f"{label}: {cause}") from cause
    except LLMProviderError as e:
        return e


# -- classification -----------------------------------------------------------


def test_status_429_is_rate_limit():
    assert classify_provider_error(wrap(FakeSDKError("slow down", 429))).kind == "rate_limit"


def test_google_resource_exhausted_is_rate_limit():
    err = wrap(FakeGoogleError("429 RESOURCE_EXHAUSTED. quota exceeded", 429))
    assert classify_provider_error(err).kind == "rate_limit"


def test_rate_limit_phrase_without_status_is_rate_limit():
    err = wrap(FakeSDKError("Rate limit reached for model xyz on tokens per day"))
    assert classify_provider_error(err).kind == "rate_limit"


@pytest.mark.parametrize("status", [401, 403])
def test_auth_statuses(status):
    assert classify_provider_error(wrap(FakeSDKError("nope", status))).kind == "auth"


def test_invalid_api_key_phrase_is_auth():
    assert classify_provider_error(wrap(FakeSDKError("Invalid API Key provided"))).kind == "auth"


@pytest.mark.parametrize("status", [500, 502, 503, 529])
def test_server_errors_are_transient(status):
    assert classify_provider_error(wrap(FakeSDKError("boom", status))).kind == "transient"


def test_overloaded_phrase_is_transient():
    assert classify_provider_error(wrap(FakeSDKError("Overloaded"))).kind == "transient"


def test_timeout_is_transient():
    class ReadTimeout(Exception):
        pass

    assert classify_provider_error(wrap(ReadTimeout("timed out"))).kind == "transient"
    assert classify_provider_error(wrap(TimeoutError("timed out"))).kind == "transient"


def test_bad_request_is_other():
    assert classify_provider_error(wrap(FakeSDKError("bad schema", 400))).kind == "other"


def test_error_without_a_cause_still_classifies_from_its_message():
    assert classify_provider_error(LLMProviderError("Rate limit reached")).kind == "rate_limit"


# -- retry-after ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Rate limit reached. Please try again in 7m12.5s. Need more tokens?", 432.5),
        ("Please try again in 35.2s.", 35.2),
        ("Please retry in 250ms", 0.25),
        ("try again in 1h2m3s", 3723.0),
        ("{'retryDelay': '41s'}", 41.0),
        ("nothing useful here", None),
    ],
)
def test_wait_time_is_parsed_from_message(text, expected):
    got = _seconds_from_text(text)
    assert got == pytest.approx(expected) if expected is not None else got is None


def test_retry_after_header_wins():
    err = wrap(FakeSDKError("rate limited", 429, headers={"retry-after": "12"}))
    assert classify_provider_error(err).retry_after == 12.0


# -- friendly messages ------------------------------------------------------------


def test_rate_limit_message_mentions_wait_and_alternatives():
    err = wrap(FakeSDKError("Rate limit reached. Please try again in 7m12.5s.", 429))
    message = friendly_error_message(err)
    assert "rate-limiting" in message
    assert "8 minutes" in message
    assert "another model" in message


def test_rate_limit_without_wait_time():
    message = friendly_error_message(wrap(FakeSDKError("slow down", 429)))
    assert "Wait a moment" in message


def test_auth_message_points_to_settings():
    assert "Settings" in friendly_error_message(wrap(FakeSDKError("nope", 401)))


def test_transient_message():
    assert "temporarily unavailable" in friendly_error_message(wrap(FakeSDKError("boom", 503)))


def test_unclassified_provider_error_keeps_its_text():
    err = wrap(FakeSDKError("bad schema", 400), label="Groq call failed")
    assert friendly_error_message(err) == str(err)


def test_non_provider_errors_pass_through():
    assert friendly_error_message(ValueError("plain")) == "plain"


def test_error_codes():
    assert error_code(wrap(FakeSDKError("slow down", 429))) == "rate_limit"
    assert error_code(wrap(FakeSDKError("nope", 401))) == "auth"
    assert error_code(wrap(FakeSDKError("boom", 503))) == "transient"
    assert error_code(wrap(FakeSDKError("bad schema", 400))) == "error"
    assert error_code(ValueError("x")) == "error"
