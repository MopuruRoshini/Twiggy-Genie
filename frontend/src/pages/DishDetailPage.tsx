import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Clock, Flame, Plus, ShieldAlert, ShieldCheck, Star } from 'lucide-react';
import { api } from '../services/api';
import { useCart } from '../context/CartContext';
import { Dish } from '../types';
import { VegIndicator } from '../components/DishCard';
import { DishImage } from '../components/DishImage';
import { resolveDishImage } from '../utils/dishImages';

export const DishDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { addToCart } = useCart();
  const [dish, setDish] = useState<Dish | null>(null);
  const [qty, setQty] = useState(1);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!id) return;
    api.getDish(id).then(setDish).catch((e) => setError(e?.message || 'Dish not found'));
  }, [id]);

  if (error) {
    return (
      <div className="max-w-lg mx-auto py-20 px-4 text-center space-y-4">
        <p className="font-bold text-xl">{error}</p>
        <Link to="/categories" className="inline-block px-6 py-2.5 rounded-full bg-dark-green text-white text-sm font-bold">
          Browse Dishes
        </Link>
      </div>
    );
  }
  if (!dish) return <div className="max-w-4xl mx-auto py-20 px-4 text-center opacity-60">Loading dish...</div>;

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      <Link to={`/restaurants/${dish.restaurant_id}`} className="inline-flex items-center gap-1.5 text-sm font-semibold text-forest dark:text-emerald-300 hover:underline">
        <ArrowLeft className="w-4 h-4" /> Back to {dish.restaurant_name}
      </Link>

      <div className="bg-white dark:bg-[#16201B] rounded-3xl overflow-hidden shadow-soft border border-forest/10 grid grid-cols-1 md:grid-cols-2">
        <DishImage
          src={resolveDishImage(dish.id, dish.image_url)}
          alt={dish.name}
          vegType={dish.veg_type}
          loading="eager"
          className="w-full h-72 md:h-full md:min-h-[340px]"
        />
        <div className="p-6 sm:p-8 flex flex-col justify-between gap-6">
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <VegIndicator type={dish.veg_type} />
              <span className="text-xs font-bold uppercase tracking-wider opacity-70">{dish.veg_type}</span>
              {dish.jain_friendly && (
                <span className="px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 text-xs font-bold">Jain Friendly</span>
              )}
              <span className="ml-auto text-xs font-mono opacity-50">{dish.id}</span>
            </div>

            <h1 className="font-display font-extrabold text-3xl text-charcoal dark:text-white">{dish.name}</h1>
            <Link to={`/restaurants/${dish.restaurant_id}`} className="text-sm font-bold text-forest dark:text-emerald-300 hover:underline inline-block">
              {dish.restaurant_name} • {dish.restaurant_city}
            </Link>

            <div className="grid grid-cols-3 gap-2 pt-2 text-center">
              <div className="rounded-xl bg-cream dark:bg-[#0F1713] p-2.5">
                <Star className="w-4 h-4 mx-auto text-amber-400 fill-amber-400" />
                <p className="text-xs font-bold mt-1">{dish.rating.toFixed(1)}</p>
              </div>
              <div className="rounded-xl bg-cream dark:bg-[#0F1713] p-2.5">
                <Flame className="w-4 h-4 mx-auto text-brand-orange" />
                <p className="text-xs font-bold mt-1">Spice {dish.spice_level}/5</p>
              </div>
              <div className="rounded-xl bg-cream dark:bg-[#0F1713] p-2.5">
                <Clock className="w-4 h-4 mx-auto text-forest dark:text-emerald-300" />
                <p className="text-xs font-bold mt-1">{dish.eta_minutes}m ETA</p>
              </div>
            </div>

            <div className="pt-2">
              <p className="text-xs font-bold uppercase tracking-wider opacity-60 mb-1.5">Allergen Information</p>
              {dish.allergens && dish.allergens.length > 0 ? (
                <div className="flex flex-wrap gap-1.5">
                  {dish.allergens.map((a) => (
                    <span key={a} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-red-50 text-red-700 text-xs font-bold">
                      <ShieldAlert className="w-3.5 h-3.5" /> {a}
                    </span>
                  ))}
                </div>
              ) : (
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 text-fresh-green text-xs font-bold">
                  <ShieldCheck className="w-4 h-4" /> No declared common allergens
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center justify-between gap-4 pt-4 border-t border-black/5 dark:border-white/10">
            <span className="text-3xl font-extrabold">₹{dish.price}</span>
            <div className="flex items-center gap-2">
              <div className="flex items-center border border-forest/20 rounded-full overflow-hidden">
                <button onClick={() => setQty((q) => Math.max(1, q - 1))} className="px-3 py-2 font-bold">−</button>
                <span className="px-3 text-sm font-bold">{qty}</span>
                <button onClick={() => setQty((q) => Math.min(20, q + 1))} className="px-3 py-2 font-bold">+</button>
              </div>
              <button
                disabled={dish.restaurant_is_open === false}
                onClick={() => addToCart(dish.id, qty)}
                className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-full bg-dark-green hover:bg-forest text-white text-sm font-bold disabled:opacity-40"
              >
                <Plus className="w-4 h-4" /> Add ₹{dish.price * qty}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
