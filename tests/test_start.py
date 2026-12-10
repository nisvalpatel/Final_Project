from pathlib import Path

import start


def test_launcher_starts_local_frontend(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(start, "environment", lambda *_: "/fake/python")
    monkeypatch.setattr(
        start.subprocess, "call", lambda args, **kwargs: calls.append((args, kwargs)) or 0
    )
    monkeypatch.chdir(tmp_path)
    assert start.main([]) == 0
    assert calls[0][0][1:4] == ["-m", "streamlit", "run"]
    assert "--server.address=127.0.0.1" in calls[0][0]
    assert "--server.headless=true" in calls[0][0]
    assert "--server.showEmailPrompt=false" in calls[0][0]
    assert "--browser.gatherUsageStats=false" in calls[0][0]
    assert Path(calls[0][1]["cwd"]) == start.ROOT


def test_launcher_test_command(monkeypatch):
    calls = []
    monkeypatch.setattr(start, "environment", lambda *_: "/fake/python")
    monkeypatch.setattr(start.subprocess, "call", lambda args, **_: calls.append(args) or 0)
    assert start.main(["--test"]) == 0
    assert calls[0][1:] == ["-m", "pytest", "-q"]
