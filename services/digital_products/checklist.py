"""services.digital_products.checklist — build_launch_checklist."""
from __future__ import annotations

from typing import Any

from .schemas import DigitalOffer, DigitalProductValidation, FunnelPlan


def build_launch_checklist(
    offer: DigitalOffer, funnel: FunnelPlan, validation: DigitalProductValidation,
) -> list[dict[str, Any]]:
    """Never raises."""
    return [
        {"item": "offer name, target customer, and transformation promised are defined", "done": bool(offer.offer_name and offer.target_customer)},
        {"item": "price is set", "done": offer.price > 0},
        {"item": "lead magnet and funnel steps are defined", "done": bool(funnel.funnel_steps)},
        {"item": "sales page structure drafted", "done": bool(funnel.sales_page_structure)},
        {"item": "pre-launch traffic scenario calculated", "done": validation.traffic_estimate_status == "scenario"},
        {"item": "validation scenario is viable or strong (planning only; paid traffic requires separate approval)", "done": validation.traffic_estimate_status == "scenario" and validation.verdict in ("viable", "strong")},
        {"item": "payment processing configured (Stripe or equivalent)", "done": False},
        {"item": "delivery mechanism ready (download link / course platform / calendar booking)", "done": False},
        {"item": "analytics/tracking configured on the sales page and checkout", "done": False},
    ]
