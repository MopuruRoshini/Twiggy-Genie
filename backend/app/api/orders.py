from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import User
from app.schemas.commerce import (
    ApproveOrderRequest,
    ApproveOrderResponse,
    CancelOrderRequest,
    OrderPreviewRequest,
    PlaceOrderRequest,
)
from app.security.auth import get_current_user
from app.services.commerce import (
    CommerceError,
    approve_order_service,
    cancel_order_service,
    list_orders_service,
    place_order_service,
    preview_order_service,
    track_order_service,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview")
def preview_order(
    payload: OrderPreviewRequest = OrderPreviewRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return preview_order_service(db, user, address_id=payload.address_id, notes=payload.notes)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})


@router.post("/{confirmation_id}/approve", response_model=ApproveOrderResponse)
def approve_order(
    confirmation_id: str,
    payload: ApproveOrderRequest = ApproveOrderRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return approve_order_service(
            db,
            user,
            confirmation_id=confirmation_id,
            high_value_approved=payload.high_value_approved,
        )
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})


@router.post("", status_code=status.HTTP_201_CREATED)
def place_order(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return place_order_service(
            db,
            user,
            confirmation_id=payload.confirmation_id,
            high_value_confirm=payload.high_value_confirm,
            notes=payload.notes,
        )
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})


@router.get("")
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"orders": list_orders_service(db, user)}


@router.get("/{order_id}")
def get_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return track_order_service(db, user, order_id)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})


@router.get("/{order_id}/track")
def track_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return track_order_service(db, user, order_id)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: str,
    payload: CancelOrderRequest = CancelOrderRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return cancel_order_service(db, user, order_id, reason=payload.reason)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})
