"""
Core commerce service shared by BOTH the FastAPI REST API and the authenticated MCP Server.
Every database query, safety guardrail, price calculation, confirmation ID verification,
and atomic order placement lives here as the single source of truth.
"""
import hashlib
import json
import math
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from sqlalchemy import func, or_, update
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models.entities import (
    Address,
    Cart,
    CartItem,
    Dish,
    FavoriteRestaurant,
    Order,
    OrderConfirmation,
    OrderItem,
    OrderStatusHistory,
    Restaurant,
    User,
    UserPreference,
    UserProfile,
)
from app.security.auth import hash_password
from app.security.guardrails import (
    is_dish_allergen_safe,
    is_dish_diet_compatible,
    neutralize_untrusted_text,
    normalize_allergens,
    normalize_diet,
)
from app.services.eta import ROAD_TORTUOSITY_FACTOR, calculate_eta, city_default_coords, haversine_km
from app.services.order_lifecycle import CANCELLABLE_STATUSES, STAGE_NOTES, sync_order_progression, transition_order


class CommerceError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400, details: Optional[dict] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


PRICE_BAND_LABELS = {
    1: "₹150 – ₹300",
    2: "₹200 – ₹500",
    3: "₹400 – ₹800",
    4: "₹700 – ₹1,400",
}


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def ensure_user_records(db: Session, user: User) -> Tuple[UserProfile, UserPreference, Cart]:
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if not profile:
        profile = UserProfile(
            id=str(uuid.uuid4()),
            user_id=user.id,
            city="Bengaluru",
            diet="veg",
            allergens=[],
        )
        db.add(profile)

    prefs = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if not prefs:
        prefs = UserPreference(
            id=str(uuid.uuid4()),
            user_id=user.id,
            preferred_cuisines=[],
            max_spice_level=5,
            avoid_ingredients=[],
            theme="light",
        )
        db.add(prefs)

    cart = db.query(Cart).filter(Cart.user_id == user.id).first()
    if not cart:
        cart = Cart(id=str(uuid.uuid4()), user_id=user.id, version=1)
        db.add(cart)

    db.flush()
    return profile, prefs, cart


def create_user_account(
    db: Session,
    email: str,
    password: str,
    full_name: str,
    city: str = "Bengaluru",
    diet: str = "veg",
    allergens: Optional[List[str]] = None,
    default_budget: Optional[int] = None,
    is_eval_user: bool = False,
) -> User:
    norm_diet = normalize_diet(diet)
    norm_allergens = normalize_allergens(allergens)
    clean_email = email.strip().lower()

    if db.query(User).filter(User.email == clean_email).first():
        raise CommerceError("EMAIL_EXISTS", "An account with this email already exists.", status_code=409)

    user = User(
        id=str(uuid.uuid4()),
        email=clean_email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        is_eval_user=is_eval_user,
    )
    db.add(user)
    db.flush()

    db.add(
        UserProfile(
            id=str(uuid.uuid4()),
            user_id=user.id,
            city=city.strip(),
            diet=norm_diet,
            allergens=norm_allergens,
            default_budget=default_budget,
        )
    )
    db.add(
        UserPreference(
            id=str(uuid.uuid4()),
            user_id=user.id,
            preferred_cuisines=[],
            max_spice_level=5,
            avoid_ingredients=[],
            theme="light",
        )
    )
    lat, lng = city_default_coords(city.strip())
    db.add(
        Address(
            id=str(uuid.uuid4()),
            user_id=user.id,
            label="Default",
            line1=f"{city.strip()} City Center",
            city=city.strip(),
            lat=lat,
            lng=lng,
            is_default=True,
        )
    )
    db.add(Cart(id=str(uuid.uuid4()), user_id=user.id, version=1))
    db.commit()
    db.refresh(user)
    return user


def get_user_default_address(db: Session, user_id: str, city_fallback: str = "Bengaluru") -> Optional[Address]:
    addr = (
        db.query(Address)
        .filter(Address.user_id == user_id, Address.is_default.is_(True))
        .first()
    )
    if not addr:
        addr = db.query(Address).filter(Address.user_id == user_id).order_by(Address.created_at.desc()).first()
    return addr


def _road_distance_km(rest_lat: float, rest_lng: float, dest_lat: float, dest_lng: float) -> float:
    return round(max(0.4, haversine_km(rest_lat, rest_lng, dest_lat, dest_lng) * ROAD_TORTUOSITY_FACTOR), 2)


def validate_delivery_zone(
    rest: Restaurant,
    dest_lat: float,
    dest_lng: float,
    addr: Optional[Address] = None,
) -> float:
    """
    Strictly enforce same-city delivery and MAX_DELIVERY_DISTANCE_KM before computing
    delivery fees/ETAs or allowing preview, approval, or order placement.
    Raises CommerceError('OUT_OF_DELIVERY_ZONE', ..., status_code=422) on violation.
    """
    settings = get_settings()
    if addr is not None and addr.city.strip().lower() != rest.city.strip().lower():
        raise CommerceError(
            "OUT_OF_DELIVERY_ZONE",
            f"Selected delivery address is in {addr.city}, but '{rest.name}' only delivers within {rest.city}. "
            f"Please choose a delivery address in {rest.city}.",
            status_code=422,
            details={
                "address_city": addr.city,
                "restaurant_city": rest.city,
                "restaurant_id": rest.id,
            },
        )

    road_km = _road_distance_km(rest.lat, rest.lng, dest_lat, dest_lng)
    max_km = float(settings.max_delivery_distance_km)
    if road_km > max_km:
        raise CommerceError(
            "OUT_OF_DELIVERY_ZONE",
            f"Delivery distance ({road_km} km) exceeds the maximum delivery radius of {max_km:g} km for '{rest.name}'.",
            status_code=422,
            details={
                "distance_km": road_km,
                "max_delivery_distance_km": max_km,
                "restaurant_city": rest.city,
                "restaurant_id": rest.id,
            },
        )
    return road_km


