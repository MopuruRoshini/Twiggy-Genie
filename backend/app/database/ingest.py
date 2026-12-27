"""Idempotent ingestion of the official Twiggy Genie v1 dataset into SQLAlchemy DB."""
import json
import logging
from pathlib import Path
from typing import Tuple

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import Dish, Restaurant

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RESTAURANT_IMAGES_DIR = PROJECT_ROOT / "frontend" / "public" / "images" / "restaurants"
DISH_IMAGE_MAP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "dish_image_map.json"


def _load_dish_image_map() -> dict[str, str]:
    if DISH_IMAGE_MAP_PATH.exists():
        try:
            data = json.loads(DISH_IMAGE_MAP_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items() if v}
        except Exception as exc:
            logger.warning("Failed to load dish image map %s: %s", DISH_IMAGE_MAP_PATH, exc)
    return {}

CUISINE_IMAGE_MAP = {
    "Biryani": "/images/biryani-hero.jpg",
    "South Indian": "/images/south-indian.jpg",
    "North Indian": "/images/north-indian.jpg",
    "Chinese": "/images/chinese.jpg",
    "Street Food": "/images/street-food.jpg",
    "Healthy": "/images/healthy.jpg",
    "Seafood": "/images/seafood.jpg",
    "Desserts": "/images/desserts.jpg",
}


def infer_dish_category(dish_name: str, cuisine: str) -> str:
    """Derive menu display section from real dish name without inventing dishes."""
    n = dish_name.lower()
    if any(k in n for k in ["lassi", "chai", "coffee", "juice", "shake", "smoothie", "tea", "mojito", "lemonade", "soda", "drink"]):
        return "Beverages"
    if any(k in n for k in ["jamun", "rasmalai", "cake", "brownie", "ice cream", "kheer", "halwa", "payasam", "mousse", "cheesecake", "falooda", "kulfi", "pastry", "sweet", "laddu", "mysore pak", "tiramisu"]):
        return "Desserts"
    if any(k in n for k in ["biryani", "pulao", "fried rice", "rice", "khichdi", "jeera rice"]):
        return "Rice & Biryani"
    if any(k in n for k in ["naan", "roti", "paratha", "kulcha", "bhature", "poori", "chapati", "bhatura"]):
        return "Breads"
    if any(k in n for k in ["tikka", "roll", "momo", "samosa", "chaat", "puri", "pakora", "vada", "spring roll", "manchurian", "kebab", "wings", "cutlet", "fries", "nachos", "bhel", "sev"]):
        return "Starters & Sides"
    if cuisine == "Desserts":
        return "Desserts"
    return "Main Course"


def infer_dish_image(dish_name: str, cuisine: str) -> str:
    n = dish_name.lower()
    if any(k in n for k in ["biryani", "pulao"]):
        return "/images/biryani-hero.jpg"
    if any(k in n for k in ["pizza", "pasta", "lasagna", "garlic bread"]):
        return "/images/pizza.jpg"
    if any(k in n for k in ["dosa", "idli", "vada", "upma", "uttapam", "pongal", "sambar", "appam"]):
        return "/images/south-indian.jpg"
    if any(k in n for k in ["noodle", "manchurian", "fried rice", "momo", "spring roll", "hakka", "schezwan", "dim sum"]):
        return "/images/chinese.jpg"
    if any(k in n for k in ["prawn", "fish", "crab", "seafood", "shrimp", "malabar", "pomfret", "squid"]):
        return "/images/seafood.jpg"
    if any(k in n for k in ["chaat", "puri", "pav bhaji", "samosa", "bhel", "kachori", "vada pav", "tikki"]):
        return "/images/street-food.jpg"
    if any(k in n for k in ["salad", "bowl", "quinoa", "oats", "sprout", "grilled", "smoothie"]):
        return "/images/healthy.jpg"
    if any(k in n for k in ["jamun", "rasmalai", "cake", "brownie", "ice cream", "kheer", "halwa", "payasam", "kulfi", "mousse", "cheesecake", "laddu"]):
        return "/images/desserts.jpg"
    return CUISINE_IMAGE_MAP.get(cuisine, "/images/north-indian.jpg")


