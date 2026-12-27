"""Generate 120 distinct, architectural hospitality photography briefs matching each restaurant's cuisine, city, and price band."""
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESTAURANTS_JSON = PROJECT_ROOT / "dataset" / "twiggy_genie_v1" / "restaurants.json"
OUT_JSON = Path(__file__).resolve().parent / "restaurant_photo_briefs.json"

ARCH_SHOTS = [
    "sunlit street-level restaurant storefront facade with large arched glass windows, clean stone signage wall without text, and potted olive trees",
    "welcoming contemporary restaurant entrance with carved teakwood doorway, brass sconces, and quiet stone steps",
    "airy minimalist main dining room interior with natural linen curtains, pale oak tables, and woven cane chairs",
    "serene indoor courtyard dining space with skylight, indoor courtyard tree, limewash plaster walls, and terrazzo floor",
    "refined corner cafe and bistro interior with banquette seating, travertine tabletops, and soft morning window light",
    "architectural double-height restaurant hall with exposed timber ceiling beams, pendant ceramic lamps, and generous spacing between tables",
    "calm veranda-style restaurant dining area with louvered wooden shutters, natural rattan seating, and soft dappled daylight",
    "intimate upscale dining room with fluted glass partitions, curved dark-walnut booths, and subtle warm architectural lighting",
    "bright contemporary counter-service cafe interior with curved terrazzo service bar, floating wooden shelves, and clean plaster walls",
    "sophisticated terrace dining pavilion with pergola shade, stone planters, lush ferns, and refined outdoor armchairs",
    "modern heritage-inspired restaurant facade featuring warm terracotta brickwork, dark steel-framed windows, and lush entrance greenery",
    "quiet gallery-like dining interior with arched wall niches, matte ceramic vessels, minimalist oak furniture, and diffused daylight",
]

CUISINE_STYLE = {
    "South Indian": [
        "subtle South Indian heritage aesthetic with Athangudi-inspired muted tiles, dark teakwood accents, brass uruli centerpiece, and indoor palm fronds",
        "modern coastal Karnataka architectural style with laterite-toned plaster, woven cane backs, granite tabletops, and lush courtyard greenery",
        "contemporary Chennai minimalist dining aesthetic with cream limewash arches, carved wooden columns, copper water vessels, and soft sunlight",
    ],
    "North Indian": [
        "contemporary Delhi hospitality design with sandstone arches, brushed brass detailing, cream terrazzo floors, and tailored upholstered booths",
        "refined modern Indian dining aesthetic with muted sage walls, scalloped wood paneling, alabaster sconces, and linen-draped tables",
        "timeless architectural Indian restaurant design with fluted limestone columns, warm walnut tables, terracotta planters, and balanced warm light",
    ],
    "Biryani": [
        "royal Deccan-inspired modern restaurant architecture with tall pointed arches, dark timber lattice screens, matte brass lanterns, and stone flooring",
        "warm understated Hyderabadi dining room with textured sand-colored walls, deep forest-green banquettes, oak tables, and subtle warm pendants",
        "elegant heritage-modern Indian dining pavilion with patterned stone inlay floor, arched courtyard view, soft linen drapes, and natural light",
    ],
    "Chinese": [
        "serene contemporary East Asian restaurant interior with vertical cedar slats, soft rice-paper pendant lanterns, dark slate floor, and minimalist oak seating",
        "modern Shanghai-inspired bistro interior with jade-green ceramic tile accent wall, curved timber booths, pale stone tables, and diffused daylight",
        "minimalist Asian dining architecture with bamboo screen divider, bonsai centerpiece, charcoal plaster walls, and subtle warm architectural lighting",
    ],
    "Street Food": [
        "refined urban Indian cafe and casual dining storefront with steel-framed folding windows, pastel plaster wall, neat bar stools, and indoor plants",
        "chic contemporary Indian bistro interior with warm terrazzo counter, mustard and cream accents, hanging greenery, and bright natural daylight",
        "modern boutique casual dining hall with clean tiled open counter, timber communal table, matte black pendant lights, and calm daylight ambience",
    ],
    "Healthy": [
        "bright botanical organic cafe interior with abundant indoor greenery, pale ash wood tables, cream limewash walls, and floor-to-ceiling daylight windows",
        "Scandinavian-meets-Indian wellness bistro with minimalist travertine bar, linen pendant lights, sage ceramic planters, and sunlit concrete floor",
        "airy sunlit conservatory cafe with glass roof, whitewashed brick, woven rattan chairs, fiddle-leaf fig trees, and serene natural light",
    ],
    "Seafood": [
        "breezy coastal Mediterranean-meets-Malabar restaurant interior with soft white plaster walls, pale driftwood timber, muted teal tiles, and ocean-breeze sheer curtains",
        "refined waterfront coastal dining pavilion with whitewashed arches, rope-woven armchairs, limestone flooring, and crisp natural daylight",
        "modern coastal oyster and seafood house with honed marble counter, soft sea-glass tile backsplash, warm oak beams, and calm sunlit interior",
    ],
    "Desserts": [
        "refined European-inspired artisan patisserie and dessert cafe with curved pale-marble counter, soft cream boiserie walls, brass shelving, and morning sunlight",
        "minimalist boutique bakery cafe interior with arched display alcove, blush-sand plaster, oak cafe tables, ceramic vases, and airy daylight",
        "elegant modern dessert lounge with fluted cream walls, sculptural travertine tables, velvet sage armchairs, and soft diffused window light",
    ],
}

