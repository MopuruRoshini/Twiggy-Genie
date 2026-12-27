import dishImageMapRaw from '../data/dishImageMap.json';

const DISH_IMAGE_MAP: Record<string, string> = dishImageMapRaw;

/**
 * Resolves a dish's verified local photograph directly by official dish ID (D0001..D3000).
 * This ensures every dish renders its exact matching food photo from frontend/public/images/dishes/
 * even when the backend API returns an empty image_url (e.g. when backend containers omit frontend assets).
 */
export function resolveDishImage(dishId?: string | null, apiImageUrl?: string | null): string | null {
  if (dishId && DISH_IMAGE_MAP[dishId]) {
    return DISH_IMAGE_MAP[dishId];
  }
  return apiImageUrl || null;
}
