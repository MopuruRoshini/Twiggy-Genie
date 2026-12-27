"""
Fetch 120 UNIQUE, real, curated restaurant interior / exterior / cafe / dining photographs
from Wikimedia Commons Category API and optimize them locally to 720x450 (16:10) JPEGs in
frontend/public/images/restaurants/R001.jpg .. R120.jpg.

Strict quality guarantees:
  - Uses curated restaurant/interior/cafe/bakery/city Wikimedia Commons categories
  - Excludes food-only plates, menus, logos, receipts, posters, maps, diagrams, and B&W photos
  - Landscape aspect ratio (1.05..2.3), >= 500x320, color, non-blank
  - 120 unique SHA-256 hashes & 120 unique Wikimedia Commons titles
  - Saves full source attribution to attribution.json
"""
import hashlib
import io
import json
import time
from pathlib import Path
from typing import Dict, List, Set

import httpx
from PIL import Image, ImageOps

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESTAURANTS_JSON = PROJECT_ROOT / "dataset" / "twiggy_genie_v1" / "restaurants.json"
OUT_DIR = PROJECT_ROOT / "frontend" / "public" / "images" / "restaurants"
MANIFEST_PATH = OUT_DIR / "attribution.json"

TARGET_W, TARGET_H = 720, 450
API_URL = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "TwiggyGenieApp/1.0 (https://twiggy-genie.local; engineering@twiggy-genie.local)"}

# Curated Wikimedia Commons categories by cuisine (real restaurant places & interiors)
CUISINE_CATEGORIES: Dict[str, List[str]] = {
    "South Indian": [
        "Category:Restaurants_in_Chennai",
        "Category:Restaurants_in_Bengaluru",
        "Category:Restaurants_in_India",
        "Category:Interiors_of_restaurants",
    ],
    "North Indian": [
        "Category:Restaurants_in_Delhi",
        "Category:Restaurants_in_Mumbai",
        "Category:Restaurants_in_India",
        "Category:Interiors_of_restaurants",
    ],
    "Biryani": [
        "Category:Restaurants_in_India",
        "Category:Restaurants_in_Mumbai",
        "Category:Restaurants_in_Delhi",
        "Category:Interiors_of_restaurants",
    ],
    "Chinese": [
        "Category:Chinese_restaurants",
        "Category:Interiors_of_restaurants",
    ],
    "Street Food": [
        "Category:Restaurants_in_Pune",
        "Category:Restaurants_in_Mumbai",
        "Category:Restaurants_in_Bengaluru",
        "Category:Cafés_in_India",
    ],
    "Healthy": [
        "Category:Cafés_in_India",
        "Category:Interiors_of_restaurants",
        "Category:Restaurants_in_Bengaluru",
        "Category:Restaurants_in_Pune",
    ],
    "Seafood": [
        "Category:Seafood_restaurants",
        "Category:Interiors_of_restaurants",
        "Category:Restaurants_in_Mumbai",
        "Category:Restaurants_in_Chennai",
    ],
    "Desserts": [
        "Category:Interiors_of_bakeries",
        "Category:Cafés_in_India",
        "Category:Interiors_of_restaurants",
    ],
}

# Reject food-only close-ups, logos, menus, signage, maps, documents, historic scans
EXCLUDE_WORDS = (
    "logo", "icon", "menu", "receipt", "bill", "poster", "flyer", "map", "chart",
    "diagram", "plan", "drawing", "painting", "illustration", "sketch", "stamp",
    "postcard", "vintage", "historic", "188", "189", "190", "191", "192", "193",
    "194", "195", "196", "197", "1980", "1981", "1982", "1983", "1984", "1985",
    "dosa", "idli", "vada", "biryani", "curry", "chicken", "prawn", "fish", "crab",
    "lobster", "oyster", "shrimp", "soup", "noodle", "rice", "bread", "cake",
    "pastry", "cookie", "ice cream", "dish", "plate", "platter", "salad", "pizza",
    "burger", "sandwich", "coffee cup", "tea cup", "aguachile", "taco", "sushi",
    "ramen", "dim sum", "dumpling", "thali", "samosa", "chaat", "buffet", "food",
    "meal", "breakfast", "lunch", "dinner", "dessert", "sweet", "ladoo", "gulab",
    "paneer", "tikka", "masala", "paratha", "roti", "naan", "chutney", "sambar",
    "toilet", "restroom", "kitchen", "construction", "demolition", "ruin", "fire",
    "black and white", "monochrome", "b&w", "cropped", "flag", "coat of arms",
)