PRICE_MOOD = {
    1: "approachable, clean, airy casual-dining atmosphere",
    2: "stylish contemporary boutique hospitality atmosphere",
    3: "upscale refined dining room atmosphere with elevated materials",
    4: "architectural luxury fine-dining atmosphere with museum-grade craftsmanship",
}

LIGHTING_VARIANTS = [
    "soft natural morning daylight streaming through tall windows",
    "diffused bright overcast afternoon daylight with calm neutral tones",
    "golden-hour gentle natural light balanced with subtle understated interior sconces",
    "refined neutral architectural lighting with soft warm highlights and realistic shadows",
]

restaurants = json.loads(RESTAURANTS_JSON.read_text(encoding="utf-8"))
briefs = []
cuisine_counts = {}

for i, rest in enumerate(restaurants):
    c = rest["cuisine"]
    c_idx = cuisine_counts.get(c, 0)
    cuisine_counts[c] = c_idx + 1

    shot = ARCH_SHOTS[(i + c_idx * 5) % len(ARCH_SHOTS)]
    style_list = CUISINE_STYLE[c]
    style = style_list[(c_idx + i) % len(style_list)]
    mood = PRICE_MOOD.get(rest["price_band"], PRICE_MOOD[2])
    lighting = LIGHTING_VARIANTS[(i + c_idx) % len(LIGHTING_VARIANTS)]

    prompt = (
        f"Editorial architectural hospitality photograph (16:9 wide landscape) of {shot}, "
        f"for an upscale {c} establishment in {rest['city']}, India ({mood}). "
        f"Design direction: {style}. Lighting: {lighting}. "
        f"Color harmony: crisp natural neutrals, warm cream plaster, natural wood, subtle deep forest-green accents. "
        f"Shot on medium-format architectural camera, sharp focus, realistic textures, balanced exposure, no oversaturation, no heavy orange cast. "
        f"Strictly NO people, NO crowds, NO food close-ups, NO vegetable stalls, NO street vendors, NO vehicles, NO text, NO logos, NO signage, NO watermarks."
    )
    briefs.append({
        "id": rest["id"],
        "name": rest["name"],
        "city": rest["city"],
        "cuisine": c,
        "price_band": rest["price_band"],
        "prompt": prompt,
    })

OUT_JSON.write_text(json.dumps(briefs, indent=2), encoding="utf-8")
print(f"Generated {len(briefs)} unique briefs -> {OUT_JSON}")
