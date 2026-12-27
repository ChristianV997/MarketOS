"""api.routes.simulation — simulation layer scores, health report, and calibration audit."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from api.routes.event_access import event_read_gate

_log = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(event_read_gate)])


@router.get("/simulation/scores")
def simulation_scores(limit: int = 20):
    """Return top-ranked simulation scores from the most recent scoring run."""
    try:
        from simulation.engine import simulation_engine
        from core.signals import signal_engine as _sig
        from core.content.patterns import pattern_store
        from core.content.playbook import playbook_memory

        patterns = pattern_store.get_patterns()
        all_playbooks = {p.product: p for p in playbook_memory.all()}
        signals = _sig.get()[:limit]
        ranked = simulation_engine.score_signals(
            signals,
            patterns=patterns,
            playbooks=all_playbooks,
        )
        return {
            "scores": [r.to_dict() for r in ranked],
            "total": len(ranked),
            "model_info": simulation_engine.report().get("model", {}),
        }
    except Exception:
        _log.warning("simulation_scores_failed")
        return {"error": "internal_error", "scores": []}


@router.get("/simulation/report")
def simulation_report():
    """Return simulation layer health: calibration stats, model info, replay row count."""
    try:
        from simulation.engine import simulation_engine
        return simulation_engine.report()
    except Exception:
        _log.warning("simulation_report_failed")
        return {"error": "internal_error"}


@router.get("/simulation/calibration")
def simulation_calibration():
    """Return prediction-vs-reality calibration audit (MAE, RMSE, bias, per-product)."""
    try:
        from simulation.calibration import calibration_store
        return calibration_store.summary()
    except Exception:
        _log.warning("simulation_calibration_failed")
        return {"error": "internal_error"}


__all__ = ["router"]
