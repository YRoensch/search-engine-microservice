from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import statistics
import time
from typing import Any

from candidate_a_precomputed_keys import PrecomputedTopKEngine
from candidate_b_inverted_index import InvertedIndexEngine
from tests.catalog_factory import build_catalog

WORKLOAD = [
    ("keyboard", "peripherals", 150.0, 20),
    ("pro", None, 300.0, 20),
    ("", "audio", 200.0, 15),
    ("studio monitor", "displays", None, 10),
    ("drive", "storage", 120.0, 25),
]


@dataclass(frozen=True)
class BenchResult:
    name: str
    mean_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    passed: bool

    def format_line(self, budget_ms: float) -> str:
        status = "PASS" if self.passed else "FAIL"
        return (
            f"{self.name:26s} | mean={self.mean_ms:6.3f}ms | p50={self.p50_ms:6.3f}ms | "
            f"p95={self.p95_ms:6.3f}ms | p99={self.p99_ms:6.3f}ms | budget<{budget_ms}ms -> {status}"
        )


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(len(ordered) * pct))
    return ordered[idx]


def _product_tuple(p: Any) -> tuple[str, str, str, float, float]:
    return (p.id, p.name, p.category, p.price, p.rating)


def run_bench(name: str, engine: Any, iterations: int, budget_ms: float) -> BenchResult:
    durations_ms: list[float] = []
    for i in range(iterations):
        q, cat, max_p, lim = WORKLOAD[i % len(WORKLOAD)]
        start = time.perf_counter()
        engine.search(q, cat, max_p, lim)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        durations_ms.append(elapsed_ms)

    p50 = percentile(durations_ms, 0.50)
    p95 = percentile(durations_ms, 0.95)
    p99 = percentile(durations_ms, 0.99)
    mean = statistics.mean(durations_ms)
    return BenchResult(
        name=name,
        mean_ms=mean,
        p50_ms=p50,
        p95_ms=p95,
        p99_ms=p99,
        passed=p95 < budget_ms,
    )


def verify_parity(a: Any, b: Any) -> tuple[bool, str]:
    for q, cat, max_p, lim in WORKLOAD:
        res_a = [_product_tuple(p) for p in a.search(q, cat, max_p, lim)]
        res_b = [_product_tuple(p) for p in b.search(q, cat, max_p, lim)]
        if res_a != res_b:
            return False, f"Mismatch on {(q, cat, max_p, lim)} (A={len(res_a)}, B={len(res_b)})"
    return True, f"OK across {len(WORKLOAD)} workload profiles"


def append_decision_summary(
    decision_path: Path,
    timestamp: str,
    catalog_size: int,
    iterations: int,
    budget_ms: float,
    parity_ok: bool,
    parity_detail: str,
    res_a: BenchResult,
    res_b: BenchResult,
) -> None:
    if not decision_path.exists():
        decision_path.write_text("# Catalog Search Decision Log\n", encoding="utf-8")

    existing = decision_path.read_text(encoding="utf-8")
    prefix = ""
    if existing and not existing.endswith("\n"):
        prefix = "\n\n"
    elif existing and not existing.endswith("\n\n"):
        prefix = "\n"

    parity_label = "PASS" if parity_ok else "FAIL"
    summary_block = (
        f"{prefix}## Run {timestamp}\n"
        f"- **Config:** catalog_size={catalog_size}, iterations={iterations}, budget<{budget_ms}ms\n"
        f"- **verify_parity:** {parity_label} ({parity_detail})\n"
        f"- **Candidate A (Top-K Heap):** p95={res_a.p95_ms:.3f}ms, mean={res_a.mean_ms:.3f}ms, "
        f"budget={'PASS' if res_a.passed else 'FAIL'}\n"
        f"- **Candidate B (Inverted+Sort):** p95={res_b.p95_ms:.3f}ms, mean={res_b.mean_ms:.3f}ms, "
        f"budget={'PASS' if res_b.passed else 'FAIL'}\n"
    )

    with decision_path.open("a", encoding="utf-8") as fh:
        fh.write(summary_block)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog-size", type=int, default=5000)
    parser.add_argument("--iterations", type=int, default=500)
    parser.add_argument("--budget-ms", type=float, default=25.0)
    parser.add_argument("--log-file", type=Path, default=Path("logs/benchmark_run.log"))
    parser.add_argument("--decision-file", type=Path, default=Path("DECISION.md"))
    args = parser.parse_args()

    catalog = build_catalog(args.catalog_size)
    engine_a = PrecomputedTopKEngine(catalog)
    engine_b = InvertedIndexEngine(catalog)

    parity_ok, parity_detail = verify_parity(engine_a, engine_b)
    res_a = run_bench("Candidate A (Top-K Heap)", engine_a, args.iterations, args.budget_ms)
    res_b = run_bench("Candidate B (Inverted+Sort)", engine_b, args.iterations, args.budget_ms)

    timestamp = datetime.now(timezone.utc).isoformat()
    lines = [
        f"timestamp={timestamp} catalog_size={args.catalog_size} iterations={args.iterations} budget_ms={args.budget_ms}",
        f"parity={'OK' if parity_ok else 'FAIL'} detail=\"{parity_detail}\"",
        res_a.format_line(args.budget_ms),
        res_b.format_line(args.budget_ms),
    ]

    output = "\n".join(lines)
    print(output)

    args.log_file.parent.mkdir(parents=True, exist_ok=True)
    with args.log_file.open("a", encoding="utf-8") as fh:
        fh.write(output + "\n\n")

    append_decision_summary(
        decision_path=args.decision_file,
        timestamp=timestamp,
        catalog_size=args.catalog_size,
        iterations=args.iterations,
        budget_ms=args.budget_ms,
        parity_ok=parity_ok,
        parity_detail=parity_detail,
        res_a=res_a,
        res_b=res_b,
    )


if __name__ == "__main__":
    main()