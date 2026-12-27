"""
Persistent order lifecycle state machine & simulator.

Exact valid progression:
    PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED

Cancellation is allowed ONLY in PLACED or ACCEPTED states.
All transitions are persisted in OrderStatusHistory.
"""
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import Order, OrderStatusHistory

VALID_PROGRESSION: List[str] = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]

ALLOWED_TRANSITIONS: Dict[str, List[str]] = {
    "PLACED": ["ACCEPTED", "CANCELLED"],
    "ACCEPTED": ["PREPARING", "CANCELLED"],
    "PREPARING": ["OUT_FOR_DELIVERY"],
    "OUT_FOR_DELIVERY": ["DELIVERED"],
    "DELIVERED": [],
    "CANCELLED": [],
}

CANCELLABLE_STATUSES = {"PLACED", "ACCEPTED"}

STAGE_NOTES = {
    "PLACED": "Order received by Twiggy Genie and sent to restaurant.",
    "ACCEPTED": "Restaurant accepted your order and queued preparation.",
    "PREPARING": "Kitchen is freshly preparing your dishes.",
    "OUT_FOR_DELIVERY": "Delivery partner picked up your order and is on the way.",
    "DELIVERED": "Order delivered. Enjoy your meal!",
    "CANCELLED": "Order was cancelled.",
}


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def can_transition(current_status: str, target_status: str) -> bool:
    return target_status in ALLOWED_TRANSITIONS.get(current_status, [])


def transition_order(
    db: Session,
    order: Order,
    target_status: str,
    note: Optional[str] = None,
    event_time: Optional[datetime] = None,
) -> Order:
    import uuid

    if not can_transition(order.status, target_status):
        raise ValueError(f"Invalid order transition from {order.status} to {target_status}")

    ts = event_time or datetime.now(timezone.utc)
    order.status = target_status
    order.updated_at = ts
    db.add(
        OrderStatusHistory(
            id=str(uuid.uuid4()),
            order_id=order.id,
            status=target_status,
            note=note or STAGE_NOTES.get(target_status, ""),
            created_at=ts,
        )
    )
    return order


def sync_order_progression(db: Session, order: Order) -> Order:
    """
    Deterministic persistent lifecycle simulator:
    Advances an active order through PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    based on elapsed wall-clock time since creation, persisting every skipped stage cleanly in DB.
    """
    settings = get_settings()
    if not settings.auto_progress_orders:
        return order
    if order.status in ("DELIVERED", "CANCELLED"):
        return order

    now = datetime.now(timezone.utc)
    created = _as_utc(order.created_at)
    elapsed_seconds = max(0.0, (now - created).total_seconds())
    interval = max(10, int(settings.order_stage_interval_seconds))
    target_idx = min(len(VALID_PROGRESSION) - 1, int(elapsed_seconds // interval))
    current_idx = VALID_PROGRESSION.index(order.status) if order.status in VALID_PROGRESSION else 0

    if target_idx <= current_idx:
        return order

    from datetime import timedelta

    for idx in range(current_idx + 1, target_idx + 1):
        stage = VALID_PROGRESSION[idx]
        stage_ts = created + timedelta(seconds=idx * interval)
        transition_order(db, order, stage, STAGE_NOTES[stage], event_time=stage_ts)

    db.commit()
    db.refresh(order)
    return order


def advance_all_active_orders(db: Session) -> int:
    active = db.query(Order).filter(Order.status.notin_(["DELIVERED", "CANCELLED"])).all()
    count = 0
    for order in active:
        before = order.status
        sync_order_progression(db, order)
        if order.status != before:
            count += 1
    return count
