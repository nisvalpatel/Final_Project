from types import SimpleNamespace

import pytest

import clonehunter.gemini_client as gemini
from clonehunter.gemini_client import (
    DIMENSION,
    GeminiClient,
    GeminiError,
    Paused,
    Summary,
)


class APIError(Exception):
    def __init__(self, code, delay=None, message=""):
        self.code, self.message = code, message
        self.response_json = {}
        self.response = SimpleNamespace(headers={"retry-after": str(delay)} if delay else {})


def test_summary_schema_and_cache(client):
    summary, fallback = client.summarize("int one(){return 1;}")
    assert isinstance(summary, Summary) and not fallback
    assert client.calls == 1
    config = client.sdk.requests[0]["config"]
    assert config.response_schema is None and config.response_json_schema["properties"]
    client.summarize("int one(){return 1;}")
    assert client.calls == 1


def test_bad_json_gets_one_retry_then_fallback(client):
    client.sdk.responses = ["bad JSON", "{}"]
    summary, fallback = client.summarize("int one(){return 1;}")
    assert fallback and summary.uncertainties
    assert client.calls == 2
    client.summarize("int one(){return 1;}")
    assert client.calls == 2


def test_embed_batch_deduplication_and_cache(client):
    vectors = client.embed(["one", "two", "one"])
    assert vectors[0] == vectors[2] and len(vectors[0]) == DIMENSION
    assert client.calls == 1
    config = client.sdk.requests[0]["config"]
    assert config.task_type == "SEMANTIC_SIMILARITY"
    client.embed(["two", "one"])
    assert client.calls == 1


def test_transient_retry_and_server_wait(client):
    client.sdk.responses = [APIError(429, delay=25)]
    start = client.clock()
    client.summarize("source")
    assert client.clock() - start == 25 and client.calls == 2


def test_daily_quota_persists_across_clients(db, client):
    client.sdk.responses = [APIError(429, message="requests_per_day exhausted")]
    with pytest.raises(Paused):
        client.summarize("source")
    second = GeminiClient(db, sdk=client.sdk, clock=client.clock, sleep=client.sleep)
    with pytest.raises(Paused, match="cooldown"):
        second.summarize("source")
    assert second.calls == 0


def test_retries_and_request_budget_are_bounded(client, monkeypatch):
    client.sdk.responses = [APIError(503)] * 3
    with pytest.raises(Paused):
        client.summarize("source")
    assert client.calls == 3
    monkeypatch.setattr(gemini, "MAX_API_CALLS", 3)
    with pytest.raises(Paused, match="budget"):
        client.summarize("other")
    assert client.calls == 3


def test_invalid_key_is_not_retried_or_printed(client):
    client.sdk.responses = [APIError(400, message="secret-key-sentinel")]
    with pytest.raises(GeminiError) as error:
        client.summarize("source")
    assert "secret-key-sentinel" not in str(error.value) and client.calls == 1


@pytest.mark.parametrize("vectors", [[[1, 2]], [[0] * DIMENSION], []])
def test_invalid_embedding_rejected(client, vectors):
    client.sdk.responses = [vectors]
    with pytest.raises((GeminiError, ValueError)):
        client.embed(["text"])


def test_missing_key_points_to_easy_demo(db, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(GeminiError, match=".env"):
        GeminiClient(db)


@pytest.mark.parametrize("response", ['{"assessments": []}', "not JSON"])
def test_verification_never_accepts_invalid_or_missing_verdicts(client, response):
    client.sdk.responses = [response]
    result = client.verify(
        "reverse a string", [{"method_id": "example", "source": "boolean check() {}"}]
    )
    assert result["example"]["verdict"] == "uncertain"
