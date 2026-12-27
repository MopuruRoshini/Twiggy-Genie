import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Filter, Search, SlidersHorizontal } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Restaurant } from '../types';
import { RestaurantCard } from '../components/RestaurantCard';

const CITIES = ['All', 'Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai'];
const CUISINES = ['All', 'Biryani', 'South Indian', 'North Indian', 'Chinese', 'Street Food', 'Healthy', 'Seafood', 'Desserts'];

export const RestaurantsPage: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const { user } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();

  const [query, setQuery] = useState(params.get('query') || '');
  const [city, setCity] = useState(params.get('city') || 'All');
  const [cuisine, setCuisine] = useState(params.get('cuisine') || 'All');
  const [diet, setDiet] = useState(params.get('diet') || 'all');
  const [priceBand, setPriceBand] = useState('');
  const [minRating, setMinRating] = useState('');
  const [maxEta, setMaxEta] = useState('');
  const [openOnly, setOpenOnly] = useState(false);
  const [sortBy, setSortBy] = useState('rating');

  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getRestaurants({
        query: query || undefined,
        city: city !== 'All' ? city : undefined,
        cuisine: cuisine !== 'All' ? cuisine : undefined,
        diet: diet !== 'all' ? diet : undefined,
        price_band: priceBand ? Number(priceBand) : undefined,
        min_rating: minRating ? Number(minRating) : undefined,
        max_eta: maxEta ? Number(maxEta) : undefined,
        open_only: openOnly,
        sort_by: sortBy,
        limit: 120,
      })
      .then((res) => {
        setRestaurants(res.restaurants);
        setTotal(res.total);
      })
      .catch((err) => toast(err?.message || 'Could not load restaurants', 'error'))
      .finally(() => setLoading(false));
  }, [query, city, cuisine, diet, priceBand, minRating, maxEta, openOnly, sortBy, toast]);

  const handleToggleFavorite = async (id: string) => {
    if (!user) {
      toast('Sign in to save favourite restaurants.', 'info');
      navigate('/login');
      return;
    }
    try {
      const res = await api.toggleFavorite(id);
      setRestaurants((prev) => prev.map((r) => (r.id === id ? { ...r, is_favorite: res.is_favorite } : r)));
    } catch (err: any) {
      toast(err?.message || 'Failed to toggle favourite', 'error');
    }
  };

  const resetAll = () => {
    setQuery('');
    setCity('All');
    setCuisine('All');
    setDiet('all');
    setPriceBand('');
    setMinRating('');
    setMaxEta('');
    setOpenOnly(false);
    setSortBy('rating');
    setParams({});
  };

  return (
    <div className="max-w-[1380px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="font-display font-extrabold text-3xl text-charcoal dark:text-white">
            Explore Restaurants
          </h1>
          <p className="text-sm text-charcoal/70 dark:text-white/70 mt-1">
            Showing <span className="font-bold text-forest dark:text-emerald-300">{total}</span> real restaurants from the official Twiggy Genie catalogue.
          </p>
        </div>

        <div className="flex items-center gap-2 bg-white dark:bg-[#16201B] rounded-full px-4 py-2.5 border border-forest/15 shadow-sm w-full md:w-96">
          <Search className="w-4 h-4 text-charcoal/50" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search restaurants, dishes, cuisines..."
            className="flex-1 bg-transparent text-sm outline-none"
          />
        </div>
      </div>

      {/* Filter Toolbar */}
      <div className="bg-white dark:bg-[#16201B] rounded-2xl p-4 border border-forest/10 shadow-card flex flex-wrap items-center gap-3">
        <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-forest dark:text-emerald-300 mr-1">
          <SlidersHorizontal className="w-3.5 h-3.5" /> Filters
        </span>
        <select value={city} onChange={(e) => setCity(e.target.value)} className="text-xs font-semibold px-3 py-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/10">
          {CITIES.map((c) => <option key={c} value={c}>{c === 'All' ? 'All Cities' : c}</option>)}
        </select>
        <select value={cuisine} onChange={(e) => setCuisine(e.target.value)} className="text-xs font-semibold px-3 py-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/10">
          {CUISINES.map((c) => <option key={c} value={c}>{c === 'All' ? 'All Cuisines' : c}</option>)}
        </select>
        <select value={diet} onChange={(e) => setDiet(e.target.value)} className="text-xs font-semibold px-3 py-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/10">
          <option value="all">All Diets</option>
          <option value="veg">Veg</option>
          <option value="jain">Jain</option>
          <option value="eggetarian">Eggetarian</option>
          <option value="nonveg">Non-Veg</option>
        </select>
        <select value={priceBand} onChange={(e) => setPriceBand(e.target.value)} className="text-xs font-semibold px-3 py-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/10">
          <option value="">Any Price</option>
          <option value="1">₹ Budget</option>
          <option value="2">₹₹ Moderate</option>
          <option value="3">₹₹₹ Premium</option>
          <option value="4">₹₹₹₹ Luxury</option>
        </select>
        <select value={minRating} onChange={(e) => setMinRating(e.target.value)} className="text-xs font-semibold px-3 py-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/10">
          <option value="">Any Rating</option>
          <option value="4.5">4.5+</option>
          <option value="4.2">4.2+</option>
          <option value="4.0">4.0+</option>
        </select>
        <select value={maxEta} onChange={(e) => setMaxEta(e.target.value)} className="text-xs font-semibold px-3 py-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/10">
          <option value="">Any ETA</option>
          <option value="25">≤ 25 mins</option>
          <option value="30">≤ 30 mins</option>
          <option value="40">≤ 40 mins</option>
        </select>
        <label className="inline-flex items-center gap-2 text-xs font-semibold cursor-pointer px-3 py-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/10">
          <input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} className="accent-forest" />
          Open Now
        </label>
        <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="ml-auto text-xs font-bold px-3 py-2 rounded-full bg-dark-green text-white">
          <option value="rating">Sort: Rating</option>
          <option value="eta">Sort: Fastest ETA</option>
          <option value="price_low">Sort: Price Low → High</option>
          <option value="price_high">Sort: Price High → Low</option>
        </select>
        <button onClick={resetAll} className="text-xs font-bold text-brand-orange hover:underline px-2">
          Reset
        </button>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="h-64 rounded-2xl bg-white/70 dark:bg-[#16201B] animate-pulse" />
          ))}
        </div>
      ) : restaurants.length === 0 ? (
        <div className="bg-white dark:bg-[#16201B] rounded-3xl p-12 text-center border border-dashed border-forest/20">
          <Filter className="w-8 h-8 mx-auto text-forest/40 mb-3" />
          <p className="font-bold text-lg">No matching restaurants found</p>
          <button onClick={resetAll} className="mt-4 px-5 py-2.5 rounded-full bg-dark-green text-white text-sm font-bold">
            Clear Filters
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
          {restaurants.map((r) => (
            <RestaurantCard
              key={r.id}
              restaurant={r}
              onToggleFavorite={handleToggleFavorite}
            />
          ))}
        </div>
      )}
    </div>
  );
};
