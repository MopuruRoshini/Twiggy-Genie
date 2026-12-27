"""
Fetch authentic, dish-accurate, unique food photographs from Wikimedia Commons
for ALL 46 base dishes in dataset/twiggy_genie_v1/dishes.json.

Strict guarantees:
  - Does NOT touch frontend/public/images/restaurants/ or any restaurant record.
  - Enforces strict `must_all` synonym-group matching + `forbid` cross-dish rules
    so e.g. Mysore Masala Dosa requires BOTH mysore & dosa, Egg Fried Rice
    requires BOTH egg & fried rice, Butter Chicken requires butter chicken / makhani.
  - Prioritizes exact-phrase dish matches over broader category matches.
  - Optimizes each unique photo to crisp 640x420 progressive JPEG locally under
    frontend/public/images/dishes/<slug>/<slug>_XX.jpg (zero hotlink failures).
  - Deduplicates globally by Wikimedia title AND SHA-256 hash.
  - Generates backend/scripts/dish_image_map.json assigning every dish ID
    (D0001..D3000) to a photo from its own base dish pool, spreading variants
    round-robin so repeated dishes across restaurants and inside the same
    restaurant menu get distinct images.
"""
import collections
import concurrent.futures
import hashlib
import io
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Set, Tuple

import httpx
from PIL import Image, ImageOps, ImageStat

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DISHES_JSON = PROJECT_ROOT / "dataset" / "twiggy_genie_v1" / "dishes.json"
OUT_ROOT = PROJECT_ROOT / "frontend" / "public" / "images" / "dishes"
MAP_JSON = Path(__file__).resolve().parent / "dish_image_map.json"
ATTR_JSON = OUT_ROOT / "attribution.json"

API_URL = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "TwiggyGenieApp/1.0 (https://twiggy-genie.local; engineering@twiggy-genie.local)"}
TARGET_W, TARGET_H = 640, 420
PER_DISH_TARGET = 20

