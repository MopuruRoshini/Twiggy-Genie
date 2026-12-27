import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowRight,
  Award,
  Clock,
  Flame,
  Hexagon,
  Leaf,
  MapPin,
  Play,
  Search,
  ShieldCheck,
  Sparkles,
  Store,
  UtensilsCrossed,
  X,
  Zap,
} from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useGenieChat } from '../context/GenieChatContext';
import { useToast } from '../context/ToastContext';
import { PlatformStats, Restaurant } from '../types';
import { RestaurantCard } from '../components/RestaurantCard';
import { selectDiverseRestaurants } from '../utils/restaurantImages';

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai'];
const CUISINES = ['All', 'Biryani', 'South Indian', 'North Indian', 'Chinese', 'Street Food', 'Healthy', 'Seafood', 'Desserts'];

export const HomePage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { openCompact } = useGenieChat();
  const { toast } = useToast();

  const [stats, setStats] = useState<PlatformStats | null>(null);
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [loadingRest, setLoadingRest] = useState(true);

  // Filters connected to backend
  const [searchQuery, setSearchQuery] = useState('');
  const [dietFilter, setDietFilter] = useState<'all' | 'veg' | 'nonveg' | 'jain'>('all');
  const [cuisineFilter, setCuisineFilter] = useState('All');
  const [priceBand, setPriceBand] = useState<string>('');
  const [minRating, setMinRating] = useState<string>('');
  const [city, setCity] = useState('Bengaluru');

  // Track order bottom bar
  const [trackInput, setTrackInput] = useState('');

  // Architecture walkthrough modal ("Watch Demo")
  const [walkthroughOpen, setWalkthroughOpen] = useState(false);

  useEffect(() => {
    api.getStats().then(setStats).catch(() => {});
  }, []);

  useEffect(() => {
    setLoadingRest(true);
    api
      .getRestaurants({
        query: searchQuery || undefined,
        city,
        cuisine: cuisineFilter !== 'All' ? cuisineFilter : undefined,
        diet: dietFilter !== 'all' ? dietFilter : undefined,
        price_band: priceBand ? Number(priceBand) : undefined,
        min_rating: minRating ? Number(minRating) : undefined,
        open_only: false,
        sort_by: 'rating',
        limit: 20,
      })
      .then((res) => setRestaurants(res.restaurants))
      .catch((err) => toast(err?.message || 'Failed to load restaurants from backend', 'error'))
      .finally(() => setLoadingRest(false));
  }, [searchQuery, dietFilter, cuisineFilter, priceBand, minRating, city, toast]);

  // Pick up to 5 real restaurants with diverse cuisines first; each restaurant has its own unique photograph
  const featuredRestaurants = useMemo(
    () => selectDiverseRestaurants(restaurants, 5),
    [restaurants]
  );

  const handleToggleFavorite = async (id: string) => {
    if (!user) {
      toast('Sign in to save favourite restaurants.', 'info');
      navigate('/login');
      return;
    }
    try {
      const res = await api.toggleFavorite(id);
      setRestaurants((prev) => prev.map((r) => (r.id === id ? { ...r, is_favorite: res.is_favorite } : r)));
      toast(res.is_favorite ? 'Added to favourites' : 'Removed from favourites', 'success');
    } catch (err: any) {
      toast(err?.message || 'Could not update favourite', 'error');
    }
  };

  const handleTrackSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const oid = trackInput.trim();
    navigate(oid ? `/track?orderId=${encodeURIComponent(oid)}` : '/track');
  };

  return (
    <div className="min-h-screen bg-cream dark:bg-[#0E1512]">
      {/* ======================== HERO SECTION ======================== */}
      <section className="relative overflow-x-clip">
        <div className="max-w-[1380px] mx-auto px-4 sm:px-6 lg:px-8 pt-6 pb-8 lg:pt-10 lg:pb-10">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-6 items-center relative">
            {/* LEFT COLUMN */}
            <motion.div
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45 }}
              className="lg:col-span-6 z-10 space-y-5"
            >
              <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white dark:bg-[#17211C] border border-brand-orange/25 shadow-sm text-xs sm:text-sm font-semibold text-charcoal dark:text-cream">
                <Sparkles className="w-4 h-4 text-brand-orange fill-brand-orange" />
                India&apos;s First AI Food Ordering Assistant
              </div>

              <h1 className="font-display font-extrabold tracking-tight text-4xl sm:text-5xl xl:text-[58px] leading-[1.06] text-charcoal dark:text-white">
                Order Food with
                <br />
                Twiggy <span className="text-forest dark:text-fresh-green">Genie</span>
              </h1>

              <p className="text-base sm:text-[17px] text-charcoal/75 dark:text-white/75 leading-relaxed max-w-[490px]">
                Ask, choose, and order — from any AI assistant or our smart Genie. Delicious food, powered by MCP.
              </p>

              {/* Three Feature Indicators */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1 max-w-[560px]">
                <div className="flex items-center gap-2.5 bg-white/85 dark:bg-[#16201B] border border-forest/10 dark:border-white/10 rounded-2xl px-3 py-2.5 shadow-sm">
                  <span className="w-8 h-8 rounded-full bg-brand-orange/15 text-brand-orange flex items-center justify-center shrink-0">
                    <Zap className="w-4 h-4 fill-brand-orange" />
                  </span>
                  <div className="leading-tight">
                    <p className="text-xs font-bold text-charcoal dark:text-white">Smart Filters</p>
                    <p className="text-[10px] text-charcoal/65 dark:text-white/60">Veg, Jain, Allergens</p>
                  </div>
                </div>
                <div className="flex items-center gap-2.5 bg-white/85 dark:bg-[#16201B] border border-forest/10 dark:border-white/10 rounded-2xl px-3 py-2.5 shadow-sm">
                  <span className="w-8 h-8 rounded-full bg-brand-orange/15 text-brand-orange flex items-center justify-center shrink-0">
                    <Clock className="w-4 h-4" />
                  </span>
                  <div className="leading-tight">
                    <p className="text-xs font-bold text-charcoal dark:text-white">Fast Delivery</p>
                    <p className="text-[10px] text-charcoal/65 dark:text-white/60">Under 30 mins</p>
                  </div>
                </div>
                <div className="flex items-center gap-2.5 bg-white/85 dark:bg-[#16201B] border border-forest/10 dark:border-white/10 rounded-2xl px-3 py-2.5 shadow-sm">
                  <span className="w-8 h-8 rounded-full bg-emerald-500/15 text-fresh-green flex items-center justify-center shrink-0">
                    <ShieldCheck className="w-4 h-4" />
                  </span>
                  <div className="leading-tight">
                    <p className="text-xs font-bold text-charcoal dark:text-white">Safe &amp; Secure</p>
                    <p className="text-[10px] text-charcoal/65 dark:text-white/60">Your data, our priority</p>
                  </div>
                </div>
              </div>

              {/* Hero CTAs */}
              <div className="flex flex-wrap items-center gap-3.5 pt-2">
                <button
                  type="button"
                  onClick={openCompact}
                  className="inline-flex items-center gap-2.5 px-7 py-3.5 rounded-full bg-dark-green hover:bg-forest text-white text-sm sm:text-base font-bold shadow-soft transition-all"
                >
                  Start Ordering <ArrowRight className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setWalkthroughOpen(true)}
                  className="inline-flex items-center gap-2.5 px-6 py-3.5 rounded-full bg-white dark:bg-[#17211C] hover:bg-cream-dark border border-charcoal/15 dark:border-white/15 text-charcoal dark:text-white text-sm sm:text-base font-bold shadow-sm transition-all"
                >
                  <Play className="w-4 h-4 fill-current" /> Watch Demo
                </button>
              </div>
            </motion.div>

            {/* RIGHT COLUMN: Clean Editorial Biryani Photography + Handwritten Slogan */}
            <div className="lg:col-span-6 relative flex items-center justify-center min-h-[300px] sm:min-h-[380px] lg:min-h-[420px]">
              {/* Handwritten Slogan */}
              <div className="hidden sm:block absolute top-4 left-2 lg:left-4 z-20 -rotate-12 select-none pointer-events-none">
                <p className="font-script font-bold text-3xl xl:text-4xl text-charcoal/85 dark:text-cream leading-[0.95] drop-shadow-sm">
                  Good Food.
                  <br />
                  Smarter Way!
                </p>
              </div>

              <motion.div
                initial={{ opacity: 0, scale: 0.96 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ duration: 0.55 }}
                className="relative w-full max-w-[580px] z-0"
              >
                <img
                  src="/images/biryani-hero.jpg"
                  alt="Fragrant saffron Hyderabadi biryani bowl"
                  className="w-full h-[290px] sm:h-[370px] lg:h-[420px] object-cover hero-food-mask rounded-[36px] select-none"
                />
              </motion.div>
            </div>
          </div>

          {/* ======================== SEARCH & FILTER BAR ======================== */}
          <div className="mt-6 bg-white dark:bg-[#16201B] rounded-2xl lg:rounded-full border border-forest/10 dark:border-white/10 shadow-card p-2 flex flex-col lg:flex-row items-stretch lg:items-center gap-2">
            <div className="flex items-center gap-2.5 flex-1 px-3 py-2">
              <Search className="w-4 h-4 text-charcoal/50 dark:text-white/50 shrink-0" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search for restaurants, cuisines or dishes..."
                className="w-full bg-transparent text-sm outline-none text-charcoal dark:text-white placeholder:text-charcoal/50 dark:placeholder:text-white/40"
              />
            </div>

            <div className="flex flex-wrap items-center gap-1.5 px-1 lg:pr-2">
              {[
                { key: 'all', label: 'All', icon: null },
                { key: 'veg', label: 'Veg', icon: Leaf },
                { key: 'nonveg', label: 'Non-Veg', icon: Flame },
                { key: 'jain', label: 'Jain', icon: Sparkles },
              ].map(({ key, label, icon: Icon }) => {
                const active = dietFilter === key;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setDietFilter(key as any)}
                    className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full text-xs font-bold transition-all ${
                      active
                        ? 'bg-charcoal dark:bg-fresh-green text-white shadow-sm'
                        : 'bg-cream dark:bg-[#0F1713] hover:bg-cream-dark text-charcoal/80 dark:text-white/80'
                    }`}
                  >
                    {Icon && (
                      <Icon
                        className={`w-3.5 h-3.5 ${
                          active
                            ? 'text-white'
                            : key === 'veg'
                            ? 'text-fresh-green'
                            : key === 'nonveg'
                            ? 'text-rose-500'
                            : 'text-amber-500'
                        }`}
                      />
                    )}
                    {label}
                  </button>
                );
              })}

              {/* Cuisine dropdown */}
              <select
                value={cuisineFilter}
                onChange={(e) => setCuisineFilter(e.target.value)}
                aria-label="Filter by cuisine"
                className="bg-cream dark:bg-[#0F1713] text-charcoal dark:text-white text-xs font-semibold pl-3 pr-2 py-2 rounded-full border border-forest/10 dark:border-white/10 outline-none cursor-pointer"
              >
                {CUISINES.map((c) => (
                  <option key={c} value={c}>
                    {c === 'All' ? 'Cuisine' : c}
                  </option>
                ))}
              </select>

              {/* Price dropdown */}
              <select
                value={priceBand}
                onChange={(e) => setPriceBand(e.target.value)}
                aria-label="Filter by price"
                className="bg-cream dark:bg-[#0F1713] text-charcoal dark:text-white text-xs font-semibold pl-3 pr-2 py-2 rounded-full border border-forest/10 dark:border-white/10 outline-none cursor-pointer"
              >
                <option value="">Price</option>
                <option value="1">₹ Budget</option>
                <option value="2">₹₹ Moderate</option>
                <option value="3">₹₹₹ Premium</option>
                <option value="4">₹₹₹₹ Luxury</option>
              </select>

              {/* Rating dropdown */}
              <select
                value={minRating}
                onChange={(e) => setMinRating(e.target.value)}
                aria-label="Filter by rating"
                className="bg-cream dark:bg-[#0F1713] text-charcoal dark:text-white text-xs font-semibold pl-3 pr-2 py-2 rounded-full border border-forest/10 dark:border-white/10 outline-none cursor-pointer"
              >
                <option value="">Rating</option>
                <option value="4.5">4.5+</option>
                <option value="4.2">4.2+</option>
                <option value="4.0">4.0+</option>
                <option value="3.5">3.5+</option>
              </select>

              {/* City Selector */}
              <div className="relative flex items-center">
                <MapPin className="w-3.5 h-3.5 text-brand-orange pointer-events-none absolute left-2.5" />
                <select
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  aria-label="Select city"
                  className="bg-brand-orange/10 dark:bg-brand-orange/20 text-charcoal dark:text-white text-xs font-bold pl-7 pr-2 py-2 rounded-full border border-brand-orange/25 outline-none cursor-pointer"
                >
                  {CITIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          {/* ======================== POPULAR RESTAURANTS + MCP CARD ======================== */}
          <div className="mt-8">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-display font-extrabold text-xl text-charcoal dark:text-white flex items-center gap-2.5">
                <span className="w-1.5 h-6 rounded-full bg-fresh-green inline-block" />
                Popular Restaurants
                <span className="text-xs font-semibold text-charcoal/50 dark:text-white/50 hidden sm:inline">
                  in {city}
                </span>
              </h2>
              <Link
                to={`/restaurants?city=${encodeURIComponent(city)}`}
                className="inline-flex items-center gap-1 text-sm font-bold text-forest dark:text-emerald-300 hover:underline"
              >
                View All <ArrowRight className="w-4 h-4" />
              </Link>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-4 items-stretch">
              {/* 5 Real Restaurant Cards with deduplicated cuisine-accurate images */}
              {loadingRest ? (
                Array.from({ length: 5 }).map((_, i) => (
                  <div
                    key={i}
                    className="h-60 rounded-2xl bg-white/70 dark:bg-[#16201B] animate-pulse border border-black/5"
                  />
                ))
              ) : featuredRestaurants.length > 0 ? (
                featuredRestaurants.map((r) => (
                  <RestaurantCard
                    key={r.id}
                    restaurant={r}
                    onToggleFavorite={handleToggleFavorite}
                    compact
                  />
                ))
              ) : (
                <div className="lg:col-span-5 bg-white dark:bg-[#16201B] rounded-2xl p-8 text-center border border-dashed border-forest/20">
                  <p className="font-bold text-charcoal dark:text-white">No restaurants match your current filters.</p>
                  <button
                    onClick={() => {
                      setSearchQuery('');
                      setDietFilter('all');
                      setCuisineFilter('All');
                      setPriceBand('');
                      setMinRating('');
                    }}
                    className="mt-3 px-4 py-2 rounded-full bg-dark-green text-white text-xs font-bold"
                  >
                    Reset Filters
                  </button>
                </div>
              )}

              {/* Dark-Green MCP Technology Promo Card */}
              <div className="rounded-2xl bg-gradient-to-br from-dark-green via-forest to-[#05352B] text-white p-5 flex flex-col justify-between shadow-soft relative overflow-hidden">
                <div className="relative z-10 space-y-2">
                  <p className="font-display font-extrabold text-lg leading-tight">
                    Powered by
                    <br />
                    MCP Technology
                  </p>
                  <p className="text-[11px] text-white/75 leading-relaxed">
                    Seamless integration with Claude, ChatGPT, Gemini &amp; any MCP client.
                  </p>
                </div>

                <div className="relative z-10 flex items-center justify-between mt-4 gap-2">
                  <Link
                    to="/about#mcp"
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-white text-dark-green text-xs font-extrabold hover:bg-cream transition-colors shrink-0"
                  >
                    Learn More <ArrowRight className="w-3 h-3" />
                  </Link>
                  <div className="relative w-14 h-14 flex items-center justify-center shrink-0">
                    <Hexagon className="w-14 h-14 text-emerald-300/80 stroke-[1.5]" />
                    <span className="absolute text-xs font-extrabold tracking-wider text-white">MCP</span>
                  </div>
                </div>
                <div className="absolute -right-8 -bottom-8 w-28 h-28 rounded-full bg-fresh-green/25 blur-2xl" />
              </div>
            </div>
          </div>

          {/* ======================== BOTTOM STATS + TRACK ORDER BANNER ======================== */}
          <div className="mt-8 rounded-3xl overflow-hidden shadow-soft flex flex-col lg:flex-row">
            {/* Dark green live statistics */}
            <div className="flex-1 bg-dark-green text-white px-6 sm:px-8 py-6 grid grid-cols-2 md:grid-cols-4 gap-6 items-center">
              <div className="flex items-center gap-3">
                <span className="w-10 h-10 rounded-xl bg-white/10 text-brand-orange flex items-center justify-center shrink-0">
                  <Store className="w-5 h-5" />
                </span>
                <div>
                  <p className="font-display font-extrabold text-xl leading-none">
                    {stats ? `${stats.restaurants_count}` : '120'}
                  </p>
                  <p className="text-xs text-white/70 mt-1">Restaurants</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <span className="w-10 h-10 rounded-xl bg-white/10 text-brand-orange flex items-center justify-center shrink-0">
                  <UtensilsCrossed className="w-5 h-5" />
                </span>
                <div>
                  <p className="font-display font-extrabold text-xl leading-none">
                    {stats ? stats.dishes_count.toLocaleString('en-IN') : '3,000'}
                  </p>
                  <p className="text-xs text-white/70 mt-1">Dishes</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <span className="w-10 h-10 rounded-xl bg-white/10 text-brand-orange flex items-center justify-center shrink-0">
                  <Zap className="w-5 h-5" />
                </span>
                <div>
                  <p className="font-display font-extrabold text-xl leading-none">
                    {stats ? `${stats.cities_count} Cities` : '6 Cities'}
                  </p>
                  <p className="text-xs text-white/70 mt-1">Across India</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <span className="w-10 h-10 rounded-xl bg-white/10 text-brand-orange flex items-center justify-center shrink-0">
                  <Award className="w-5 h-5" />
                </span>
                <div>
                  <p className="font-display font-extrabold text-xl leading-none">
                    {stats ? `${stats.average_rating}/5` : '4.2/5'}
                  </p>
                  <p className="text-xs text-white/70 mt-1">Avg Rating</p>
                </div>
              </div>
            </div>

            {/* Track Your Order */}
            <form
              onSubmit={handleTrackSubmit}
              className="bg-white dark:bg-[#16201B] px-6 py-5 lg:w-[440px] flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 border-t lg:border-t-0 lg:border-l border-forest/10"
            >
              <div className="shrink-0">
                <p className="font-display font-extrabold text-base text-charcoal dark:text-white leading-tight">
                  Track Your Order
                </p>
                <p className="text-xs text-charcoal/60 dark:text-white/60">Get real-time updates</p>
              </div>
              <div className="flex items-center gap-1.5 bg-cream dark:bg-[#0F1713] border border-forest/15 dark:border-white/15 rounded-full pl-4 pr-1.5 py-1.5 flex-1">
                <input
                  type="text"
                  value={trackInput}
                  onChange={(e) => setTrackInput(e.target.value)}
                  placeholder="Enter Order ID"
                  className="flex-1 min-w-0 bg-transparent text-xs font-medium outline-none text-charcoal dark:text-white"
                />
                <button
                  type="submit"
                  aria-label="Track order"
                  className="w-8 h-8 rounded-full bg-dark-green hover:bg-forest text-white flex items-center justify-center shrink-0 transition-colors"
                >
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </form>
          </div>
        </div>
      </section>

      {/* Architecture & MCP Walkthrough Modal ("Watch Demo") */}
      <AnimatePresence>
        {walkthroughOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setWalkthroughOpen(false)}
            className="fixed inset-0 z-50 bg-charcoal/60 backdrop-blur-sm flex items-center justify-center p-4"
          >
            <motion.div
              initial={{ scale: 0.94, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.94, opacity: 0 }}
              onClick={(e) => e.stopPropagation()}
              className="bg-white dark:bg-[#16201B] rounded-3xl max-w-2xl w-full p-6 sm:p-8 shadow-floating border border-forest/15 space-y-5"
            >
              <div className="flex items-center justify-between">
                <h3 className="font-display font-extrabold text-xl text-charcoal dark:text-white flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-brand-orange" /> How Twiggy Genie Works
                </h3>
                <button
                  onClick={() => setWalkthroughOpen(false)}
                  className="p-2 rounded-full hover:bg-cream dark:hover:bg-white/10"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
                {[
                  {
                    step: '1. Authenticate',
                    desc: 'Sign up or call POST /api/eval/token to create a fresh user with diet, allergens, city & budget.',
                  },
                  {
                    step: '2. Connect via MCP',
                    desc: 'Any MCP client connects to /mcp (Streamable HTTP) with Authorization: Bearer <token>.',
                  },
                  {
                    step: '3. Guardrails Enforced',
                    desc: 'Backend blocks diet/allergen violations, closed restaurants, and neutralizes prompt injections.',
                  },
                  {
                    step: '4. Preview & Approve',
                    desc: 'preview_order issues a CFM-* ID; explicit user approval via /approve is required before place_order.',
                  },
                ].map((item) => (
                  <div key={item.step} className="rounded-2xl bg-cream dark:bg-[#0F1713] p-4 border border-forest/10">
                    <p className="font-bold text-forest dark:text-emerald-300">{item.step}</p>
                    <p className="text-xs text-charcoal/75 dark:text-white/75 mt-1 leading-relaxed">{item.desc}</p>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap gap-3 pt-2">
                <Link
                  to="/genie"
                  onClick={() => setWalkthroughOpen(false)}
                  className="px-5 py-2.5 rounded-full bg-dark-green text-white text-sm font-bold inline-flex items-center gap-2"
                >
                  Launch Genie AI <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  to="/about"
                  onClick={() => setWalkthroughOpen(false)}
                  className="px-5 py-2.5 rounded-full border border-forest/20 text-forest dark:text-emerald-300 text-sm font-bold"
                >
                  Read MCP Docs
                </Link>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
