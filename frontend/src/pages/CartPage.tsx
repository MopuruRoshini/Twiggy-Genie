import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Clock, ShoppingBag, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { DishImage } from '../components/DishImage';
import { resolveDishImage } from '../utils/dishImages';

export const CartPage: React.FC = () => {
  const { user } = useAuth();
  const { cart, updateQuantity, removeItem, clearCart } = useCart();

  if (!user) {
    return (
      <div className="max-w-md mx-auto py-20 px-4 text-center space-y-4">
        <ShoppingBag className="w-12 h-12 mx-auto text-forest/40" />
        <h1 className="font-display font-extrabold text-2xl">Sign in to view your cart</h1>
        <Link to="/login" className="inline-block px-6 py-3 rounded-full bg-dark-green text-white font-bold text-sm">
          Sign In
        </Link>
      </div>
    );
  }

  if (!cart || cart.items.length === 0) {
    return (
      <div className="max-w-md mx-auto py-20 px-4 text-center space-y-4">
        <ShoppingBag className="w-12 h-12 mx-auto text-forest/40" />
        <h1 className="font-display font-extrabold text-2xl">Your cart is empty</h1>
        <p className="text-sm opacity-70">Explore real restaurants or ask Twiggy Genie for recommendations.</p>
        <div className="flex gap-3 justify-center">
          <Link to="/restaurants" className="px-5 py-2.5 rounded-full bg-dark-green text-white text-sm font-bold">Browse Restaurants</Link>
          <Link to="/genie" className="px-5 py-2.5 rounded-full border border-forest/20 text-sm font-bold">Ask Genie</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display font-extrabold text-3xl">Your Cart</h1>
          <p className="text-sm text-forest dark:text-emerald-300 font-semibold mt-0.5">
            {cart.restaurant_name} • {cart.restaurant_city}
            {cart.eta_minutes ? ` • Est. ${cart.eta_minutes} mins` : ''}
          </p>
        </div>
        <button onClick={clearCart} className="text-xs font-bold text-red-600 hover:underline">
          Clear Cart
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="md:col-span-2 space-y-3">
          {cart.items.map((item) => (
            <div key={item.dish_id} className="bg-white dark:bg-[#16201B] rounded-2xl p-4 border border-forest/10 shadow-card flex items-center gap-4">
              <DishImage src={resolveDishImage(item.dish_id, item.image_url)} alt={item.dish_name} compact className="w-20 h-20 rounded-xl shrink-0" />
              <div className="flex-1 min-w-0">
                <h3 className="font-bold text-base truncate">{item.dish_name}</h3>
                <p className="text-xs opacity-65">₹{item.unit_price} each • Prep {item.prep_minutes}m</p>
                <div className="flex items-center gap-3 mt-2">
                  <div className="inline-flex items-center rounded-full border border-forest/20">
                    <button onClick={() => updateQuantity(item.dish_id, item.quantity - 1)} className="px-3 py-1 font-bold">−</button>
                    <span className="px-2 text-sm font-bold">{item.quantity}</span>
                    <button onClick={() => updateQuantity(item.dish_id, item.quantity + 1)} className="px-3 py-1 font-bold">+</button>
                  </div>
                  <button onClick={() => removeItem(item.dish_id)} className="text-red-500 hover:text-red-700 text-xs font-semibold inline-flex items-center gap-1">
                    <Trash2 className="w-3.5 h-3.5" /> Remove
                  </button>
                </div>
              </div>
              <span className="font-extrabold text-lg">₹{item.line_total}</span>
            </div>
          ))}
        </div>

        <div className="bg-white dark:bg-[#16201B] rounded-2xl p-5 border border-forest/10 shadow-card h-fit space-y-3 text-sm">
          <h2 className="font-display font-extrabold text-lg">Bill Summary</h2>
          <div className="flex justify-between"><span className="opacity-70">Subtotal</span><span>₹{cart.subtotal}</span></div>
          <div className="flex justify-between"><span className="opacity-70">Delivery ({cart.distance_km} km)</span><span>{cart.delivery_fee === 0 ? 'FREE' : `₹${cart.delivery_fee}`}</span></div>
          <div className="flex justify-between"><span className="opacity-70">Platform fee</span><span>₹{cart.platform_fee}</span></div>
          <div className="flex justify-between"><span className="opacity-70">GST (5%)</span><span>₹{cart.tax}</span></div>
          <div className="flex justify-between text-base font-extrabold pt-3 border-t border-black/10 dark:border-white/10">
            <span>Total</span><span>₹{cart.total_amount}</span>
          </div>
          {cart.eta_minutes && (
            <p className="text-xs text-forest dark:text-emerald-300 font-semibold flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5" /> Estimated Arrival: {cart.eta_minutes} mins
            </p>
          )}
          <Link
            to="/checkout"
            className="w-full mt-2 py-3 rounded-full bg-dark-green hover:bg-forest text-white font-bold flex items-center justify-center gap-2 transition-colors"
          >
            Proceed to Preview <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </div>
    </div>
  );
};