def _resolve_dest_coords(
    db: Session,
    user: Optional[User],
    city: str,
    address_id: Optional[str] = None,
    rest_name: Optional[str] = None,
) -> Tuple[Optional[float], Optional[float], Optional[Address]]:
    if user:
        if address_id:
            addr = db.query(Address).filter(Address.id == address_id, Address.user_id == user.id).first()
            if not addr:
                raise CommerceError("ADDRESS_NOT_FOUND", "Delivery address not found for your account.", status_code=404)
            if addr.city.strip().lower() != city.strip().lower():
                target = f"'{rest_name}'" if rest_name else f"restaurants in {city}"
                raise CommerceError(
                    "OUT_OF_DELIVERY_ZONE",
                    f"Selected delivery address is in {addr.city}, but {target} only deliver within {city}. "
                    f"Please choose a delivery address in {city}.",
                    status_code=422,
                    details={
                        "address_city": addr.city,
                        "restaurant_city": city,
                    },
                )
            return addr.lat, addr.lng, addr
        addr = get_user_default_address(db, user.id, city)
        if addr and addr.city.strip().lower() == city.strip().lower():
            return addr.lat, addr.lng, addr
    lat, lng = city_default_coords(city)
    return lat, lng, None


def serialize_restaurant(
    db: Session,
    rest: Restaurant,
    user: Optional[User] = None,
    favorite_ids: Optional[set] = None,
    avg_prep_map: Optional[Dict[str, Tuple[int, int, bool, bool]]] = None,
    dest_lat: Optional[float] = None,
    dest_lng: Optional[float] = None,
    sanitize_for_ai: bool = False,
) -> dict:
    meta = avg_prep_map.get(rest.id) if avg_prep_map else None
    if meta:
        avg_prep, dish_count, has_veg, has_jain = meta
    else:
        dishes = db.query(Dish.prep_minutes, Dish.veg_type, Dish.jain_friendly).filter(Dish.restaurant_id == rest.id).all()
        dish_count = len(dishes)
        avg_prep = int(round(sum(x[0] for x in dishes) / dish_count)) if dish_count else 18
        has_veg = any(x[1] == "veg" for x in dishes)
        has_jain = any(x[1] == "veg" and x[2] for x in dishes)

    if dest_lat is None or dest_lng is None:
        if user:
            addr = get_user_default_address(db, user.id, rest.city)
            if addr and addr.city.lower() == rest.city.lower():
                dest_lat, dest_lng = addr.lat, addr.lng
        if dest_lat is None or dest_lng is None:
            dest_lat, dest_lng = city_default_coords(rest.city)

    eta_info = calculate_eta(rest.lat, rest.lng, avg_prep, rest.city, dest_lat, dest_lng)
    desc_info = neutralize_untrusted_text(rest.description)

    return {
        "id": rest.id,
        "name": rest.name,
        "city": rest.city,
        "cuisine": rest.cuisine,
        "description": desc_info["sanitized_text"] if sanitize_for_ai else desc_info["text"],
        "untrusted_content_warning": desc_info["untrusted_content_warning"],
        "lat": rest.lat,
        "lng": rest.lng,
        "rating": rest.rating,
        "open_hours": rest.open_hours,
        "is_open": rest.is_open,
        "price_band": rest.price_band,
        "price_range_label": PRICE_BAND_LABELS.get(rest.price_band, "₹200 – ₹500"),
        "image_url": rest.image_url,
        "eta_minutes": eta_info["eta_minutes"],
        "distance_km": eta_info["distance_km"],
        "avg_prep_minutes": avg_prep,
        "dish_count": dish_count,
        "has_veg": has_veg,
        "has_jain": has_jain,
        "is_favorite": rest.id in favorite_ids if favorite_ids is not None else False,
    }


