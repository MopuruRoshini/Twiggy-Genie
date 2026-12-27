"""
Deterministic Jain verification & strict total-budget validator.

The backend — NEVER the LLM alone — is the final authority on:
  - Explicit Jain verification from actual database fields (veg_type='veg' AND jain_friendly is True).
    Vegetarian does NOT imply Jain-friendly. Missing/None jain_friendly is strictly excluded.
  - Complete payable bill calculation:
      subtotal + delivery_fee + platform_fee + tax + other_charges = total_amount
  - Strict budget enforcement (total_amount <= max_total_inr).
  - Pure read-only recommendation quotes (NEVER modifies the user's cart).
"""
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import Dish, Restaurant, User
from app.security.guardrails import is_dish_allergen_safe, is_dish_diet_compatible
from app.services.commerce import _calculate_bill, _resolve_dest_coords
from app.services.eta import calculate_eta


_VARIANT_SUFFIX_RE = re.compile(
    r"\s*\((?:Regular|Large|Small|Combo|Special|Family|Mini|Half|Full|Bowl|Plate|Share|Classic|Deluxe)\)\s*$",
    re.I,
)


def base_dish_name(name: Optional[str]) -> str:
    """Normalize dish variants like 'Medu Vada (Regular)' -> 'medu vada' for deduplication."""
    return _VARIANT_SUFFIX_RE.sub("", (name or "").strip()).strip().lower()


def inspect_jain_suitability(dish: Dish) -> Dict[str, Any]:
    """
    Verify Jain suitability STRICTLY from actual database fields.
    Never infers Jain suitability from dish name or vegetarian status.
    Never fabricates missing ingredient lists.
    """
    raw_flag = getattr(dish, "jain_friendly", None)
    veg_type = (getattr(dish, "veg_type", "") or "").strip().lower()

    if raw_flag is None:
        return {
            "verified_jain": False,
            "code": "JAIN_STATUS_UNKNOWN",
            "status_label": "Unverified (missing Jain flag in database)",
            "veg_type": veg_type,
            "jain_friendly": None,
            "ingredients_info": "Not provided in official dataset",
            "onion_garlic_info": "Unverified — no ingredient breakdown in database",
            "root_veg_info": "Unverified — no ingredient breakdown in database",
        }

    if veg_type != "veg":
        return {
            "verified_jain": False,
            "code": "NOT_JAIN_FRIENDLY",
            "status_label": f"Not Jain-friendly (veg_type={veg_type})",
            "veg_type": veg_type,
            "jain_friendly": bool(raw_flag),
            "ingredients_info": "Not provided in official dataset",
            "onion_garlic_info": "Not applicable / non-vegetarian item",
            "root_veg_info": "Not applicable / non-vegetarian item",
        }

    if raw_flag is not True:
        return {
            "verified_jain": False,
            "code": "NOT_JAIN_FRIENDLY",
            "status_label": "Not Jain-friendly (jain_friendly=False in database)",
            "veg_type": veg_type,
            "jain_friendly": False,
            "ingredients_info": "Not provided in official dataset",
            "onion_garlic_info": "Not verified Jain-friendly in database",
            "root_veg_info": "Not verified Jain-friendly in database",
        }

    return {
        "verified_jain": True,
        "code": "VERIFIED_JAIN",
        "status_label": "Verified Jain-friendly (database: veg_type='veg', jain_friendly=true)",
        "veg_type": veg_type,
        "jain_friendly": True,
        "ingredients_info": "Not provided in official dataset",
        "onion_garlic_info": "Not separately itemized in dataset; flagged jain_friendly=true",
        "root_veg_info": "Not separately itemized in dataset; flagged jain_friendly=true",
    }


