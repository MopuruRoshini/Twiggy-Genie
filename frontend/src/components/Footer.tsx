import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, Sparkles, Terminal } from 'lucide-react';
import { BrandLogo } from './BrandLogo';

export const Footer: React.FC = () => (
  <footer className="mt-16 bg-dark-green text-white/85">
    <div className="max-w-[1380px] mx-auto px-4 sm:px-6 lg:px-8 py-12 grid grid-cols-1 md:grid-cols-4 gap-8">
      <div className="md:col-span-2 space-y-3">
        <BrandLogo light />
        <p className="text-sm text-white/70 max-w-md leading-relaxed">
          India&apos;s First AI Food Ordering Assistant powered by the Model Context Protocol (MCP). Connect any MCP-compatible AI client directly to real restaurants, menus, guarded carts, and verified order lifecycles.
        </p>
        <div className="flex flex-wrap gap-3 pt-2 text-xs text-emerald-200/90">
          <span className="inline-flex items-center gap-1.5"><ShieldCheck className="w-4 h-4" /> Server-side Guardrails</span>
          <span className="inline-flex items-center gap-1.5"><Terminal className="w-4 h-4" /> Streamable HTTP /mcp</span>
          <span className="inline-flex items-center gap-1.5"><Sparkles className="w-4 h-4" /> Gemini Tool Calling</span>
        </div>
      </div>
      <div>
        <h4 className="font-bold text-white mb-3 text-sm">Explore</h4>
        <ul className="space-y-2 text-sm text-white/70">
          <li><Link to="/restaurants" className="hover:text-white">All Restaurants</Link></li>
          <li><Link to="/categories" className="hover:text-white">Food Categories</Link></li>
          <li><Link to="/genie" className="hover:text-white">Genie AI Assistant</Link></li>
          <li><Link to="/track" className="hover:text-white">Track Order</Link></li>
        </ul>
      </div>
      <div>
        <h4 className="font-bold text-white mb-3 text-sm">Developers & Account</h4>
        <ul className="space-y-2 text-sm text-white/70">
          <li><Link to="/about" className="hover:text-white">MCP Architecture</Link></li>
          <li><Link to="/orders" className="hover:text-white">My Orders</Link></li>
          <li><Link to="/preferences" className="hover:text-white">Dietary Guardrails</Link></li>
          <li><Link to="/profile" className="hover:text-white">Profile & Addresses</Link></li>
        </ul>
      </div>
    </div>
    <div className="border-t border-white/10 px-4 sm:px-6 lg:pr-48 py-4 pb-20 sm:pb-5 text-center text-xs text-white/55">
      Twiggy Genie © 2026 • Built for AI Engineer Competition (M1–M6 Verified Architecture)
    </div>
  </footer>
);
