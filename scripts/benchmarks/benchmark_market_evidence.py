"""Measure the stored-research workflow on a throwaway local PostgreSQL server.

  python scripts/benchmarks/benchmark_market_evidence.py [--subjects 200] [--requests 200]

Synthetic data, generated keys, a Unix-socket database and an in-process HTTP
client: no network and no provider. The numbers compare runs on one machine;
they are not a production forecast.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def _report(candidate: str, query: str) -> dict:
    return {"evidence_mode": "manual", "candidates": [{
        "candidate_id": candidate, "query": query, "observed_at": datetime.now(timezone.utc).date().isoformat(),
        "score": {"overall_marketplace_opportunity": 0.7, "overall_supplier_feasibility": 0.6},
        "evidence": [{"evidence_mode": "manual", "price": 19.99, "currency": "USD", "row": n} for n in range(40)],
    }]}


def _timed(call, count: int) -> dict[str, float]:
    samples = []
    started = time.perf_counter()
    for number in range(count):
        before = time.perf_counter()
        call(number)
        samples.append((time.perf_counter() - before) * 1000)
    total = time.perf_counter() - started
    samples.sort()
    return {"p50_ms": round(samples[count // 2], 2), "p95_ms": round(samples[int(count * 0.95) - 1], 2),
            "per_second": round(count / total, 1)}


def measure(dsn: str, subjects: int, requests: int) -> dict:
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    from fastapi.testclient import TestClient

    from backend.api import app
    from backend.deployment import identity_wiring as wiring
    from backend.deployment.migrations import apply_migrations
    from services.market_research.evidence_store import MarketEvidenceStore, ResearchSubject

    issuer, party = "https://issuer.example.test", "https://app.example.test"
    connect = wiring.postgres_connector(dsn)
    before = time.perf_counter()
    apply_migrations(connect)
    migrate_ms = round((time.perf_counter() - before) * 1000, 1)
    store = MarketEvidenceStore(connect)
    store.create_workspace("ws_bench", "internal", "Bench")
    store.add_member("ws_bench", issuer, "operator", "internal_operator")
    now = datetime.now(timezone.utc)

    def write(number: int) -> None:
        name = f"cand-{number}"
        body = _report(name, f"product {number}")
        store.record("ws_bench", ResearchSubject(name, f"product {number}"),
                     {"marketplace_report": body, "supplier_report": body}, now=now)

    result = {"migrate_ms": migrate_ms, "write": _timed(write, subjects), "repeat_write": _timed(write, subjects)}
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    entry = {**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key())), "kid": "k", "alg": "RS256"}
    with tempfile.TemporaryDirectory() as folder:
        jwks = Path(folder) / "jwks.json"
        jwks.write_text(json.dumps({"keys": [entry]}))
        saved = dict(app.dependency_overrides)
        deployment = wiring.configure_identity(app, {
            wiring.ISSUER_VAR: issuer, wiring.PARTIES_VAR: party, wiring.JWKS_VAR: str(jwks), wiring.DATABASE_VAR: dsn})
        if deployment.status != "ready":
            raise RuntimeError("benchmark identity configuration was rejected")
        token = jwt.encode({"iss": issuer, "sub": "operator", "azp": party, "exp": int(time.time()) + 3600}, key, "RS256", {"kid": "k"})
        client = TestClient(app)
        supplied: list[float] = []

        def read(number: int) -> None:
            response = client.post("/api/consulting-research/report", headers={"Authorization": f"Bearer {token}"}, json={
                "request_version": "consulting-live-research-request-v1", "query": f"product {number % subjects}"})
            response.raise_for_status()
            rows = response.json()["evidence_matrix"]
            supplied.append(sum(row["status"] == "supplied" for row in rows) / len(rows))

        try:
            read(0)
            result["authorized_report_request"] = _timed(read, requests)
            tracemalloc.start()
            for number in range(20):
                read(number)
            result["peak_python_heap_mb_20_requests"] = round(tracemalloc.get_traced_memory()[1] / 1e6, 2)
            tracemalloc.stop()
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(saved)
    result["evidence_pillars_supplied"] = round(sum(supplied) / len(supplied), 2)
    result["provider_requests"], result["provider_cost_usd"] = 0, 0
    return {"classification": "synthetic_local", "subjects": subjects, "requests": requests, **result}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--subjects", type=int, default=200)
    parser.add_argument("--requests", type=int, default=200)
    args = parser.parse_args()
    if not (20 <= args.subjects <= 5000 and 20 <= args.requests <= 5000):
        parser.error("counts must be between 20 and 5000")
    from tests.postgres_server import temporary_database, temporary_server

    with temporary_server() as server, temporary_database(server) as dsn:
        print(json.dumps(measure(dsn, args.subjects, args.requests), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
