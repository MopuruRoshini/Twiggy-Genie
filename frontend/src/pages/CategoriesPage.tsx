import React, { useEffect, useState } from 'react';
import { Search } from 'lucide-react';
import { api } from '../services/api';
import { useCart } from '../context/CartContext';
import { useToast } from '../context/ToastContext';
import { Dish } from '../types';
import { DishCard } from '../components/DishCard';

const CATEGORIES = ['All', 'Rice & Biryani', 'Main Course', 'Starters & Sides', 'Breads', 'Desserts', 'Beverages'];
const CUISINES = ['All', 'Biryani', 'South Indian', 'North Indian', 'Chinese', 'Street Food', 'Healthy', 'Seafood', 'Desserts'];
const CITIES = ['All', 'Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai'];

export const CategoriesPage: React.FC = () => {
  const { addToCart } = useCart();
  const { toast } = useToast();

  const [category, setCategory] = useState('All');
  const [cuisine, setCuisine] = useState('All');
  const [city, setCity] = useState('Bengaluru');
  const [diet, setDiet] = useState('all');
  const [maxPrice, setMaxPrice] = useState('');
  const [excludeAllergen, setExcludeAllergen] = useState('');
  const [query, setQuery] = useState('');
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getDishes({
        query: query || undefined,
        category: category !== 'All' ? category : undefined,
        cuisine: cuisine !== 'All' ? cuisine : undefined,
        city: city !== 'All' ? city : undefined,
        diet: diet !== 'all' ? diet : undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        allergens: excludeAllergen || undefined,
        open_only: true,
        limit: 60,
      })
      .then((res) => {
        setDishes(res.dishes);
        setTotal(res.total);
      })
      .catch((err) => toast(err?.message || 'Failed to load dishes', 'error'))
      .finally(() => setLoading(false));
  }, [query, category, cuisine, city, diet, maxPrice, excludeAllergen, toast]);

  return (
    <div className="max-w-[1380px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="font-display font-extrabold text-3xl text-charcoal dark:text-white">Food Categories &amp; Dishes</h1>
          <p className="text-sm text-charcoal/70 dark:text-white/70 mt-1">
            {total} live dishes available from open restaurants.
          </p>
        </div>
        <div className="flex items-center gap-2 bg-white dark:bg-[#16201B] rounded-full px-4 py-2.5 border border-forest/15 w-full md:w-80">
          <Search className="w-4 h-4 text-charcoal/50" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search biryani, dosa, paneer..."
            className="flex-1 bg-transparent text-sm outline-none"
          />
        </div>
      </div>

      {/* Category Chips */}
      <div className="flex flex-wrap gap-2">
        {CATEGORIES.map((c) => (
          <button
            key={c}
            onClick={() => setCategory(c)}
            className={`px-4 py-2 rounded-full text-xs font-bold transition-colors ${
              category === c ? 'bg-dark-green text-white' : 'bg-white dark:bg-[#16201B] border border-forest/15 hover:bg-cream-dark'
            }`}
          >
            {c}
          </button>
        ))}
      </div>

      {/* Secondary Filters */}
      <div className="flex flex-wrap gap-2.5 items-center bg-white dark:bg-[#16201B] p-3.5 rounded-2xl border border-forest/10">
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
        <select value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} className="text-xs font-semibold px-3 py-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/10">
          <option value="">Any Price</option>
          <option value="150">Under ₹150</option>
          <option value="250">Under ₹250</option>
          <option value="350">Under ₹350</option>
          <option value="500">Under ₹500</option>
        </select>
        <select value={excludeAllergen} onChange={(e) => setExcludeAllergen(e.target.value)} className="text-xs font-semibold px-3 py-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/10">
          <option value="">Exclude Allergen...</option>
          <option value="peanut">No Peanuts</option>
          <option value="dairy">No Dairy</option>
          <option value="gluten">No Gluten</option>
          <option value="soy">No Soy</option>
          <option value="tree_nut">No Tree Nuts</option>
          <option value="egg">No Egg</option>
          <option value="shellfish">No Shellfish</option>
        </select>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, i) => <div key={i} className="h-64 rounded-2xl bg-white/70 animate-pulse" />)}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {dishes.map((d) => <DishCard key={d.id} dish={d} onAdd={(item) => addToCart(item.id, 1)} />)}
        </div>
      )}
    </div>
  );
};
