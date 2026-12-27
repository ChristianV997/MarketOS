"""Failure contracts for the portfolio API routes.

The route-level tests deliberately patch the existing domain authorities.  They
verify the boundary response without running providers, simulation jobs, or
live portfolio work.
"""

import sys
import types

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.routes import portfolio as portfolio_routes


def test_portfolio_failure_is_unavailable_without_reflecting_exception(
    sign_in_operator, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    portfolio_engine = types.ModuleType("backend.decision.portfolio_engine")

    def fail() -> dict[str, float]:
        raise RuntimeError("secret-path/canary-token")

    portfolio_engine.get_allocations = fail
    portfolio_engine.top_products = lambda *, n: []
    monkeypatch.setitem(sys.modules, "backend.decision.portfolio_engine", portfolio_engine)

    with pytest.raises(HTTPException) as exc_info:
        portfolio_routes.portfolio()

    assert "portfolio_allocation_unavailable" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "secret-path" not in caplog.text
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == {
        "status": "unavailable",
        "error": "portfolio_unavailable",
    }

    app = FastAPI()
    app.include_router(portfolio_routes.router)
    sign_in_operator(app)
    response = TestClient(app).get("/portfolio")
    assert response.status_code == 503
    assert response.json() == {
        "detail": {
            "status": "unavailable",
            "error": "portfolio_unavailable",
        }
    }
    assert "secret-path" not in response.text
    assert "canary-token" not in response.text


def test_portfolio_success_schema_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    portfolio_engine = types.ModuleType("backend.decision.portfolio_engine")

    portfolio_engine.get_allocations = lambda: {"sku-a": 1.0}
    portfolio_engine.top_products = lambda *, n: [{"product": "sku-a"}]
    monkeypatch.setitem(sys.modules, "backend.decision.portfolio_engine", portfolio_engine)

    assert portfolio_routes.portfolio() == {
        "allocations": {"sku-a": 1.0},
        "top_products": [{"product": "sku-a"}],
    }


def test_opportunities_failure_is_unavailable_and_bounded(
    sign_in_operator, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fail(*_args, **_kwargs):
        raise RuntimeError("/private/server/path")

    simulation_engine = types.SimpleNamespace(score_signals=fail)
    monkeypatch.setitem(
        sys.modules,
        "simulation.engine",
        types.SimpleNamespace(simulation_engine=simulation_engine),
    )
    monkeypatch.setitem(
        sys.modules,
        "core.content.patterns",
        types.SimpleNamespace(
            pattern_store=types.SimpleNamespace(get_patterns=lambda: {})
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "core.content.playbook",
        types.SimpleNamespace(
            playbook_memory=types.SimpleNamespace(all=lambda: [])
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "simulation.calibration",
        types.SimpleNamespace(
            calibration_store=types.SimpleNamespace(
                summary=lambda: {"by_product": {}}
            )
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "core.signals",
        types.SimpleNamespace(
            signal_engine=types.SimpleNamespace(get=lambda: [])
        ),
    )

    with pytest.raises(HTTPException) as exc_info:
        portfolio_routes.opportunities(limit=100)

    assert "opportunities_unavailable" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "/private/server/path" not in caplog.text
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == {
        "status": "unavailable",
        "error": "opportunities_unavailable",
    }

    app = FastAPI()
    app.include_router(portfolio_routes.router)
    sign_in_operator(app)
    response = TestClient(app).get("/opportunities?limit=100")
    assert response.status_code == 503
    assert response.json() == {
        "detail": {
            "status": "unavailable",
            "error": "opportunities_unavailable",
        }
    }
    assert len(response.text) < 512
    assert "/private/server/path" not in response.text


def _store_with_records(monkeypatch: pytest.MonkeyPatch, product: str, count: int):
    from simulation import calibration

    store = calibration.CalibrationStore()
    for _ in range(count):
        store.record(product, predicted=1.5, actual=1.2)
    monkeypatch.setattr(calibration, "calibration_store", store)
    return store


def test_calibration_counts_reach_beyond_the_five_most_active_products(monkeypatch: pytest.MonkeyPatch) -> None:
    from core import intelligence_loop
    from core.signals import signal_engine

    store = _store_with_records(monkeypatch, "sixth", 5)
    for index in range(5):
        for _ in range(6):
            store.record(f"busier-{index}", predicted=1.5, actual=1.2)
    for _ in range(4):
        store.record("thin", predicted=1.5, actual=1.2)
    monkeypatch.setattr(signal_engine, "get", lambda **_: [
        {"product": "sixth", "score": 0.9}, {"product": "thin", "score": 0.8}])

    items = {i["product"]: i for i in portfolio_routes.opportunities(limit=5)["opportunities"]}

    assert (items["sixth"]["calibrated"], items["sixth"]["calibration_records"]) == (True, 5)
    assert (items["thin"]["calibrated"], items["thin"]["calibration_records"]) == (False, 4)
    assert intelligence_loop._is_calibrated("sixth") is True
    assert intelligence_loop._is_calibrated("thin") is False
    assert len(store.summary()["by_product"]) == 5


def test_opportunities_reads_real_calibration_records(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.signals import signal_engine

    _store_with_records(monkeypatch, "offline-widget", 5)
    monkeypatch.setattr(signal_engine, "get", lambda **_: [{"product": "offline-widget", "score": 0.9}])

    (item,) = portfolio_routes.opportunities(limit=5)["opportunities"]

    assert (item["calibrated"], item["calibration_records"]) == (True, 5)


def test_intelligence_loop_sees_a_calibrated_product(monkeypatch: pytest.MonkeyPatch) -> None:
    from core import intelligence_loop

    _store_with_records(monkeypatch, "offline-widget", 5)

    assert intelligence_loop._is_calibrated("offline-widget") is True
    assert intelligence_loop._is_calibrated("never-recorded") is False
