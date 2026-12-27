import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Bike, CheckCircle2, ChefHat, Clock, Package, RefreshCw, Search, XCircle } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Order } from '../types';

const STAGES = [
  { key: 'PLACED', label: 'Placed', icon: Package },
  { key: 'ACCEPTED', label: 'Accepted', icon: CheckCircle2 },
  { key: 'PREPARING', label: 'Preparing', icon: ChefHat },
  { key: 'OUT_FOR_DELIVERY', label: 'Out for Delivery', icon: Bike },
  { key: 'DELIVERED', label: 'Delivered', icon: CheckCircle2 },
];

export const TrackOrderPage: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const { user } = useAuth();
  const { toast } = useToast();

  const [orderIdInput, setOrderIdInput] = useState(params.get('orderId') || '');
  const [order, setOrder] = useState<Order | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const fetchOrder = useCallback(async (oid: string) => {
    if (!oid.trim()) return;
    setLoading(true);
    setError('');
    try {
      const data = await api.trackOrder(oid.trim());
      setOrder(data);
    } catch (err: any) {
      setOrder(null);
      setError(err?.message || 'Order not found or belongs to another account.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const initial = params.get('orderId');
    if (initial && user) {
      setOrderIdInput(initial);
      fetchOrder(initial);
    }
  }, [params, user, fetchOrder]);

  // Real polling against persistent backend order-lifecycle simulator
  useEffect(() => {
    if (!order || order.status === 'DELIVERED' || order.status === 'CANCELLED') return;
    const timer = setInterval(() => {
      api.trackOrder(order.id).then(setOrder).catch(() => {});
    }, 8000);
    return () => clearInterval(timer);
  }, [order]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!orderIdInput.trim()) return;
    setParams({ orderId: orderIdInput.trim() });
    fetchOrder(orderIdInput.trim());
  };

  const handleCancel = async () => {
    if (!order) return;
    try {
      const updated = await api.cancelOrder(order.id, 'Cancelled from live tracking page');
      setOrder(updated);
      toast('Order cancelled.', 'info');
    } catch (err: any) {
      toast(err?.message || 'Order cannot be cancelled.', 'error');
    }
  };

  const stageIdx = order ? STAGES.findIndex((s) => s.key === order.status) : -1;

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      <div>
        <h1 className="font-display font-extrabold text-3xl">Track Your Order</h1>
        <p className="text-sm text-charcoal/70 dark:text-white/70 mt-1">
          Real-time status driven by the persistent backend order lifecycle: PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED.
        </p>
      </div>

      {!user ? (
        <div className="bg-white dark:bg-[#16201B] rounded-3xl p-8 text-center border border-forest/10 space-y-3">
          <p className="font-bold text-lg">Sign in to track your orders securely</p>
          <p className="text-sm opacity-70">Strict user-level ownership isolation prevents unauthorized tracking of other users&apos; orders.</p>
          <Link to="/login" className="inline-block px-6 py-2.5 rounded-full bg-dark-green text-white text-sm font-bold">
            Sign In
          </Link>
        </div>
      ) : (
        <>
          <form onSubmit={handleSubmit} className="bg-white dark:bg-[#16201B] rounded-full p-2 border border-forest/15 shadow-card flex items-center gap-2">
            <Search className="w-4 h-4 ml-3 opacity-50" />
            <input
              type="text"
              value={orderIdInput}
              onChange={(e) => setOrderIdInput(e.target.value)}
              placeholder="Enter Order ID (e.g. ORD-A1B2C3D4)"
              className="flex-1 bg-transparent text-sm outline-none font-mono"
            />
            <button
              type="submit"
              disabled={loading}
              className="px-6 py-2.5 rounded-full bg-dark-green hover:bg-forest text-white text-sm font-bold transition-colors"
            >
              {loading ? 'Checking...' : 'Track'}
            </button>
          </form>

          {error && (
            <div className="rounded-2xl bg-red-50 dark:bg-red-900/30 border border-red-200 px-5 py-4 text-sm font-semibold text-red-700 dark:text-red-200">
              {error}
            </div>
          )}

          {order && (
            <div className="bg-white dark:bg-[#16201B] rounded-3xl p-6 sm:p-8 shadow-soft border border-forest/10 space-y-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <span className="font-mono text-xs font-bold px-2.5 py-1 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/15">
                    {order.id}
                  </span>
                  <h2 className="font-display font-extrabold text-2xl mt-2">{order.restaurant_name}</h2>
                  <p className="text-xs opacity-70 flex items-center gap-1.5 mt-0.5">
                    <Clock className="w-3.5 h-3.5" /> Est. Delivery: {order.eta_minutes} mins (prep {order.prep_minutes}m + travel {order.travel_minutes}m • {order.distance_km} km)
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => fetchOrder(order.id)}
                    className="p-2.5 rounded-full border border-forest/15 hover:bg-cream dark:hover:bg-white/10"
                    title="Refresh status"
                  >
                    <RefreshCw className="w-4 h-4" />
                  </button>
                  <span
                    className={`px-4 py-1.5 rounded-full text-xs font-extrabold ${
                      order.status === 'CANCELLED'
                        ? 'bg-red-100 text-red-700'
                        : order.status === 'DELIVERED'
                        ? 'bg-emerald-100 text-forest'
                        : 'bg-brand-orange/20 text-brand-orange'
                    }`}
                  >
                    {order.status.replace(/_/g, ' ')}
                  </span>
                </div>
              </div>

              {/* Lifecycle Stepper */}
              {order.status === 'CANCELLED' ? (
                <div className="rounded-2xl bg-red-50 dark:bg-red-900/20 p-4 flex items-center gap-3 text-red-700 dark:text-red-200 text-sm font-semibold">
                  <XCircle className="w-6 h-6 shrink-0" />
                  <div>
                    <p className="font-bold">Order Cancelled</p>
                    <p className="text-xs opacity-80">{order.cancelled_reason || 'Cancelled by user'}</p>
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-5 gap-2">
                  {STAGES.map((st, idx) => {
                    const Icon = st.icon;
                    const done = idx <= stageIdx;
                    return (
                      <div key={st.key} className="text-center space-y-2">
                        <div
                          className={`mx-auto w-10 h-10 rounded-full flex items-center justify-center transition-all ${
                            done ? 'bg-fresh-green text-white shadow' : 'bg-cream dark:bg-[#0F1713] text-charcoal/40 border border-forest/15'
                          }`}
                        >
                          <Icon className="w-5 h-5" />
                        </div>
                        <p className={`text-[11px] font-bold ${done ? 'text-forest dark:text-emerald-300' : 'opacity-50'}`}>
                          {st.label}
                        </p>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Items + History */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-4 border-t border-black/5 dark:border-white/10 text-sm">
                <div className="space-y-2">
                  <h3 className="font-bold text-xs uppercase tracking-wider opacity-60">Order Items</h3>
                  {order.items.map((i) => (
                    <div key={i.dish_id} className="flex justify-between text-xs">
                      <span>{i.quantity}× {i.dish_name}</span>
                      <span className="font-semibold">₹{i.line_total}</span>
                    </div>
                  ))}
                  <div className="flex justify-between font-extrabold pt-2 border-t border-black/5 dark:border-white/10">
                    <span>Total Paid</span><span>₹{order.total_amount}</span>
                  </div>
                </div>

                <div className="space-y-2">
                  <h3 className="font-bold text-xs uppercase tracking-wider opacity-60">Persisted Status History</h3>
                  <ul className="space-y-2">
                    {order.status_history.map((h, i) => (
                      <li key={i} className="text-xs flex items-start justify-between gap-2">
                        <span>
                          <span className="font-bold text-forest dark:text-emerald-300">{h.status}</span>
                          {h.note && <span className="opacity-70 block">{h.note}</span>}
                        </span>
                        <span className="font-mono text-[10px] opacity-55 shrink-0">
                          {new Date(h.created_at).toLocaleTimeString()}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {order.can_cancel && (
                <div className="pt-2 flex justify-end">
                  <button
                    onClick={handleCancel}
                    className="px-5 py-2 rounded-full border border-red-300 text-red-600 hover:bg-red-50 text-xs font-bold transition-colors"
                  >
                    Cancel Order
                  </button>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
};
