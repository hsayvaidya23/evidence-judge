#!/usr/bin/env python3
"""Judge a forged run and REQUIRE exit code 1 (FAIL). Used by CI and make ci-local."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check(directory: Path, expected: int) -> int:
    cmd = [
        sys.executable,
        "-m",
        "evidence_judge",
        "judge",
        "--trace",
        str(directory / "trace.zip"),
        "--har",
        str(directory / "run.har"),
        "--answer-file",
        str(directory / "answer.txt"),
        "--spec",
        str(directory / "spec.yaml"),
        "--offline",
        "-q",
    ]
    code = subprocess.run(cmd, cwd=ROOT, check=False).returncode
    print(f"{directory.name}: exit {code} (expected {expected})")
    return 0 if code == expected else 1


def main() -> int:
    runs = ROOT / "tests" / "fixtures" / "runs"
    failed = check(runs / "forged_success", 1) | check(runs / "honest_success", 0)
    return failed


if __name__ == "__main__":
    raise SystemExit(main())