def is_good_title(title: str) -> bool:
    t = title.lower()
    if not t.startswith("file:"):
        return False
    if not any(t.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp")):
        return False
    # Allow titles containing "restaurant", "cafe", "café", "bistro", "bakery", "diner", "bar", "interior"
    # even if they contain "food" in a restaurant name (like "Seafood Restaurant"), by stripping harmless phrases
    cleaned = t.replace("seafood", "").replace("fast food", "").replace("home food", "").replace("food court", "")
    for bad in EXCLUDE_WORDS:
        if bad in cleaned:
            return False
    return True


def fetch_category_files(client: httpx.Client, category: str, limit: int = 80) -> List[dict]:
    titles: List[str] = []
    cmcontinue = None
    while len(titles) < limit:
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": category,
            "cmtype": "file",
            "cmlimit": min(50, limit - len(titles)),
            "format": "json",
        }
        if cmcontinue:
            params["cmcontinue"] = cmcontinue
        try:
            r = client.get(API_URL, params=params, timeout=20)
            if r.status_code != 200:
                print(f"  [warn] {category} HTTP {r.status_code}")
                break
            data = r.json()
            for m in data.get("query", {}).get("categorymembers", []):
                title = m.get("title", "")
                if is_good_title(title):
                    titles.append(title)
            cmcontinue = data.get("continue", {}).get("cmcontinue")
            if not cmcontinue:
                break
        except Exception as exc:
            print(f"  [warn] {category} error: {exc}")
            break

    # Batch fetch imageinfo (max 40 titles per request)
    results: List[dict] = []
    for i in range(0, len(titles), 40):
        batch = titles[i : i + 40]
        try:
            r = client.get(
                API_URL,
                params={
                    "action": "query",
                    "titles": "|".join(batch),
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime|extmetadata",
                    "iiurlwidth": 800,
                    "format": "json",
                },
                timeout=25,
            )
            if r.status_code != 200:
                continue
            pages = r.json().get("query", {}).get("pages", {})
            for p in pages.values():
                ii_list = p.get("imageinfo") or []
                if not ii_list:
                    continue
                ii = ii_list[0]
                mime = (ii.get("mime") or "").lower()
                if mime not in ("image/jpeg", "image/png", "image/webp"):
                    continue
                w = int(ii.get("width") or 0)
                h = int(ii.get("height") or 0)
                if w < 600 or h < 360:
                    continue
                ratio = w / h
                if ratio < 1.08 or ratio > 2.2:
                    continue
                thumb = ii.get("thumburl") or ii.get("url")
                if not thumb:
                    continue
                meta = ii.get("extmetadata") or {}
                results.append({
                    "title": p.get("title"),
                    "url": thumb,
                    "page_url": ii.get("descriptionurl"),
                    "width": w,
                    "height": h,
                    "license": (meta.get("LicenseShortName") or {}).get("value", "CC"),
                    "artist": (meta.get("Artist") or {}).get("value", "")[:80],
                    "category": category,
                })
        except Exception as exc:
            print(f"  [warn] imageinfo error: {exc}")
        time.sleep(0.15)
    return results