def validate_jain_and_budget(
    db: Session,
    user: Optional[User],
    items: List[Dict[str, Any]],
    max_total_inr: int,
    require_jain: bool = False,
    address_id: Optional[str] = None,
    other_mandatory_charges: int = 0,
) -> Dict[str, Any]:
    """
    Deterministically validate a candidate dish combination against:
      - real database existence & availability
      - restaurant open status & single-restaurant constraint
      - explicit Jain suitability (when require_jain=True or user.profile.diet == 'jain')
      - user's active diet & allergen guardrails
      - authoritative bill total <= max_total_inr (including all fees & taxes)

    Pure read-only: NEVER modifies any cart or order table.
    """
    if not items:
        return {"valid": False, "code": "EMPTY_ITEMS", "message": "No candidate dishes were provided."}
    if max_total_inr <= 0:
        return {"valid": False, "code": "INVALID_BUDGET", "message": "Budget must be greater than ₹0."}

    must_be_jain = bool(require_jain) or bool(user and user.profile and user.profile.diet == "jain")
    user_diet = user.profile.diet if (user and user.profile) else ("jain" if must_be_jain else "nonveg")
    user_allergens = user.profile.allergens if (user and user.profile) else []

    resolved_items: List[Dict[str, Any]] = []
    rest: Optional[Restaurant] = None
    subtotal = 0
    max_prep = 0

    for entry in items:
        dish_id = str(entry.get("dish_id") or "").strip().upper()
        try:
            qty = int(entry.get("quantity", 1))
        except (TypeError, ValueError):
            return {"valid": False, "code": "INVALID_QUANTITY", "message": f"Invalid quantity for dish '{dish_id}'."}
        if qty < 1 or qty > 50:
            return {"valid": False, "code": "INVALID_QUANTITY", "message": f"Quantity for '{dish_id}' must be 1–50."}

        dish = db.query(Dish).filter(Dish.id == dish_id).first()
        if not dish:
            return {"valid": False, "code": "DISH_NOT_FOUND", "message": f"Dish '{dish_id}' does not exist in database."}
        if not dish.is_available:
            return {"valid": False, "code": "DISH_UNAVAILABLE", "message": f"'{dish.name}' is currently unavailable."}

        dish_rest = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
        if not dish_rest:
            return {"valid": False, "code": "RESTAURANT_NOT_FOUND", "message": f"Restaurant for '{dish.name}' not found."}
        if not dish_rest.is_open:
            return {"valid": False, "code": "RESTAURANT_CLOSED", "message": f"'{dish_rest.name}' is currently closed."}

        if rest is None:
            rest = dish_rest
        elif rest.id != dish_rest.id:
            return {
                "valid": False,
                "code": "MULTIPLE_RESTAURANTS",
                "message": "All items in a single order must come from the same restaurant.",
            }

        jain_info = inspect_jain_suitability(dish)
        if must_be_jain and not jain_info["verified_jain"]:
            return {
                "valid": False,
                "code": jain_info["code"],
                "message": f"'{dish.name}' excluded: {jain_info['status_label']}.",
                "dish_id": dish.id,
                "dish_name": dish.name,
            }

        diet_ok, diet_reason = is_dish_diet_compatible(user_diet, dish.veg_type, dish.jain_friendly is True)
        if not diet_ok:
            return {
                "valid": False,
                "code": "DIET_VIOLATION",
                "message": f"'{dish.name}' excluded: {diet_reason}",
                "dish_id": dish.id,
            }

        allergen_ok, allergen_reason, overlap = is_dish_allergen_safe(user_allergens, dish.allergens)
        if not allergen_ok:
            return {
                "valid": False,
                "code": "ALLERGEN_VIOLATION",
                "message": f"'{dish.name}' excluded: {allergen_reason}",
                "dish_id": dish.id,
                "allergens": overlap,
            }

        line_total = int(dish.price) * qty
        subtotal += line_total
        max_prep = max(max_prep, int(dish.prep_minutes))
        resolved_items.append({
            "dish_id": dish.id,
            "name": dish.name,
            "restaurant_id": dish_rest.id,
            "restaurant_name": dish_rest.name,
            "restaurant_rating": dish_rest.rating,
            "quantity": qty,
            "unit_price": int(dish.price),
            "line_total": line_total,
            "veg_type": dish.veg_type,
            "jain_friendly": dish.jain_friendly,
            "jain_verification": jain_info,
            "allergens": dish.allergens,
            "spice_level": dish.spice_level,
            "rating": dish.rating,
            "prep_minutes": dish.prep_minutes,
            "image_url": dish.image_url,
        })

    assert rest is not None
    dest_lat, dest_lng, _ = _resolve_dest_coords(db, user, rest.city, address_id)
    eta_info = calculate_eta(rest.lat, rest.lng, max_prep, rest.city, dest_lat, dest_lng)
    delivery_fee, platform_fee, tax, base_total = _calculate_bill(subtotal, eta_info["distance_km"])
    other_charges = max(0, int(other_mandatory_charges))
    total_amount = base_total + other_charges
    remaining_budget = int(max_total_inr) - total_amount

    bill = {
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "platform_fee": platform_fee,
        "tax": tax,
        "other_mandatory_charges": other_charges,
        "total_amount": total_amount,
        "budget_limit": int(max_total_inr),
        "remaining_budget": remaining_budget,
        "gst_rate_percent": round(get_settings().gst_rate * 100, 1),
    }

    if total_amount > int(max_total_inr):
        return {
            "valid": False,
            "code": "BUDGET_EXCEEDED",
            "message": (
                f"Total payable ₹{total_amount} (Subtotal ₹{subtotal} + Delivery ₹{delivery_fee} "
                f"+ Platform ₹{platform_fee} + Tax ₹{tax}"
                + (f" + Other ₹{other_charges}" if other_charges else "")
                + f") exceeds strict budget of ₹{max_total_inr} by ₹{total_amount - int(max_total_inr)}."
            ),
            "restaurant_id": rest.id,
            "restaurant_name": rest.name,
            "bill": bill,
            "eta_minutes": eta_info["eta_minutes"],
            "distance_km": eta_info["distance_km"],
            "items": resolved_items,
        }

    return {
        "valid": True,
        "code": "WITHIN_BUDGET",
        "restaurant": {
            "id": rest.id,
            "name": rest.name,
            "city": rest.city,
            "cuisine": rest.cuisine,
            "rating": rest.rating,
            "is_open": rest.is_open,
            "eta_minutes": eta_info["eta_minutes"],
            "distance_km": eta_info["distance_km"],
        },
        "items": resolved_items,
        "bill": bill,
        "eta_minutes": eta_info["eta_minutes"],
        "distance_km": eta_info["distance_km"],
    }


