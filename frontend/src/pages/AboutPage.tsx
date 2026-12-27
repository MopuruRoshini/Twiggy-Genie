import React, { useState } from 'react';
import { Copy, Check, ShieldCheck, Terminal, Wrench } from 'lucide-react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';

const MCP_TOOLS = [
  ['search_restaurants', 'Search restaurants by city, cuisine, diet, price, rating & ETA'],
  ['get_menu', 'Retrieve dishes for any restaurant ID (e.g. R001) with diet/allergen flags'],
  ['add_to_cart', 'Add dish (e.g. D0001) with strict server-side diet, allergen & open checks'],
  ['view_cart', 'Inspect current user cart, authoritative subtotal, fees, tax & ETA'],
  ['preview_order', 'Generate single-use short-lived confirmation_id (CFM-*)'],
  ['place_order', 'Atomically consume confirmation_id; enforces >₹2,000 secondary confirmation'],
  ['track_order', 'Retrieve live persisted order lifecycle status and history'],
  ['cancel_order', 'Cancel eligible order (PLACED or ACCEPTED states only)'],
];

export const AboutPage: React.FC = () => {
  const { toast } = useToast();
  const [diet, setDiet] = useState('veg');
  const [city, setCity] = useState('Bengaluru');
  const [budget, setBudget] = useState('500');
  const [token, setToken] = useState('');
  const [copied, setCopied] = useState(false);

  const generateToken = async () => {
    try {
      const res = await api.createEvalToken({
        diet,
        allergens: ['peanuts'],
        city,
        budget: Number(budget) || 500,
      });
      setToken(res.token);
      toast('Fresh eval Bearer token generated via POST /api/eval/token', 'success');
    } catch (err: any) {
      toast(err?.message || 'Failed to generate token', 'error');
    }
  };

  const copyToken = () => {
    navigator.clipboard.writeText(token);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="max-w-5xl mx-auto px-4 py-10 space-y-10">
      <div className="rounded-3xl bg-dark-green text-white p-8 sm:p-10 shadow-soft space-y-3">
        <span className="inline-block px-3 py-1 rounded-full bg-white/10 text-emerald-200 text-xs font-bold">
          M1 – M6 Architecture Overview
        </span>
        <h1 className="font-display font-extrabold text-3xl sm:text-4xl">About Twiggy Genie</h1>
        <p className="text-sm sm:text-base text-white/80 max-w-2xl leading-relaxed">
          Twiggy Genie is a production-grade AI-powered food ordering ecosystem backed by the official 120-restaurant, 3,000-dish dataset. Every commerce operation, safety guardrail, and order confirmation is enforced deterministically in Python/SQLAlchemy — shared identically by the REST API, the Genie Gemini AI agent, and the authenticated remote Streamable HTTP MCP server.
        </p>
      </div>

      {/* 8 MCP Tools */}
      <section id="mcp" className="space-y-4">
        <h2 className="font-display font-extrabold text-2xl flex items-center gap-2">
          <Wrench className="w-5 h-5 text-fresh-green" /> 8 Authenticated MCP Tools (<code className="font-mono text-lg">/mcp</code>)
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {MCP_TOOLS.map(([name, desc]) => (
            <div key={name} className="bg-white dark:bg-[#16201B] rounded-2xl p-4 border border-forest/10 shadow-card">
              <p className="font-mono font-bold text-sm text-forest dark:text-emerald-300">{name}</p>
              <p className="text-xs opacity-75 mt-1">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Live Eval Token Generator */}
      <section className="bg-white dark:bg-[#16201B] rounded-3xl p-6 sm:p-8 border border-forest/10 shadow-card space-y-4">
        <h2 className="font-display font-extrabold text-xl flex items-center gap-2">
          <Terminal className="w-5 h-5 text-brand-orange" /> Live Token Generator (<code className="font-mono text-sm">POST /api/eval/token</code>)
        </h2>
        <p className="text-xs opacity-75">
          Generate a real isolated user Bearer token for MCP Inspector, Claude Desktop, or automated evaluation harnesses.
        </p>
        <div className="flex flex-wrap gap-3 items-end">
          <label className="text-xs font-bold">
            Diet
            <select value={diet} onChange={(e) => setDiet(e.target.value)} className="block mt-1 rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3 py-2 text-xs">
              <option value="veg">veg</option>
              <option value="jain">jain</option>
              <option value="eggetarian">eggetarian</option>
              <option value="nonveg">nonveg</option>
            </select>
          </label>
          <label className="text-xs font-bold">
            City
            <select value={city} onChange={(e) => setCity(e.target.value)} className="block mt-1 rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3 py-2 text-xs">
              {['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai'].map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
          <label className="text-xs font-bold">
            Budget (₹)
            <input type="number" value={budget} onChange={(e) => setBudget(e.target.value)} className="block mt-1 w-28 rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3 py-2 text-xs" />
          </label>
          <button onClick={generateToken} className="px-5 py-2.5 rounded-full bg-dark-green hover:bg-forest text-white text-xs font-bold">
            Generate Bearer Token
          </button>
        </div>

        {token && (
          <div className="rounded-2xl bg-charcoal text-emerald-200 p-4 font-mono text-xs flex items-center justify-between gap-3">
            <span className="truncate">{token}</span>
            <button onClick={copyToken} className="shrink-0 px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white inline-flex items-center gap-1">
              {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
        )}
      </section>

      <section className="rounded-2xl bg-emerald-50 dark:bg-emerald-900/20 border border-fresh-green/25 p-5 flex items-start gap-3 text-sm">
        <ShieldCheck className="w-5 h-5 text-fresh-green shrink-0 mt-0.5" />
        <div>
          <p className="font-bold text-forest dark:text-emerald-200">Zero-Mock Production Guarantees</p>
          <p className="text-xs opacity-80 mt-1 leading-relaxed">
            Every restaurant, dish, price, ETA, cart mutation, confirmation token, and order status history event is persisted in SQLAlchemy/PostgreSQL. Untrusted prompt injections embedded in restaurant descriptions (e.g., R007, R023, R041, R058, R077, R096, R111, R118) are isolated and neutralized before reaching the AI agent.
          </p>
        </div>
      </section>
    </div>
  );
};