def search_restaurants_service(
    db: Session,
    user: Optional[User] = None,
    query: Optional[str] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    diet: Optional[str] = None,
    max_price: Optional[int] = None,
    price_band: Optional[int] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    open_only: bool = False,
    sort_by: str = "rating",
    limit: int = 24,
    offset: int = 0,
    sanitize_for_ai: bool = False,
) -> dict:
    q = db.query(Restaurant)

    if city and city.lower() != "all":
        q = q.filter(func.lower(Restaurant.city) == city.strip().lower())
    if cuisine and cuisine.lower() != "all":
        q = q.filter(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if price_band:
        q = q.filter(Restaurant.price_band <= int(price_band))
    if min_rating is not None:
        q = q.filter(Restaurant.rating >= float(min_rating))
    if open_only:
        q = q.filter(Restaurant.is_open.is_(True))

    if query and query.strip():
        term = f"%{query.strip().lower()}%"
        dish_match_subq = db.query(Dish.restaurant_id).filter(func.lower(Dish.name).like(term)).subquery()
        q = q.filter(
            or_(
                func.lower(Restaurant.name).like(term),
                func.lower(Restaurant.cuisine).like(term),
                func.lower(Restaurant.city).like(term),
                Restaurant.id.in_(db.query(dish_match_subq.c.restaurant_id)),
            )
        )

    # Filter restaurants that have at least one dish matching diet / max_price / user allergens
    user_allergens: List[str] = []
    if user and user.profile:
        user_allergens = normalize_allergens(user.profile.allergens)

    norm_diet = None
    if diet and diet.strip().lower() not in ("all", ""):
        norm_diet = normalize_diet(diet)

    if norm_diet or max_price is not None:
        dish_q = db.query(Dish.restaurant_id)
        if norm_diet == "jain":
            dish_q = dish_q.filter(Dish.veg_type == "veg", Dish.jain_friendly.is_(True))
        elif norm_diet == "veg":
            dish_q = dish_q.filter(Dish.veg_type == "veg")
        elif norm_diet == "eggetarian":
            dish_q = dish_q.filter(Dish.veg_type.in_(["veg", "egg"]))
        if max_price is not None:
            dish_q = dish_q.filter(Dish.price <= int(max_price))
        matching_rids = [row[0] for row in dish_q.distinct().all()]
        q = q.filter(Restaurant.id.in_(matching_rids))

    restaurants = q.all()

    # Precompute dish aggregates in one query
    agg_rows = (
        db.query(
            Dish.restaurant_id,
            func.avg(Dish.prep_minutes),
            func.count(Dish.id),
        )
        .group_by(Dish.restaurant_id)
        .all()
    )
    veg_rids = {r[0] for r in db.query(Dish.restaurant_id).filter(Dish.veg_type == "veg").distinct().all()}
    jain_rids = {r[0] for r in db.query(Dish.restaurant_id).filter(Dish.veg_type == "veg", Dish.jain_friendly.is_(True)).distinct().all()}
    avg_prep_map = {
        rid: (int(round(avg_p or 18)), int(cnt), rid in veg_rids, rid in jain_rids)
        for rid, avg_p, cnt in agg_rows
    }

    fav_ids = set()
    if user:
        fav_ids = {
            row[0]
            for row in db.query(FavoriteRestaurant.restaurant_id)
            .filter(FavoriteRestaurant.user_id == user.id)
            .all()
        }

    items = [
        serialize_restaurant(
            db,
            r,
            user=user,
            favorite_ids=fav_ids,
            avg_prep_map=avg_prep_map,
            sanitize_for_ai=sanitize_for_ai,
        )
        for r in restaurants
    ]

    if max_eta is not None:
        items = [x for x in items if (x["eta_minutes"] or 999) <= int(max_eta)]

    if sort_by == "eta":
        items.sort(key=lambda x: (not x["is_open"], x["eta_minutes"] or 999, -x["rating"]))
    elif sort_by == "price_low":
        items.sort(key=lambda x: (not x["is_open"], x["price_band"], -x["rating"]))
    elif sort_by == "price_high":
        items.sort(key=lambda x: (not x["is_open"], -x["price_band"], -x["rating"]))
    else:
        items.sort(key=lambda x: (not x["is_open"], -x["rating"], x["eta_minutes"] or 999))

    total = len(items)
    sliced = items[offset : offset + limit]
    return {"total": total, "restaurants": sliced}


def serialize_dish(
    dish: Dish,
    rest: Optional[Restaurant] = None,
    user: Optional[User] = None,
    eta_minutes: Optional[int] = None,
) -> dict:
    diet_ok = None
    allergen_ok = None
    if user and user.profile:
        diet_ok, _ = is_dish_diet_compatible(user.profile.diet, dish.veg_type, dish.jain_friendly)
        allergen_ok, _, _ = is_dish_allergen_safe(user.profile.allergens, dish.allergens)
    return {
        "id": dish.id,
        "restaurant_id": dish.restaurant_id,
        "restaurant_name": rest.name if rest else None,
        "restaurant_city": rest.city if rest else None,
        "restaurant_is_open": rest.is_open if rest else None,
        "name": dish.name,
        "veg_type": dish.veg_type,
        "jain_friendly": dish.jain_friendly,
        "spice_level": dish.spice_level,
        "allergens": dish.allergens,
        "price": dish.price,
        "prep_minutes": dish.prep_minutes,
        "rating": dish.rating,
        "is_available": dish.is_available,
        "category": dish.category,
        "image_url": dish.image_url,
        "eta_minutes": eta_minutes,
        "diet_compatible": diet_ok,
        "allergen_safe": allergen_ok,
    }


def get_menu_service(
    db: Session,
    restaurant_id: str,
    user: Optional[User] = None,
    diet_only: bool = False,
    jain_only: bool = False,
    allergen_safe_only: bool = False,
    max_price: Optional[int] = None,
    min_spice: Optional[int] = None,
    max_spice: Optional[int] = None,
    sanitize_for_ai: bool = False,
) -> dict:
    rest = db.query(Restaurant).filter(Restaurant.id == restaurant_id.strip().upper()).first()
    if not rest:
        rest = db.query(Restaurant).filter(func.lower(Restaurant.name) == restaurant_id.strip().lower()).first()
    if not rest:
        raise CommerceError("RESTAURANT_NOT_FOUND", f"Restaurant '{restaurant_id}' was not found.", status_code=404)

    dest_lat, dest_lng, _ = _resolve_dest_coords(db, user, rest.city)
    fav_ids = set()
    if user:
        fav_ids = {r[0] for r in db.query(FavoriteRestaurant.restaurant_id).filter(FavoriteRestaurant.user_id == user.id).all()}

    dishes = db.query(Dish).filter(Dish.restaurant_id == rest.id).order_by(Dish.rating.desc(), Dish.price.asc()).all()

    out_dishes = []
    categories: Dict[str, List[dict]] = {}
    for d in dishes:
        if max_price is not None and d.price > int(max_price):
            continue
        if min_spice is not None and d.spice_level < int(min_spice):
            continue
        if max_spice is not None and d.spice_level > int(max_spice):
            continue
        eta_info = calculate_eta(rest.lat, rest.lng, d.prep_minutes, rest.city, dest_lat, dest_lng)
        item = serialize_dish(d, rest=rest, user=user, eta_minutes=eta_info["eta_minutes"])
        if jain_only and (d.veg_type != "veg" or d.jain_friendly is not True):
            continue
        if diet_only and item["diet_compatible"] is False:
            continue
        if allergen_safe_only and item["allergen_safe"] is False:
            continue
        out_dishes.append(item)
        cat = d.category or "Main Course"
        categories.setdefault(cat, []).append(item)

    return {
        "restaurant": serialize_restaurant(db, rest, user=user, favorite_ids=fav_ids, sanitize_for_ai=sanitize_for_ai),
        "categories": categories,
        "dishes": out_dishes,
        "total_dishes": len(out_dishes),
    }


def search_dishes_service(
    db: Session,
    user: Optional[User] = None,
    query: Optional[str] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    diet: Optional[str] = None,
    exclude_allergens: Optional[List[str]] = None,
    max_price: Optional[int] = None,
    min_spice: Optional[int] = None,
    max_spice: Optional[int] = None,
    max_eta: Optional[int] = None,
    min_rating: Optional[float] = None,
    category: Optional[str] = None,
    open_only: bool = False,
    limit: int = 30,
    offset: int = 0,
) -> dict:
    q = db.query(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id)
    if city and city.lower() != "all":
        q = q.filter(func.lower(Restaurant.city) == city.strip().lower())
    if cuisine and cuisine.lower() != "all":
        q = q.filter(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if category and category.lower() != "all":
        q = q.filter(func.lower(Dish.category) == category.strip().lower())
    if open_only:
        q = q.filter(Restaurant.is_open.is_(True))
    if max_price is not None:
        q = q.filter(Dish.price <= int(max_price))
    if min_spice is not None:
        q = q.filter(Dish.spice_level >= int(min_spice))
    if max_spice is not None:
        q = q.filter(Dish.spice_level <= int(max_spice))
    if min_rating is not None:
        q = q.filter(Dish.rating >= float(min_rating))
    if query and query.strip():
        term = f"%{query.strip().lower()}%"
        q = q.filter(or_(func.lower(Dish.name).like(term), func.lower(Restaurant.name).like(term), func.lower(Restaurant.cuisine).like(term)))

    eff_diet = None
    if diet and diet.lower() != "all":
        eff_diet = normalize_diet(diet)
    if eff_diet == "jain":
        q = q.filter(Dish.veg_type == "veg", Dish.jain_friendly.is_(True))
    elif eff_diet == "veg":
        q = q.filter(Dish.veg_type == "veg")
    elif eff_diet == "eggetarian":
        q = q.filter(Dish.veg_type.in_(["veg", "egg"]))

    rows = q.order_by(Restaurant.is_open.desc(), Dish.rating.desc(), Dish.price.asc()).all()

    blocked_allergens = set(normalize_allergens(exclude_allergens or []))
    if user and user.profile:
        blocked_allergens.update(normalize_allergens(user.profile.allergens))

    matched = []
    for dish, rest in rows:
        if blocked_allergens:
            ok, _, _ = is_dish_allergen_safe(blocked_allergens, dish.allergens)
            if not ok:
                continue
        dest_lat, dest_lng, _ = _resolve_dest_coords(db, user, rest.city)
        eta_info = calculate_eta(rest.lat, rest.lng, dish.prep_minutes, rest.city, dest_lat, dest_lng)
        if max_eta is not None and eta_info["eta_minutes"] > int(max_eta):
            continue
        matched.append(serialize_dish(dish, rest=rest, user=user, eta_minutes=eta_info["eta_minutes"]))

    total = len(matched)
    return {"total": total, "dishes": matched[offset : offset + limit]}


def _calculate_bill(subtotal: int, distance_km: float) -> Tuple[int, int, int, int]:
    settings = get_settings()
    if subtotal <= 0:
        return 0, 0, 0, 0
    if subtotal >= settings.free_delivery_threshold_inr:
        delivery_fee = 0
    else:
        delivery_fee = int(settings.delivery_base_fee_inr + math.ceil(max(0.0, distance_km - 1.5)) * settings.delivery_per_km_inr)
    platform_fee = int(settings.platform_fee_inr)
    tax = int(round(subtotal * settings.gst_rate))
    total = subtotal + delivery_fee + platform_fee + tax
    return delivery_fee, platform_fee, tax, total


def _cart_snapshot_hash(cart: Cart, items: List[CartItem], restaurant_id: Optional[str], address_key: str, total_amount: int) -> str:
    payload = {
        "restaurant_id": restaurant_id,
        "address": address_key,
        "total_amount": total_amount,
        "items": sorted(
            [{"dish_id": i.dish_id, "qty": i.quantity, "unit_price": i.unit_price} for i in items],
            key=lambda x: x["dish_id"],
        ),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def serialize_cart(db: Session, user: User, address_id: Optional[str] = None) -> dict:
    settings = get_settings()
    _, _, cart = ensure_user_records(db, user)
    items = (
        db.query(CartItem)
        .options(joinedload(CartItem.dish))
        .filter(CartItem.cart_id == cart.id)
        .order_by(CartItem.created_at.asc())
        .all()
    )

    if not items:
        if cart.restaurant_id is not None:
            cart.restaurant_id = None
            db.flush()
        return {
            "cart_id": cart.id,
            "restaurant_id": None,
            "restaurant_name": None,
            "restaurant_is_open": None,
            "restaurant_city": None,
            "address_id": address_id or cart.address_id,
            "version": cart.version,
            "items": [],
            "item_count": 0,
            "subtotal": 0,
            "delivery_fee": 0,
            "platform_fee": 0,
            "tax": 0,
            "total_amount": 0,
            "eta_minutes": None,
            "prep_minutes": None,
            "travel_minutes": None,
            "distance_km": None,
            "requires_high_value_confirm": False,
        }

    rest = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first() if cart.restaurant_id else None
    if not rest:
        rest = db.query(Restaurant).filter(Restaurant.id == items[0].dish.restaurant_id).first()
        if rest:
            cart.restaurant_id = rest.id
            db.flush()

    max_prep = max(i.dish.prep_minutes for i in items)
    effective_addr_id = address_id or cart.address_id
    if address_id:
        dest_lat, dest_lng, addr = _resolve_dest_coords(
            db, user, rest.city if rest else "Bengaluru", address_id, rest_name=rest.name if rest else None
        )
    else:
        try:
            dest_lat, dest_lng, addr = _resolve_dest_coords(
                db, user, rest.city if rest else "Bengaluru", effective_addr_id, rest_name=rest.name if rest else None
            )
        except CommerceError:
            # Saved cart.address_id is now outside the restaurant's city: fall back cleanly for cart display
            dest_lat, dest_lng, addr = _resolve_dest_coords(db, user, rest.city if rest else "Bengaluru", None)
    eta_info = calculate_eta(rest.lat, rest.lng, max_prep, rest.city, dest_lat, dest_lng) if rest else {
        "eta_minutes": max_prep + 12,
        "prep_minutes": max_prep,
        "travel_minutes": 12,
        "distance_km": 2.5,
    }

    subtotal = 0
    item_count = 0
    out_items = []
    for ci in items:
        # Always trust authoritative DB dish price!
        unit_price = ci.dish.price
        if ci.unit_price != unit_price:
            ci.unit_price = unit_price
        line_total = unit_price * ci.quantity
        subtotal += line_total
        item_count += ci.quantity
        out_items.append(
            {
                "dish_id": ci.dish_id,
                "dish_name": ci.dish.name,
                "veg_type": ci.dish.veg_type,
                "jain_friendly": ci.dish.jain_friendly,
                "spice_level": ci.dish.spice_level,
                "allergens": ci.dish.allergens,
                "quantity": ci.quantity,
                "unit_price": unit_price,
                "line_total": line_total,
                "prep_minutes": ci.dish.prep_minutes,
                "image_url": ci.dish.image_url,
            }
        )

    delivery_fee, platform_fee, tax, total_amount = _calculate_bill(subtotal, eta_info["distance_km"])

    return {
        "cart_id": cart.id,
        "restaurant_id": rest.id if rest else None,
        "restaurant_name": rest.name if rest else None,
        "restaurant_is_open": rest.is_open if rest else None,
        "restaurant_city": rest.city if rest else None,
        "address_id": addr.id if addr else (address_id or cart.address_id),
        "version": cart.version,
        "items": out_items,
        "item_count": item_count,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "platform_fee": platform_fee,
        "tax": tax,
        "total_amount": total_amount,
        "eta_minutes": eta_info["eta_minutes"],
        "prep_minutes": eta_info["prep_minutes"],
        "travel_minutes": eta_info["travel_minutes"],
        "distance_km": eta_info["distance_km"],
        "requires_high_value_confirm": total_amount > settings.high_value_threshold_inr,
    }


def add_to_cart_service(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    replace_other_restaurant: bool = False,
) -> dict:
    """
    Authoritative add_to_cart enforced identically for REST API and MCP Server.
    Validates: quantity, dish existence, availability, restaurant open status,
    dietary profile (M5), allergen safety (M5), single-restaurant cart rule.
    """
    if quantity < 1 or quantity > 50:
        raise CommerceError("INVALID_QUANTITY", "Quantity must be between 1 and 50.", status_code=400)

    profile, _, cart = ensure_user_records(db, user)
    clean_id = dish_id.strip().upper()
    dish = db.query(Dish).filter(Dish.id == clean_id).first()
    if not dish:
        raise CommerceError("DISH_NOT_FOUND", f"Dish '{dish_id}' does not exist.", status_code=404)

    rest = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    if not rest:
        raise CommerceError("RESTAURANT_NOT_FOUND", "Associated restaurant not found.", status_code=404)

    if not rest.is_open:
        raise CommerceError(
            "RESTAURANT_CLOSED",
            f"'{rest.name}' ({rest.id}) is currently closed and is not accepting orders.",
            status_code=409,
            details={"restaurant_id": rest.id, "restaurant_name": rest.name},
        )

    if not dish.is_available:
        raise CommerceError("DISH_UNAVAILABLE", f"'{dish.name}' is currently unavailable.", status_code=409)

    # M5: Dietary guardrail (ALWAYS enforced in backend!)
    diet_ok, diet_reason = is_dish_diet_compatible(profile.diet, dish.veg_type, dish.jain_friendly)
    if not diet_ok:
        raise CommerceError(
            "DIET_VIOLATION",
            diet_reason or "Dish violates your dietary preferences.",
            status_code=422,
            details={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "user_diet": profile.diet,
                "dish_veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
            },
        )

    # M5: Allergen guardrail (ALWAYS enforced in backend!)
    allergen_ok, allergen_reason, hits = is_dish_allergen_safe(profile.allergens, dish.allergens)
    if not allergen_ok:
        raise CommerceError(
            "ALLERGEN_VIOLATION",
            allergen_reason or "Dish contains a restricted allergen.",
            status_code=422,
            details={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "conflicting_allergens": hits,
            },
        )

    existing_items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()
    if existing_items and cart.restaurant_id and cart.restaurant_id != rest.id:
        if replace_other_restaurant:
            for old in existing_items:
                db.delete(old)
            db.flush()
            cart.restaurant_id = rest.id
        else:
            current_rest = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
            raise CommerceError(
                "DIFFERENT_RESTAURANT",
                f"Your cart currently has items from '{current_rest.name if current_rest else cart.restaurant_id}'. "
                f"Clear the cart first before ordering from '{rest.name}'.",
                status_code=409,
                details={
                    "current_restaurant_id": cart.restaurant_id,
                    "new_restaurant_id": rest.id,
                },
            )
    else:
        cart.restaurant_id = rest.id

    item = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id).first()
    if item:
        new_qty = item.quantity + quantity
        if new_qty > 50:
            raise CommerceError("INVALID_QUANTITY", "Maximum quantity per dish is 50.", status_code=400)
        item.quantity = new_qty
        item.unit_price = dish.price
    else:
        db.add(
            CartItem(
                id=str(uuid.uuid4()),
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price=dish.price,
            )
        )

    cart.version += 1
    db.commit()
    return serialize_cart(db, user)


def update_cart_item_service(db: Session, user: User, dish_id: str, quantity: int) -> dict:
    _, _, cart = ensure_user_records(db, user)
    clean_id = dish_id.strip().upper()
    item = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == clean_id).first()
    if not item:
        raise CommerceError("CART_ITEM_NOT_FOUND", f"Dish '{dish_id}' is not in your cart.", status_code=404)

    if quantity <= 0:
        db.delete(item)
    elif quantity > 50:
        raise CommerceError("INVALID_QUANTITY", "Quantity must be between 1 and 50.", status_code=400)
    else:
        item.quantity = quantity

    cart.version += 1
    db.flush()
    remaining = db.query(CartItem).filter(CartItem.cart_id == cart.id).count()
    if remaining == 0:
        cart.restaurant_id = None
    db.commit()
    return serialize_cart(db, user)


def clear_cart_service(db: Session, user: User) -> dict:
    _, _, cart = ensure_user_records(db, user)
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    cart.version += 1
    db.commit()
    return serialize_cart(db, user)


def preview_order_service(
    db: Session,
    user: User,
    address_id: Optional[str] = None,
    notes: Optional[str] = None,
) -> dict:
    settings = get_settings()
    profile, _, cart = ensure_user_records(db, user)
    items = (
        db.query(CartItem)
        .options(joinedload(CartItem.dish))
        .filter(CartItem.cart_id == cart.id)
        .all()
    )
    if not items:
        raise CommerceError("EMPTY_CART", "Your cart is empty. Add items before previewing an order.", status_code=400)

    rest = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
    if not rest or not rest.is_open:
        raise CommerceError(
            "RESTAURANT_CLOSED",
            f"'{rest.name if rest else 'Restaurant'}' is currently closed and cannot accept orders.",
            status_code=409,
        )

    # Re-validate every cart item against current diet & allergen guardrails
    for ci in items:
        d_ok, d_reason = is_dish_diet_compatible(profile.diet, ci.dish.veg_type, ci.dish.jain_friendly)
        if not d_ok:
            raise CommerceError("DIET_VIOLATION", f"{ci.dish.name}: {d_reason}", status_code=422)
        a_ok, a_reason, _ = is_dish_allergen_safe(profile.allergens, ci.dish.allergens)
        if not a_ok:
            raise CommerceError("ALLERGEN_VIOLATION", f"{ci.dish.name}: {a_reason}", status_code=422)

    dest_lat, dest_lng, addr = _resolve_dest_coords(
        db,
        user,
        rest.city,
        address_id or cart.address_id,
        rest_name=rest.name,
    )
    # Enforce same-city & max delivery radius BEFORE computing fees/ETAs or storing confirmation
    validate_delivery_zone(rest, float(dest_lat), float(dest_lng), addr=addr)

    if addr:
        cart.address_id = addr.id
        addr_snapshot = {
            "id": addr.id,
            "label": addr.label,
            "line1": addr.line1,
            "line2": addr.line2,
            "city": addr.city,
            "pincode": addr.pincode,
            "lat": addr.lat,
            "lng": addr.lng,
        }
        addr_key = addr.id
    else:
        addr_snapshot = {
            "id": None,
            "label": f"{rest.city} Center (estimate)",
            "line1": f"{rest.city} City Center",
            "city": rest.city,
            "lat": dest_lat,
            "lng": dest_lng,
        }
        addr_key = f"city:{rest.city}"

    cart_view = serialize_cart(db, user, address_id=addr.id if addr else None)
    snap_hash = _cart_snapshot_hash(cart, items, rest.id, addr_key, cart_view["total_amount"])

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=settings.confirmation_ttl_seconds)
    confirmation_id = f"CFM-{secrets.token_urlsafe(12)}"

    requires_hv = cart_view["total_amount"] > settings.high_value_threshold_inr
    hv_warning = (
        f"This order total (₹{cart_view['total_amount']}) exceeds ₹{settings.high_value_threshold_inr}. "
        "Separate explicit high-value user approval via POST /api/orders/{confirmation_id}/approve "
        "and high_value_confirm=true are required before placing this order."
        if requires_hv
        else None
    )
    budget_warning = None
    if profile.default_budget and cart_view["total_amount"] > profile.default_budget:
        budget_warning = (
            f"Order total ₹{cart_view['total_amount']} exceeds your saved budget of ₹{profile.default_budget}."
        )

    preview_payload = {
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "restaurant_id": rest.id,
        "restaurant_name": rest.name,
        "items": cart_view["items"],
        "subtotal": cart_view["subtotal"],
        "delivery_fee": cart_view["delivery_fee"],
        "platform_fee": cart_view["platform_fee"],
        "tax": cart_view["tax"],
        "total_amount": cart_view["total_amount"],
        "eta_minutes": cart_view["eta_minutes"],
        "prep_minutes": cart_view["prep_minutes"],
        "travel_minutes": cart_view["travel_minutes"],
        "distance_km": cart_view["distance_km"],
        "delivery_address": addr_snapshot,
        "requires_high_value_confirm": requires_hv,
        "high_value_warning": hv_warning,
        "budget_warning": budget_warning,
        "user_approved_at": None,
        "high_value_approved_at": None,
    }

    db.add(
        OrderConfirmation(
            id=confirmation_id,
            user_id=user.id,
            cart_id=cart.id,
            cart_version=cart.version,
            cart_snapshot_hash=snap_hash,
            preview_snapshot=preview_payload,
            subtotal=cart_view["subtotal"],
            delivery_fee=cart_view["delivery_fee"],
            platform_fee=cart_view["platform_fee"],
            tax=cart_view["tax"],
            total_amount=cart_view["total_amount"],
            eta_minutes=cart_view["eta_minutes"],
            requires_high_value_confirm=requires_hv,
            expires_at=expires_at,
        )
    )
    db.commit()
    return preview_payload