def find_verified_budget_recommendations(
    db: Session,
    user: Optional[User],
    max_total_inr: int,
    require_jain: bool = False,
    city: Optional[str] = None,
    query: Optional[str] = None,
    cuisine: Optional[str] = None,
    max_eta: Optional[int] = None,
    limit: int = 5,
    candidate_dish_ids: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Pure read-only backend search + deterministic Jain & total-budget validation.
    Returns ONLY qualifying options whose COMPLETE bill (subtotal + delivery +
    platform fee + GST tax) is <= max_total_inr. Never modifies any cart.
    """
    if candidate_dish_ids:
        single = validate_jain_and_budget(
            db,
            user=user,
            items=candidate_dish_ids,
            max_total_inr=max_total_inr,
            require_jain=require_jain,
        )
        return {
            "ok": True,
            "max_total_inr": int(max_total_inr),
            "require_jain": bool(require_jain),
            "candidate_check": single,
            "qualifying_options": [single] if single.get("valid") else [],
            "total_qualifying": 1 if single.get("valid") else 0,
            "cart_modified": False,
        }

    eff_city = city or (user.profile.city if user and user.profile else None)
    rq = db.query(Restaurant).filter(Restaurant.is_open.is_(True))
    if eff_city and eff_city.lower() != "all":
        rq = rq.filter(Restaurant.city.ilike(eff_city.strip()))
    if cuisine and cuisine.lower() != "all":
        rq = rq.filter(Restaurant.cuisine.ilike(cuisine.strip()))
    open_rests = rq.all()
    if not open_rests:
        return {
            "ok": True,
            "max_total_inr": int(max_total_inr),
            "require_jain": bool(require_jain),
            "city": eff_city,
            "qualifying_options": [],
            "total_qualifying": 0,
            "rejected_summary": {"no_open_restaurants": 1},
            "message": f"No open restaurants matched city '{eff_city}'.",
            "cart_modified": False,
        }

    rest_ids = [r.id for r in open_rests]
    dq = db.query(Dish).filter(Dish.restaurant_id.in_(rest_ids), Dish.is_available.is_(True))
    if query and query.strip():
        dq = dq.filter(Dish.name.ilike(f"%{query.strip()}%"))
    # Rough DB pre-filter: individual item price cannot exceed budget
    dq = dq.filter(Dish.price <= int(max_total_inr))
    dishes = dq.order_by(Dish.rating.desc(), Dish.price.asc()).all()

    qualifying: List[Dict[str, Any]] = []
    rejected_counts: Dict[str, int] = {}
    sample_rejections: List[str] = []

    for d in dishes:
        res = validate_jain_and_budget(
            db,
            user=user,
            items=[{"dish_id": d.id, "quantity": 1}],
            max_total_inr=max_total_inr,
            require_jain=require_jain,
        )
        if not res.get("valid"):
            code = res.get("code", "REJECTED")
            rejected_counts[code] = rejected_counts.get(code, 0) + 1
            if len(sample_rejections) < 4:
                sample_rejections.append(res.get("message", code))
            continue
        if max_eta is not None and (res.get("eta_minutes") or 999) > int(max_eta):
            rejected_counts["ETA_EXCEEDED"] = rejected_counts.get("ETA_EXCEEDED", 0) + 1
            continue
        qualifying.append(res)

    # Sort best quality first, then lowest total payable, preferring distinct restaurants
    qualifying.sort(
        key=lambda x: (
            -float(x["items"][0]["rating"]),
            -float(x["restaurant"]["rating"]),
            int(x["bill"]["total_amount"]),
        )
    )

    picked: List[Dict[str, Any]] = []
    seen_rest_base = set()
    used_rests = set()
    used_bases = set()
    max_limit = min(max(1, int(limit)), 10)

    # First pass: distinct restaurants AND distinct base dish names (no duplicate variants!)
    for opt in qualifying:
        rid = opt["restaurant"]["id"]
        bname = base_dish_name(opt["items"][0]["name"])
        if rid in used_rests or bname in used_bases:
            continue
        used_rests.add(rid)
        used_bases.add(bname)
        seen_rest_base.add((rid, bname))
        picked.append(opt)
        if len(picked) >= max_limit:
            break

    # Second pass: distinct base dishes even if same restaurant
    if len(picked) < max_limit:
        for opt in qualifying:
            rid = opt["restaurant"]["id"]
            bname = base_dish_name(opt["items"][0]["name"])
            if (rid, bname) in seen_rest_base or bname in used_bases:
                continue
            used_bases.add(bname)
            seen_rest_base.add((rid, bname))
            picked.append(opt)
            if len(picked) >= max_limit:
                break

    # Third pass: only allow same base dish from a different restaurant if still below limit
    if len(picked) < max_limit:
        for opt in qualifying:
            rid = opt["restaurant"]["id"]
            bname = base_dish_name(opt["items"][0]["name"])
            if (rid, bname) in seen_rest_base:
                continue
            seen_rest_base.add((rid, bname))
            picked.append(opt)
            if len(picked) >= max_limit:
                break

    if not picked:
        return {
            "ok": True,
            "max_total_inr": int(max_total_inr),
            "require_jain": bool(require_jain),
            "city": eff_city,
            "qualifying_options": [],
            "total_qualifying": 0,
            "rejected_summary": rejected_counts,
            "sample_rejections": sample_rejections,
            "message": (
                f"No verified {'Jain-friendly ' if require_jain else ''}order in {eff_city or 'your city'} "
                f"fits within the strict total budget of ₹{max_total_inr} including delivery charges, "
                f"platform fee, and taxes."
            ),
            "cart_modified": False,
        }

    return {
        "ok": True,
        "max_total_inr": int(max_total_inr),
        "require_jain": bool(require_jain),
        "city": eff_city,
        "qualifying_options": picked,
        "total_qualifying": len(qualifying),
        "rejected_summary": rejected_counts,
        "sample_rejections": sample_rejections,
        "cart_modified": False,
        "dataset_note": (
            "Jain suitability is verified strictly from database fields (veg_type='veg' and jain_friendly=true). "
            "Granular ingredient lists (onion/garlic/root vegetables) are not included in the official dataset."
        ),
    }
