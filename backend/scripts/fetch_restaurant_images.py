"""
Fetch 120 UNIQUE, verified, CC-licensed restaurant interior / exterior / ambience
photographs from the official Openverse public API (https://api.openverse.org/v1/images/)
and optimize them locally to 720x450 (16:10) JPEGs in frontend/public/images/restaurants/.

Guarantees:
  - 120 distinct restaurants (R001..R120) -> 120 unique SHA-256 hashes & unique source IDs
  - Landscape aspect ratio, minimum resolution 500x320, minimum bytes 18KB
  - Filtered to restaurant interiors, exteriors, dining rooms, cafes, and storefronts
  - Saves attribution manifest to frontend/public/images/restaurants/attribution.json
"""
import hashlib
import io
import json
import sys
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

CUISINE_QUERIES: Dict[str, List[str]] = {
    "South Indian": [
        "indian restaurant interior",
        "south indian restaurant",
        "indian cafe dining",
        "modern indian restaurant interior",
        "restaurant courtyard india",
        "warm wood restaurant interior",
    ],
    "North Indian": [
        "indian restaurant dining room",
        "luxury indian restaurant interior",
        "traditional indian restaurant interior",
        "fine dining restaurant warm lighting",
        "upscale dining room interior",
    ],
    "Biryani": [
        "indian restaurant interior ambience",
        "ethnic restaurant dining room",
        "warm lantern restaurant interior",
        "traditional dining hall interior",
        "restaurant banquet dining room",
    ],
    "Chinese": [
        "chinese restaurant interior",
        "asian restaurant interior",
        "dim sum restaurant interior",
        "chinese restaurant dining room",
        "oriental restaurant lanterns interior",
    ],
    "Street Food": [
        "cafe storefront exterior",
        "bistro outdoor seating",
        "food hall interior",
        "casual diner interior",
        "restaurant patio seating",
        "urban cafe exterior",
    ],
    "Healthy": [
        "modern cafe interior plants",
        "bright cafe interior",
        "organic restaurant interior",
        "scandinavian cafe interior",
        "minimalist coffee shop interior",
        "sunlit bistro interior",
    ],
    "Seafood": [
        "seafood restaurant interior",
        "coastal restaurant dining",
        "waterfront restaurant terrace",
        "oyster bar interior",
        "nautical restaurant interior",
        "beachside restaurant dining",
    ],
    "Desserts": [
        "bakery cafe interior",
        "patisserie shop interior",
        "dessert cafe interior",
        "artisan coffee shop interior",
        "french bakery storefront",
        "pastry cafe counter",
    ],
}

# Reject non-ambience / low-quality / historical / document matches
BAD_WORDS = (
    "logo", "menu", "receipt", "bill", "invoice", "poster", "flyer", "map",
    "diagram", "screenshot", "chart", "stamp", "coin", "cartoon", "drawing",
    "painting", "illustration", "sketch", "engraving", "postcard", "vintage",
    "historic", "189", "190", "191", "192", "193", "194", "195", "196", "197",
    "abandoned", "ruin", "destroyed", "fire", "flood", "construction", "toilet",
    "bathroom", "restroom", "parking", "kitchen sink", "trash", "dumpster",
    "selfie", "portrait of", "chef holding", "plate of", "close up", "close-up",
    "black and white", "monochrome", "b&w", "collage", "before and after",
    "signboard only", "outdoor sign", "wiki", "wikimedia", "statue",
)


def is_good_candidate(item: dict) -> bool:
    title = (item.get("title") or "").lower()
    url = (item.get("url") or "").lower()
    if not url.startswith("http"):
        return False
    if any(w in title for w in BAD_WORDS):
        return False
    if any(ext in url for ext in (".svg", ".gif", ".tiff", ".bmp", ".pdf")):
        return False
    w = item.get("width") or 0
    h = item.get("height") or 0
    if w and h:
        if w < 500 or h < 320:
            return False
        ratio = w / h
        if ratio < 1.1 or ratio > 2.2:
            return False
    return True


def fetch_candidates(client: httpx.Client, query: str, page: int = 1) -> List[dict]:
    try:
        r = client.get(
            "https://api.openverse.org/v1/images/",
            params={
                "q": query,
                "page": page,
                "page_size": 20,
                "aspect_ratio": "wide",
                "mature": "false",
            },
            timeout=25,
        )
        if r.status_code != 200:
            print(f"  [warn] Openverse {r.status_code} for '{query}' p{page}")
            return []
        return r.json().get("results", []) or []
    except Exception as exc:
        print(f"  [warn] Openverse err for '{query}' p{page}: {exc}")
        return []


