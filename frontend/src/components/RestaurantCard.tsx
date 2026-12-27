import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CakeSlice,
  Clock,
  Fish,
  Heart,
  Leaf,
  MapPin,
  Salad,
  ShieldAlert,
  Soup,
  Star,
  Store,
  Utensils,
  UtensilsCrossed,
} from 'lucide-react';
import { Restaurant } from '../types';
import { resolveRestaurantImage } from '../utils/restaurantImages';

interface RestaurantCardProps {
  restaurant: Restaurant;
  onToggleFavorite?: (id: string) => void;
  compact?: boolean;
  /** Optional override URL; defaults to the restaurant's own unique photograph. */
  imageSrc?: string | null;
}

function RestaurantFallback({ cuisine, name }: { cuisine: string; name: string }) {
  const c = cuisine.toLowerCase();
  const Icon = c.includes('dessert')
    ? CakeSlice
    : c.includes('seafood')
    ? Fish
    : c.includes('healthy')
    ? Salad
    : c.includes('chinese')
    ? Soup
    : c.includes('biryani')
    ? Utensils
    : c.includes('south')
    ? UtensilsCrossed
    : Store;

  const initials = name
    .replace(/\d+/g, '')
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() || '')
    .join('');

  return (
    <div
      className="w-full h-full flex flex-col items-center justify-center bg-[#F3EEE4] dark:bg-[#1D2823] text-forest/70 dark:text-emerald-200/70 select-none relative overflow-hidden"
      role="img"
      aria-label={`${cuisine} ambience placeholder for ${name}`}
    >
      <div
        className="absolute inset-0 opacity-[0.07] dark:opacity-[0.09]"
        style={{
          backgroundImage: 'radial-gradient(circle at 1px 1px, currentColor 1px, transparent 0)',
          backgroundSize: '14px 14px',
        }}
      />
      <div className="relative flex flex-col items-center gap-1.5 px-3 text-center">
        <span className="w-11 h-11 rounded-2xl bg-white/90 dark:bg-[#131C18] border border-forest/10 dark:border-white/10 shadow-sm flex items-center justify-center text-forest dark:text-emerald-300">
          <Icon className="w-5 h-5" strokeWidth={1.75} />
        </span>
        <span className="text-[11px] font-bold tracking-wide text-charcoal/70 dark:text-white/70">
          {cuisine}
        </span>
        {initials && (
          <span className="text-[10px] font-semibold uppercase tracking-widest text-charcoal/40 dark:text-white/40">
            {initials}
          </span>
        )}
      </div>
    </div>
  );
}

