import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

import clonehunter.gemini_client as gemini
from clonehunter.project import cosine

from .conftest import Clock, FakeSDK
from .test_project import archive

ROOT = Path(__file__).resolve().parents[1]


def test_upload_prepare_search_and_new_upload(monkeypatch):
    real_client = gemini.GeminiClient
    clock = Clock()
    monkeypatch.setattr(
        gemini,
        "GeminiClient",
        lambda store: real_client(store, sdk=FakeSDK(), clock=clock.time, sleep=clock.sleep),
    )
    app = AppTest.from_file(str(ROOT / "src/clonehunter/app.py")).run()
    assert not app.exception and app.title[0].value == "CloneHunter"
    app.file_uploader[0].upload(
        "sample.zip", (ROOT / "sample_codebase.zip").read_bytes(), "application/zip"
    ).run()
    assert not app.exception
    assert len(app.session_state["methods"]) == 16
    assert app.button[1].disabled
    app.button[0].click().run()
    assert not app.exception and len(app.session_state["records"]) == 16
    assert not app.button[1].disabled
    app.text_input[0].set_value("clamp a number")
    app.button[1].click().run()
    assert not app.exception and app.code
    app.file_uploader[0].upload(
        "other.zip", archive([("Other.java", "class Other { void hello() {} }")]), "application/zip"
    ).run()
    assert len(app.session_state["methods"]) == 1 and not app.session_state["records"]
    assert "results" not in app.session_state


def test_invalid_zip_and_missing_key(monkeypatch):
    app = AppTest.from_file(str(ROOT / "src/clonehunter/app.py")).run()
    app.file_uploader[0].upload("bad.zip", b"broken", "application/zip").run()
    assert app.error and not app.exception
    app.file_uploader[0].upload(
        "ok.zip", archive([("A.java", "class A { void f() {} }")]), "application/zip"
    ).run()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    # The app's explicit local dotenv loading is bypassed only for this no-key test.
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_, **__: None)
    app.button[0].click().run()
    assert app.warning and not app.exception


def test_no_match_clears_previous_source_results(monkeypatch):
    real_client = gemini.GeminiClient
    clock = Clock()
    monkeypatch.setattr(
        gemini,
        "GeminiClient",
        lambda store: real_client(store, sdk=FakeSDK(), clock=clock.time, sleep=clock.sleep),
    )
    app = AppTest.from_file(str(ROOT / "src/clonehunter/app.py")).run()
    app.file_uploader[0].upload(
        "sample.zip", (ROOT / "sample_codebase.zip").read_bytes(), "application/zip"
    ).run()
    app.button[0].click().run()
    app.text_input[0].set_value("clamp a number")
    app.button[1].click().run()
    assert app.code
    client = app.session_state["client"]
    query = "Send an email"
    vector = client.embed([query])[0]
    ranked = sorted(
        app.session_state["records"].values(), key=lambda row: -cosine(vector, row["embedding"])
    )[:5]
    client.sdk.responses = [
        json.dumps(
            {
                "assessments": [
                    {
                        "method_id": row["method_id"],
                        "verdict": "related",
                        "reason": "No email code.",
                    }
                    for row in ranked
                ]
            }
        )
    ]
    app.text_input[0].set_value(query)
    app.button[1].click().run()
    assert not app.exception and not app.code
    assert any("No likely match" in item.value for item in app.info)