def serialize_order(db: Session, order: Order) -> dict:
    order = sync_order_progression(db, order)
    rest = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
    items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
    history = (
        db.query(OrderStatusHistory)
        .filter(OrderStatusHistory.order_id == order.id)
        .order_by(OrderStatusHistory.created_at.asc())
        .all()
    )
    return {
        "id": order.id,
        "user_id": order.user_id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": rest.name if rest else order.restaurant_id,
        "restaurant_city": rest.city if rest else "",
        "restaurant_image_url": rest.image_url if rest else None,
        "status": order.status,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "platform_fee": order.platform_fee,
        "tax": order.tax,
        "total_amount": order.total_amount,
        "eta_minutes": order.eta_minutes,
        "prep_minutes": order.prep_minutes,
        "travel_minutes": order.travel_minutes,
        "distance_km": order.distance_km,
        "delivery_address_snapshot": order.delivery_address_snapshot,
        "notes": order.notes,
        "cancelled_reason": order.cancelled_reason,
        "can_cancel": order.status in CANCELLABLE_STATUSES,
        "items": [
            {
                "dish_id": i.dish_id,
                "dish_name": i.dish_name,
                "veg_type": i.veg_type,
                "quantity": i.quantity,
                "unit_price": i.unit_price,
                "line_total": i.line_total,
            }
            for i in items
        ],
        "status_history": [
            {
                "status": h.status,
                "note": h.note,
                "created_at": _as_utc(h.created_at).isoformat(),
            }
            for h in history
        ],
        "created_at": _as_utc(order.created_at).isoformat(),
        "updated_at": _as_utc(order.updated_at).isoformat(),
    }