# Each spec uses:
#   must_all: list of synonym-groups; EVERY group must match at least one term in the title.
#   prefer:   optional substrings that boost ranking so exact dish hits come first.
#   forbid:   substrings that disqualify misleading cross-dish photos.
DISH_SPECS: Dict[str, dict] = {
    # --- South Indian ---
    "Idli Sambar": {
        "slug": "idli-sambar",
        "cats": ["Category:Idli_sambar", "Category:Idli"],
        "searches": ["idli sambar", "idli chutney"],
        "must_all": [["idli"]],
        "prefer": ["sambar", "idly"],
        "forbid": ["dosa", "vada pav", "cake", "burger", "pizza", "roti", "paratha", "fry", "chili", "chilli", "idli fry", "upma", "manchurian"],
    },
    "Masala Dosa": {
        "slug": "masala-dosa",
        "cats": ["Category:Masala_dosas", "Category:Dosa"],
        "searches": ["masala dosa", "crispy masala dosa"],
        "must_all": [["dosa"]],
        "prefer": ["masala dosa", "masala"],
        "forbid": ["mysore", "idli", "upma", "uttapam", "pongal", "paneer", "chicken", "making", "batter", "pan ", "rava", "neer", "set dosa", "ragi", "chocolate", "cheese", "benne", "podi", "ghee roast", "pesarattu"],
    },
    "Mysore Masala Dosa": {
        "slug": "mysore-masala-dosa",
        "cats": ["Category:Mysore_masala_dosa", "Category:Masala_dosas"],
        "searches": ["mysore masala dosa", "mysore dosa", "mysuru masala dosa"],
        "must_all": [["mysore", "mysuru"], ["dosa"]],
        "prefer": ["mysore masala dosa"],
        "forbid": ["idli", "upma", "pak", "palace", "temple", "batter"],
    },
    "Rava Upma": {
        "slug": "rava-upma",
        "cats": ["Category:Upma"],
        "searches": ["rava upma", "sooji upma", "upma"],
        "must_all": [["upma", "uppuma", "uppittu"]],
        "prefer": ["rava", "sooji", "suji"],
        "forbid": ["dosa", "idli", "pongal", "poha", "vermicelli", "semiya", "bread", "oats", "quinoa"],
    },
    "Medu Vada": {
        "slug": "medu-vada",
        "cats": ["Category:Medu_vada", "Category:Vada"],
        "searches": ["medu vada", "uzhunnu vada", "ulundu vadai"],
        "must_all": [["vada", "vadai"]],
        "prefer": ["medu", "uzhunnu", "ulundu", "sambar"],
        "forbid": ["vada pav", "dahi vada", "sabudana", "dosa", "idli", "pav", "parippu", "dal vada", "masala vada", "batata", "aloo", "rasam vada", "bonda", "maddur"],
    },
    "Lemon Rice": {
        "slug": "lemon-rice",
        "cats": ["Category:Lemon_rice", "Category:Chitranna"],
        "searches": ["lemon rice", "chitranna"],
        "must_all": [["lemon", "chitranna", "elumichai", "nimbu"], ["rice", "chitranna", "sadham", "sadam"]],
        "prefer": ["lemon rice", "chitranna"],
        "forbid": ["curd", "tomato", "biryani", "fried rice", "jeera", "juice", "tea", "chicken", "fish", "prawn"],
    },
    "Chettinad Chicken": {
        "slug": "chettinad-chicken",
        "cats": ["Category:Chicken_Chettinad", "Category:Chicken_curries_of_India"],
        "searches": ["chicken chettinad", "chettinad chicken curry", "south indian chicken curry", "pepper chicken curry"],
        "must_all": [["chicken"], ["chettinad", "curry", "gravy", "masala", "kozhi", "kuzhambu", "varuval", "pepper"]],
        "prefer": ["chettinad", "kozhi", "south indian"],
        "forbid": ["biryani", "butter chicken", "makhani", "tikka", "roll", "tandoori", "grilled", "salad", "noodle", "fried rice", "korma", "burger", "pizza", "wings", "nugget", "soup", "thai", "japanese", "katsu", "teriyaki", "karahi", "kadai", "vindaloo", "65"],
    },
    "Veg Thali (Coastal)": {
        "slug": "veg-thali",
        "cats": ["Category:South_Indian_thali", "Category:Thali", "Category:Sadya"],
        "searches": ["south indian thali", "vegetarian thali", "coastal veg thali", "kerala sadya"],
        "must_all": [["thali", "sadhya", "sadya", "meals", "banana leaf"]],
        "prefer": ["south indian", "veg", "coastal", "kerala", "sadya"],
        "forbid": ["chicken", "mutton", "fish", "crab", "prawn", "egg", "non-veg", "nonveg", "meat", "beef", "pork", "kebab", "biryani"],
    },

    # --- North Indian ---
    "Paneer Butter Masala": {
        "slug": "paneer-butter-masala",
        "cats": ["Category:Paneer_butter_masala", "Category:Paneer_makhani", "Category:Shahi_paneer"],
        "searches": ["paneer butter masala", "paneer makhani", "shahi paneer"],
        "must_all": [["paneer"], ["butter masala", "makhani", "shahi"]],
        "prefer": ["paneer butter masala", "paneer makhani"],
        "forbid": ["chicken", "mutton", "tikka salad", "biryani", "chilli", "chili", "roll", "paratha", "dosa", "kadai", "karahi", "palak", "saag", "matar", "mutter", "bhurji"],
    },
    "Kadai Paneer": {
        "slug": "kadai-paneer",
        "cats": ["Category:Kadai_paneer", "Category:Paneer_dishes"],
        "searches": ["kadai paneer", "karahi paneer", "kadhai paneer", "paneer masala curry"],
        "must_all": [["paneer"]],
        "prefer": ["kadai", "kadhai", "karahi", "masala"],
        "forbid": ["butter masala", "makhani", "shahi", "biryani", "chilli", "chili", "salad", "tikka", "pakora", "paratha", "dosa", "palak", "saag", "bhurji", "roll", "sandwich", "pizza", "burger", "momos", "momo", "cutlet", "samosa", "jalebi", "rasmalai", "sweet", "manchurian"],
    },
    "Dal Makhani": {
        "slug": "dal-makhani",
        "cats": ["Category:Dal_makhani"],
        "searches": ["dal makhani", "daal makhani", "black dal makhani"],
        "must_all": [["dal", "daal", "dahl"], ["makhani", "makhan", "black", "bukhara", "urad"]],
        "prefer": ["makhani"],
        "forbid": ["paneer", "chicken", "tadka", "fry", "khichdi", "sambar", "yellow", "moong", "masoor", "chana", "toor", "palak"],
    },
    "Chole Bhature": {
        "slug": "chole-bhature",
        "cats": ["Category:Chole_bhature"],
        "searches": ["chole bhature", "chana bhatura", "chhole bhature"],
        "must_all": [["chole", "chhole", "chana", "channa"], ["bhatur", "bhature", "bhatoor"]],
        "prefer": ["chole bhature"],
        "forbid": ["pav", "dosa", "idli", "samosa", "puri", "kulcha", "tikki", "chaat", "rice", "chawal"],
    },
    "Aloo Paratha": {
        "slug": "aloo-paratha",
        "cats": ["Category:Aloo_paratha", "Category:Paratha"],
        "searches": ["aloo paratha", "alu paratha", "stuffed aloo paratha"],
        "must_all": [["paratha", "parantha"]],
        "prefer": ["aloo", "alu", "stuffed"],
        "forbid": ["chicken", "egg", "keema", "paneer", "dosa", "naan", "kathi", "malabar", "porotta", "parotta", "methi", "palak", "gobi", "gobhi", "mooli", "pyaz", "onion", "lachha", "lacha"],
    },
    "Butter Chicken": {
        "slug": "butter-chicken",
        "cats": ["Category:Butter_chicken", "Category:Murgh_makhani"],
        "searches": ["butter chicken", "murgh makhani", "chicken makhani"],
        "must_all": [["butter chicken", "murgh makhani", "chicken makhani"]],
        "prefer": ["butter chicken", "murgh makhani"],
        "forbid": ["paneer", "biryani", "salad", "roll", "grilled", "noodle", "chettinad", "kung pao", "pizza", "burger", "wrap", "pasta", "wing", "tofu", "vegan"],
    },
    "Rogan Josh": {
        "slug": "rogan-josh",
        "cats": ["Category:Rogan Josh", "Category:Rogan_josh", "Category:Mutton_curries", "Category:Wazwan"],
        "searches": ["rogan josh", "mutton rogan josh", "indian mutton curry", "lamb rogan josh", "kashmiri mutton curry"],
        "must_all": [["rogan", "mutton", "lamb", "gosht"], ["josh", "curry", "kashmiri", "masala", "tarkari", "wazwan"]],
        "prefer": ["rogan josh", "kashmiri"],
        "forbid": ["biryani", "chicken", "paneer", "fish", "prawn", "crab", "egg", "roll", "kebab", "tikka", "pulao", "chops", "stew", "soup", "noodle", "burger"],
    },
    "Jeera Rice": {
        "slug": "jeera-rice",
        "cats": ["Category:Jeera_rice"],
        "searches": ["jeera rice", "zeera rice", "cumin rice", "jira rice"],
        "must_all": [["jeera", "zeera", "jira", "cumin"], ["rice", "pulao", "chawal"]],
        "prefer": ["jeera rice"],
        "forbid": ["biryani", "fried rice", "lemon", "curd", "chicken", "mutton", "fish", "egg", "paneer", "veg pulao"],
    },

    # --- Biryani ---
    "Hyderabadi Chicken Biryani": {
        "slug": "hyderabadi-chicken-biryani",
        "cats": ["Category:Hyderabadi_biryani", "Category:Chicken_biryani"],
        "searches": ["hyderabadi chicken biryani", "chicken dum biryani", "chicken biryani"],
        "must_all": [["chicken"], ["biryani", "biriyani", "briyani"]],
        "prefer": ["hyderabadi", "dum"],
        "forbid": ["veg", "paneer", "mutton", "lamb", "beef", "egg", "fish", "prawn", "fried rice", "pulao"],
    },
    "Veg Dum Biryani": {
        "slug": "veg-dum-biryani",
        "cats": ["Category:Vegetable_biryani"],
        "searches": ["veg biryani", "vegetable biryani", "veg dum biryani"],
        "must_all": [["veg", "vegetable", "subz", "sabzi"], ["biryani", "biriyani", "briyani"]],
        "prefer": ["dum", "vegetable"],
        "forbid": ["chicken", "mutton", "lamb", "beef", "egg", "fish", "prawn", "shrimp", "paneer", "pulao", "fried rice"],
    },
    "Paneer Biryani": {
        "slug": "paneer-biryani",
        "cats": ["Category:Paneer_biryani", "Category:Vegetable_biryani", "Category:Paneer_dishes"],
        "searches": ["paneer biryani", "paneer biriyani", "paneer dum biryani", "paneer tikka biryani"],
        "must_all": [["paneer", "panner"], ["biryani", "biriyani", "briyani"]],
        "prefer": ["paneer biryani", "paneer biriyani", "dum"],
        "forbid": ["chicken", "mutton", "lamb", "beef", "egg", "fish", "prawn", "fried rice", "combo"],
    },
    "Egg Biryani": {
        "slug": "egg-biryani",
        "cats": ["Category:Egg_biryani"],
        "searches": ["egg biryani", "anda biryani", "egg dum biryani"],
        "must_all": [["egg", "anda", "muttai"], ["biryani", "biriyani", "briyani"]],
        "prefer": ["egg biryani", "anda"],
        "forbid": ["chicken", "mutton", "lamb", "fish", "prawn", "fried rice", "noodle", "curry"],
    },
    "Mutton Biryani": {
        "slug": "mutton-biryani",
        "cats": ["Category:Mutton_biryani", "Category:Hyderabadi_biryani"],
        "searches": ["mutton biryani", "lamb biryani", "goat biryani", "hyderabadi mutton biryani"],
        "must_all": [["mutton", "lamb", "goat", "gosht"], ["biryani", "biriyani", "briyani"]],
        "prefer": ["mutton biryani", "hyderabadi"],
        "forbid": ["veg", "paneer", "egg", "fish", "prawn", "chicken", "fried rice"],
    },

    # --- Chinese ---
    "Veg Manchurian": {
        "slug": "veg-manchurian",
        "cats": ["Category:Manchurian_(dish)", "Category:Gobi_manchurian"],
        "searches": ["veg manchurian", "gobi manchurian", "vegetable manchurian", "manchurian balls"],
        "must_all": [["manchurian"]],
        "prefer": ["veg", "gobi", "vegetable"],
        "forbid": ["chicken", "prawn", "fish", "beef", "pork", "egg", "mutton", "fried rice", "noodle"],
    },
    "Chilli Paneer": {
        "slug": "chilli-paneer",
        "cats": ["Category:Chilli Paneer", "Category:Chilli_paneer", "Category:Paneer_dishes"],
        "searches": ["chilli paneer", "chilly paneer", "paneer chilli", "chili paneer"],
        "must_all": [["chilli", "chili", "chilly", "chillie"], ["paneer"]],
        "prefer": ["chilli paneer", "paneer chilli"],
        "forbid": ["chicken", "fish", "prawn", "butter masala", "makhani", "biryani", "paratha", "roll", "dosa", "fried rice", "noodle", "noodels"],
    },
    "Veg Hakka Noodles": {
        "slug": "veg-hakka-noodles",
        "cats": ["Category:Hakka_noodles", "Category:Chow_mein"],
        "searches": ["veg hakka noodles", "vegetable hakka noodles", "veg chow mein", "vegetable chow mein"],
        "must_all": [["noodle", "chow mein", "chowmein", "hakka"]],
        "prefer": ["hakka", "veg", "vegetable"],
        "forbid": ["chicken", "beef", "pork", "shrimp", "prawn", "egg", "fish", "ramen", "pho", "pasta", "spaghetti", "maggi", "soup", "instant", "udon", "soba", "pad thai", "manchurian"],
    },
    "Schezwan Fried Rice": {
        "slug": "schezwan-fried-rice",
        "cats": ["Category:Fried_rice"],
        "searches": ["schezwan fried rice", "szechuan fried rice", "spicy vegetable fried rice", "veg fried rice"],
        "must_all": [["fried rice"]],
        "prefer": ["schezwan", "szechuan", "sichuan", "spicy", "veg", "vegetable"],
        "forbid": ["chicken", "prawn", "shrimp", "beef", "pork", "ham", "bacon", "sausage", "seafood", "crab", "fish", "egg", "biryani", "noodle", "kimchi", "pineapple", "thai", "indonesian", "nasi"],
    },
    "Kung Pao Chicken": {
        "slug": "kung-pao-chicken",
        "cats": ["Category:Kung_Pao_chicken"],
        "searches": ["kung pao chicken", "gong bao chicken", "kungpao chicken"],
        "must_all": [["kung pao", "kungpao", "gong bao", "gongbao"]],
        "prefer": ["chicken"],
        "forbid": ["tofu", "vegan", "biryani", "curry", "tikka", "butter", "shrimp", "prawn", "beef", "pork", "vegetarian"],
    },
    "Egg Fried Rice": {
        "slug": "egg-fried-rice",
        "cats": ["Category:Egg fried rice", "Category:Yeung Chow fried rice", "Category:Fried_rice"],
        "searches": ["egg fried rice", "fried rice with egg", "fried rice egg"],
        "must_all": [["egg", "eggs"], ["fried rice", "fried_rice"]],
        "prefer": ["egg fried rice"],
        "forbid": ["chicken", "prawn", "shrimp", "beef", "pork", "ham", "bacon", "sausage", "seafood", "crab", "fish", "biryani", "noodle"],
    },

    # --- Street Food ---
    "Pav Bhaji": {
        "slug": "pav-bhaji",
        "cats": ["Category:Pav_bhaji"],
        "searches": ["pav bhaji", "pao bhaji"],
        "must_all": [["pav", "pao"], ["bhaji"]],
        "prefer": ["pav bhaji"],
        "forbid": ["vada pav", "dabeli", "dosa", "misal", "keema", "chicken", "egg"],
    },
    "Bhel Puri": {
        "slug": "bhel-puri",
        "cats": ["Category:Bhelpuri"],
        "searches": ["bhel puri", "bhelpuri", "jhal muri"],
        "must_all": [["bhel", "jhal muri", "jhalmuri"]],
        "prefer": ["bhel puri", "bhelpuri"],
        "forbid": ["pani puri", "sev puri", "dahi puri", "dabeli", "chana", "samosa"],
    },
    "Vada Pav": {
        "slug": "vada-pav",
        "cats": ["Category:Vada_pav"],
        "searches": ["vada pav", "batata vada pav", "wada pav"],
        "must_all": [["vada pav", "wada pav", "vadapav", "wadapav"]],
        "prefer": ["vada pav"],
        "forbid": ["medu", "dabeli", "pav bhaji", "sambar", "idli", "misal"],
    },
    "Dabeli": {
        "slug": "dabeli",
        "cats": ["Category:Dabeli"],
        "searches": ["kutchi dabeli", "dabeli", "kacchi dabeli"],
        "must_all": [["dabeli"]],
        "prefer": ["kutchi", "kacchi"],
        "forbid": ["vada pav", "pav bhaji", "burger"],
    },
    "Pani Puri": {
        "slug": "pani-puri",
        "cats": ["Category:Panipuri"],
        "searches": ["pani puri", "panipuri", "golgappa", "puchka"],
        "must_all": [["pani puri", "panipuri", "golgappa", "gol gappa", "puchka", "phuchka", "gupchup"]],
        "prefer": ["pani puri", "panipuri", "golgappa"],
        "forbid": ["bhel", "dahi puri", "sev puri", "dahi", "chaat platter"],
    },
    "Chicken Kathi Roll": {
        "slug": "chicken-kathi-roll",
        "cats": ["Category:Kathi roll", "Category:Kati roll", "Category:Kati_roll"],
        "searches": ["chicken kathi roll", "chicken kati roll", "chicken frankie", "chicken tikka roll", "kathi roll", "chicken wrap"],
        "must_all": [["kati", "kathi", "frankie", "chicken"], ["roll", "wrap", "frankie"]],
        "prefer": ["chicken kathi", "chicken kati", "chicken frankie", "chicken tikka roll"],
        "forbid": ["sushi", "spring roll", "cinnamon", "egg roll", "paneer", "veg ", "vegetable", "sausage", "lobster", "crab", "pork", "beef", "swiss", "bread roll", "toilet", "paper", "cheese roll"],
    },

    # --- Healthy ---
    "Grilled Chicken Bowl": {
        "slug": "grilled-chicken-bowl",
        "cats": ["Category:Chicken_salads", "Category:Grilled_chicken"],
        "searches": ["grilled chicken bowl", "grilled chicken salad bowl", "grilled chicken salad"],
        "must_all": [["chicken"], ["grilled", "salad", "bowl", "roasted", "herb"]],
        "prefer": ["grilled chicken salad", "bowl", "grilled"],
        "forbid": ["biryani", "curry", "butter chicken", "tikka masala", "fried", "wing", "noodle", "burger", "pizza", "sandwich", "mayo", "mayonnaise", "wrap", "pasta", "skewers", "satay", "kebab", "shawarma"],
    },
    "Millet Khichdi": {
        "slug": "millet-khichdi",
        "cats": ["Category:Khichdi", "Category:Khichri"],
        "searches": ["millet khichdi", "moong dal khichdi", "vegetable khichdi", "khichdi", "khichri"],
        "must_all": [["khichdi", "khichri", "khichuri", "kichadi"]],
        "prefer": ["millet", "moong", "dal", "vegetable", "veg"],
        "forbid": ["biryani", "chicken", "egg", "prawn", "fish", "mutton", "keema", "sabudana"],
    },
    "Sprouts Chaat": {
        "slug": "sprouts-chaat",
        "cats": ["Category:Mung_bean_sprouts", "Category:Bean_sprouts"],
        "searches": ["sprouts chaat", "moong sprouts salad", "sprout salad", "sprouts salad indian"],
        "must_all": [["sprout"]],
        "prefer": ["chaat", "salad", "moong", "mung"],
        "forbid": ["chicken", "egg", "fish", "beef", "pork", "shrimp", "noodle", "brussels", "brussel", "stir fry", "soup", "ramen", "seedling", "plant", "garden", "farm", "field", "growing", "pot "],
    },
    "Paneer Tikka Salad": {
        "slug": "paneer-tikka-salad",
        "cats": ["Category:Paneer_tikka"],
        "searches": ["paneer tikka", "paneer tikka salad"],
        "must_all": [["paneer"], ["tikka"]],
        "prefer": ["salad", "paneer tikka"],
        "forbid": ["chicken", "butter masala", "biryani", "roll", "pizza", "makhani", "kadai", "masala curry", "gravy", "sandwich", "wrap", "burger", "naan"],
    },
    "Quinoa Salad": {
        "slug": "quinoa-salad",
        "cats": ["Category:Quinoa_dishes", "Category:Quinoa salads", "Category:Quinoa_salads", "Category:Quinoa food"],
        "searches": ["quinoa salad", "quinoa bowl", "quinoa vegetable", "quinoa tabbouleh", "quinoa"],
        "must_all": [["quinoa"]],
        "prefer": ["salad", "bowl", "tabbouleh", "veggie"],
        "forbid": ["chicken", "fish", "shrimp", "beef", "pork", "salmon", "tuna", "turkey", "bacon", "egg", "plant", "seed", "field", "farm", "harvest", "flower", "grain only", "crop", "leaf", "leaves", "stem", "root", "chenopodium", "sack", "bag", "granola", "cookie", "bread", "cake", "flour", "bar ", "chocolate"],
    },

    # --- Seafood ---
    "Crab Masala": {
        "slug": "crab-masala",
        "cats": ["Category:Crab_dishes"],
        "searches": ["crab masala", "crab curry", "masala crab", "indian crab curry"],
        "must_all": [["crab"], ["masala", "curry", "fry", "roast", "pepper", "chilli", "chili", "gravy", "dish", "indian", "kerala", "goan", "chettinad", "mangalore"]],
        "prefer": ["masala", "curry", "kerala", "goan"],
        "forbid": ["soup", "cake", "salad", "roll", "sushi", "live", "raw", "fish fry", "prawn", "stick", "rangoon", "pasta", "crabstick", "crab cake", "spider", "hermit", "beach", "shellfish market", "aquarium", "claw raw", "crabbing"],
    },
    "Fish Fry": {
        "slug": "fish-fry",
        "cats": ["Category:Fried_fish", "Category:Fish_fry"],
        "searches": ["indian fish fry", "masala fish fry", "rava fish fry", "king fish fry", "kerala fish fry"],
        "must_all": [["fish"], ["fry", "fried", "tawa", "rava", "karimeen", "surmai", "pomfret", "pollichathu"]],
        "prefer": ["indian", "masala", "kerala", "tawa", "rava", "king", "pomfret", "karimeen"],
        "forbid": ["chips", "crab", "prawn", "shrimp", "curry", "soup", "sushi", "market", "raw", "aquarium", "burger", "sandwich", "taco", "cake", "finger", "ball", "noodle", "rice", "catfish"],
    },
    "Prawn Curry": {
        "slug": "prawn-curry",
        "cats": ["Category:Shrimp or prawn curries of India", "Category:Shrimp or prawn curries of Kerala", "Category:Prawn curries of India", "Category:Prawn malai curry", "Category:Daab Chingri"],
        "searches": ["prawn curry", "prawn masala", "prawns masala", "shrimp curry", "malabar prawn curry", "goan prawn curry", "kerala prawn curry"],
        "must_all": [["prawn", "prawns", "shrimp", "chingri"], ["curry", "masala", "malai", "moilee", "gassi", "gravy", "chingri"]],
        "prefer": ["prawn curry", "goan", "kerala", "malabar", "indian", "masala"],
        "forbid": ["crab", "fish", "biryani", "biriyani", "fried rice", "noodle", "sushi", "pasta", "raw", "market", "thai", "soup", "tempura", "scampi"],
    },

    # --- Desserts ---
    "Gulab Jamun": {
        "slug": "gulab-jamun",
        "cats": ["Category:Gulab_jamun"],
        "searches": ["gulab jamun"],
        "must_all": [["gulab", "jamun"]],
        "prefer": ["gulab jamun"],
        "forbid": ["rasmalai", "rasgulla", "jalebi", "cake", "ice cream", "kala jamun", "jamun fruit", "java plum", "syzygium"],
    },
    "Rasmalai": {
        "slug": "rasmalai",
        "cats": ["Category:Rasmalai"],
        "searches": ["rasmalai", "ras malai"],
        "must_all": [["rasmalai", "ras malai", "rossomalai", "rosomalai"]],
        "prefer": ["rasmalai"],
        "forbid": ["gulab jamun", "cake", "jalebi", "ice cream", "rabri", "basundi"],
    },
    "Fruit Custard": {
        "slug": "fruit-custard",
        "cats": ["Category:Fruit custard in India", "Category:Custards"],
        "searches": ["fruit custard", "indian fruit custard", "custard fruit"],
        "must_all": [["custard"]],
        "prefer": ["fruit custard", "mixed fruit", "india"],
        "forbid": ["cake", "tart", "pie", "bun", "donut", "doughnut", "cream puff", "eclair", "pastry", "bread", "custard apple", "annona", "sitaphal", "cream slice", "flan", "caramel", "crème", "creme brulee", "biscuit", "mille", "trifle", "galette", "slice", "pudding bar", "sweets"],
    },
    "Chocolate Brownie": {
        "slug": "chocolate-brownie",
        "cats": ["Category:Brownies"],
        "searches": ["chocolate brownie", "fudge brownie"],
        "must_all": [["brownie"]],
        "prefer": ["chocolate", "fudge", "walnut"],
        "forbid": ["camera", "girl", "scout", "bird", "dog", "cookie", "muffin", "blondie", "ice cream sundae"],
    },
    "Peanut Chikki": {
        "slug": "peanut-chikki",
        "cats": ["Category:Peanut chikki", "Category:Peanut brittle", "Category:Lonavala chikki", "Category:Chikki"],
        "searches": ["peanut chikki", "groundnut chikki", "peanut brittle", "chikki"],
        "must_all": [["chikki", "brittle", "gajak"]],
        "prefer": ["peanut", "groundnut", "chikki"],
        "forbid": ["laddu", "barfi", "halwa", "chocolate", "sesame", "til", "rajgira", "dry fruit", "almond", "cashew", "bacon", "pistachio"],
    },
}