export const RestaurantCard: React.FC<RestaurantCardProps> = ({
  restaurant,
  onToggleFavorite,
  compact = false,
  imageSrc,
}) => {
  const [imgLoaded, setImgLoaded] = useState(false);
  const [imgFailed, setImgFailed] = useState(false);

  const primarySrc =
    imageSrc !== undefined
      ? imageSrc
      : resolveRestaurantImage(restaurant.id, restaurant.image_url);
  const showImage = Boolean(primarySrc) && !imgFailed;

  useEffect(() => {
    setImgLoaded(false);
    setImgFailed(false);
  }, [primarySrc]);

  const dietBadge = restaurant.has_jain
    ? { label: 'Jain', cls: 'bg-amber-50 text-amber-800 border-amber-200/70 dark:bg-amber-900/30 dark:text-amber-200 dark:border-amber-700/40' }
    : restaurant.has_veg
    ? { label: 'Veg Options', cls: 'bg-emerald-50 text-fresh-green border-emerald-200/70 dark:bg-emerald-900/30 dark:text-emerald-300 dark:border-emerald-700/40' }
    : null;

  return (
    <article className="group bg-white dark:bg-[#16201B] rounded-2xl border border-black/[0.06] dark:border-white/10 shadow-card hover:shadow-soft transition-all duration-300 overflow-hidden flex flex-col">
      {/* Crisp 16:9 architectural restaurant photograph */}
      <div className="relative aspect-video w-full overflow-hidden bg-[#EDE6DA] dark:bg-[#1D2823]">
        <Link to={`/restaurants/${restaurant.id}`} className="block w-full h-full">
          {showImage ? (
            <>
              {!imgLoaded && (
                <div className="absolute inset-0 bg-[#EDE6DA] dark:bg-[#1D2823] animate-pulse" />
              )}
              <img
                src={primarySrc!}
                alt={`${restaurant.name} — ${restaurant.cuisine} restaurant in ${restaurant.city}`}
                loading="lazy"
                decoding="async"
                onLoad={() => setImgLoaded(true)}
                onError={() => setImgFailed(true)}
                className={`w-full h-full object-cover object-center group-hover:scale-[1.03] transition-all duration-500 ${
                  imgLoaded ? 'opacity-100' : 'opacity-0'
                }`}
              />
            </>
          ) : (
            <RestaurantFallback cuisine={restaurant.cuisine} name={restaurant.name} />
          )}
        </Link>

        {/* Open / Closed status pill */}
        <span
          className={`absolute top-2.5 left-2.5 inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wide backdrop-blur-sm shadow-sm ${
            restaurant.is_open
              ? 'bg-white/95 text-fresh-green dark:bg-charcoal/90 dark:text-emerald-300'
              : 'bg-red-600/95 text-white'
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${restaurant.is_open ? 'bg-fresh-green' : 'bg-white'}`}
          />
          {restaurant.is_open ? 'Open' : 'Closed'}
        </span>

        {/* Favorite button */}
        <button
          type="button"
          onClick={(e) => {
            e.preventDefault();
            onToggleFavorite?.(restaurant.id);
          }}
          aria-label={restaurant.is_favorite ? `Remove ${restaurant.name} from favorites` : `Save ${restaurant.name} to favorites`}
          className="absolute top-2.5 right-2.5 w-8 h-8 rounded-full bg-dark-green/75 hover:bg-dark-green text-white flex items-center justify-center backdrop-blur-sm transition-colors"
        >
          <Heart className={`w-4 h-4 ${restaurant.is_favorite ? 'fill-brand-orange text-brand-orange' : ''}`} />
        </button>

        {/* Star rating overlay chip */}
        <div className="absolute bottom-2 left-2.5 inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-charcoal/80 backdrop-blur-sm text-white text-[11px] font-bold">
          <Star className="w-3 h-3 fill-amber-400 text-amber-400" />
          <span>{restaurant.rating.toFixed(1)}</span>
          {!compact && restaurant.dish_count ? (
            <span className="text-white/75 font-medium ml-0.5">({restaurant.dish_count} dishes)</span>
          ) : null}
        </div>

        {restaurant.untrusted_content_warning && (
          <span
            title="Contains untrusted text safely isolated by guardrails"
            className="absolute bottom-2 right-2.5 inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-500/90 text-white text-[10px] font-bold"
          >
            <ShieldAlert className="w-3 h-3" /> Sanitized
          </span>
        )}
      </div>

      {/* Card Body */}
      <div className={`flex-1 flex flex-col justify-between ${compact ? 'p-3 gap-2' : 'p-4 gap-3'}`}>
        <div className="space-y-1">
          <div className="flex items-start justify-between gap-2">
            <Link to={`/restaurants/${restaurant.id}`} className="min-w-0 flex-1">
              <h3
                className={`font-display font-bold leading-snug text-charcoal dark:text-white truncate group-hover:text-forest dark:group-hover:text-emerald-300 transition-colors ${
                  compact ? 'text-[14px]' : 'text-[16px]'
                }`}
                title={restaurant.name}
              >
                {restaurant.name}
              </h3>
            </Link>
            {dietBadge && !compact && (
              <span
                className={`shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold border ${dietBadge.cls}`}
              >
                <Leaf className="w-2.5 h-2.5" />
                {dietBadge.label}
              </span>
            )}
          </div>

          <p className="text-xs text-charcoal/70 dark:text-white/70 font-medium flex items-center gap-1.5 truncate">
            <span className="truncate">{restaurant.cuisine}</span>
            <span className="opacity-40">•</span>
            <span className="inline-flex items-center gap-0.5 shrink-0">
              <MapPin className="w-3 h-3 text-brand-orange" />
              {restaurant.city}
            </span>
          </p>
        </div>

        <div className="space-y-2.5">
          <div className="flex items-center justify-between gap-2 text-[11px] font-semibold text-charcoal/75 dark:text-white/70">
            <span>{restaurant.price_range_label}</span>
            <span className="inline-flex items-center gap-1 shrink-0">
              <Clock className="w-3 h-3 text-forest dark:text-emerald-300" />
              {restaurant.eta_minutes ?? 25} mins
            </span>
          </div>

          {!compact ? (
            <Link
              to={`/restaurants/${restaurant.id}`}
              className={`w-full py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 transition-colors ${
                restaurant.is_open
                  ? 'bg-cream dark:bg-[#0F1713] text-forest dark:text-emerald-200 border border-forest/15 dark:border-white/10 hover:bg-dark-green hover:text-white hover:border-dark-green'
                  : 'bg-gray-100 dark:bg-white/5 text-charcoal/60 dark:text-white/55 border border-black/5 hover:bg-gray-200 dark:hover:bg-white/10'
              }`}
            >
              View Menu <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          ) : (
            <div className="flex items-center justify-between gap-1.5 pt-0.5">
              {dietBadge ? (
                <span
                  className={`inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full text-[10px] font-bold border ${dietBadge.cls}`}
                >
                  <Leaf className="w-2.5 h-2.5" />
                  {dietBadge.label}
                </span>
              ) : (
                <span />
              )}
              <Link
                to={`/restaurants/${restaurant.id}`}
                className="text-[11px] font-bold text-forest dark:text-emerald-300 hover:underline inline-flex items-center gap-0.5 shrink-0"
              >
                Menu <ArrowRight className="w-3 h-3" />
              </Link>
            </div>
          )}
        </div>
      </div>
    </article>
  );
};