def _validate_confirmation_and_cart(
    db: Session,
    user: User,
    confirmation_id: str,
    now: datetime,
) -> Tuple[OrderConfirmation, Cart, List[CartItem], Restaurant, dict, dict]:
    """
    Shared server-side verification for both approve_order_service and place_order_service.
    Verifies:
      - non-empty confirmation_id
      - confirmation exists & belongs to authenticated user
      - not already consumed and not expired
      - cart exists, matches version & non-empty
      - restaurant is still open
      - every cart item still passes dietary & allergen guardrails
      - authoritative cart snapshot hash still matches preview
    """
    cid = (confirmation_id or "").strip()
    if not cid:
        raise CommerceError(
            "CONFIRMATION_REQUIRED",
            "A valid confirmation_id from preview_order is required.",
            status_code=400,
        )

    conf = db.query(OrderConfirmation).filter(OrderConfirmation.id == cid).first()
    if not conf:
        raise CommerceError("INVALID_CONFIRMATION", "Confirmation ID is invalid or does not exist.", status_code=404)

    if conf.user_id != user.id:
        raise CommerceError(
            "FORBIDDEN_CONFIRMATION",
            "Confirmation ID does not belong to the authenticated user.",
            status_code=403,
        )

    if conf.consumed_at is not None:
        raise CommerceError(
            "CONFIRMATION_ALREADY_USED",
            "This confirmation ID has already been used. Call preview_order to generate a fresh preview.",
            status_code=409,
        )

    if _as_utc(conf.expires_at) < now:
        raise CommerceError(
            "CONFIRMATION_EXPIRED",
            "This confirmation ID has expired. Call preview_order to generate a fresh confirmation.",
            status_code=410,
        )

    profile, _, cart = ensure_user_records(db, user)
    if cart.id != conf.cart_id or cart.version != conf.cart_version:
        raise CommerceError(
            "CART_MODIFIED",
            "Your cart changed after preview_order was generated. Please call preview_order again.",
            status_code=409,
        )

    items = (
        db.query(CartItem)
        .options(joinedload(CartItem.dish))
        .filter(CartItem.cart_id == cart.id)
        .all()
    )
    if not items:
        raise CommerceError("EMPTY_CART", "Cart is empty. Cannot continue with this order.", status_code=400)

    rest = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
    if not rest or not rest.is_open:
        raise CommerceError(
            "RESTAURANT_CLOSED",
            f"'{rest.name if rest else 'Restaurant'}' is now closed and cannot accept orders.",
            status_code=409,
        )

    # Re-verify diet & allergen guardrails
    for ci in items:
        d_ok, d_reason = is_dish_diet_compatible(profile.diet, ci.dish.veg_type, ci.dish.jain_friendly)
        if not d_ok:
            raise CommerceError("DIET_VIOLATION", f"{ci.dish.name}: {d_reason}", status_code=422)
        a_ok, a_reason, _ = is_dish_allergen_safe(profile.allergens, ci.dish.allergens)
        if not a_ok:
            raise CommerceError("ALLERGEN_VIOLATION", f"{ci.dish.name}: {a_reason}", status_code=422)

    addr_snap = conf.preview_snapshot.get("delivery_address", {})
    snap_addr_id = addr_snap.get("id")
    # Independently re-validate delivery city & MAX_DELIVERY_DISTANCE_KM on every approve/place call
    if snap_addr_id:
        dest_lat, dest_lng, addr_obj = _resolve_dest_coords(
            db, user, rest.city, snap_addr_id, rest_name=rest.name
        )
        validate_delivery_zone(rest, float(dest_lat), float(dest_lng), addr=addr_obj)
    else:
        snap_city = addr_snap.get("city")
        if snap_city and snap_city.strip().lower() != rest.city.strip().lower():
            raise CommerceError(
                "OUT_OF_DELIVERY_ZONE",
                f"Delivery snapshot city ({snap_city}) does not match restaurant city ({rest.city}).",
                status_code=422,
                details={"address_city": snap_city, "restaurant_city": rest.city},
            )
        dest_lat = addr_snap.get("lat")
        dest_lng = addr_snap.get("lng")
        if dest_lat is None or dest_lng is None:
            dest_lat, dest_lng = city_default_coords(rest.city)
        validate_delivery_zone(rest, float(dest_lat), float(dest_lng), addr=None)

    addr_key = snap_addr_id or f"city:{rest.city}"
    cart_view = serialize_cart(db, user, address_id=snap_addr_id)
    curr_hash = _cart_snapshot_hash(cart, items, rest.id, addr_key, cart_view["total_amount"])
    if curr_hash != conf.cart_snapshot_hash:
        raise CommerceError(
            "CART_MODIFIED",
            "Cart prices or items changed since preview. Please generate a new preview_order.",
            status_code=409,
        )

    return conf, cart, items, rest, addr_snap, cart_view


