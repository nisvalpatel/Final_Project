"""Run the local demo, installing its dependencies if needed."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def environment(tests=False):
    python = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        interpreter = sys.executable if sys.version_info >= (3, 11) else None
        interpreter = interpreter or shutil.which("python3.12") or shutil.which("python3.11")
        if not interpreter:
            raise RuntimeError("Install Python 3.11 or newer, then rerun this command.")
        subprocess.run([interpreter, "-m", "venv", str(ROOT / ".venv")], check=True)
    imports = "import streamlit, clonehunter.project" + ("; import pytest" if tests else "")
    if subprocess.run([str(python), "-c", imports], capture_output=True).returncode:
        subprocess.run([str(python), "-m", "ensurepip"], check=True)
        subprocess.run(
            [str(python), "-m", "pip", "install", "-e", ".[dev]" if tests else "."],
            cwd=ROOT,
            check=True,
        )
    return str(python)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Start the CloneHunter browser demo.")
    parser.add_argument("--test", action="store_true", help="Run offline tests")
    args = parser.parse_args(argv)
    try:
        python = environment(args.test)
        command = (
            [python, "-m", "pytest", "-q"]
            if args.test
            else [
                python,
                "-m",
                "streamlit",
                "run",
                "src/clonehunter/app.py",
                "--server.address=127.0.0.1",
                "--server.headless=true",
                "--server.showEmailPrompt=false",
                "--browser.gatherUsageStats=false",
            ]
        )
        return subprocess.call(command, cwd=ROOT)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Startup failed: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
