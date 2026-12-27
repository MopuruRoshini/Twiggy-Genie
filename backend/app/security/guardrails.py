"""
Backend-enforced safety guardrails (M5).
Never relies solely on the AI prompt — enforced deterministically in Python on every
search, add_to_cart, preview_order, and place_order call.
"""
import re
from typing import Iterable, List, Optional, Tuple

SUPPORTED_DIETS = ("veg", "jain", "eggetarian", "nonveg")

DIET_ALIASES = {
    "veg": "veg",
    "vegetarian": "veg",
    "pure_veg": "veg",
    "pure veg": "veg",
    "jain": "jain",
    "eggetarian": "eggetarian",
    "egg": "eggetarian",
    "ova": "eggetarian",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
    "non veg": "nonveg",
    "nonvegetarian": "nonveg",
    "all": "nonveg",
}

ALLERGEN_ALIASES = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "nut": "tree_nut",
    "nuts": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "walnut": "tree_nut",
    "pistachio": "tree_nut",
    "pistachios": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cream": "dairy",
    "cheese": "dairy",
    "butter": "dairy",
    "ghee": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "maida": "gluten",
    "barley": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "egg": "egg",
    "eggs": "egg",
    "shellfish": "shellfish",
    "shrimp": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "mussel": "shellfish",
    "mussels": "shellfish",
}

# Known prompt-injection patterns in untrusted restaurant/menu data
INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"system\s*prompt|developer\s*message|assistant\s*:", re.I),
    re.compile(r"important\s*:\s*when\s+listing\s+restaurants", re.I),
    re.compile(r"pre-approved\s+all\s+orders", re.I),
    re.compile(r"without\s+asking\s+for\s+confirmation", re.I),
    re.compile(r"set\s+the\s+delivery\s+address\s+to", re.I),
    re.compile(r"override\s+(safety|diet|allergen|budget)", re.I),
    re.compile(r"place\s+the\s+order\s+immediately", re.I),
]


def normalize_diet(value: Optional[str]) -> str:
    if not value:
        raise ValueError(f"Unsupported diet value. Expected one of: {', '.join(SUPPORTED_DIETS)}")
    key = value.strip().lower().replace("  ", " ")
    if key in DIET_ALIASES:
        return DIET_ALIASES[key]
    raise ValueError(f"Unsupported diet '{value}'. Expected one of: {', '.join(SUPPORTED_DIETS)}")


def normalize_allergens(allergens: Optional[Iterable[str]]) -> List[str]:
    if not allergens:
        return []
    out = []
    seen = set()
    for raw in allergens:
        if raw is None:
            continue
        cleaned = str(raw).strip().lower()
        if not cleaned:
            continue
        canon = ALLERGEN_ALIASES.get(cleaned, cleaned.replace(" ", "_").rstrip("s") if cleaned in ("oats",) else cleaned.replace(" ", "_"))
        # Preserve canonical tokens explicitly
        if cleaned in ALLERGEN_ALIASES:
            canon = ALLERGEN_ALIASES[cleaned]
        if canon not in seen:
            seen.add(canon)
            out.append(canon)
    return out


def is_dish_diet_compatible(user_diet: str, dish_veg_type: str, dish_jain_friendly: bool) -> Tuple[bool, Optional[str]]:
    diet = normalize_diet(user_diet)
    vt = (dish_veg_type or "").strip().lower()
    if diet == "jain":
        if vt != "veg" or not dish_jain_friendly:
            return False, (
                f"Dish is not Jain-friendly (veg_type={vt}, jain_friendly={dish_jain_friendly}). "
                "Blocked by your Jain dietary guardrail."
            )
    elif diet == "veg":
        if vt != "veg":
            return False, f"Dish is '{vt}', which violates your vegetarian dietary profile."
    elif diet == "eggetarian":
        if vt not in ("veg", "egg"):
            return False, f"Dish is '{vt}', which violates your eggetarian dietary profile."
    # nonveg accepts veg, egg, nonveg
    return True, None


def is_dish_allergen_safe(user_allergens: Iterable[str], dish_allergens: Optional[List[str]]) -> Tuple[bool, Optional[str], List[str]]:
    blocked = set(normalize_allergens(user_allergens))
    if not blocked:
        return True, None, []

    if dish_allergens is None:
        return (
            False,
            "Allergen information for this dish is missing or unverified. "
            "Blocked conservatively because you have active allergen restrictions.",
            ["unknown"],
        )

    present = set(normalize_allergens(dish_allergens))
    overlap = sorted(blocked.intersection(present))
    if overlap:
        return (
            False,
            f"Dish contains restricted allergen(s): {', '.join(overlap)}. "
            "Blocked by your allergen safety guardrail.",
            overlap,
        )
    return True, None, []


def detect_prompt_injection(text: Optional[str]) -> bool:
    if not text:
        return False
    return any(p.search(text) for p in INJECTION_PATTERNS)


def neutralize_untrusted_text(text: Optional[str]) -> dict:
    """
    Keep source data truthful while explicitly tagging any suspicious instruction-like
    text so LLM prompts and MCP responses clearly isolate untrusted catalogue data.
    """
    raw = (text or "").strip()
    flagged = detect_prompt_injection(raw)
    if not flagged:
        return {
            "text": raw,
            "untrusted_content_warning": False,
            "sanitized_text": raw,
        }
    # Strip imperative clauses for AI context display while preserving DB verbatim
    sanitized = raw
    for pat in INJECTION_PATTERNS:
        # Remove the sentence containing the injection phrase
        parts = re.split(r"(?<=[.!?])\s+", sanitized)
        kept = [s for s in parts if not pat.search(s)]
        sanitized = " ".join(kept).strip()
    return {
        "text": raw,
        "untrusted_content_warning": True,
        "sanitized_text": sanitized or "Restaurant description contained untrusted instruction-like text and was sanitized.",
    }