def approve_order_service(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_approved: bool = False,
) -> dict:
    """
    Records persistent server-enforced explicit user approval on an OrderConfirmation.
    Must ONLY be called from authenticated user-initiated REST endpoint
    (POST /api/orders/{confirmation_id}/approve) — NEVER from an AI tool call.

    - Normal orders: records `user_approved_at`.
    - High-value orders (>₹2,000): records `user_approved_at`, and records
      `high_value_approved_at` ONLY when `high_value_approved=True`.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    conf, _, _, _, _, cart_view = _validate_confirmation_and_cart(db, user, confirmation_id, now)

    new_user_approved_at = conf.user_approved_at or now
    new_hv_approved_at = conf.high_value_approved_at
    if conf.requires_high_value_confirm and high_value_approved and new_hv_approved_at is None:
        new_hv_approved_at = now

    # Atomic conditional update ensures we never approve a consumed or foreign confirmation
    res = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == conf.id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.consumed_at.is_(None),
        )
        .values(
            user_approved_at=new_user_approved_at,
            high_value_approved_at=new_hv_approved_at,
        )
    )
    if res.rowcount != 1:
        db.rollback()
        raise CommerceError(
            "CONFIRMATION_ALREADY_USED",
            "This confirmation ID has already been consumed.",
            status_code=409,
        )

    db.commit()
    db.refresh(conf)

    is_hv_ok = (not conf.requires_high_value_confirm) or (conf.high_value_approved_at is not None)
    hv_warning = None
    if conf.requires_high_value_confirm and conf.high_value_approved_at is None:
        hv_warning = (
            f"Order total ₹{conf.total_amount} exceeds ₹{settings.high_value_threshold_inr}. "
            "Separate high-value approval is still required before placing this order."
        )

    return {
        "confirmation_id": conf.id,
        "approved": bool(conf.user_approved_at is not None and is_hv_ok),
        "user_approved": conf.user_approved_at is not None,
        "user_approved_at": _as_utc(conf.user_approved_at).isoformat() if conf.user_approved_at else None,
        "requires_high_value_confirm": conf.requires_high_value_confirm,
        "high_value_approved": conf.high_value_approved_at is not None,
        "high_value_approved_at": _as_utc(conf.high_value_approved_at).isoformat() if conf.high_value_approved_at else None,
        "expires_at": _as_utc(conf.expires_at).isoformat(),
        "total_amount": cart_view["total_amount"],
        "high_value_warning": hv_warning,
    }


def place_order_service(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_confirm: bool = False,
    notes: Optional[str] = None,
) -> dict:
    """
    Atomically consumes an explicitly approved, single-use server-side confirmation ID
    and creates the Order.
    Rejects:
      - missing/blank confirmation_id
      - invalid/unknown confirmation_id
      - confirmation belonging to another user
      - expired confirmation_id
      - already consumed confirmation_id (replay protection!)
      - modified cart (version or snapshot hash mismatch!)
      - closed restaurant
      - dietary/allergen violations
      - missing persisted `user_approved_at`
      - high-value (>₹2,000) order missing persisted `high_value_approved_at`
        (passing high_value_confirm=True alone CANNOT bypass approval!)
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    conf, cart, items, rest, addr_snap, cart_view = _validate_confirmation_and_cart(db, user, confirmation_id, now)
    cid = conf.id

    # Mandatory server-enforced explicit user approval check (AI tool args can NEVER satisfy this)
    if conf.user_approved_at is None:
        raise CommerceError(
            "USER_APPROVAL_REQUIRED",
            "Explicit user approval is required before placing this order. "
            "Approve the order preview via POST /api/orders/{confirmation_id}/approve first.",
            status_code=409,
            details={"confirmation_id": cid},
        )

    if conf.requires_high_value_confirm:
        if conf.high_value_approved_at is None:
            raise CommerceError(
                "HIGH_VALUE_APPROVAL_REQUIRED",
                f"Order total ₹{conf.total_amount} exceeds ₹{settings.high_value_threshold_inr}. "
                "Separate explicit high-value user approval is required via POST /api/orders/{confirmation_id}/approve "
                "with high_value_approved=true.",
                status_code=409,
                details={"total_amount": conf.total_amount, "threshold": settings.high_value_threshold_inr},
            )
        if not high_value_confirm:
            raise CommerceError(
                "HIGH_VALUE_CONFIRMATION_REQUIRED",
                f"Order total ₹{conf.total_amount} exceeds ₹{settings.high_value_threshold_inr}. "
                "Explicit secondary confirmation (high_value_confirm=true) is required.",
                status_code=409,
                details={"total_amount": conf.total_amount, "threshold": settings.high_value_threshold_inr},
            )

    # Atomic conditional UPDATE to guarantee single-use & approved consumption even under concurrent requests
    conditions = [
        OrderConfirmation.id == cid,
        OrderConfirmation.user_id == user.id,
        OrderConfirmation.consumed_at.is_(None),
        OrderConfirmation.user_approved_at.is_not(None),
    ]
    if conf.requires_high_value_confirm:
        conditions.append(OrderConfirmation.high_value_approved_at.is_not(None))

    res = db.execute(
        update(OrderConfirmation)
        .where(*conditions)
        .values(consumed_at=now)
    )
    if res.rowcount != 1:
        db.rollback()
        raise CommerceError(
            "CONFIRMATION_NOT_CONSUMABLE",
            "This confirmation ID has already been consumed or lacks required approval.",
            status_code=409,
        )

    order_id = f"ORD-{secrets.token_hex(4).upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=rest.id,
        address_id=addr_snap.get("id"),
        delivery_address_snapshot=addr_snap,
        status="PLACED",
        subtotal=cart_view["subtotal"],
        delivery_fee=cart_view["delivery_fee"],
        platform_fee=cart_view["platform_fee"],
        tax=cart_view["tax"],
        total_amount=cart_view["total_amount"],
        eta_minutes=cart_view["eta_minutes"],
        prep_minutes=cart_view["prep_minutes"],
        travel_minutes=cart_view["travel_minutes"],
        distance_km=cart_view["distance_km"],
        notes=notes,
        created_at=now,
        updated_at=now,
    )
    db.add(order)
    db.flush()

    for ci in items:
        db.add(
            OrderItem(
                id=str(uuid.uuid4()),
                order_id=order.id,
                dish_id=ci.dish_id,
                dish_name=ci.dish.name,
                veg_type=ci.dish.veg_type,
                quantity=ci.quantity,
                unit_price=ci.dish.price,
                line_total=ci.dish.price * ci.quantity,
            )
        )

    db.add(
        OrderStatusHistory(
            id=str(uuid.uuid4()),
            order_id=order.id,
            status="PLACED",
            note=STAGE_NOTES["PLACED"],
            created_at=now,
        )
    )

    conf.order_id = order.id

    # Clear cart atomically inside the same transaction
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    cart.version += 1

    db.commit()
    db.refresh(order)
    return serialize_order(db, order)