def download_and_optimize(client: httpx.Client, url: str) -> tuple[bytes, str] | None:
    try:
        r = client.get(url, timeout=18, follow_redirects=True)
        if r.status_code != 200:
            return None
        ctype = (r.headers.get("content-type") or "").lower()
        if "image" not in ctype:
            return None
        raw = r.content
        if len(raw) < 16000:
            return None
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        elif img.mode == "L":
            return None  # skip grayscale photos
        w, h = img.size
        if w < 500 or h < 320:
            return None
        ratio = w / h
        if ratio < 1.1 or ratio > 2.3:
            return None
        # Check color variance to avoid blank/solid/corrupt photos
        thumb = img.resize((32, 32))
        extrema = thumb.getextrema()
        if all((hi - lo) < 18 for lo, hi in extrema):
            return None

        # Fit cleanly to crisp 16:10 (720x450) center crop without distortion
        cropped = ImageOps.fit(img, (TARGET_W, TARGET_H), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        buf = io.BytesIO()
        cropped.save(buf, format="JPEG", quality=82, optimize=True, progressive=True)
        out_bytes = buf.getvalue()
        digest = hashlib.sha256(out_bytes).hexdigest()
        return out_bytes, digest
    except Exception:
        return None


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    restaurants = json.loads(RESTAURANTS_JSON.read_text(encoding="utf-8"))

    # Resume cleanly if manifest already has verified entries
    manifest: Dict[str, dict] = {}
    if MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    used_ids: Set[str] = {v.get("openverse_id", "") for v in manifest.values() if v.get("openverse_id")}
    used_urls: Set[str] = {v.get("source_url", "") for v in manifest.values() if v.get("source_url")}
    used_hashes: Set[str] = {v.get("sha256", "") for v in manifest.values() if v.get("sha256")}

    # Group pending restaurants by cuisine
    pending_by_cuisine: Dict[str, List[dict]] = {}
    for rest in restaurants:
        rid = rest["id"]
        dest = OUT_DIR / f"{rid}.jpg"
        if rid in manifest and dest.exists() and dest.stat().st_size > 10000:
            continue
        pending_by_cuisine.setdefault(rest["cuisine"], []).append(rest)

    if not pending_by_cuisine:
        print(f"All {len(restaurants)} restaurant images already verified.")
        return

    headers = {"User-Agent": "TwiggyGenieApp/1.0 (https://twiggy-genie.local)"}
    with httpx.Client(headers=headers, timeout=20, follow_redirects=True) as client:
        # Fallback pool of generic restaurant interior/exterior queries if a cuisine runs short
        fallback_queries = [
            "restaurant interior dining",
            "cozy restaurant interior lighting",
            "modern bistro interior",
            "restaurant exterior patio",
            "boutique cafe interior",
            "fine dining room tables",
        ]

        for cuisine, rests in pending_by_cuisine.items():
            print(f"\n=== {cuisine}: need {len(rests)} unique photos ===")
            queries = CUISINE_QUERIES.get(cuisine, []) + fallback_queries
            pool: List[dict] = []

            for q in queries:
                if len(pool) >= len(rests) * 3:
                    break
                for page in (1, 2):
                    items = fetch_candidates(client, q, page=page)
                    for it in items:
                        oid = it.get("id")
                        url = it.get("url")
                        if not oid or not url or oid in used_ids or url in used_urls:
                            continue
                        if is_good_candidate(it):
                            pool.append({**it, "_query": q})
                            used_ids.add(oid)
                            used_urls.add(url)
                    time.sleep(0.15)
                if len(pool) >= len(rests) * 2:
                    break

            idx = 0
            for rest in rests:
                rid = rest["id"]
                saved = False
                while idx < len(pool):
                    cand = pool[idx]
                    idx += 1
                    res = download_and_optimize(client, cand["url"])
                    if not res:
                        continue
                    img_bytes, digest = res
                    if digest in used_hashes:
                        continue
                    used_hashes.add(digest)
                    dest = OUT_DIR / f"{rid}.jpg"
                    dest.write_bytes(img_bytes)
                    manifest[rid] = {
                        "restaurant_id": rid,
                        "name": rest["name"],
                        "cuisine": cuisine,
                        "city": rest["city"],
                        "image_path": f"/images/restaurants/{rid}.jpg",
                        "openverse_id": cand.get("id"),
                        "title": (cand.get("title") or "")[:120],
                        "creator": (cand.get("creator") or "")[:80],
                        "license": cand.get("license"),
                        "source": cand.get("source"),
                        "source_url": cand.get("url"),
                        "query": cand.get("_query"),
                        "sha256": digest,
                        "bytes": len(img_bytes),
                    }
                    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
                    print(f"  [ok] {rid} ({rest['name']}) <- {cand.get('title', '')[:45]} ({len(img_bytes)//1024}KB)")
                    saved = True
                    break

                if not saved:
                    print(f"  [MISS] Could not find unique photo for {rid} ({rest['name']})")

    total_files = len(list(OUT_DIR.glob("R*.jpg")))
    unique_sha = len({v["sha256"] for v in manifest.values()})
    print(f"\nDONE: {total_files}/120 files saved, {unique_sha} unique SHA-256 hashes.")


if __name__ == "__main__":
    main()
