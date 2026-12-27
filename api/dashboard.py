from fastapi import APIRouter, Depends

from backend.core.state import SystemState
from api.routes.event_access import event_read_gate

router = APIRouter(dependencies=[Depends(event_read_gate)])


@router.get("/product/{product_id}")
def product_lifecycle(product_id: str):
    state = SystemState()
    events = [row for row in state.event_log.rows if row.get("product_id") == product_id]

    return [
        {
            "timestamp": event.get("timestamp"),
            "roas": event.get("roas", 0),
            "spend": event.get("cost", event.get("spend", 0)),
            "revenue": event.get("revenue", 0),
        }
        for event in events
    ]
