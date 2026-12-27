import React from 'react';
import { Link } from 'react-router-dom';
import { Clock, Flame, Plus, ShieldAlert, Star } from 'lucide-react';
import { Dish } from '../types';
import { DishImage } from './DishImage';
import { resolveDishImage } from '../utils/dishImages';

interface DishCardProps {
  dish: Dish;
  onAdd?: (dish: Dish) => void;
  disabled?: boolean;
}

export const VegIndicator: React.FC<{ type: 'veg' | 'egg' | 'nonveg' }> = ({ type }) => {
  const color = type === 'veg' ? 'border-emerald-600 text-emerald-600' : type === 'egg' ? 'border-amber-500 text-amber-500' : 'border-red-600 text-red-600';
  const dot = type === 'veg' ? 'bg-emerald-600' : type === 'egg' ? 'bg-amber-500' : 'bg-red-600';
  return (
    <span className={`inline-flex items-center justify-center w-4 h-4 rounded-[3px] border-2 ${color} shrink-0`} title={type}>
      <span className={`w-1.5 h-1.5 rounded-full ${dot}`} />
    </span>
  );
};

export const DishCard: React.FC<DishCardProps> = ({ dish, onAdd, disabled = false }) => {
  const closed = dish.restaurant_is_open === false;
  const blocked = dish.diet_compatible === false || dish.allergen_safe === false;

  return (
    <div className="bg-white dark:bg-[#16201B] rounded-2xl border border-black/5 dark:border-white/10 shadow-card hover:shadow-soft transition-all overflow-hidden flex flex-col">
      <Link to={`/dishes/${dish.id}`} className="relative aspect-[4/3] bg-cream-dark overflow-hidden block">
        <DishImage
          src={resolveDishImage(dish.id, dish.image_url)}
          alt={dish.name}
          vegType={dish.veg_type}
          loading="lazy"
          className="w-full h-full"
          imgClassName="hover:scale-105 transition-transform duration-500"
        />
        <div className="absolute top-2.5 left-2.5 flex items-center gap-1.5">
          <span className="bg-white/95 dark:bg-charcoal/90 rounded-md p-1 shadow-sm">
            <VegIndicator type={dish.veg_type} />
          </span>
          {dish.jain_friendly && (
            <span className="px-2 py-0.5 rounded-full bg-amber-100/95 text-amber-800 text-[10px] font-bold">
              Jain
            </span>
          )}
        </div>
        <span className="absolute bottom-2 right-2 px-2 py-0.5 rounded-full bg-dark-green/85 text-white text-[11px] font-semibold inline-flex items-center gap-1">
          <Star className="w-3 h-3 fill-amber-400 text-amber-400" /> {dish.rating.toFixed(1)}
        </span>
      </Link>

      <div className="p-4 flex-1 flex flex-col justify-between gap-3">
        <div>
          <Link to={`/dishes/${dish.id}`}>
            <h3 className="font-bold text-[15px] leading-snug text-charcoal dark:text-white hover:text-forest dark:hover:text-emerald-300">
              {dish.name}
            </h3>
          </Link>
          {dish.restaurant_name && (
            <Link
              to={`/restaurants/${dish.restaurant_id}`}
              className="text-xs text-forest dark:text-emerald-300 font-medium hover:underline block mt-0.5"
            >
              {dish.restaurant_name} {dish.restaurant_city ? `• ${dish.restaurant_city}` : ''}
            </Link>
          )}

          <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-charcoal/70 dark:text-white/70">
            <span className="inline-flex items-center gap-0.5">
              <Clock className="w-3 h-3" /> {dish.eta_minutes ? `${dish.eta_minutes}m ETA` : `${dish.prep_minutes}m prep`}
            </span>
            <span className="inline-flex items-center gap-0.5">
              <Flame className={`w-3 h-3 ${dish.spice_level >= 4 ? 'text-red-500' : dish.spice_level >= 2 ? 'text-brand-orange' : 'text-emerald-500'}`} />
              Spice {dish.spice_level}/5
            </span>
          </div>

          {dish.allergens && dish.allergens.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1">
              {dish.allergens.map((a) => (
                <span
                  key={a}
                  className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-red-50 dark:bg-red-900/30 text-red-700 dark:text-red-300 text-[10px] font-semibold"
                >
                  <ShieldAlert className="w-2.5 h-2.5" /> {a}
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-black/5 dark:border-white/10">
          <span className="text-lg font-extrabold text-charcoal dark:text-white">₹{dish.price}</span>
          <button
            type="button"
            disabled={disabled || closed || !dish.is_available}
            onClick={() => onAdd?.(dish)}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full text-xs font-bold transition-all ${
              closed || !dish.is_available
                ? 'bg-gray-200 dark:bg-white/10 text-gray-500 cursor-not-allowed'
                : blocked
                ? 'bg-amber-100 text-amber-800 hover:bg-amber-200'
                : 'bg-dark-green hover:bg-forest text-white shadow-sm'
            }`}
          >
            <Plus className="w-3.5 h-3.5" />
            {closed ? 'Closed' : blocked ? 'Restricted' : 'Add'}
          </button>
        </div>
      </div>
    </div>
  );
};
