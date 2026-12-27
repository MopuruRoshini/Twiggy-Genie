import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Clock, MapPin, ShieldCheck } from 'lucide-react';
import { api, ApiError } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useToast } from '../context/ToastContext';
import { OrderPreview } from '../types';

export const CheckoutPage: React.FC = () => {
  const { user } = useAuth();
  const { cart, refreshCart } = useCart();
  const { toast } = useToast();
  const navigate = useNavigate();

  const [selectedAddressId, setSelectedAddressId] = useState<string>('');
  const [notes, setNotes] = useState('');
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [hvConfirmed, setHvConfirmed] = useState(false);
  const [placing, setPlacing] = useState(false);
  const [stageLabel, setStageLabel] = useState<'idle' | 'approving' | 'placing'>('idle');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isExpired, setIsExpired] = useState(false);
  const submitLockRef = useRef(false);

  const restaurantCity = (cart?.restaurant_city || '').trim();
  const eligibleAddresses = (user?.addresses || []).filter(
    (a) => !restaurantCity || a.city.trim().toLowerCase() === restaurantCity.toLowerCase()
  );
  const ineligibleAddresses = (user?.addresses || []).filter(
    (a) => restaurantCity && a.city.trim().toLowerCase() !== restaurantCity.toLowerCase()
  );

  useEffect(() => {
    if (!user || !cart || cart.items.length === 0) return;
    // Never silently select an out-of-city default address
    const validIds = new Set(eligibleAddresses.map((a) => a.id));
    if (selectedAddressId && validIds.has(selectedAddressId)) return;
    if (eligibleAddresses.length > 0) {
      const matchDef = eligibleAddresses.find((a) => a.is_default) || eligibleAddresses[0];
      setSelectedAddressId(matchDef.id);
    } else if (selectedAddressId) {
      setSelectedAddressId('');
      setPreview(null);
    }
  }, [user, cart, restaurantCity, selectedAddressId, eligibleAddresses.length]);

  useEffect(() => {
    if (!preview) {
      setIsExpired(false);
      return;
    }
    const checkExpiry = () => {
      const expMs = new Date(preview.expires_at).getTime();
      setIsExpired(Number.isFinite(expMs) && Date.now() >= expMs);
    };
    checkExpiry();
    const timer = setInterval(checkExpiry, 1000);
    return () => clearInterval(timer);
  }, [preview]);

  const generatePreview = async () => {
    if (loadingPreview || placing) return;
    setLoadingPreview(true);
    setHvConfirmed(false);
    setErrorMsg(null);
    setIsExpired(false);
    try {
      const p = await api.previewOrder(selectedAddressId || undefined, notes || undefined);
      setPreview(p);
      toast('Server-side order preview & confirmation ID generated.', 'success');
    } catch (err: any) {
      const msg = err?.message || 'Could not generate order preview.';
      setErrorMsg(msg);
      toast(msg, 'error');
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleConfirmAndPlaceOrder = async () => {
    if (!preview || submitLockRef.current) return;

    const expMs = new Date(preview.expires_at).getTime();
    if (Number.isFinite(expMs) && Date.now() >= expMs) {
      setIsExpired(true);
      const msg = 'This order preview has expired. Please generate a fresh preview.';
      setErrorMsg(msg);
      toast(msg, 'error');
      return;
    }

    if (preview.requires_high_value_confirm && !hvConfirmed) {
      const msg = 'Please check the high-value approval box before confirming this order.';
      setErrorMsg(msg);
      toast(msg, 'error');
      return;
    }

    submitLockRef.current = true;
    setPlacing(true);
    setErrorMsg(null);
    try {
      // Step 1: Record explicit server-enforced user approval first
      setStageLabel('approving');
      const approval = await api.approveOrder(preview.confirmation_id, hvConfirmed);
      if (!approval.approved) {
        const msg =
          approval.high_value_warning ||
          'Server did not grant complete approval for this order.';
        setErrorMsg(msg);
        toast(msg, 'error');
        return;
      }

      // Reflect server-persisted approval timestamps in UI state
      setPreview((prev) =>
        prev && prev.confirmation_id === approval.confirmation_id
          ? {
              ...prev,
              user_approved_at: approval.user_approved_at,
              high_value_approved_at: approval.high_value_approved_at,
            }
          : prev
      );

      // Step 2: Only after successful approval, place the order
      setStageLabel('placing');
      const order = await api.placeOrder(
        preview.confirmation_id,
        hvConfirmed,
        notes || undefined
      );
      await refreshCart();
      toast(`Order ${order.id} placed successfully!`, 'success');
      navigate(`/track?orderId=${encodeURIComponent(order.id)}`);
    } catch (err: any) {
      const msg = err?.message || 'Could not complete order approval or placement.';
      setErrorMsg(msg);
      toast(msg, 'error');
      if (
        err instanceof ApiError &&
        ['CONFIRMATION_EXPIRED', 'CONFIRMATION_ALREADY_USED', 'CART_MODIFIED', 'INVALID_CONFIRMATION'].includes(
          err.code
        )
      ) {
        if (err.code === 'CONFIRMATION_EXPIRED') setIsExpired(true);
        else setPreview(null);
      }
    } finally {
      submitLockRef.current = false;
      setPlacing(false);
      setStageLabel('idle');
    }
  };

  if (!user) {
    return (
      <div className="max-w-md mx-auto py-20 text-center space-y-4">
        <h1 className="font-display font-extrabold text-2xl">Sign in to checkout</h1>
        <Link to="/login" className="inline-block px-6 py-3 rounded-full bg-dark-green text-white font-bold text-sm">
          Sign In
        </Link>
      </div>
    );
  }

  if (!cart || cart.items.length === 0) {
    return (
      <div className="max-w-md mx-auto py-20 text-center space-y-4">
        <h1 className="font-display font-extrabold text-2xl">Cart is empty</h1>
        <Link to="/restaurants" className="inline-block px-6 py-3 rounded-full bg-dark-green text-white font-bold text-sm">
          Browse Restaurants
        </Link>
      </div>
    );
  }

  const displayedItems = preview ? preview.items : cart.items;
  const displayedSubtotal = preview ? preview.subtotal : cart.subtotal;
  const displayedDeliveryFee = preview ? preview.delivery_fee : cart.delivery_fee;
  const displayedPlatformFee = preview ? preview.platform_fee : cart.platform_fee;
  const displayedTax = preview ? preview.tax : cart.tax;
  const displayedTotal = preview ? preview.total_amount : cart.total_amount;

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      <div>
        <h1 className="font-display font-extrabold text-3xl">Checkout &amp; Confirmation</h1>
        <p className="text-sm text-charcoal/70 dark:text-white/70 mt-1">
          Every order requires a server-side preview followed by your explicit persistent approval before placement.
        </p>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-2xl bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-700/40 px-5 py-3.5 text-sm font-semibold text-red-700 dark:text-red-200"
        >
          {errorMsg}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-5 gap-6">
        <div className="md:col-span-3 space-y-4">
          <div className="bg-white dark:bg-[#16201B] rounded-2xl p-5 border border-forest/10 space-y-3">
            <h2 className="font-bold text-base flex items-center gap-2">
              <MapPin className="w-4 h-4 text-brand-orange" /> Delivery Address
              {restaurantCity && (
                <span className="ml-auto text-[11px] font-semibold text-forest dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-900/30 px-2.5 py-0.5 rounded-full">
                  Delivers in {restaurantCity}
                </span>
              )}
            </h2>
            {eligibleAddresses.length === 0 ? (
              <div className="space-y-3">
                <div className="rounded-xl bg-amber-50 dark:bg-amber-900/30 border border-amber-300 dark:border-amber-700/40 p-3.5 text-xs text-amber-900 dark:text-amber-100 space-y-2">
                  <p className="font-bold flex items-center gap-1.5">
                    <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
                    No saved address in {restaurantCity || 'this restaurant\'s city'}
                  </p>
                  <p className="opacity-90 leading-relaxed">
                    <strong>{cart.restaurant_name}</strong> only delivers within{' '}
                    <strong>{restaurantCity}</strong>. Please add a delivery address in {restaurantCity} or browse restaurants in your city.
                  </p>
                  <div className="flex flex-wrap gap-2 pt-1">
                    <Link
                      to="/profile"
                      className="px-3.5 py-1.5 rounded-full bg-dark-green hover:bg-forest text-white font-bold text-[11px]"
                    >
                      Add Address in {restaurantCity}
                    </Link>
                    <Link
                      to="/restaurants"
                      className="px-3.5 py-1.5 rounded-full border border-forest/20 bg-white dark:bg-[#16201B] text-charcoal dark:text-white font-bold text-[11px]"
                    >
                      Browse Local Restaurants
                    </Link>
                  </div>
                </div>
                {ineligibleAddresses.length > 0 && (
                  <div className="space-y-1.5 opacity-60">
                    <p className="text-[11px] font-semibold text-charcoal/60 dark:text-white/60">
                      Other saved addresses (outside {restaurantCity})
                    </p>
                    {ineligibleAddresses.map((addr) => (
                      <div
                        key={addr.id}
                        className="flex items-start justify-between gap-2 p-2.5 rounded-xl border border-dashed border-forest/15 text-xs"
                      >
                        <div>
                          <p className="font-bold">{addr.label}</p>
                          <p className="opacity-75">
                            {addr.line1}, {addr.city} {addr.pincode || ''}
                          </p>
                        </div>
                        <span className="shrink-0 px-2 py-0.5 rounded-full bg-red-100 text-red-700 text-[10px] font-bold">
                          Outside {restaurantCity}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-2">
                {eligibleAddresses.map((addr) => (
                  <label
                    key={addr.id}
                    className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer text-sm ${
                      selectedAddressId === addr.id
                        ? 'border-dark-green bg-emerald-50/50 dark:bg-emerald-900/20'
                        : 'border-forest/10'
                    }`}
                  >
                    <input
                      type="radio"
                      name="addr"
                      checked={selectedAddressId === addr.id}
                      disabled={placing}
                      onChange={() => {
                        setSelectedAddressId(addr.id);
                        setPreview(null);
                        setHvConfirmed(false);
                        setErrorMsg(null);
                      }}
                      className="mt-1 accent-forest"
                    />
                    <div>
                      <p className="font-bold">{addr.label}</p>
                      <p className="text-xs opacity-75">
                        {addr.line1}, {addr.city} {addr.pincode || ''}
                      </p>
                    </div>
                  </label>
                ))}
                {ineligibleAddresses.length > 0 && (
                  <div className="pt-2 space-y-1.5 opacity-60">
                    <p className="text-[11px] font-semibold text-charcoal/60 dark:text-white/60">
                      Unavailable for {cart.restaurant_name} (outside {restaurantCity})
                    </p>
                    {ineligibleAddresses.map((addr) => (
                      <div
                        key={addr.id}
                        className="flex items-start justify-between gap-2 p-2.5 rounded-xl border border-dashed border-forest/15 text-xs"
                      >
                        <div>
                          <p className="font-bold">{addr.label}</p>
                          <p className="opacity-75">
                            {addr.line1}, {addr.city} {addr.pincode || ''}
                          </p>
                        </div>
                        <span className="shrink-0 px-2 py-0.5 rounded-full bg-red-100 text-red-700 text-[10px] font-bold">
                          Outside {restaurantCity}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="bg-white dark:bg-[#16201B] rounded-2xl p-5 border border-forest/10 space-y-2">
            <label className="text-sm font-bold block">Delivery Instructions (Optional)</label>
            <textarea
              rows={2}
              value={notes}
              disabled={placing}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Ring the doorbell, leave with security..."
              className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3 py-2 text-sm outline-none disabled:opacity-60"
            />
          </div>

          {preview?.delivery_address && (
            <div className="bg-white dark:bg-[#16201B] rounded-2xl p-5 border border-forest/10 space-y-1 text-xs">
              <p className="font-bold text-sm">Verified Delivery Snapshot</p>
              <p className="font-semibold">{preview.delivery_address.label}</p>
              <p className="opacity-75">
                {preview.delivery_address.line1}, {preview.delivery_address.city}{' '}
                {preview.delivery_address.pincode || ''}
              </p>
              <p className="opacity-70">
                Distance: {preview.distance_km} km • Prep {preview.prep_minutes}m + Travel {preview.travel_minutes}m = ETA ~{preview.eta_minutes} mins
              </p>
            </div>
          )}
        </div>

        <div className="md:col-span-2 bg-white dark:bg-[#16201B] rounded-2xl p-5 border border-forest/10 shadow-card h-fit space-y-3 text-sm">
          <h2 className="font-display font-extrabold text-lg">
            {preview ? preview.restaurant_name : cart.restaurant_name}
          </h2>
          <div className="space-y-1.5 text-xs">
            {displayedItems.map((i) => (
              <div key={i.dish_id} className="flex justify-between">
                <span>
                  {i.quantity}× {i.dish_name}
                </span>
                <span className="font-semibold">₹{i.line_total}</span>
              </div>
            ))}
          </div>

          <div className="border-t border-black/10 dark:border-white/10 pt-2 space-y-1 text-xs">
            <div className="flex justify-between">
              <span className="opacity-70">Subtotal</span>
              <span>₹{displayedSubtotal}</span>
            </div>
            <div className="flex justify-between">
              <span className="opacity-70">Delivery fee</span>
              <span>₹{displayedDeliveryFee}</span>
            </div>
            <div className="flex justify-between">
              <span className="opacity-70">Platform fee</span>
              <span>₹{displayedPlatformFee}</span>
            </div>
            <div className="flex justify-between">
              <span className="opacity-70">GST</span>
              <span>₹{displayedTax}</span>
            </div>
          </div>

          <div className="flex justify-between text-base font-extrabold pt-2 border-t border-black/10 dark:border-white/10">
            <span>Final Total</span>
            <span>₹{displayedTotal}</span>
          </div>

          {!preview ? (
            <button
              onClick={generatePreview}
              disabled={loadingPreview || eligibleAddresses.length === 0 || !selectedAddressId}
              className="w-full py-3 rounded-full bg-dark-green hover:bg-forest text-white font-bold text-sm transition-colors disabled:opacity-45 disabled:cursor-not-allowed"
            >
              {loadingPreview
                ? 'Generating Preview...'
                : eligibleAddresses.length === 0
                ? `Add ${restaurantCity || 'Local'} Address to Continue`
                : '1. Generate Order Preview'}
            </button>
          ) : (
            <div className="space-y-3 pt-2">
              <div
                className={`rounded-xl p-3 text-xs space-y-1 border ${
                  isExpired
                    ? 'bg-red-50 dark:bg-red-900/30 border-red-300 text-red-800 dark:text-red-200'
                    : 'bg-emerald-50 dark:bg-emerald-900/30 border-fresh-green/30'
                }`}
              >
                <p className="font-bold flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4" />
                  {isExpired ? 'Preview Expired' : 'Confirmation Ready'}
                </p>
                <p className="font-mono text-[11px] break-all">{preview.confirmation_id}</p>
                <p className="flex items-center gap-1 opacity-75">
                  <Clock className="w-3 h-3" /> ETA ~{preview.eta_minutes} mins (prep {preview.prep_minutes}m + travel {preview.travel_minutes}m)
                </p>
                <p className="opacity-75">
                  Expires at: {new Date(preview.expires_at).toLocaleTimeString()}
                </p>
              </div>

              {preview.budget_warning && (
                <div className="rounded-xl bg-amber-50 dark:bg-amber-900/30 border border-amber-300 p-2.5 text-xs text-amber-800 dark:text-amber-100">
                  {preview.budget_warning}
                </div>
              )}

              {preview.requires_high_value_confirm && (
                <label className="flex items-start gap-2 rounded-xl bg-amber-50 dark:bg-amber-900/30 border border-amber-300 p-3 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={hvConfirmed}
                    disabled={placing || isExpired}
                    onChange={(e) => setHvConfirmed(e.target.checked)}
                    className="mt-0.5 accent-amber-600"
                  />
                  <span className="font-semibold text-amber-900 dark:text-amber-100">
                    <AlertTriangle className="w-3.5 h-3.5 inline mr-1" />
                    I separately approve this high-value order exceeding ₹2,000 (₹{preview.total_amount}).
                  </span>
                </label>
              )}

              {isExpired ? (
                <button
                  onClick={generatePreview}
                  disabled={loadingPreview}
                  className="w-full py-3 rounded-full bg-dark-green hover:bg-forest text-white font-bold text-sm transition-colors disabled:opacity-50"
                >
                  {loadingPreview ? 'Refreshing Preview...' : 'Refresh Expired Preview'}
                </button>
              ) : (
                <button
                  onClick={handleConfirmAndPlaceOrder}
                  disabled={placing || (preview.requires_high_value_confirm && !hvConfirmed)}
                  className="w-full py-3 rounded-full bg-fresh-green hover:bg-forest text-white font-bold text-sm flex items-center justify-center gap-2 transition-colors disabled:opacity-45"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  {stageLabel === 'approving'
                    ? 'Recording Approval...'
                    : stageLabel === 'placing'
                    ? 'Placing Order...'
                    : '2. Approve & Place Order'}
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
