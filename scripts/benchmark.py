import argparse
import json
import statistics
import time
from typing import List

from db.storage import StorageBackend


def run_iterations(fn, iterations: int) -> List[float]:
    samples_ms: List[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        fn()
        samples_ms.append((time.perf_counter() - t0) * 1000.0)
    return samples_ms


def summarize(name: str, samples_ms: List[float]) -> dict:
    total_s = sum(samples_ms) / 1000.0
    throughput = len(samples_ms) / total_s if total_s > 0 else 0.0
    return {
        "workload": name,
        "iterations": len(samples_ms),
        "min_ms": round(min(samples_ms), 3),
        "median_ms": round(statistics.median(samples_ms), 3),
        "mean_ms": round(statistics.mean(samples_ms), 3),
        "p95_ms": round(sorted(samples_ms)[int(0.95 * (len(samples_ms) - 1))], 3),
        "max_ms": round(max(samples_ms), 3),
        "throughput_ops_per_sec": round(throughput, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark search and status update latency (GQM Q3).")
    parser.add_argument("--iterations", type=int, default=50, help="Number of benchmark iterations")
    args = parser.parse_args()

    db = StorageBackend()
    sample_items = db.search_items(limit=1)
    sample_id = sample_items[0]["id"] if sample_items else None

    search_samples = run_iterations(
        lambda: db.search_items(query="backpack", status="OPEN", limit=25),
        args.iterations,
    )
    results = [summarize("basic_text_search", search_samples)]

    if sample_id:
        update_samples = run_iterations(
            lambda: db.update_status(sample_id, "MATCHED", changed_by="benchmark", enforce_transitions=False),
            args.iterations,
        )
        results.append(summarize("explicit_status_update", update_samples))

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()