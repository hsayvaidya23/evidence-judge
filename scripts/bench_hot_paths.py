#!/usr/bin/env python3
"""Time the pieces the unit suite spends most of its time in, so an optimisation is measured.

Run before and after a change:

    uv run python scripts/bench_hot_paths.py

Each row reports the median of repeated runs. The numbers are machine-specific; compare a run
before a change with one after on the same machine.
"""

from __future__ import annotations

import statistics
import time
from pathlib import Path

from evidence_judge.bench import BenchConfig, BenchmarkRunner, load_scenarios
from evidence_judge.config import read_settings
from evidence_judge.core.echo import _Folded
from evidence_judge.redact import Redactor

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "runs"

SAMPLE = (
    "Contact alice.secret@example.com or call +1 415 555 0142. Order #1042 was confirmed for "
    "the red kettle at $24.00. API key sk-live-1234567890abcdef and password hunter2 in the form. "
    "See https://shop.example.com/orders/1042?token=abc123 for details. " * 6
)


def timed(label: str, fn, repeat: int = 5) -> None:
    runs: list[float] = []
    for _ in range(repeat):
        start = time.perf_counter()
        fn()
        runs.append(time.perf_counter() - start)
    print(f"{label:<44} {statistics.median(runs) * 1000:8.1f} ms")


def main() -> int:
    import asyncio

    redactor = Redactor(b"bench")

    def redact() -> None:
        redactor.redact_text(SAMPLE)

    timed("redact one 1.2 KB text block", redact)
    timed("fold one 1.2 KB text block (echo)", lambda: _Folded(SAMPLE))

    scenarios = load_scenarios(FIXTURES)
    settings = read_settings()

    def bench() -> None:
        asyncio.run(BenchmarkRunner(settings, BenchConfig(seeds=1)).run(scenarios))

    timed("bench: every fixture run, 1 seed", bench, repeat=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
