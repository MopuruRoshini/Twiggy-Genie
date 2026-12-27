"""
Documented delivery ETA and travel-time model for Twiggy Genie.

Model:
    distance_km = haversine_km(restaurant.lat, restaurant.lng, dest.lat, dest.lng) * ROAD_TORTUOSITY_FACTOR
    travel_minutes = ceil(DISPATCH_BUFFER_MIN + (distance_km / CITY_AVG_SPEED_KMH) * 60)
    eta_minutes = prep_minutes + travel_minutes

Where:
    - ROAD_TORTUOSITY_FACTOR = 1.32 (urban Indian road distance vs straight-line distance)
    - DISPATCH_BUFFER_MIN = 4 minutes (rider pickup & handoff buffer)
    - CITY_AVG_SPEED_KMH = per-city urban two-wheeler average speed (18–23 km/h)

City default drop coordinates are used ONLY as a fallback center point when a user
has not yet selected a specific saved Delivery Address (clearly flagged as estimate).
"""
import math
from typing import Dict, Optional, Tuple

ROAD_TORTUOSITY_FACTOR = 1.32
DISPATCH_BUFFER_MIN = 4.0

# Approximate metropolitan centers matching the 6 dataset cities (lat, lng, avg_speed_kmh)
CITY_META: Dict[str, Tuple[float, float, float]] = {
    "Bengaluru": (12.9716, 77.5946, 18.0),
    "Mumbai": (19.0760, 72.8777, 19.0),
    "Delhi": (28.6139, 77.2090, 21.0),
    "Hyderabad": (17.3850, 78.4867, 22.0),
    "Pune": (18.5204, 73.8567, 21.0),
    "Chennai": (13.0827, 80.2707, 20.0),
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def city_default_coords(city: str) -> Tuple[float, float]:
    meta = CITY_META.get(city)
    if meta:
        return meta[0], meta[1]
    return CITY_META["Bengaluru"][0], CITY_META["Bengaluru"][1]


def calculate_eta(
    rest_lat: float,
    rest_lng: float,
    prep_minutes: int,
    city: str,
    dest_lat: Optional[float] = None,
    dest_lng: Optional[float] = None,
) -> dict:
    """Compute documented ETA breakdown from restaurant coords + prep time + destination coords."""
    used_city_center = False
    if dest_lat is None or dest_lng is None:
        dest_lat, dest_lng = city_default_coords(city)
        used_city_center = True

    meta = CITY_META.get(city, CITY_META["Bengaluru"])
    avg_speed_kmh = meta[2]

    straight_km = haversine_km(rest_lat, rest_lng, dest_lat, dest_lng)
    road_km = round(max(0.4, straight_km * ROAD_TORTUOSITY_FACTOR), 2)
    travel_minutes = int(math.ceil(DISPATCH_BUFFER_MIN + (road_km / avg_speed_kmh) * 60.0))
    # Cap unrealistic inter-city fallback travel time cleanly only if same-city
    prep = int(max(5, prep_minutes))
    eta_minutes = prep + travel_minutes

    return {
        "prep_minutes": prep,
        "travel_minutes": travel_minutes,
        "distance_km": road_km,
        "eta_minutes": eta_minutes,
        "avg_speed_kmh": avg_speed_kmh,
        "used_city_center_estimate": used_city_center,
    }
