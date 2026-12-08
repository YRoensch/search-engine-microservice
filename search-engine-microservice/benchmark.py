from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import statistics
import sys
import time
from typing import Any

from tests.catalog_factory import build_catalog

PROJECT_DIR = Path(__file__).resolve().parent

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
            f"{self.name:30s} | mean={self.mean_ms:6.3f}ms | p50={self.p50_ms:6.3f}ms | "
            f"p95={self.p95_ms:6.3f}ms | p99={self.p99_ms:6.3f}ms | budget<{budget_ms}ms -> {status}"
        )


def _resolve_project_path(raw_path: Path) -> Path:
    """Resolve relative paths against PROJECT_DIR when not found in cwd."""
    if raw_path.is_absolute():
        return raw_path
    if raw_path.exists():
        return raw_path.resolve()
    anchored = PROJECT_DIR / raw_path
    return anchored.resolve() if anchored.exists() or not raw_path.parent.exists() else raw_path.resolve()


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(len(ordered) * pct))
    return ordered[idx]


def _product_tuple(p: Any) -> tuple[str, str, str, float, float]:
    return (p.id, p.name, p.category, p.price, p.rating)


def load_engine_from_spec(spec: str, catalog: list[Any]) -> tuple[str, Any]:
    """Load an engine instance from a script path (optional 'path/to/file.py:ClassName')."""
    if ":" in spec:
        file_part, class_name = spec.split(":", 1)
    else:
        file_part, class_name = spec, ""

    script_path = _resolve_project_path(Path(file_part))
    if not script_path.exists():
        raise FileNotFoundError(f"Script not found: {script_path}")

    module_name = f"bench_mod_{script_path.stem}_{abs(hash(str(script_path.resolve())))}"
    module_spec = importlib.util.spec_from_file_location(module_name, script_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f"Could not load module from {script_path}")

    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_name] = module
    module_spec.loader.exec_module(module)

    if class_name:
        cls = getattr(module, class_name)
    else:
        candidates = [
            obj
            for name, obj in vars(module).items()
            if isinstance(obj, type)
            and name != "SearchEngine"
            and callable(getattr(obj, "search", None))
        ]
        if not candidates:
            raise AttributeError(f"No search engine class with .search() found in {script_path}")
        cls = candidates[0]

    label = f"{script_path.stem}:{cls.__name__}"
    return label, cls(catalog)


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


def verify_parity(engines: list[tuple[str, Any]]) -> tuple[bool, str]:
    if len(engines) < 2:
        return True, "Skipped (fewer than 2 engines provided)"

    base_name, base_engine = engines[0]
    for q, cat, max_p, lim in WORKLOAD:
        base_res = [_product_tuple(p) for p in base_engine.search(q, cat, max_p, lim)]
        for other_name, other_engine in engines[1:]:
            other_res = [_product_tuple(p) for p in other_engine.search(q, cat, max_p, lim)]
            if base_res != other_res:
                return (
                    False,
                    f"Mismatch on {(q, cat, max_p, lim)} between {base_name} ({len(base_res)}) "
                    f"and {other_name} ({len(other_res)})",
                )
    return True, f"OK across {len(WORKLOAD)} workload profiles"


def append_decision_summary(
    decision_path: Path,
    timestamp: str,
    catalog_size: int,
    iterations: int,
    budget_ms: float,
    parity_ok: bool,
    parity_detail: str,
    results: list[BenchResult],
) -> None:
    if not decision_path.exists():
        decision_path.write_text("# Catalog Search Service\n", encoding="utf-8")

    existing = decision_path.read_text(encoding="utf-8")
    prefix = ""
    if existing and not existing.endswith("\n"):
        prefix = "\n\n"
    elif existing and not existing.endswith("\n\n"):
        prefix = "\n"

    parity_label = "PASS" if parity_ok else "FAIL"
    result_lines = "\n".join(
        f"- **{r.name}:** p95={r.p95_ms:.3f}ms, mean={r.mean_ms:.3f}ms, "
        f"budget={'PASS' if r.passed else 'FAIL'}"
        for r in results
    )
    summary_block = (
        f"{prefix}## Run {timestamp}\n"
        f"- **Config:** catalog_size={catalog_size}, iterations={iterations}, budget<{budget_ms}ms\n"
        f"- **verify_parity:** {parity_label} ({parity_detail})\n"
        f"{result_lines}\n"
    )

    with decision_path.open("a", encoding="utf-8") as fh:
        fh.write(summary_block)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--scripts",
        nargs="+",
        default=[
            "service.py",
            "candidate_a_precomputed_keys.py",
            "../docs/arc42/OLD_candidate_b_inverted_index.py",
        ],
        help="One or more script paths (optional 'script.py:ClassName') to benchmark.",
    )
    parser.add_argument("--catalog-size", type=int, default=5000)
    parser.add_argument("--iterations", type=int, default=500)
    parser.add_argument("--budget-ms", type=float, default=25.0)
    parser.add_argument(
        "--log-file",
        type=Path,
        default=PROJECT_DIR / "logs" / "benchmark_run.log",
    )
    parser.add_argument(
        "--decision-file",
        type=Path,
        default=PROJECT_DIR / "DECISION.md",
    )
    args = parser.parse_args()

    log_file = _resolve_project_path(args.log_file)
    decision_file = _resolve_project_path(args.decision_file)

    catalog = build_catalog(args.catalog_size)
    loaded_engines = [load_engine_from_spec(spec, catalog) for spec in args.scripts]

    parity_ok, parity_detail = verify_parity(loaded_engines)
    results = [
        run_bench(name, engine, args.iterations, args.budget_ms)
        for name, engine in loaded_engines
    ]

    timestamp = datetime.now(timezone.utc).isoformat()
    lines = [
        f"timestamp={timestamp} catalog_size={args.catalog_size} iterations={args.iterations} budget_ms={args.budget_ms}",
        f"parity={'OK' if parity_ok else 'FAIL'} detail=\"{parity_detail}\"",
        *(r.format_line(args.budget_ms) for r in results),
    ]

    output = "\n".join(lines)
    print(output)

    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("a", encoding="utf-8") as fh:
        fh.write(output + "\n\n")

    append_decision_summary(
        decision_path=decision_file,
        timestamp=timestamp,
        catalog_size=args.catalog_size,
        iterations=args.iterations,
        budget_ms=args.budget_ms,
        parity_ok=parity_ok,
        parity_detail=parity_detail,
        results=results,
    )


if __name__ == "__main__":
    main()