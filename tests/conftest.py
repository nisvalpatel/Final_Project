import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from clonehunter.gemini_client import (
    DIMENSION,
    GeminiClient,
    MemoryStore,
    Summary,
    cache_key,
)

TOY = Path(__file__).resolve().parents[1] / "data/toy_java_repo"


class Clock:
    now = 1700000000.0

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeSDK:
    """Tests API plumbing, not semantic model quality. Never connects to the network."""

    def __init__(self):
        self.models = self
        self.requests = []
        self.responses = []

    def result(self, default):
        result = self.responses.pop(0) if self.responses else default
        if isinstance(result, Exception):
            raise result
        return result

    def generate_content(self, **kwargs):
        self.requests.append(kwargs)
        if "assessments" in kwargs["config"].response_json_schema.get("properties", {}):
            payload = json.loads(kwargs["contents"].split("\n", 1)[1])
            return SimpleNamespace(
                text=self.result(
                    json.dumps(
                        {
                            "assessments": [
                                {
                                    "method_id": row["method_id"],
                                    "verdict": "likely_match",
                                    "reason": "Fixture verdict.",
                                }
                                for row in payload["candidates"]
                            ]
                        }
                    )
                )
            )
        summary = Summary(
            purpose=f"Fake behavior {cache_key(kwargs['contents'])[:12]}",
            inputs=[],
            outputs="Test value",
            side_effects=[],
            edge_cases=[],
            uncertainties=[],
        )
        return SimpleNamespace(text=self.result(summary.model_dump_json()))

    def embed_content(self, **kwargs):
        self.requests.append(kwargs)
        vectors = [
            [(int(cache_key(text)[i % 60 : i % 60 + 2], 16) + 1) / 256 for i in range(DIMENSION)]
            for text in kwargs["contents"]
        ]
        return SimpleNamespace(embeddings=[SimpleNamespace(values=v) for v in self.result(vectors)])

    def close(self):
        pass


@pytest.fixture
def db():
    return MemoryStore()


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.delenv("GEMINI_GENERATION_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_EMBEDDING_MODEL", raising=False)
    clock = Clock()
    return GeminiClient(db, sdk=FakeSDK(), clock=clock.time, sleep=clock.sleep)
