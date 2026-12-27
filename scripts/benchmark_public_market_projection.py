"""Compare CLI enrichment with single-pass projection, never fetching market data."""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.commerce.opportunity_synthesis import build_product_opportunity_synthesis
from scripts import run_phase1_public_market_benchmark as cli


def single_pass(report):
    market = cli.to_marketplace_trend_report(report).to_dict()
    synthesis = build_product_opportunity_synthesis(market, None, None)
    return {**report, "marketplace_trend_report": market, "opportunity_synthesis": synthesis.to_dict()}


def _peak(fn, report):
    if tracemalloc.is_tracing():
        return None
    tracemalloc.start()
    try:
        fn(report)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def benchmark(iterations=100):
    if not 1 <= iterations <= 1000:
        raise ValueError("iterations must be 1..1000")
    candidates, warnings = cli.load_public_market_seed(cli.DEFAULT_SEED)
    if warnings or not candidates:
        raise ValueError("expected a clean fixture seed")
    report = cli.build_public_market_benchmark(candidates, allow_network=False).to_dict()
    if report["evidence_mode"] != "fixture_demo":
        raise ValueError("expected fixture_demo")
    original = json.dumps(report, sort_keys=True, allow_nan=False)
    expected = cli._enrich(report)
    variants = [("cli", cli._enrich), ("single_pass", single_pass)]
    samples = {key: [] for key, _ in variants}
    for index in range(iterations + 1):
        for key, fn in variants:
            start = time.perf_counter_ns()
            result = fn(report)
            elapsed = time.perf_counter_ns() - start
            if result != expected or json.dumps(report, sort_keys=True, allow_nan=False) != original:
                raise ValueError(f"{key}: output mismatch or input mutation")
            if index:
                samples[key].append(elapsed / 1e6)
        variants.reverse()
    timings = {}
    for key, fn in variants:
        values = samples[key]
        timings[key] = {
            "p50_ms": statistics.median(values),
            "p95_ms": sorted(values)[math.ceil(iterations * 0.95) - 1],
            "reports_per_second": 1000 / statistics.mean(values),
            "peak_python_bytes": _peak(fn, report),
        }
    return {
        "scope": "fixture_demo_enrichment_only",
        "iterations_per_variant": iterations,
        "candidates": report["candidates_tested"],
        "pricing_coverage": report["pricing_coverage"],
        "outputs_equal": True,
        "network_enabled": False,
        "timings": timings,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=100)
    print(json.dumps(benchmark(parser.parse_args().iterations), indent=2))
