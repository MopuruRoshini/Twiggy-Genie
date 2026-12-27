import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  Maximize2,
  MessageSquarePlus,
  Minimize2,
  Send,
  ShoppingBag,
  Sparkles,
  Trash2,
  Wrench,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { SUGGESTED_PROMPTS, useGenieChat } from '../context/GenieChatContext';
import { TwiggyGenieIcon } from './BrandLogo';
import { DishImage } from './DishImage';
import { resolveDishImage } from '../utils/dishImages';
import { ChatMarkdown } from './ChatMarkdown';

/**
 * Shared Genie AI floating chat widget.
 * States:
 *   - 'minimized' (default): unobtrusive bottom-right launcher with purple Twiggy Genie icon
 *   - 'expanded': compact 368x490px floating panel (responsive on mobile)
 *   - 'maximized': near-full-screen overlay with conversation history sidebar
 * Uses real Gemini SSE streaming via GenieChatContext and preserves conversation across resizes.
 */
export const GenieChatWidget: React.FC = () => {
  const { user } = useAuth();
  const { cart } = useCart();
  const navigate = useNavigate();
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
    widgetMode,
    openCompact,
    maximize,
    minimize,
    sendMessage,
    loadConversation,
    startNewChat,
    deleteConversation,
  } = useGenieChat();

  const [expandedTrace, setExpandedTrace] = useState<Record<string, boolean>>({});
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (widgetMode !== 'minimized') {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, liveTrace, streamingText, sending, widgetMode]);

  useEffect(() => {
    if (widgetMode !== 'minimized') {
      const t = setTimeout(() => inputRef.current?.focus(), 160);
      return () => clearTimeout(t);
    }
  }, [widgetMode]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && widgetMode === 'maximized') {
        openCompact();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [widgetMode, openCompact]);

  const handleSend = async (e?: React.FormEvent, textOverride?: string) => {
    e?.preventDefault();
    if (!user) {
      minimize();
      navigate('/login');
      return;
    }
    await sendMessage(textOverride);
  };

  const isMaximized = widgetMode === 'maximized';

  const statusText = agentStatus
    ? agentStatus.configured
      ? `Online • ${agentStatus.model}`
      : 'API key required'
    : 'Connecting...';

  return (
    <>
      {/* Minimized Floating Launcher (Default) */}
      <AnimatePresence>
        {widgetMode === 'minimized' && (
          <motion.button
            key="genie-launcher"
            type="button"
            initial={{ opacity: 0, scale: 0.85, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.85, y: 12 }}
            transition={{ duration: 0.2 }}
            onClick={openCompact}
            aria-label="Open Twiggy Genie AI Assistant"
            className="fixed bottom-4 right-4 sm:bottom-5 sm:right-5 z-40 inline-flex items-center gap-2.5 p-2 sm:pl-2 sm:pr-4 rounded-full bg-white dark:bg-[#16201B] border border-forest/15 dark:border-white/15 shadow-floating hover:scale-[1.03] active:scale-[0.98] transition-transform"
          >
            <span className="relative flex items-center justify-center">
              <TwiggyGenieIcon className="w-10 h-10" />
              <span
                className={`absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full border-2 border-white dark:border-[#16201B] ${
                  agentStatus?.configured ? 'bg-fresh-green' : 'bg-amber-400'
                }`}
              />
            </span>
            <span className="hidden sm:flex flex-col items-start leading-tight pr-0.5">
              <span className="text-[13px] font-extrabold text-charcoal dark:text-white">Ask Genie</span>
              <span className="text-[10px] font-medium text-charcoal/55 dark:text-white/55">AI Assistant</span>
            </span>
          </motion.button>
        )}
      </AnimatePresence>

      {/* Backdrop only in maximized mode */}
      <AnimatePresence>
        {isMaximized && (
          <motion.div
            key="genie-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            onClick={openCompact}
            className="fixed inset-0 z-40 bg-charcoal/45 backdrop-blur-[2px]"
          />
        )}
      </AnimatePresence>

      {/* Expanded Compact Panel OR Maximized Overlay */}
      <AnimatePresence>
        {widgetMode !== 'minimized' && (
          <motion.section
            key="genie-panel"
            role="dialog"
            aria-label="Twiggy Genie AI Chat"
            initial={{ opacity: 0, scale: 0.94, y: 16 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.94, y: 16 }}
            transition={{ duration: 0.22, ease: 'easeOut' }}
            className={
              isMaximized
                ? 'fixed inset-3 sm:inset-6 z-50 flex overflow-hidden rounded-3xl bg-white dark:bg-[#141D19] border border-forest/15 dark:border-white/10 shadow-floating'
                : 'fixed bottom-3 right-3 sm:bottom-5 sm:right-5 z-50 w-[calc(100vw-1.5rem)] sm:w-[368px] h-[min(490px,calc(100vh-5.5rem))] flex flex-col overflow-hidden rounded-3xl bg-white dark:bg-[#141D19] border border-forest/15 dark:border-white/10 shadow-floating'
            }
          >
            {/* Sidebar shown ONLY when maximized on md+ screens */}
            {isMaximized && (
              <aside className="hidden md:flex flex-col w-64 shrink-0 bg-cream/70 dark:bg-[#101814] border-r border-forest/10 dark:border-white/10 p-4 gap-3">
                <div className="flex items-center gap-2.5 px-1">
                  <TwiggyGenieIcon className="w-8 h-8 shrink-0" />
                  <div className="leading-tight">
                    <p className="font-display font-extrabold text-sm text-charcoal dark:text-white">Twiggy Genie</p>
                    <p className="text-[11px] text-charcoal/60 dark:text-white/60">MCP AI Ordering</p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={startNewChat}
                  className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-3 rounded-full bg-dark-green hover:bg-forest text-white text-xs font-bold transition-colors"
                >
                  <MessageSquarePlus className="w-4 h-4" /> New Chat
                </button>

                <div className="flex-1 overflow-y-auto space-y-1">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-charcoal/50 dark:text-white/45 px-2 py-1">
                    Conversations
                  </p>
                  {!user ? (
                    <p className="text-xs text-charcoal/60 dark:text-white/60 px-2">Sign in to view saved chats.</p>
                  ) : conversations.length === 0 ? (
                    <p className="text-xs text-charcoal/50 dark:text-white/50 px-2">No saved chats yet.</p>
                  ) : (
                    conversations.map((c) => (
                      <div
                        key={c.id}
                        onClick={() => loadConversation(c.id)}
                        className={`group flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-xs font-semibold cursor-pointer transition-colors ${
                          activeConvId === c.id
                            ? 'bg-emerald-100/80 dark:bg-emerald-900/35 text-forest dark:text-emerald-200'
                            : 'hover:bg-white dark:hover:bg-white/5 text-charcoal/80 dark:text-white/80'
                        }`}
                      >
                        <span className="truncate">{c.title}</span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            deleteConversation(c.id);
                          }}
                          aria-label="Delete conversation"
                          className="opacity-0 group-hover:opacity-100 text-red-500 hover:text-red-700 shrink-0"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ))
                  )}
                </div>

                {cart && cart.item_count > 0 && (
                  <Link
                    to="/checkout"
                    onClick={minimize}
                    className="flex items-center justify-between px-3.5 py-2.5 rounded-2xl bg-dark-green text-white text-xs font-bold hover:bg-forest transition-colors"
                  >
                    <span className="inline-flex items-center gap-1.5">
                      <ShoppingBag className="w-3.5 h-3.5 text-brand-orange" />
                      {cart.item_count} item{cart.item_count > 1 ? 's' : ''}
                    </span>
                    <span>₹{cart.total_amount} →</span>
                  </Link>
                )}
              </aside>
            )}

            {/* Main Chat Area */}
            <div className="flex-1 flex flex-col min-w-0 h-full">
              {/* Header */}
              <header className="px-4 py-3 border-b border-forest/10 dark:border-white/10 bg-white dark:bg-[#141D19] flex items-center justify-between gap-2 shrink-0">
                <div className="flex items-center gap-2.5 min-w-0">
                  <TwiggyGenieIcon className="w-8 h-8 shrink-0" />
                  <div className="leading-tight min-w-0">
                    <p className="font-display font-extrabold text-sm text-charcoal dark:text-white truncate">
                      Twiggy Genie
                    </p>
                    <p className="text-[11px] font-medium text-charcoal/60 dark:text-white/60 flex items-center gap-1.5 truncate">
                      <span
                        className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                          agentStatus?.configured ? 'bg-fresh-green' : 'bg-amber-400'
                        }`}
                      />
                      <span className="truncate">{statusText}</span>
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-1 shrink-0">
                  {user && (
                    <button
                      type="button"
                      onClick={startNewChat}
                      title="New conversation"
                      aria-label="New conversation"
                      className="w-8 h-8 rounded-lg hover:bg-cream dark:hover:bg-white/10 flex items-center justify-center text-charcoal/70 dark:text-white/70 transition-colors"
                    >
                      <MessageSquarePlus className="w-4 h-4" />
                    </button>
                  )}

                  {isMaximized ? (
                    <button
                      type="button"
                      onClick={openCompact}
                      title="Restore compact panel"
                      aria-label="Restore compact chat panel"
                      className="w-8 h-8 rounded-lg hover:bg-cream dark:hover:bg-white/10 flex items-center justify-center text-charcoal/70 dark:text-white/70 transition-colors"
                    >
                      <Minimize2 className="w-4 h-4" />
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={maximize}
                      title="Maximize chat"
                      aria-label="Maximize chat"
                      className="w-8 h-8 rounded-lg hover:bg-cream dark:hover:bg-white/10 flex items-center justify-center text-charcoal/70 dark:text-white/70 transition-colors"
                    >
                      <Maximize2 className="w-4 h-4" />
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={minimize}
                    title="Close chat (keeps history)"
                    aria-label="Close chat"
                    className="w-8 h-8 rounded-lg hover:bg-cream dark:hover:bg-white/10 flex items-center justify-center text-charcoal/70 dark:text-white/70 transition-colors"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              </header>

              {/* Honest missing GEMINI_API_KEY notice */}
              {agentStatus && !agentStatus.configured && (
                <div className="mx-3 mt-2.5 rounded-xl bg-amber-50 dark:bg-amber-900/30 border border-amber-200 dark:border-amber-700/40 px-3 py-2 text-[11px] text-amber-900 dark:text-amber-100 flex items-start gap-2 shrink-0">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5 text-amber-600" />
                  <p className="leading-snug">
                    <span className="font-bold">GEMINI_API_KEY missing.</span> Live AI replies require a configured key in{' '}
                    <code className="font-mono">backend/.env</code>.
                  </p>
                </div>
              )}

              {errorBanner && (
                <div className="mx-3 mt-2.5 rounded-xl bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-700/40 px-3 py-2 text-[11px] font-medium text-red-700 dark:text-red-200 flex items-center justify-between gap-2 shrink-0">
                  <span className="leading-snug">{errorBanner}</span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {lastFailedMessage && !sending && (
                      <button
                        type="button"
                        onClick={() => retryLastMessage()}
                        className="px-2 py-0.5 rounded-full bg-red-600 text-white font-bold text-[10px] hover:bg-red-700"
                      >
                        Retry
                      </button>
                    )}
                    <button type="button" onClick={() => setErrorBanner(null)} aria-label="Dismiss error">
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              )}

              {/* Message Feed */}
              <div className="flex-1 overflow-y-auto px-3.5 py-3.5 space-y-3 bg-cream/35 dark:bg-[#0F1713]/50">
                {!user ? (
                  <div className="h-full flex flex-col items-center justify-center text-center px-4 space-y-3">
                    <TwiggyGenieIcon className="w-11 h-11" />
                    <div className="space-y-1">
                      <p className="font-display font-extrabold text-sm text-charcoal dark:text-white">
                        Sign in to chat with Genie
                      </p>
                      <p className="text-xs text-charcoal/65 dark:text-white/65 leading-relaxed">
                        Your diet, allergens, cart, and conversations stay isolated per account.
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <Link
                        to="/login"
                        onClick={minimize}
                        className="px-4 py-2 rounded-full bg-dark-green hover:bg-forest text-white text-xs font-bold"
                      >
                        Sign In
                      </Link>
                      <Link
                        to="/signup"
                        onClick={minimize}
                        className="px-4 py-2 rounded-full border border-forest/20 text-xs font-bold hover:bg-white"
                      >
                        Sign Up
                      </Link>
                    </div>
                  </div>
                ) : messages.length === 0 ? (
                  <div className="py-4 space-y-4">
                    <div className="flex items-start gap-2.5">
                      <TwiggyGenieIcon className="w-6 h-6 shrink-0 mt-0.5" />
                      <div className="rounded-2xl rounded-tl-sm bg-white dark:bg-[#16201B] border border-forest/10 px-3.5 py-2.5 text-xs text-charcoal/85 dark:text-white/85 leading-relaxed shadow-sm">
                        Hi {user.full_name.split(' ')[0]}! Tell me what you&apos;re craving. Active guardrails:{' '}
                        <span className="font-bold text-forest dark:text-emerald-300 uppercase">
                          {user.profile.diet}
                        </span>
                        {user.profile.allergens.length > 0 ? ` • No ${user.profile.allergens.join(', ')}` : ''}
                        {` • ${user.profile.city}`}.
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-1.5 pl-8">
                      {(isMaximized ? SUGGESTED_PROMPTS : SUGGESTED_PROMPTS.slice(0, 4)).map((prompt) => (
                        <button
                          key={prompt}
                          type="button"
                          onClick={() => handleSend(undefined, prompt)}
                          className="px-3 py-1.5 rounded-full bg-white dark:bg-[#16201B] hover:bg-dark-green hover:text-white border border-forest/15 text-[11px] font-semibold transition-colors"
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
                      className={`flex gap-2 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                    >
                      {msg.role !== 'user' && <TwiggyGenieIcon className="w-6 h-6 shrink-0 mt-0.5" />}
                      <div
                        className={`space-y-1.5 min-w-0 ${
                          isMaximized ? 'max-w-[78%]' : 'max-w-[84%]'
                        }`}
                      >
                        <div
                          className={`rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed break-words shadow-sm ${
                            msg.role === 'user'
                              ? 'bg-dark-green text-white rounded-tr-sm whitespace-pre-wrap'
                              : 'bg-white dark:bg-[#16201B] border border-forest/10 text-charcoal dark:text-white rounded-tl-sm overflow-x-auto'
                          }`}
                        >
                          {msg.role === 'user' ? (
                            msg.content
                          ) : (
                            <ChatMarkdown content={msg.content} compact={!isMaximized} />
                          )}
                        </div>

                        {msg.tool_trace && msg.tool_trace.length > 0 && (
                          <div className="rounded-xl bg-cream-dark/80 dark:bg-[#16201B] border border-forest/10 overflow-hidden text-[10px]">
                            <button
                              type="button"
                              onClick={() => setExpandedTrace((p) => ({ ...p, [msg.id]: !p[msg.id] }))}
                              className="w-full px-2.5 py-1.5 flex items-center justify-between font-bold text-forest dark:text-emerald-300"
                            >
                              <span className="inline-flex items-center gap-1">
                                <Wrench className="w-3 h-3" />
                                {msg.tool_trace.length} tool call{msg.tool_trace.length > 1 ? 's' : ''}
                              </span>
                              {expandedTrace[msg.id] ? (
                                <ChevronUp className="w-3 h-3" />
                              ) : (
                                <ChevronDown className="w-3 h-3" />
                              )}
                            </button>
                            {expandedTrace[msg.id] && (
                              <div className="px-2.5 pb-2 pt-1 border-t border-forest/10 space-y-1 font-mono">
                                {msg.tool_trace.map((t, idx) => (
                                  <div key={idx} className="break-all">
                                    <span className={t.ok ? 'text-fresh-green' : 'text-red-500'}>
                                      {t.ok ? '✓' : '✕'} {t.tool}
                                    </span>{' '}
                                    <span className="opacity-60">{t.duration_ms}ms</span>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        )}

                        {msg.metadata?.recommended_dishes && msg.metadata.recommended_dishes.length > 0 && (
                          <div className="grid grid-cols-1 gap-1.5">
                            {msg.metadata.recommended_dishes.slice(0, 4).map((dish: any) => (
                              <Link
                                key={dish.id || dish.name}
                                to={dish.id ? `/dishes/${dish.id}` : `/restaurants/${dish.restaurant_id}`}
                                onClick={minimize}
                                className="flex items-center gap-2.5 rounded-xl bg-white dark:bg-[#16201B] border border-forest/10 hover:border-forest/30 p-2 transition-colors"
                              >
                                <DishImage
                                  src={resolveDishImage(dish.id, dish.image_url)}
                                  alt={dish.name}
                                  vegType={dish.veg_type}
                                  compact
                                  className="w-12 h-12 rounded-lg shrink-0"
                                />
                                <div className="min-w-0 flex-1 leading-tight space-y-0.5">
                                  <p className="text-[11px] font-bold text-charcoal dark:text-white truncate">
                                    {dish.name}
                                  </p>
                                  <p className="text-[10px] text-charcoal/60 dark:text-white/60 truncate">
                                    {dish.restaurant_name}
                                    {dish.restaurant_rating ? ` • ${dish.restaurant_rating}★` : ''}
                                    {dish.eta_minutes ? ` • ${dish.eta_minutes}m` : ''}
                                  </p>
                                  <div className="flex items-center gap-1.5 pt-0.5">
                                    <span className="text-[11px] font-extrabold text-forest dark:text-emerald-300">
                                      ₹{dish.price}
                                      {dish.total_amount ? ` (Total ₹${dish.total_amount})` : ''}
                                    </span>
                                    {dish.jain_friendly === true && (
                                      <span className="px-1.5 py-0.2 rounded-full bg-amber-100 text-amber-800 text-[9px] font-bold">
                                        Jain Verified
                                      </span>
                                    )}
                                  </div>
                                </div>
                              </Link>
                            ))}
                          </div>
                        )}

                        {msg.metadata?.preview && (
                          <div className="rounded-xl bg-white dark:bg-[#16201B] border border-fresh-green/35 p-2.5 text-[11px] space-y-1">
                            <p className="font-bold text-forest dark:text-emerald-300">
                              Preview: {msg.metadata.preview.restaurant_name} • ₹{msg.metadata.preview.total_amount}
                            </p>
                            <Link
                              to="/checkout"
                              onClick={minimize}
                              className="inline-block px-3 py-1 rounded-full bg-dark-green text-white font-bold text-[10px]"
                            >
                              Review &amp; Approve →
                            </Link>
                          </div>
                        )}

                        {msg.metadata?.order && (
                          <div className="rounded-xl bg-emerald-50 dark:bg-emerald-900/30 border border-fresh-green/30 p-2.5 flex items-center justify-between text-[11px]">
                            <span className="font-bold text-forest dark:text-emerald-200">
                              {msg.metadata.order.id}
                            </span>
                            <Link
                              to={`/track?orderId=${msg.metadata.order.id}`}
                              onClick={minimize}
                              className="font-bold text-dark-green dark:text-emerald-300 underline"
                            >
                              Track →
                            </Link>
                          </div>
                        )}
                      </div>
                    </div>
                  ))
                )}

                {sending && (
                  <div className="flex items-start gap-2">
                    <span className="w-6 h-6 rounded-lg bg-brand-orange/15 flex items-center justify-center shrink-0 mt-0.5">
                      <Sparkles className="w-3.5 h-3.5 text-brand-orange animate-pulse" />
                    </span>
                    <div className={`rounded-2xl rounded-tl-sm bg-white dark:bg-[#16201B] border border-forest/10 px-3.5 py-2.5 text-xs space-y-1.5 shadow-sm ${isMaximized ? 'max-w-[78%]' : 'max-w-[84%]'}`}>
                      {streamingText ? (
                        <div className="space-y-1">
                          <ChatMarkdown content={streamingText} compact={!isMaximized} isStreaming />
                          <span
                            aria-label="Streaming response"
                            className="inline-block w-1.5 h-3.5 bg-forest dark:bg-emerald-300 align-middle animate-pulse"
                          />
                        </div>
                      ) : (
                        <p className="text-[11px] font-bold text-forest dark:text-emerald-300">
                          Genie is thinking...
                        </p>
                      )}
                      {liveTrace.length > 0 && (
                        <div className="pt-1 border-t border-forest/10 space-y-0.5">
                          {liveTrace.map((t, i) => (
                            <p key={i} className="font-mono text-[10px] opacity-75 break-all">
                              {t.ok ? '→' : '✕'} {t.tool}
                            </p>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                )}

                <div ref={bottomRef} />
              </div>

              {/* Compact Input Composer */}
              <form
                onSubmit={handleSend}
                className="p-3 border-t border-forest/10 dark:border-white/10 bg-white dark:bg-[#141D19] shrink-0"
              >
                <div className="flex items-center gap-2 rounded-full bg-cream dark:bg-[#0F1713] border border-forest/15 dark:border-white/10 pl-3.5 pr-1.5 py-1.5">
                  <input
                    ref={inputRef}
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    disabled={sending}
                    placeholder={user ? 'Ask Genie for food...' : 'Sign in to chat...'}
                    className="flex-1 min-w-0 bg-transparent text-xs outline-none text-charcoal dark:text-white placeholder:text-charcoal/45 dark:placeholder:text-white/40"
                  />
                  <button
                    type="submit"
                    disabled={sending || (Boolean(user) && !input.trim())}
                    aria-label="Send message"
                    className="w-8 h-8 rounded-full bg-dark-green hover:bg-forest text-white flex items-center justify-center shrink-0 disabled:opacity-40 transition-colors"
                  >
                    <Send className="w-3.5 h-3.5" />
                  </button>
                </div>
              </form>
            </div>
          </motion.section>
        )}
      </AnimatePresence>
    </>
  );
};
