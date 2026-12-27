from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import User
from app.schemas.commerce import CartItemAddRequest, CartItemUpdateRequest
from app.security.auth import get_current_user
from app.services.commerce import (
    CommerceError,
    add_to_cart_service,
    clear_cart_service,
    serialize_cart,
    update_cart_item_service,
)

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("")
def get_cart(
    address_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return serialize_cart(db, user, address_id=address_id)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})


@router.post("/items")
def add_cart_item(
    payload: CartItemAddRequest,
    replace_restaurant: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return add_to_cart_service(
            db,
            user,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            replace_other_restaurant=replace_restaurant,
        )
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})


@router.put("/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    payload: CartItemUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return update_cart_item_service(db, user, dish_id=dish_id, quantity=payload.quantity)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})


@router.delete("/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return update_cart_item_service(db, user, dish_id=dish_id, quantity=0)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message, **exc.details})


@router.delete("")
def clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return clear_cart_service(db, user)