def ingest_dataset(db: Session, dataset_dir: str | None = None) -> Tuple[int, int]:
    """
    Idempotently load restaurants.json and dishes.json into PostgreSQL / SQLAlchemy DB.
    Preserves exact official IDs (R001..R120, D0001..D3000) and ALL source fields verbatim
    (including raw restaurant descriptions so prompt-injection defenses are genuinely tested).
    Returns (restaurants_upserted, dishes_upserted).
    """
    settings = get_settings()
    base = Path(dataset_dir or settings.dataset_dir)
    restaurants_file = base / "restaurants.json"
    dishes_file = base / "dishes.json"

    if not restaurants_file.exists() or not dishes_file.exists():
        raise FileNotFoundError(
            f"Official dataset files not found in {base}. Expected restaurants.json and dishes.json."
        )

    restaurants_data = json.loads(restaurants_file.read_text(encoding="utf-8"))
    dishes_data = json.loads(dishes_file.read_text(encoding="utf-8"))

    rest_cuisine_by_id = {}
    existing_rests = {r.id: r for r in db.query(Restaurant).all()}

    for rec in restaurants_data:
        rid = str(rec["id"])
        cuisine = str(rec["cuisine"])
        rest_cuisine_by_id[rid] = cuisine
        unique_local_img = RESTAURANT_IMAGES_DIR / f"{rid}.jpg"
        if unique_local_img.exists():
            image_url = f"/images/restaurants/{rid}.jpg"
        else:
            image_url = CUISINE_IMAGE_MAP.get(cuisine, "/images/north-indian.jpg")

        if rid in existing_rests:
            r = existing_rests[rid]
            r.name = rec["name"]
            r.city = rec["city"]
            r.cuisine = cuisine
            r.description = rec.get("description") or ""
            r.lat = float(rec["lat"])
            r.lng = float(rec["lng"])
            r.rating = float(rec["rating"])
            r.open_hours = str(rec["open_hours"])
            r.is_open = bool(rec["is_open"])
            r.price_band = int(rec["price_band"])
            r.image_url = image_url
        else:
            db.add(
                Restaurant(
                    id=rid,
                    name=rec["name"],
                    city=rec["city"],
                    cuisine=cuisine,
                    description=rec.get("description") or "",
                    lat=float(rec["lat"]),
                    lng=float(rec["lng"]),
                    rating=float(rec["rating"]),
                    open_hours=str(rec["open_hours"]),
                    is_open=bool(rec["is_open"]),
                    price_band=int(rec["price_band"]),
                    image_url=image_url,
                )
            )

    db.flush()

    dish_image_map = _load_dish_image_map()
    existing_dishes = {d.id: d for d in db.query(Dish).all()}
    for rec in dishes_data:
        did = str(rec["id"])
        rid = str(rec["restaurant_id"])
        cuisine = rest_cuisine_by_id.get(rid, "")
        raw_allergens = rec.get("allergens")
        allergens = None if raw_allergens is None else [str(a).strip().lower() for a in raw_allergens]
        category = infer_dish_category(rec["name"], cuisine)
        mapped_img = dish_image_map.get(did)
        if mapped_img and (PROJECT_ROOT / "frontend" / "public" / mapped_img.lstrip("/")).exists():
            image_url = mapped_img
        else:
            # Preserve existing dish-specific image if present; otherwise leave empty so UI shows per-dish fallback
            image_url = existing_dishes[did].image_url if did in existing_dishes else ""

        if did in existing_dishes:
            d = existing_dishes[did]
            d.restaurant_id = rid
            d.name = rec["name"]
            d.veg_type = str(rec["veg_type"])
            d.jain_friendly = bool(rec["jain_friendly"])
            d.spice_level = int(rec["spice_level"])
            d.allergens = allergens
            d.price = int(rec["price"])
            d.prep_minutes = int(rec["prep_minutes"])
            d.rating = float(rec["rating"])
            d.category = category
            d.image_url = image_url
        else:
            db.add(
                Dish(
                    id=did,
                    restaurant_id=rid,
                    name=rec["name"],
                    veg_type=str(rec["veg_type"]),
                    jain_friendly=bool(rec["jain_friendly"]),
                    spice_level=int(rec["spice_level"]),
                    allergens=allergens,
                    price=int(rec["price"]),
                    prep_minutes=int(rec["prep_minutes"]),
                    rating=float(rec["rating"]),
                    is_available=True,
                    category=category,
                    image_url=image_url,
                )
            )

    db.commit()
    logger.info("Ingested %d restaurants and %d dishes from %s", len(restaurants_data), len(dishes_data), base)
    return len(restaurants_data), len(dishes_data)


if __name__ == "__main__":
    from app.database.session import Base, SessionLocal, engine

    logging.basicConfig(level=logging.INFO)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        rc, dc = ingest_dataset(session)
        print(f"Ingestion complete: {rc} restaurants, {dc} dishes.")