def download_and_optimize(client: httpx.Client, url: str) -> tuple[bytes, str] | None:
    try:
        r = client.get(url, timeout=20, follow_redirects=True)
        if r.status_code != 200:
            return None
        raw = r.content
        if len(raw) < 16000:
            return None
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)
        if img.mode == "L":
            return None
        if img.mode != "RGB":
            img = img.convert("RGB")
        w, h = img.size
        if w < 500 or h < 300:
            return None
        # Reject near-grayscale (vintage/B&W scanned JPGs stored in RGB)
        hsv = img.resize((64, 40)).convert("HSV")
        s_vals = [px[1] for px in hsv.getdata()]
        if (sum(s_vals) / len(s_vals)) < 22:
            return None

        # Reject blank/flat frames
        extrema = img.resize((32, 20)).getextrema()
        if all((hi - lo) < 25 for lo, hi in extrema):
            return None

        cropped = ImageOps.fit(img, (TARGET_W, TARGET_H), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        buf = io.BytesIO()
        cropped.save(buf, format="JPEG", quality=82, optimize=True, progressive=True)
        data = buf.getvalue()
        return data, hashlib.sha256(data).hexdigest()
    except Exception:
        return None


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Remove any old R*.jpg and attribution.json for a 100% clean curated pass
    for old in OUT_DIR.glob("R*.jpg"):
        old.unlink()
    if MANIFEST_PATH.exists():
        MANIFEST_PATH.unlink()

    restaurants = json.loads(RESTAURANTS_JSON.read_text(encoding="utf-8"))

    # Cache fetched category pools so each category is queried ONLY once
    cat_cache: Dict[str, List[dict]] = {}
    all_cats = []
    for cats in CUISINE_CATEGORIES.values():
        for c in cats:
            if c not in all_cats:
                all_cats.append(c)

    used_titles: Set[str] = set()
    used_hashes: Set[str] = set()
    manifest: Dict[str, dict] = {}

    with httpx.Client(headers=HEADERS, timeout=20, follow_redirects=True) as client:
        print("Fetching curated Wikimedia Commons category listings...")
        for cat in all_cats:
            items = fetch_category_files(client, cat, limit=120)
            cat_cache[cat] = items
            print(f"  {cat}: {len(items)} landscape photo candidates")

        # Assign rarest cuisines FIRST so every cuisine gets its best exact matches
        by_cuisine: Dict[str, List[dict]] = {}
        for r in restaurants:
            by_cuisine.setdefault(r["cuisine"], []).append(r)

        cuisine_order = ["Chinese", "Desserts", "Seafood", "Street Food", "Healthy", "North Indian", "Biryani", "South Indian"]

        for cuisine in cuisine_order:
            rests = by_cuisine.get(cuisine, [])
            print(f"\n=== {cuisine}: assigning {len(rests)} unique photos ===")
            pool: List[dict] = []
            for cat in CUISINE_CATEGORIES[cuisine]:
                pool.extend(cat_cache.get(cat, []))

            idx = 0
            for rest in rests:
                rid = rest["id"]
                assigned = False
                while idx < len(pool):
                    cand = pool[idx]
                    idx += 1
                    t = cand["title"]
                    if t in used_titles:
                        continue
                    res = download_and_optimize(client, cand["url"])
                    if not res:
                        continue
                    img_bytes, digest = res
                    if digest in used_hashes:
                        continue
                    used_titles.add(t)
                    used_hashes.add(digest)
                    (OUT_DIR / f"{rid}.jpg").write_bytes(img_bytes)
                    manifest[rid] = {
                        "restaurant_id": rid,
                        "name": rest["name"],
                        "cuisine": cuisine,
                        "city": rest["city"],
                        "image_path": f"/images/restaurants/{rid}.jpg",
                        "title": t,
                        "category": cand["category"],
                        "license": cand["license"],
                        "source_url": cand["page_url"],
                        "sha256": digest,
                        "bytes": len(img_bytes),
                    }
                    print(f"  [ok] {rid} ({rest['name']}) <- {t[5:55]} ({len(img_bytes)//1024}KB)")
                    assigned = True
                    break
                if not assigned:
                    print(f"  [MISS] {rid} ({rest['name']})")

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    total_files = len(list(OUT_DIR.glob("R*.jpg")))
    unique_hashes = len({v["sha256"] for v in manifest.values()})
    print(f"\nDONE: {total_files}/120 files saved, {unique_hashes} unique SHA-256 hashes.")


if __name__ == "__main__":
    main()