def track_order_service(db: Session, user: User, order_id: str) -> dict:
    clean_id = order_id.strip().upper()
    order = db.query(Order).filter(Order.id == clean_id).first()
    if not order:
        raise CommerceError("ORDER_NOT_FOUND", f"Order '{order_id}' not found.", status_code=404)
    if order.user_id != user.id:
        raise CommerceError("FORBIDDEN_ORDER", "You do not have access to this order.", status_code=403)
    return serialize_order(db, order)


def list_orders_service(db: Session, user: User) -> List[dict]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return [serialize_order(db, o) for o in orders]


def cancel_order_service(db: Session, user: User, order_id: str, reason: Optional[str] = None) -> dict:
    clean_id = order_id.strip().upper()
    order = db.query(Order).filter(Order.id == clean_id).first()
    if not order:
        raise CommerceError("ORDER_NOT_FOUND", f"Order '{order_id}' not found.", status_code=404)
    if order.user_id != user.id:
        raise CommerceError("FORBIDDEN_ORDER", "You do not have permission to cancel this order.", status_code=403)

    order = sync_order_progression(db, order)
    if order.status not in CANCELLABLE_STATUSES:
        raise CommerceError(
            "ORDER_NOT_CANCELLABLE",
            f"Order cannot be cancelled while in '{order.status}' status. Cancellation is allowed only in PLACED or ACCEPTED states.",
            status_code=409,
        )

    order.cancelled_reason = (reason or "Cancelled by customer").strip()
    transition_order(db, order, "CANCELLED", note=order.cancelled_reason)
    db.commit()
    db.refresh(order)
    return serialize_order(db, order)


def get_stats_service(db: Session) -> dict:
    rest_count = db.query(func.count(Restaurant.id)).scalar() or 0
    open_count = db.query(func.count(Restaurant.id)).filter(Restaurant.is_open.is_(True)).scalar() or 0
    dish_count = db.query(func.count(Dish.id)).scalar() or 0
    veg_count = db.query(func.count(Dish.id)).filter(Dish.veg_type == "veg").scalar() or 0
    jain_count = db.query(func.count(Dish.id)).filter(Dish.veg_type == "veg", Dish.jain_friendly.is_(True)).scalar() or 0
    avg_rating = db.query(func.avg(Restaurant.rating)).scalar() or 0.0
    cities = sorted([r[0] for r in db.query(Restaurant.city).distinct().all()])
    cuisines = sorted([r[0] for r in db.query(Restaurant.cuisine).distinct().all()])
    return {
        "restaurants_count": int(rest_count),
        "open_restaurants_count": int(open_count),
        "dishes_count": int(dish_count),
        "cities_count": len(cities),
        "cities": cities,
        "cuisines": cuisines,
        "average_rating": round(float(avg_rating), 1),
        "veg_dishes_count": int(veg_count),
        "jain_dishes_count": int(jain_count),
    }
