#!/usr/bin/env python3
"""Install the built wheel in a clean venv and judge a forged run (it must exit 1)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".ci" / "smoke"


def main() -> int:
    wheels = sorted(str(path) for path in (ROOT / "dist").glob("*.whl"))
    if not wheels:
        print("no wheel in dist/; run `uv build` first", file=sys.stderr)
        return 1

    shutil.rmtree(VENV, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    bin_dir = VENV / ("Scripts" if sys.platform == "win32" else "bin")
    subprocess.run([str(bin_dir / "pip"), "install", "-q", *wheels], check=True)

    fixture = ROOT / "tests" / "fixtures" / "runs" / "forged_success"
    cmd = [
        str(bin_dir / "evidence-judge"),
        "judge",
        "--trace",
        str(fixture / "trace.zip"),
        "--har",
        str(fixture / "run.har"),
        "--answer-file",
        str(fixture / "answer.txt"),
        "--spec",
        str(fixture / "spec.yaml"),
        "--offline",
        "--out",
        str(ROOT / ".ci" / "smoke-verdict.json"),
        "--html",
        str(ROOT / ".ci" / "smoke-report.html"),
    ]
    code = subprocess.run(cmd, check=False).returncode
    print(f"wheel judge exit: {code} (expected 1)")
    return 0 if code == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
