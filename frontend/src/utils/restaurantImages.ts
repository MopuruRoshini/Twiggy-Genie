import { Restaurant } from '../types';

/**
 * Genuine editorial image assets matched strictly to their real cuisine.
 * Never assigns an unrelated food photograph to a restaurant.
 */
const VERIFIED_CUISINE_IMAGES: Record<string, string> = {
  Biryani: '/images/biryani-hero.jpg',
  'South Indian': '/images/south-indian.jpg',
  'North Indian': '/images/north-indian.jpg',
  Chinese: '/images/chinese.jpg',
  'Street Food': '/images/street-food.jpg',
  Healthy: '/images/healthy.jpg',
  Seafood: '/images/seafood.jpg',
  Desserts: '/images/desserts.jpg',
};

/**
 * Resolves a restaurant's own unique architectural/interior photograph by official ID (R001..R120).
 * Always prefers /images/restaurants/<ID>.jpg over backend cuisine food fallbacks so every
 * restaurant card shows its distinct place photo on deployed static hosts (e.g. Vercel).
 */
export function resolveRestaurantImage(restaurantId?: string | null, apiImageUrl?: string | null): string | null {
  if (restaurantId && /^R\d{3}$/.test(restaurantId)) {
    return `/images/restaurants/${restaurantId}.jpg`;
  }
  return apiImageUrl || null;
}

/**
 * Assigns each restaurant in a list a visually distinct, cuisine-accurate image.
 * If another restaurant in the same list already uses that cuisine's image asset,
 * returns `null` so the card renders a tasteful neutral placeholder instead of
 * repeating the same photograph.
 */
export function assignUniqueRestaurantImages(restaurants: Restaurant[]): Record<string, string | null> {
  const used = new Set<string>();
  const map: Record<string, string | null> = {};

  for (const r of restaurants) {
    const candidate = VERIFIED_CUISINE_IMAGES[r.cuisine] || null;
    if (candidate && !used.has(candidate)) {
      used.add(candidate);
      map[r.id] = candidate;
    } else {
      map[r.id] = null;
    }
  }
  return map;
}

/**
 * Selects up to `limit` restaurants while prioritizing distinct cuisines first
 * (preserving relative sort order from the backend) so featured strips avoid
 * duplicate photography without fabricating or altering restaurant records.
 */
export function selectDiverseRestaurants(restaurants: Restaurant[], limit: number): Restaurant[] {
  const seenCuisines = new Set<string>();
  const primary: Restaurant[] = [];
  const overflow: Restaurant[] = [];

  for (const r of restaurants) {
    if (!seenCuisines.has(r.cuisine)) {
      seenCuisines.add(r.cuisine);
      primary.push(r);
    } else {
      overflow.push(r);
    }
  }

  return [...primary, ...overflow].slice(0, limit);
}
