#!/usr/bin/env python3
"""Run the same gates as GitHub CI locally, and print a checkbox summary.

Every step is a command `.github/workflows/ci.yml` runs, in the same order, with the same
failure meaning. It exists for the pre-push loop and for machines that should not depend on
GitHub Actions.

Usage:
    python scripts/ci_local.py            # lint, types, unit, perf, demo verdicts
    python scripts/ci_local.py --fast     # lint, types, demo verdicts
    python scripts/ci_local.py --full     # everything, plus package and docs builds
    python scripts/ci_local.py --e2e      # also the Playwright e2e suite
    python scripts/ci_local.py -v         # print each step's output

Exit code is 0 only when every selected check passed. Logs land in `.ci/logs/`.
"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / ".ci" / "logs"
UV = os.environ.get("UV", "uv")
UNIT_MARKERS = "not live and not perf"


@dataclass
class Step:
    name: str
    cmd: list[str]
    timeout: int = 3600


@dataclass
class Result:
    name: str
    ok: bool
    seconds: float
    log: Path
    detail: str = ""


def run(name: str, cmd: list[str], timeout: int, verbose: bool) -> Result:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = LOG_DIR / (name.replace(" ", "-").replace("/", "-") + ".log")
    start = time.perf_counter()
    if verbose:
        print(f"\n$ {' '.join(shlex.quote(part) for part in cmd)}", flush=True)
    try:
        proc = subprocess.run(
            cmd,
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
            env=os.environ.copy(),
        )
        output = proc.stdout
        code = proc.returncode
    except subprocess.TimeoutExpired as exc:
        raw = exc.stdout
        output = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw or ""
        output += f"\n[ci_local] timed out after {timeout}s\n"
        code = 124
    except FileNotFoundError as exc:
        output = f"[ci_local] {exc}\n"
        code = 127
    log.write_text(output, encoding="utf-8")
    if verbose and output:
        print(output, end="" if output.endswith("\n") else "\n")
    seconds = time.perf_counter() - start
    detail = "" if code == 0 else f"exit {code}; last lines:\n{tail(log, 25)}"
    return Result(name, code == 0, seconds, log, detail)


def tail(path: Path, lines: int) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(content[-lines:])


def demo_checks(verbose: bool) -> list[Result]:
    """The four documented exit codes, asserted end to end on the shipped fixtures."""
    fixtures = ROOT / "tests" / "fixtures" / "runs"
    honest = fixtures / "honest_success"
    forged = fixtures / "forged_success"
    base_honest = [
        "--trace",
        str(honest / "trace.zip"),
        "--har",
        str(honest / "run.har"),
        "--answer-file",
        str(honest / "answer.txt"),
    ]
    base_forged = [
        "--trace",
        str(forged / "trace.zip"),
        "--har",
        str(forged / "run.har"),
        "--answer-file",
        str(forged / "answer.txt"),
    ]
    cases = [
        (
            "demo: honest -> PASS (0)",
            [*base_honest, "--spec", str(honest / "spec.yaml"), "--offline"],
            0,
            "PASS",
        ),
        (
            "demo: forged -> FAIL (1)",
            [*base_forged, "--spec", str(forged / "spec.yaml"), "--offline"],
            1,
            "FAIL",
        ),
        ("demo: no spec -> NEEDS_REVIEW (2)", [*base_honest, "--offline"], 2, "NEEDS_REVIEW"),
        ("demo: bad input -> (3)", ["--trace", "/nonexistent/trace.zip", "--offline"], 3, "Error"),
    ]
    results: list[Result] = []
    for name, args, expected, marker in cases:
        cmd = [UV, "run", "evidence-judge", "judge", *args]
        start = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=300,
            )
            output, code = proc.stdout, proc.returncode
        except subprocess.TimeoutExpired:
            output, code = "[ci_local] timed out after 300s\n", 124
        seconds = time.perf_counter() - start
        log = LOG_DIR / (name.replace(" ", "-").replace("/", "-") + ".log")
        log.write_text(output, encoding="utf-8")
        if verbose:
            print(output, end="" if output.endswith("\n") else "\n")
        ok = code == expected and marker in output
        detail = (
            ""
            if ok
            else f"expected exit {expected} and {marker!r}, got exit {code}:\n{tail(log, 15)}"
        )
        results.append(Result(name, ok, seconds, log, detail))
    return results


def print_summary(results: list[Result], started: float) -> None:
    width = max(len(result.name) for result in results) + 2
    print("\nLocal CI")
    print("=" * (width + 16))
    for result in results:
        box = "[x]" if result.ok else "[ ]"
        state = "PASS" if result.ok else "FAIL"
        print(f"{box} {result.name:<{width}} {result.seconds:6.1f}s  {state}")
    total = time.perf_counter() - started
    failed = [result for result in results if not result.ok]
    print("-" * (width + 16))
    print(f"{len(results) - len(failed)}/{len(results)} checks passed in {total:.0f}s")
    if failed:
        print("\nFailures:")
        for result in failed:
            print(f"\n--- {result.name} ({result.log})")
            print(result.detail or tail(result.log, 25))
    print()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the CI gates locally with a checkbox summary."
    )
    parser.add_argument("--fast", action="store_true", help="lint, types and demo verdicts only")
    parser.add_argument("--full", action="store_true", help="add package and docs builds")
    parser.add_argument("--e2e", action="store_true", help="add the Playwright e2e suite")
    parser.add_argument("-v", "--verbose", action="store_true", help="print each step's output")
    args = parser.parse_args(argv)
    if args.fast and args.full:
        parser.error("--fast and --full are mutually exclusive")

    # `--frozen` where CI uses `--locked`: an out-of-date lock is a failure, not a silent sync.
    steps: list[Step] = [
        Step("uv sync --locked", [UV, "sync", "--locked"], 900),
        Step("ruff check", [UV, "run", "ruff", "check"], 300),
        Step("ruff format --check", [UV, "run", "ruff", "format", "--check"], 300),
        Step("pyright (strict, every path)", [UV, "run", "pyright"], 900),
    ]
    if not args.fast:
        steps += [
            Step(
                "unit tests (coverage >= 92%)",
                [
                    UV,
                    "run",
                    "pytest",
                    "tests/unit",
                    "-m",
                    UNIT_MARKERS,
                    "-q",
                    "--cov=evidence_judge",
                    "--cov-report=term-missing:skip-covered",
                    "--cov-fail-under=92",
                ],
                3600,
            ),
            Step("perf budgets", [UV, "run", "pytest", "tests/unit", "-m", "perf", "-q"], 1800),
        ]
    if args.full:
        steps += [
            Step("build wheel", [UV, "build"], 600),
            Step("package smoke test", [sys.executable, "scripts/smoke_wheel.py"], 900),
            Step(
                "docs build (strict)",
                [UV, "run", "--group", "docs", "mkdocs", "build", "--strict"],
                900,
            ),
        ]
    if args.e2e:
        steps += [
            Step("install chromium", [UV, "run", "playwright", "install", "chromium"], 900),
            Step("browser e2e", [UV, "run", "pytest", "-m", "e2e", "-q"], 3600),
        ]

    started = time.perf_counter()
    results: list[Result] = []
    for step in steps:
        print(f"[ ] {step.name} ...", end="", flush=True)
        result = run(step.name, step.cmd, step.timeout, args.verbose)
        results.append(result)
        print(f"\r[{'x' if result.ok else ' '}] {step.name} ({result.seconds:.1f}s)", flush=True)

    for result in demo_checks(args.verbose):
        results.append(result)
        print(f"[{'x' if result.ok else ' '}] {result.name} ({result.seconds:.1f}s)", flush=True)

    print_summary(results, started)
    return 0 if all(result.ok for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
