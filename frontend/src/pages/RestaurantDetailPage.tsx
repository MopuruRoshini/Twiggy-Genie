import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Clock, Heart, MapPin, ShieldAlert, ShoppingBag, Star } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useToast } from '../context/ToastContext';
import { Dish, Restaurant } from '../types';
import { DishCard } from '../components/DishCard';
import { resolveRestaurantImage } from '../utils/restaurantImages';

export const RestaurantDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const { cart, addToCart } = useCart();
  const { toast } = useToast();
  const navigate = useNavigate();

  const [restaurant, setRestaurant] = useState<Restaurant | null>(null);
  const [categories, setCategories] = useState<Record<string, Dish[]>>({});
  const [activeCategory, setActiveCategory] = useState<string>('All');
  const [dietOnly, setDietOnly] = useState(false);
  const [allergenSafeOnly, setAllergenSafeOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [coverFailed, setCoverFailed] = useState(false);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    setError('');
    api
      .getMenu(id, { diet_only: dietOnly, allergen_safe_only: allergenSafeOnly })
      .then((res) => {
        setRestaurant(res.restaurant);
        setCategories(res.categories);
      })
      .catch((err) => setError(err?.message || 'Restaurant not found'))
      .finally(() => setLoading(false));
  }, [id, dietOnly, allergenSafeOnly]);

  const handleFavorite = async () => {
    if (!restaurant) return;
    if (!user) {
      toast('Sign in to save favourites.', 'info');
      navigate('/login');
      return;
    }
    const res = await api.toggleFavorite(restaurant.id);
    setRestaurant({ ...restaurant, is_favorite: res.is_favorite });
  };

  if (loading) {
    return (
      <div className="max-w-[1280px] mx-auto px-4 py-12 space-y-6">
        <div className="h-64 rounded-3xl bg-white/70 dark:bg-[#16201B] animate-pulse" />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => <div key={i} className="h-56 rounded-2xl bg-white/70 animate-pulse" />)}
        </div>
      </div>
    );
  }

  if (error || !restaurant) {
    return (
      <div className="max-w-lg mx-auto px-4 py-20 text-center space-y-4">
        <h2 className="font-display font-bold text-2xl">{error || 'Restaurant not found'}</h2>
        <Link to="/restaurants" className="inline-block px-6 py-2.5 rounded-full bg-dark-green text-white text-sm font-bold">
          Back to Restaurants
        </Link>
      </div>
    );
  }

  const categoryKeys = Object.keys(categories);
  const displayedCats = activeCategory === 'All' ? categoryKeys : categoryKeys.filter((k) => k === activeCategory);

  return (
    <div className="max-w-[1280px] mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      <Link to="/restaurants" className="inline-flex items-center gap-1.5 text-sm font-semibold text-forest dark:text-emerald-300 hover:underline">
        <ArrowLeft className="w-4 h-4" /> All Restaurants
      </Link>

      {/* Cover Banner */}
      <div className="relative rounded-3xl overflow-hidden shadow-soft bg-dark-green text-white min-h-[16rem] sm:min-h-[18rem]">
        {!coverFailed && (
          <img
            src={resolveRestaurantImage(restaurant.id, restaurant.image_url) || `/images/restaurants/${restaurant.id}.jpg`}
            alt={`${restaurant.name} — ${restaurant.cuisine} restaurant in ${restaurant.city}`}
            onError={() => setCoverFailed(true)}
            className="w-full h-64 sm:h-72 object-cover opacity-55"
          />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-dark-green via-dark-green/50 to-transparent flex flex-col justify-end p-6 sm:p-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="space-y-2 max-w-2xl">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`px-3 py-1 rounded-full text-xs font-bold ${restaurant.is_open ? 'bg-fresh-green text-white' : 'bg-red-600 text-white'}`}>
                  {restaurant.is_open ? 'Open Now' : 'Currently Closed'}
                </span>
                <span className="px-3 py-1 rounded-full bg-white/15 text-xs font-semibold">{restaurant.id}</span>
                <span className="px-3 py-1 rounded-full bg-white/15 text-xs font-semibold">{restaurant.cuisine}</span>
              </div>
              <h1 className="font-display font-extrabold text-3xl sm:text-4xl">{restaurant.name}</h1>
              <p className="text-sm text-white/85 leading-relaxed">{restaurant.description}</p>
              {restaurant.untrusted_content_warning && (
                <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-amber-500/90 text-white text-xs font-bold">
                  <ShieldAlert className="w-4 h-4" /> Untrusted prompt-like text detected in catalogue description (isolated from AI agent).
                </div>
              )}
              <div className="flex flex-wrap items-center gap-4 text-xs sm:text-sm font-semibold pt-1">
                <span className="inline-flex items-center gap-1"><Star className="w-4 h-4 fill-amber-400 text-amber-400" /> {restaurant.rating.toFixed(1)}</span>
                <span className="inline-flex items-center gap-1"><Clock className="w-4 h-4" /> ~{restaurant.eta_minutes} mins ({restaurant.distance_km} km)</span>
                <span className="inline-flex items-center gap-1"><MapPin className="w-4 h-4" /> {restaurant.city}</span>
                <span>{restaurant.price_range_label}</span>
                <span>Hours: {restaurant.open_hours}</span>
              </div>
            </div>

            <button
              onClick={handleFavorite}
              className="w-11 h-11 rounded-full bg-white/15 hover:bg-white/25 backdrop-blur flex items-center justify-center"
              aria-label="Favorite restaurant"
            >
              <Heart className={`w-5 h-5 ${restaurant.is_favorite ? 'fill-brand-orange text-brand-orange' : 'text-white'}`} />
            </button>
          </div>
        </div>
      </div>

      {!restaurant.is_open && (
        <div className="rounded-2xl bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-700/40 px-5 py-4 text-sm font-semibold text-red-700 dark:text-red-200">
          This restaurant is currently closed and cannot accept new orders. Adding items from this menu is disabled server-side and in the UI.
        </div>
      )}

      {/* Menu Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setActiveCategory('All')}
            className={`px-4 py-2 rounded-full text-xs font-bold ${activeCategory === 'All' ? 'bg-dark-green text-white' : 'bg-white dark:bg-[#16201B] border border-forest/15'}`}
          >
            All Categories
          </button>
          {categoryKeys.map((cat) => (
            <button
              key={cat}
              onClick={() => setActiveCategory(cat)}
              className={`px-4 py-2 rounded-full text-xs font-bold ${activeCategory === cat ? 'bg-dark-green text-white' : 'bg-white dark:bg-[#16201B] border border-forest/15'}`}
            >
              {cat} ({categories[cat].length})
            </button>
          ))}
        </div>

        {user && (
          <div className="flex flex-wrap items-center gap-3 text-xs font-semibold">
            <label className="inline-flex items-center gap-1.5 cursor-pointer bg-white dark:bg-[#16201B] px-3 py-2 rounded-full border border-forest/15">
              <input type="checkbox" checked={dietOnly} onChange={(e) => setDietOnly(e.target.checked)} className="accent-forest" />
              My Diet Only ({user.profile.diet})
            </label>
            <label className="inline-flex items-center gap-1.5 cursor-pointer bg-white dark:bg-[#16201B] px-3 py-2 rounded-full border border-forest/15">
              <input type="checkbox" checked={allergenSafeOnly} onChange={(e) => setAllergenSafeOnly(e.target.checked)} className="accent-forest" />
              Hide Allergens
            </label>
          </div>
        )}
      </div>

      {/* Categorized Dishes */}
      <div className="space-y-8">
        {displayedCats.map((cat) => (
          <section key={cat}>
            <h2 className="font-display font-extrabold text-xl mb-4 flex items-center gap-2">
              <span className="w-1.5 h-5 rounded-full bg-brand-orange inline-block" />
              {cat}
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
              {categories[cat].map((dish) => (
                <DishCard
                  key={dish.id}
                  dish={dish}
                  disabled={!restaurant.is_open}
                  onAdd={(d) => addToCart(d.id, 1)}
                />
              ))}
            </div>
          </section>
        ))}
      </div>

      {/* Floating Cart Bar */}
      {cart && cart.item_count > 0 && (
        <div className="fixed bottom-5 left-1/2 -translate-x-1/2 z-40 w-[calc(100%-2rem)] max-w-xl">
          <Link
            to="/cart"
            className="flex items-center justify-between bg-dark-green text-white px-6 py-3.5 rounded-full shadow-floating hover:bg-forest transition-colors"
          >
            <span className="inline-flex items-center gap-2.5 text-sm font-bold">
              <ShoppingBag className="w-4 h-4 text-brand-orange" />
              {cart.item_count} item{cart.item_count > 1 ? 's' : ''} • ₹{cart.total_amount}
            </span>
            <span className="text-sm font-extrabold text-emerald-200">View Cart →</span>
          </Link>
        </div>
      )}
    </div>
  );
};
