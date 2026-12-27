import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import Dish, FavoriteRestaurant, Restaurant, User
from app.security.auth import get_current_user, get_optional_user
from app.services.commerce import (
    CommerceError,
    get_menu_service,
    get_stats_service,
    search_dishes_service,
    search_restaurants_service,
    serialize_dish,
)
from app.services.eta import calculate_eta

router = APIRouter(prefix="/api", tags=["catalogue"])


@router.get("/stats")
def get_platform_stats(db: Session = Depends(get_db)):
    return get_stats_service(db)


@router.get("/restaurants")
def list_restaurants(
    query: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    diet: Optional[str] = Query(default=None),
    max_price: Optional[int] = Query(default=None, ge=1),
    price_band: Optional[int] = Query(default=None, ge=1, le=4),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_eta: Optional[int] = Query(default=None, ge=5, le=180),
    open_only: bool = Query(default=False),
    sort_by: str = Query(default="rating"),
    limit: int = Query(default=24, ge=1, le=120),
    offset: int = Query(default=0, ge=0),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    try:
        return search_restaurants_service(
            db,
            user=user,
            query=query,
            city=city,
            cuisine=cuisine,
            diet=diet,
            max_price=max_price,
            price_band=price_band,
            min_rating=min_rating,
            max_eta=max_eta,
            open_only=open_only,
            sort_by=sort_by,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_FILTER", "message": str(exc)})


@router.get("/restaurants/{restaurant_id}")
def get_restaurant_detail(
    restaurant_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    try:
        menu = get_menu_service(db, restaurant_id, user=user)
        return menu["restaurant"]
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    diet_only: bool = Query(default=False),
    allergen_safe_only: bool = Query(default=False),
    max_price: Optional[int] = Query(default=None, ge=1),
    min_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_spice: Optional[int] = Query(default=None, ge=0, le=5),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    try:
        return get_menu_service(
            db,
            restaurant_id,
            user=user,
            diet_only=diet_only,
            allergen_safe_only=allergen_safe_only,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
        )
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})


@router.get("/dishes")
def list_dishes(
    query: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    diet: Optional[str] = Query(default=None),
    allergens: Optional[str] = Query(default=None, description="Comma-separated allergens to exclude"),
    max_price: Optional[int] = Query(default=None, ge=1),
    min_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_spice: Optional[int] = Query(default=None, ge=0, le=5),
    max_eta: Optional[int] = Query(default=None, ge=5, le=180),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    category: Optional[str] = Query(default=None),
    open_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    exclude = [a.strip() for a in allergens.split(",") if a.strip()] if allergens else []
    try:
        return search_dishes_service(
            db,
            user=user,
            query=query,
            city=city,
            cuisine=cuisine,
            diet=diet,
            exclude_allergens=exclude,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
            max_eta=max_eta,
            min_rating=min_rating,
            category=category,
            open_only=open_only,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_FILTER", "message": str(exc)})


@router.get("/dishes/{dish_id}")
def get_dish_detail(
    dish_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(Dish, Restaurant)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(Dish.id == dish_id.strip().upper())
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail={"code": "DISH_NOT_FOUND", "message": f"Dish '{dish_id}' not found."})
    dish, rest = row
    eta = calculate_eta(rest.lat, rest.lng, dish.prep_minutes, rest.city)
    return serialize_dish(dish, rest=rest, user=user, eta_minutes=eta["eta_minutes"])


@router.get("/favorites")
def list_favorites(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(FavoriteRestaurant.restaurant_id)
        .filter(FavoriteRestaurant.user_id == user.id)
        .all()
    )
    return {"restaurant_ids": [r[0] for r in rows]}


@router.post("/favorites/{restaurant_id}")
def toggle_favorite(
    restaurant_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rid = restaurant_id.strip().upper()
    rest = db.query(Restaurant).filter(Restaurant.id == rid).first()
    if not rest:
        raise HTTPException(status_code=404, detail={"code": "RESTAURANT_NOT_FOUND", "message": "Restaurant not found."})
    existing = (
        db.query(FavoriteRestaurant)
        .filter(FavoriteRestaurant.user_id == user.id, FavoriteRestaurant.restaurant_id == rid)
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"restaurant_id": rid, "is_favorite": False}
    db.add(FavoriteRestaurant(id=str(uuid.uuid4()), user_id=user.id, restaurant_id=rid))
    db.commit()
    return {"restaurant_id": rid, "is_favorite": True}