GENERIC_BAD = (
    "logo", "icon", "menu", "recipe", "book", "poster", "flyer", "map", "chart",
    "diagram", "drawing", "painting", "illustration", "sketch", "stamp", "coin",
    "restaurant", "shop", "store", "market", "stall", "vendor", "street", "sign",
    "factory", "package", "packet", "box", "wrapper", "supermarket", "grocery",
    "b&w", "monochrome", "black and white", "historic", "190", "191", "192", "193",
    "194", "195", "196", "197", "198", "collage", "ingredient", "raw ", "uncooked",
    "selfie", "portrait", "crowd", "wedding", "cartoon", "emoji", "clipart", "wikipedia",
)


def base_dish_name(n: str) -> str:
    return re.sub(
        r"\s*\((?:Regular|Large|Small|Combo|Special|Family|Mini|Half|Full|Bowl|Plate|Share|Classic|Deluxe)\)\s*$",
        "",
        n,
        flags=re.I,
    ).strip()


def matches_spec(title: str, spec: dict) -> bool:
    tl = title.lower()
    if not tl.startswith("file:") or not any(tl.endswith(e) for e in (".jpg", ".jpeg", ".png", ".webp")):
        return False
    if any(b in tl for b in GENERIC_BAD):
        return False
    if any(f in tl for f in spec["forbid"]):
        return False
    for group in spec["must_all"]:
        if not any(term in tl for term in group):
            return False
    return True


