import io
import json
import zipfile
from pathlib import Path

import pytest

from clonehunter.gemini_client import Paused
from clonehunter.project import cosine, prepare, read_zip, search

SAMPLE = Path(__file__).resolve().parents[1] / "sample_codebase.zip"


def archive(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as zipped:
        for name, content in files:
            zipped.writestr(name, content)
    return output.getvalue()


def test_sample_contains_varied_methods():
    methods, warnings = read_zip(SAMPLE.read_bytes())
    assert len(methods) == 16 and not warnings
    assert {"clamp", "reverse", "sum", "normalizeSpaces"} <= {m.method_name for m in methods}


@pytest.mark.parametrize("name", ["../Bad.java", "/Bad.java", "C:/Bad.java", "a\\Bad.java"])
def test_unsafe_paths_rejected(name):
    with pytest.raises(ValueError, match="unsafe"):
        read_zip(archive([(name, "class Bad {}")]))


def test_bad_empty_large_and_too_many_methods():
    for data in (b"not zip", archive([("readme.txt", "hello")]), b"x" * 2_000_001):
        with pytest.raises(ValueError):
            read_zip(data)
    source = "class A {" + " ".join(f"void f{i}() {{}}" for i in range(31)) + "}"
    with pytest.raises(ValueError, match="30 methods"):
        read_zip(archive([("A.java", source)]))


def test_malformed_file_does_not_block_valid_file():
    methods, warnings = read_zip(
        archive(
            [("Bad.java", "class Bad { void broken("), ("Good.java", "class Good { void ok() {} }")]
        )
    )
    assert len(methods) == 1 and warnings


def test_prepare_search_and_cache(client):
    methods, _ = read_zip(SAMPLE.read_bytes())
    records = {}
    prepare(methods, records, client)
    assert len(records) == 16 and client.calls == 18
    prepare(methods, records, client)
    assert client.calls == 18
    results = search(records, "clamp a number", client)
    assert len(results) == 5 and all("source" in row and "embedding" not in row for row in results)
    calls = client.calls
    assert search(records, "clamp a number", client) == results and client.calls == calls


def test_missing_function_returns_no_match(client):
    methods, _ = read_zip(SAMPLE.read_bytes())
    records = {}
    prepare(methods, records, client)
    query = "Send an email"
    client.embed([query])
    ranked = sorted(
        records.values(), key=lambda r: -cosine(client.embed([query])[0], r["embedding"])
    )[:5]
    client.sdk.responses = [
        json.dumps(
            {
                "assessments": [
                    {
                        "method_id": row["method_id"],
                        "verdict": "related",
                        "reason": "No email sending code.",
                    }
                    for row in ranked
                ]
            }
        )
    ]
    assert search(records, query, client) == []


def test_preparation_resumes_after_quota(client, monkeypatch):
    methods, _ = read_zip(SAMPLE.read_bytes())
    records = {}
    original = client.summarize

    def capped(source):
        if client.calls >= 9:
            raise Paused("quota")
        return original(source)

    monkeypatch.setattr(client, "summarize", capped)
    with pytest.raises(Paused):
        prepare(methods, records, client)
    assert len(records) == 8
    monkeypatch.setattr(client, "summarize", original)
    prepare(methods, records, client)
    assert len(records) == 16 and client.calls == 18


@pytest.mark.parametrize("a,b", [([0, 0], [1, 0]), ([1], [1, 0]), ([float("nan")], [1])])
def test_invalid_vectors(a, b):
    with pytest.raises(ValueError):
        cosine(a, b)


def test_cosine():
    assert cosine([1, 0], [1, 0]) == 1
    assert cosine([1, 0], [0, 1]) == 0
