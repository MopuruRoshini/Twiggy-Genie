import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  Bot,
  ChevronDown,
  ChevronUp,
  Clock,
  MessageSquarePlus,
  Package,
  Send,
  ShieldCheck,
  ShoppingBag,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  User as UserIcon,
  UtensilsCrossed,
  Wrench,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { SUGGESTED_PROMPTS, useGenieChat } from '../context/GenieChatContext';
import { BrandLogo, TwiggyGenieIcon } from '../components/BrandLogo';
import { DishImage } from '../components/DishImage';
import { resolveDishImage } from '../utils/dishImages';
import { ChatMarkdown } from '../components/ChatMarkdown';

export const GeniePage: React.FC = () => {
  const { user, loading: authLoading } = useAuth();
  const { cart, updateQuantity, removeItem } = useCart();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const {
    agentStatus,
    conversations,
    activeConvId,
    messages,
    input,
    setInput,
    sending,
    streamingText,
    liveTrace,
    errorBanner,
    setErrorBanner,
    lastFailedMessage,
    retryLastMessage,
    sendMessage: sendChatMessage,
    loadConversation,
    startNewChat,
    deleteConversation,
  } = useGenieChat();

  const [expandedTrace, setExpandedTrace] = useState<Record<string, boolean>>({});
  const [mobileCartOpen, setMobileCartOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const q = params.get('q');
    if (q) setInput(q);
  }, [params, setInput]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, liveTrace, streamingText, sending]);

  const deleteConv = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await deleteConversation(id);
  };

  const sendMessage = async (textOverride?: string) => {
    if (!user) {
      navigate('/login');
      return;
    }
    await sendChatMessage(textOverride);
  };

  if (authLoading) {
    return <div className="p-16 text-center opacity-60">Loading Genie AI workspace...</div>;
  }

  return (
    <div className="h-[calc(100vh-72px)] bg-cream dark:bg-[#0E1512] flex overflow-hidden">
      {/* LEFT SIDEBAR */}
      <aside className="hidden lg:flex flex-col w-[260px] shrink-0 bg-white dark:bg-[#131C18] border-r border-forest/10 dark:border-white/10 p-4 gap-4">
        <Link to="/" className="px-1">
          <BrandLogo compact />
        </Link>

        <button
          onClick={startNewChat}
          className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-full bg-dark-green hover:bg-forest text-white text-sm font-bold shadow-sm transition-colors"
        >
          <MessageSquarePlus className="w-4 h-4" /> New Conversation
        </button>

        <div className="flex-1 overflow-y-auto space-y-1">
          <p className="text-[11px] font-bold uppercase tracking-wider text-charcoal/50 dark:text-white/45 px-2 mb-1.5">
            History
          </p>
          {!user ? (
            <p className="text-xs text-charcoal/60 dark:text-white/60 px-2">Sign in to save conversation history.</p>
          ) : conversations.length === 0 ? (
            <p className="text-xs text-charcoal/50 dark:text-white/50 px-2">No past chats yet.</p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                onClick={() => loadConversation(c.id)}
                className={`group flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-xs font-semibold cursor-pointer transition-colors ${
                  activeConvId === c.id
                    ? 'bg-emerald-50 dark:bg-emerald-900/30 text-forest dark:text-emerald-200'
                    : 'hover:bg-cream dark:hover:bg-white/5 text-charcoal/80 dark:text-white/80'
                }`}
              >
                <span className="truncate">{c.title}</span>
                <button
                  onClick={(e) => deleteConv(c.id, e)}
                  className="opacity-0 group-hover:opacity-100 text-red-500 hover:text-red-700"
                  aria-label="Delete conversation"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))
          )}
        </div>

        <nav className="pt-3 border-t border-black/5 dark:border-white/10 space-y-1 text-xs font-semibold">
          <Link to="/restaurants" className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-cream dark:hover:bg-white/5">
            <UtensilsCrossed className="w-4 h-4 text-forest dark:text-emerald-300" /> Restaurants
          </Link>
          <Link to="/orders" className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-cream dark:hover:bg-white/5">
            <Package className="w-4 h-4 text-forest dark:text-emerald-300" /> Orders
          </Link>
          <Link to="/preferences" className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-cream dark:hover:bg-white/5">
            <SlidersHorizontal className="w-4 h-4 text-forest dark:text-emerald-300" /> Preferences
          </Link>
          <Link to="/profile" className="flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-cream dark:hover:bg-white/5">
            <UserIcon className="w-4 h-4 text-forest dark:text-emerald-300" /> Profile
          </Link>
        </nav>
      </aside>

      {/* MAIN CHAT PANEL */}
      <main className="flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <div className="px-4 sm:px-6 py-3 bg-white/80 dark:bg-[#131C18]/80 border-b border-forest/10 dark:border-white/10 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <TwiggyGenieIcon className="w-7 h-7" />
            <div>
              <h1 className="font-display font-extrabold text-sm sm:text-base leading-tight">Twiggy Genie AI Workspace</h1>
              <p className="text-[11px] text-charcoal/60 dark:text-white/60 flex items-center gap-1.5">
                <ShieldCheck className="w-3 h-3 text-fresh-green" />
                {agentStatus
                  ? agentStatus.configured
                    ? `Gemini ${agentStatus.model} • Connected to MCP tools`
                    : `Gemini API key not configured (GEMINI_API_KEY missing)`
                  : 'Checking agent status...'}
              </p>
            </div>
          </div>
          <button
            onClick={() => setMobileCartOpen(true)}
            className="xl:hidden inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-dark-green text-white text-xs font-bold"
          >
            <ShoppingBag className="w-3.5 h-3.5" /> {cart?.item_count || 0}
          </button>
        </div>

        {/* Status warning when GEMINI_API_KEY isn't set (ZERO fake fallback!) */}
        {agentStatus && !agentStatus.configured && (
          <div className="mx-4 sm:mx-6 mt-3 rounded-2xl bg-amber-50 dark:bg-amber-900/30 border border-amber-300 dark:border-amber-700/40 px-4 py-3 text-xs text-amber-900 dark:text-amber-100 flex items-start gap-2.5">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
            <div>
              <p className="font-bold">Live Gemini API Key Required</p>
              <p className="mt-0.5 opacity-90">
                Set <code className="font-mono bg-amber-100 dark:bg-black/30 px-1 rounded">GEMINI_API_KEY</code> in <code className="font-mono">backend/.env</code> to enable live Gemini AI responses. Per the zero-mock policy, no simulated AI replies are used. Meanwhile, all REST APIs, real cart, checkout, tracking, and the authenticated <code className="font-mono">/mcp</code> server are live and ready!
              </p>
            </div>
          </div>
        )}

        {errorBanner && (
          <div className="mx-4 sm:mx-6 mt-3 rounded-2xl bg-red-50 dark:bg-red-900/30 border border-red-200 px-4 py-3 text-xs font-semibold text-red-700 dark:text-red-200 flex items-center justify-between gap-2">
            <span>{errorBanner}</span>
            <div className="flex items-center gap-2 shrink-0">
              {lastFailedMessage && !sending && (
                <button
                  type="button"
                  onClick={() => retryLastMessage()}
                  className="px-3 py-1 rounded-full bg-red-600 text-white font-bold text-[11px] hover:bg-red-700"
                >
                  Retry
                </button>
              )}
              <button type="button" onClick={() => setErrorBanner(null)} aria-label="Dismiss error">
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-5 space-y-5">
          {!user ? (
            <div className="max-w-md mx-auto mt-16 text-center bg-white dark:bg-[#16201B] rounded-3xl p-8 shadow-soft border border-forest/10 space-y-4">
              <TwiggyGenieIcon className="w-12 h-12 mx-auto" />
              <h2 className="font-display font-extrabold text-xl">Sign in to order with Genie</h2>
              <p className="text-sm text-charcoal/70 dark:text-white/70">
                Your dietary profile, allergen guardrails, persistent cart, and conversation history are isolated per authenticated account.
              </p>
              <div className="flex gap-3 justify-center pt-2">
                <Link to="/login" className="px-6 py-2.5 rounded-full bg-dark-green text-white text-sm font-bold">Sign In</Link>
                <Link to="/signup" className="px-6 py-2.5 rounded-full border border-forest/20 text-sm font-bold">Create Account</Link>
              </div>
            </div>
          ) : messages.length === 0 ? (
            <div className="max-w-2xl mx-auto mt-8 text-center space-y-5">
              <div className="w-14 h-14 mx-auto rounded-2xl bg-white dark:bg-[#16201B] shadow-soft border border-forest/10 flex items-center justify-center">
                <TwiggyGenieIcon className="w-9 h-9" />
              </div>
              <div className="space-y-1.5">
                <h2 className="font-display font-extrabold text-2xl text-charcoal dark:text-white">
                  What are you craving, {user.full_name.split(' ')[0]}?
                </h2>
                <p className="text-sm text-charcoal/70 dark:text-white/70">
                  Active guardrails: <span className="font-bold text-forest dark:text-emerald-300 uppercase">{user.profile.diet}</span>
                  {user.profile.allergens.length > 0 && ` • No ${user.profile.allergens.join(', ')}`}
                  {` • ${user.profile.city}`}
                  {user.profile.default_budget ? ` • Budget ₹${user.profile.default_budget}` : ''}
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-2 pt-2">
                {SUGGESTED_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    onClick={() => sendMessage(prompt)}
                    className="px-4 py-2 rounded-full bg-white dark:bg-[#16201B] hover:bg-dark-green hover:text-white border border-forest/15 text-xs font-semibold transition-all shadow-sm"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex gap-3 max-w-3xl ${msg.role === 'user' ? 'ml-auto justify-end' : 'mr-auto'}`}
              >
                {msg.role !== 'user' && (
                  <span className="w-8 h-8 rounded-full bg-white dark:bg-[#16201B] border border-forest/15 flex items-center justify-center shrink-0 mt-1">
                    <Bot className="w-4 h-4 text-forest dark:text-emerald-300" />
                  </span>
                )}
                <div className={`space-y-2.5 ${msg.role === 'user' ? 'max-w-[82%]' : 'flex-1 min-w-0'}`}>
                  <div
                    className={`rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm ${
                      msg.role === 'user'
                        ? 'bg-dark-green text-white rounded-tr-sm whitespace-pre-wrap break-words'
                        : 'bg-white dark:bg-[#16201B] border border-forest/10 text-charcoal dark:text-white rounded-tl-sm overflow-x-auto'
                    }`}
                  >
                    {msg.role === 'user' ? (
                      msg.content
                    ) : (
                      <ChatMarkdown content={msg.content} />
                    )}
                  </div>

                  {/* Tool Execution Trace */}
                  {msg.tool_trace && msg.tool_trace.length > 0 && (
                    <div className="rounded-2xl bg-cream-dark/70 dark:bg-[#131C18] border border-forest/10 overflow-hidden text-xs">
                      <button
                        onClick={() => setExpandedTrace((p) => ({ ...p, [msg.id]: !p[msg.id] }))}
                        className="w-full px-3.5 py-2 flex items-center justify-between font-bold text-forest dark:text-emerald-300"
                      >
                        <span className="inline-flex items-center gap-1.5">
                          <Wrench className="w-3.5 h-3.5" />
                          {msg.tool_trace.length} MCP tool call{msg.tool_trace.length > 1 ? 's' : ''}
                          {msg.metadata?.metrics?.latency_ms ? ` • ${msg.metadata.metrics.latency_ms} ms` : ''}
                        </span>
                        {expandedTrace[msg.id] ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                      </button>
                      {expandedTrace[msg.id] && (
                        <div className="px-3.5 pb-3 space-y-1.5 border-t border-forest/10 pt-2">
                          {msg.tool_trace.map((t, idx) => (
                            <div key={idx} className="font-mono text-[11px] flex items-start justify-between gap-2">
                              <span className={t.ok ? 'text-fresh-green' : 'text-red-500'}>
                                {t.ok ? '✓' : '✕'} {t.tool}({JSON.stringify(t.args)})
                                {t.error ? ` → ${t.error}` : ''}
                              </span>
                              <span className="opacity-50 shrink-0">{t.duration_ms}ms</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Recommended Dish Cards with Real Photographs */}
                  {msg.metadata?.recommended_dishes && msg.metadata.recommended_dishes.length > 0 && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      {msg.metadata.recommended_dishes.slice(0, 6).map((dish: any) => (
                        <Link
                          key={dish.id || dish.name}
                          to={dish.id ? `/dishes/${dish.id}` : `/restaurants/${dish.restaurant_id}`}
                          className="flex items-center gap-3 rounded-2xl bg-white dark:bg-[#16201B] border border-forest/10 hover:border-forest/30 p-2.5 shadow-sm transition-colors"
                        >
                          <DishImage
                            src={resolveDishImage(dish.id, dish.image_url)}
                            alt={dish.name}
                            vegType={dish.veg_type}
                            compact
                            className="w-16 h-16 rounded-xl shrink-0"
                          />
                          <div className="min-w-0 flex-1 space-y-0.5 leading-tight">
                            <p className="text-xs font-bold text-charcoal dark:text-white truncate">{dish.name}</p>
                            <p className="text-[11px] text-charcoal/60 dark:text-white/60 truncate">
                              {dish.restaurant_name}
                              {dish.restaurant_rating ? ` • ${dish.restaurant_rating}★` : ''}
                              {dish.eta_minutes ? ` • ${dish.eta_minutes}m ETA` : ''}
                            </p>
                            <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                              <span className="text-xs font-extrabold text-forest dark:text-emerald-300">
                                ₹{dish.price}
                              </span>
                              {dish.total_amount && (
                                <span className="text-[10px] font-semibold text-charcoal/70 dark:text-white/70">
                                  Total ₹{dish.total_amount}
                                </span>
                              )}
                              {dish.jain_friendly === true && (
                                <span className="px-1.5 py-0.5 rounded-full bg-amber-100 text-amber-800 text-[9px] font-bold">
                                  Jain Verified
                                </span>
                              )}
                            </div>
                          </div>
                        </Link>
                      ))}
                    </div>
                  )}

                  {/* Order Preview Confirmation Card */}
                  {msg.metadata?.preview && (
                    <div className="rounded-2xl bg-white dark:bg-[#16201B] border-2 border-fresh-green/40 p-4 space-y-2 shadow-soft text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-sm text-forest dark:text-emerald-300">Order Preview Ready</span>
                        <span className="font-mono text-[11px] opacity-70">{msg.metadata.preview.confirmation_id}</span>
                      </div>
                      <p className="font-semibold">
                        {msg.metadata.preview.restaurant_name} • Total ₹{msg.metadata.preview.total_amount} • ETA ~{msg.metadata.preview.eta_minutes}m
                      </p>
                      {msg.metadata.preview.requires_high_value_confirm && (
                        <p className="text-amber-700 font-bold">
                          ⚠ High-value order (&gt; ₹2,000): explicit secondary confirmation required.
                        </p>
                      )}
                      <div className="flex gap-2 pt-1">
                        <Link
                          to="/checkout"
                          className="px-4 py-1.5 rounded-full bg-dark-green text-white font-bold"
                        >
                          Review &amp; Approve on Checkout
                        </Link>
                      </div>
                    </div>
                  )}

                  {/* Placed Order Shortcut */}
                  {msg.metadata?.order && (
                    <div className="rounded-2xl bg-emerald-50 dark:bg-emerald-900/30 border border-fresh-green/30 p-3.5 flex items-center justify-between text-xs">
                      <span className="font-bold text-forest dark:text-emerald-200">
                        Order {msg.metadata.order.id} placed!
                      </span>
                      <Link
                        to={`/track?orderId=${msg.metadata.order.id}`}
                        className="px-3 py-1 rounded-full bg-dark-green text-white font-bold"
                      >
                        Track Live →
                      </Link>
                    </div>
                  )}
                </div>
              </div>
            ))
          )}

          {/* Live streaming text & tool trace indicator */}
          {sending && (
            <div className="flex items-start gap-3 max-w-3xl">
              <span className="w-8 h-8 rounded-full bg-brand-orange/20 flex items-center justify-center shrink-0 mt-1">
                <Sparkles className="w-4 h-4 text-brand-orange animate-pulse" />
              </span>
              <div className="rounded-2xl rounded-tl-sm bg-white dark:bg-[#16201B] border border-forest/10 px-4 py-3 text-sm space-y-2 shadow-sm flex-1 min-w-0">
                {streamingText ? (
                  <div className="space-y-1">
                    <ChatMarkdown content={streamingText} isStreaming />
                    <span
                      aria-label="Streaming response"
                      className="inline-block w-1.5 h-4 bg-forest dark:bg-emerald-300 align-middle animate-pulse"
                    />
                  </div>
                ) : (
                  <p className="text-xs font-bold text-forest dark:text-emerald-300">
                    Genie is thinking...
                  </p>
                )}
                {liveTrace.length > 0 && (
                  <div className="pt-1.5 border-t border-forest/10 space-y-1">
                    {liveTrace.map((t, i) => (
                      <p key={i} className="font-mono text-[11px] opacity-80">
                        {t.ok ? '→' : '✕'} {t.tool}({JSON.stringify(t.args)})
                      </p>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
          className="p-4 bg-white/90 dark:bg-[#131C18]/90 border-t border-forest/10 dark:border-white/10"
        >
          <div className="max-w-3xl mx-auto flex items-center gap-2 bg-cream dark:bg-[#0F1713] border border-forest/15 rounded-full pl-5 pr-2 py-2 shadow-sm">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={sending}
              placeholder="Ask Genie: 'Order spicy veg under ₹300, no peanuts'..."
              className="flex-1 bg-transparent text-sm outline-none text-charcoal dark:text-white placeholder:text-charcoal/45"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="px-4 py-2 rounded-full bg-dark-green hover:bg-forest text-white text-xs font-bold inline-flex items-center gap-1.5 disabled:opacity-40 transition-colors"
            >
              <Send className="w-3.5 h-3.5" /> Send
            </button>
          </div>
        </form>
      </main>

      {/* RIGHT CART PANEL (Desktop) */}
      <aside className="hidden xl:flex flex-col w-[320px] shrink-0 bg-white dark:bg-[#131C18] border-l border-forest/10 dark:border-white/10 p-4">
        <CartDrawerContent cart={cart} updateQuantity={updateQuantity} removeItem={removeItem} />
      </aside>

      {/* Mobile Slide-up Cart */}
      {mobileCartOpen && (
        <div className="xl:hidden fixed inset-0 z-50 bg-charcoal/60 flex items-end" onClick={() => setMobileCartOpen(false)}>
          <div
            className="w-full max-h-[82vh] bg-white dark:bg-[#131C18] rounded-t-3xl p-5 flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex justify-end mb-2">
              <button onClick={() => setMobileCartOpen(false)} className="p-1.5 rounded-full bg-cream dark:bg-white/10">
                <X className="w-4 h-4" />
              </button>
            </div>
            <CartDrawerContent cart={cart} updateQuantity={updateQuantity} removeItem={removeItem} />
          </div>
        </div>
      )}
    </div>
  );
};

const CartDrawerContent: React.FC<{
  cart: any;
  updateQuantity: (dishId: string, qty: number) => void;
  removeItem: (dishId: string) => void;
}> = ({ cart, updateQuantity, removeItem }) => (
  <div className="flex flex-col h-full">
    <div className="flex items-center justify-between pb-3 border-b border-black/5 dark:border-white/10">
      <h2 className="font-display font-extrabold text-base flex items-center gap-2">
        <ShoppingBag className="w-4 h-4 text-forest dark:text-emerald-300" /> Your Cart
      </h2>
      {cart && cart.item_count > 0 && (
        <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-forest text-xs font-bold">
          {cart.item_count} item{cart.item_count > 1 ? 's' : ''}
        </span>
      )}
    </div>

    {!cart || cart.items.length === 0 ? (
      <div className="flex-1 flex flex-col items-center justify-center text-center py-10 space-y-2 opacity-65">
        <ShoppingBag className="w-10 h-10 text-forest/40" />
        <p className="text-sm font-bold">Cart is empty</p>
        <p className="text-xs">Ask Genie or add dishes from any open restaurant.</p>
      </div>
    ) : (
      <>
        <div className="py-2.5 text-xs font-bold text-forest dark:text-emerald-300 flex items-center justify-between">
          <span className="truncate">{cart.restaurant_name}</span>
          {cart.eta_minutes && (
            <span className="inline-flex items-center gap-1 text-charcoal/65 dark:text-white/65 shrink-0">
              <Clock className="w-3 h-3" /> {cart.eta_minutes}m
            </span>
          )}
        </div>

        <div className="flex-1 overflow-y-auto space-y-3 pr-1">
          {cart.items.map((item: any) => (
            <div key={item.dish_id} className="flex gap-2.5 p-2.5 rounded-2xl bg-cream/70 dark:bg-[#0F1713] border border-forest/10">
              <DishImage
                src={resolveDishImage(item.dish_id, item.image_url)}
                alt={item.dish_name}
                compact
                className="w-12 h-12 rounded-xl shrink-0"
              />
              <div className="flex-1 min-w-0">
                <p className="text-xs font-bold truncate">{item.dish_name}</p>
                <p className="text-[11px] font-semibold text-forest dark:text-emerald-300">₹{item.line_total}</p>
                <div className="flex items-center justify-between mt-1.5">
                  <div className="inline-flex items-center rounded-full bg-white dark:bg-[#16201B] border border-forest/15">
                    <button onClick={() => updateQuantity(item.dish_id, item.quantity - 1)} className="px-2 py-0.5 text-xs font-bold">−</button>
                    <span className="px-1.5 text-xs font-bold">{item.quantity}</span>
                    <button onClick={() => updateQuantity(item.dish_id, item.quantity + 1)} className="px-2 py-0.5 text-xs font-bold">+</button>
                  </div>
                  <button onClick={() => removeItem(item.dish_id)} className="text-red-500 hover:text-red-700" aria-label="Remove item">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>

        <div className="pt-3 mt-3 border-t border-black/5 dark:border-white/10 space-y-1.5 text-xs">
          <div className="flex justify-between"><span className="opacity-70">Subtotal</span><span className="font-semibold">₹{cart.subtotal}</span></div>
          <div className="flex justify-between"><span className="opacity-70">Delivery</span><span className="font-semibold">{cart.delivery_fee === 0 ? 'FREE' : `₹${cart.delivery_fee}`}</span></div>
          <div className="flex justify-between"><span className="opacity-70">Tax &amp; Fees</span><span className="font-semibold">₹{cart.tax + cart.platform_fee}</span></div>
          <div className="flex justify-between text-sm font-extrabold pt-1.5 border-t border-black/5 dark:border-white/10">
            <span>Total</span><span>₹{cart.total_amount}</span>
          </div>
          {cart.requires_high_value_confirm && (
            <p className="text-[11px] font-bold text-amber-600 pt-1">⚠ High-value confirmation required (&gt; ₹2,000)</p>
          )}
          <Link
            to="/checkout"
            className="mt-2 w-full py-2.5 rounded-full bg-dark-green hover:bg-forest text-white text-sm font-bold flex items-center justify-center transition-colors"
          >
            Review Order →
          </Link>
        </div>
      </>
    )}
  </div>
);