def pref_score(title: str, spec: dict) -> int:
    tl = title.lower()
    return sum(1 for p in spec.get("prefer", []) if p in tl)


def _api_get(client: httpx.Client, params: dict) -> dict:
    for attempt in range(3):
        try:
            r = client.get(API_URL, params=params, timeout=22)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                time.sleep(2.0 * (attempt + 1))
                continue
        except Exception:
            time.sleep(1.0 * (attempt + 1))
    return {}


def fetch_candidates_for_spec(client: httpx.Client, spec: dict) -> List[dict]:
    titles: List[str] = []
    seen: Set[str] = set()

    for cat in spec["cats"]:
        data = _api_get(client, {"action": "query", "list": "categorymembers", "cmtitle": cat, "cmtype": "file", "cmlimit": 80, "format": "json"})
        for m in data.get("query", {}).get("categorymembers", []):
            t = m.get("title", "")
            if t not in seen and matches_spec(t, spec):
                seen.add(t)
                titles.append(t)
        time.sleep(0.15)

    for q in spec["searches"]:
        if len(titles) >= PER_DISH_TARGET * 3:
            break
        data = _api_get(client, {"action": "query", "generator": "search", "gsrsearch": q, "gsrnamespace": 6, "gsrlimit": 50, "format": "json"})
        for p in data.get("query", {}).get("pages", {}).values():
            t = p.get("title", "")
            if t not in seen and matches_spec(t, spec):
                seen.add(t)
                titles.append(t)
        time.sleep(0.15)

    results: List[dict] = []
    for i in range(0, len(titles), 40):
        batch = titles[i : i + 40]
        data = _api_get(
            client,
            {
                "action": "query",
                "titles": "|".join(batch),
                "prop": "imageinfo",
                "iiprop": "url|size|mime",
                "iiurlwidth": 720,
                "format": "json",
            },
        )
        for p in data.get("query", {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            mime = (ii.get("mime") or "").lower()
            if mime not in ("image/jpeg", "image/png", "image/webp"):
                continue
            w, h = int(ii.get("width") or 0), int(ii.get("height") or 0)
            if w < 450 or h < 300:
                continue
            ratio = w / h
            if ratio < 0.78 or ratio > 2.25:
                continue
            thumb = ii.get("thumburl") or ii.get("url")
            if not thumb:
                continue
            results.append({
                "title": p["title"],
                "url": thumb,
                "page_url": ii.get("descriptionurl"),
                "w": w,
                "h": h,
                "pscore": pref_score(p["title"], spec),
            })
        time.sleep(0.15)

    # Prefer exact-dish-name hits first, then landscape/square framing, then resolution
    results.sort(key=lambda x: (-x["pscore"], abs((x["w"] / x["h"]) - 1.48), -min(x["w"], 1600)))
    return results


def optimize_photo(raw: bytes) -> Tuple[bytes, str] | None:
    try:
        if len(raw) < 12000:
            return None
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
        if im.mode == "L":
            return None
        if im.mode != "RGB":
            im = im.convert("RGB")
        w, h = im.size
        if w < 400 or h < 280:
            return None
        small = im.resize((64, 42))
        stat = ImageStat.Stat(small)
        luma = sum(stat.mean) / 3.0
        if luma < 45 or luma > 235:
            return None
        sat = ImageStat.Stat(small.convert("HSV")).mean[1]
        if sat < 18:
            return None
        cropped = ImageOps.fit(im, (TARGET_W, TARGET_H), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        buf = io.BytesIO()
        cropped.save(buf, format="JPEG", quality=80, optimize=True, progressive=True)
        out_bytes = buf.getvalue()
        return out_bytes, hashlib.sha256(out_bytes).hexdigest()
    except Exception:
        return None


def download_and_optimize(url: str) -> Tuple[bytes, str] | None:
    try:
        with httpx.Client(headers=HEADERS, timeout=18, follow_redirects=True) as c:
            r = c.get(url)
            if r.status_code != 200:
                return None
            return optimize_photo(r.content)
    except Exception:
        return None


def main():
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    dishes = json.loads(DISHES_JSON.read_text(encoding="utf-8"))

    all_bases = sorted({base_dish_name(d["name"]) for d in dishes})
    missing_specs = [b for b in all_bases if b not in DISH_SPECS]
    if missing_specs:
        raise RuntimeError(f"Missing specs for dishes: {missing_specs}")

    attr = json.loads(ATTR_JSON.read_text(encoding="utf-8")) if ATTR_JSON.exists() else {}

    # Re-validate cached entries against current strict specs; delete any that fail
    pruned = 0
    for base_name in all_bases:
        spec = DISH_SPECS[base_name]
        slug = spec["slug"]
        kept = []
        for v in attr.get(slug, []):
            fp = PROJECT_ROOT / "frontend" / "public" / v["path"].lstrip("/")
            if fp.exists() and matches_spec(v["title"], spec):
                kept.append(v)
            else:
                if fp.exists():
                    fp.unlink()
                    pruned += 1
        attr[slug] = kept
    if pruned:
        print(f"[clean] Pruned {pruned} previously cached files that failed strict matching.", flush=True)
        ATTR_JSON.write_text(json.dumps(attr, indent=2), encoding="utf-8")

    global_hashes: Set[str] = {v["sha256"] for pool in attr.values() for v in pool}
    global_titles: Set[str] = {v["title"] for pool in attr.values() for v in pool}
    slug_pools: Dict[str, List[str]] = {}

    with httpx.Client(headers=HEADERS, timeout=20, follow_redirects=True) as client:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool_exec:
            for base_name in all_bases:
                spec = DISH_SPECS[base_name]
                slug = spec["slug"]
                dish_dir = OUT_ROOT / slug
                dish_dir.mkdir(parents=True, exist_ok=True)

                existing_valid = attr.get(slug, [])
                # Determine next safe filename index
                used_nums = []
                for v in existing_valid:
                    m = re.search(r"_(\d+)\.jpg$", v["path"])
                    if m:
                        used_nums.append(int(m.group(1)))
                next_idx = max(used_nums, default=0) + 1

                need = PER_DISH_TARGET - len(existing_valid)
                if need <= 0:
                    slug_pools[base_name] = [v["path"] for v in existing_valid]
                    print(f"[skip] {base_name:28s}: already {len(existing_valid):2d} photos", flush=True)
                    continue

                cands = [c for c in fetch_candidates_for_spec(client, spec) if c["title"] not in global_titles]
                added = 0
                # Download in small waves of 6 to stay polite & fast
                for i in range(0, len(cands), 6):
                    if added >= need:
                        break
                    wave = cands[i : i + 6]
                    futs = [(c, pool_exec.submit(download_and_optimize, c["url"])) for c in wave]
                    for c, fut in futs:
                        if added >= need:
                            break
                        res = fut.result()
                        if not res:
                            continue
                        img_bytes, digest = res
                        if digest in global_hashes or c["title"] in global_titles:
                            continue
                        fname = f"{slug}_{next_idx:02d}.jpg"
                        (dish_dir / fname).write_bytes(img_bytes)
                        rel_path = f"/images/dishes/{slug}/{fname}"
                        global_hashes.add(digest)
                        global_titles.add(c["title"])
                        existing_valid.append({
                            "path": rel_path,
                            "title": c["title"],
                            "source_url": c["page_url"],
                            "sha256": digest,
                            "bytes": len(img_bytes),
                        })
                        next_idx += 1
                        added += 1

                attr[slug] = existing_valid
                ATTR_JSON.write_text(json.dumps(attr, indent=2), encoding="utf-8")
                slug_pools[base_name] = [v["path"] for v in existing_valid]
                print(f"[done] {base_name:28s}: {len(existing_valid):2d} unique photos (candidates={len(cands)})", flush=True)

    # Assign every single dish ID (D0001..D3000) deterministically to its exact base dish pool,
    # avoiding duplicates inside every restaurant menu.
    dish_map: Dict[str, str] = {}
    rest_used: Dict[str, Set[str]] = collections.defaultdict(set)
    base_cursor: Dict[str, int] = collections.defaultdict(int)

    for d in sorted(dishes, key=lambda x: x["id"]):
        did = str(d["id"])
        rid = str(d["restaurant_id"])
        base = base_dish_name(d["name"])
        pool = slug_pools.get(base, [])
        if not pool:
            print(f"[WARN] EMPTY POOL for {base} ({did})")
            continue

        start = base_cursor[base]
        chosen = None
        for offset in range(len(pool)):
            cand = pool[(start + offset) % len(pool)]
            if cand not in rest_used[rid]:
                chosen = cand
                base_cursor[base] = (start + offset + 1) % len(pool)
                break
        if chosen is None:
            chosen = pool[start % len(pool)]
            base_cursor[base] = (start + 1) % len(pool)

        rest_used[rid].add(chosen)
        dish_map[did] = chosen

    MAP_JSON.write_text(json.dumps(dish_map, indent=2), encoding="utf-8")

    total_unique_files = len(global_hashes)
    zero_pools = [b for b, p in slug_pools.items() if not p]
    small_pools = [(b, len(p)) for b, p in slug_pools.items() if 0 < len(p) < 5]
    dups_inside_rest = 0
    by_rest = collections.defaultdict(list)
    for d in dishes:
        by_rest[d["restaurant_id"]].append(dish_map.get(d["id"]))
    for rid, urls in by_rest.items():
        if len(urls) != len(set(urls)):
            dups_inside_rest += len(urls) - len(set(urls))

    print(f"\nSUMMARY:")
    print(f"  Base dishes: {len(all_bases)}")
    print(f"  Unique dish photo files downloaded: {total_unique_files}")
    print(f"  Mapped dish IDs: {len(dish_map)} / {len(dishes)}")
    print(f"  Zero-photo dishes: {zero_pools}")
    print(f"  Small pools (<5): {small_pools}")
    print(f"  Intra-restaurant duplicate images: {dups_inside_rest}")


if __name__ == "__main__":
    main()
