import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Package } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { Order } from '../types';

export const OrdersPage: React.FC = () => {
  const { user } = useAuth();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user) return;
    api.listOrders().then((r) => setOrders(r.orders)).finally(() => setLoading(false));
  }, [user]);

  if (!user) {
    return (
      <div className="max-w-md mx-auto py-20 text-center space-y-4">
        <Package className="w-12 h-12 mx-auto opacity-40" />
        <h1 className="font-display font-extrabold text-2xl">Sign in to view orders</h1>
        <Link to="/login" className="inline-block px-6 py-2.5 rounded-full bg-dark-green text-white font-bold text-sm">Sign In</Link>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      <h1 className="font-display font-extrabold text-3xl">My Orders</h1>
      {loading ? (
        <div className="space-y-3">{[1, 2, 3].map((i) => <div key={i} className="h-28 rounded-2xl bg-white/70 animate-pulse" />)}</div>
      ) : orders.length === 0 ? (
        <div className="bg-white dark:bg-[#16201B] rounded-3xl p-10 text-center border border-forest/10 space-y-3">
          <Package className="w-10 h-10 mx-auto text-forest/40" />
          <p className="font-bold text-lg">No orders placed yet</p>
          <Link to="/genie" className="inline-block px-6 py-2.5 rounded-full bg-dark-green text-white font-bold text-sm">
            Start Ordering
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((o) => (
            <div key={o.id} className="bg-white dark:bg-[#16201B] rounded-2xl p-5 border border-forest/10 shadow-card flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-forest dark:text-emerald-300">{o.id}</span>
                  <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                    o.status === 'CANCELLED' ? 'bg-red-100 text-red-700' : o.status === 'DELIVERED' ? 'bg-emerald-100 text-forest' : 'bg-brand-orange/20 text-brand-orange'
                  }`}>
                    {o.status.replace(/_/g, ' ')}
                  </span>
                </div>
                <h2 className="font-bold text-base">{o.restaurant_name}</h2>
                <p className="text-xs opacity-70">{o.items.map((i) => `${i.quantity}× ${i.dish_name}`).join(', ')}</p>
                <p className="text-[11px] opacity-55">{new Date(o.created_at).toLocaleString()}</p>
              </div>
              <div className="flex items-center gap-4">
                <span className="font-extrabold text-lg">₹{o.total_amount}</span>
                <Link
                  to={`/track?orderId=${encodeURIComponent(o.id)}`}
                  className="inline-flex items-center gap-1 px-4 py-2 rounded-full bg-dark-green text-white text-xs font-bold"
                >
                  Track <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
