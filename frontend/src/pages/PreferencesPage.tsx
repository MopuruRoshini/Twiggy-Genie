import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const ALLERGENS = ['peanut', 'dairy', 'gluten', 'soy', 'tree_nut', 'egg', 'shellfish'];
const CUISINES = ['Biryani', 'South Indian', 'North Indian', 'Chinese', 'Street Food', 'Healthy', 'Seafood', 'Desserts'];

export const PreferencesPage: React.FC = () => {
  const { user, setUser } = useAuth();
  const { toast } = useToast();

  const [diet, setDiet] = useState(user?.profile.diet || 'veg');
  const [allergens, setAllergens] = useState<string[]>(user?.profile.allergens || []);
  const [cuisines, setCuisines] = useState<string[]>(user?.preferences.preferred_cuisines || []);
  const [maxSpice, setMaxSpice] = useState(user?.preferences.max_spice_level ?? 5);
  const [maxEta, setMaxEta] = useState(String(user?.preferences.max_delivery_minutes || ''));
  const [saving, setSaving] = useState(false);

  if (!user) {
    return (
      <div className="max-w-md mx-auto py-20 text-center space-y-4">
        <h1 className="font-display font-extrabold text-2xl">Sign in to edit preferences</h1>
        <Link to="/login" className="inline-block px-6 py-2.5 rounded-full bg-dark-green text-white font-bold text-sm">Sign In</Link>
      </div>
    );
  }

  const toggle = (list: string[], setList: (v: string[]) => void, item: string) =>
    setList(list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.updateProfile({ diet, allergens });
      const updated = await api.updatePreferences({
        preferred_cuisines: cuisines,
        max_spice_level: maxSpice,
        max_delivery_minutes: maxEta ? Number(maxEta) : null,
      });
      setUser(updated);
      toast('Dietary & safety guardrails saved!', 'success');
    } catch (err: any) {
      toast(err?.message || 'Failed to save preferences.', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto px-4 py-8 space-y-6">
      <div>
        <h1 className="font-display font-extrabold text-3xl flex items-center gap-2.5">
          <ShieldCheck className="w-7 h-7 text-fresh-green" /> Dietary &amp; Safety Preferences
        </h1>
        <p className="text-sm opacity-70 mt-1">
          Changes take effect immediately across the REST API, Genie AI Agent, and remote MCP server.
        </p>
      </div>

      <div className="bg-white dark:bg-[#16201B] rounded-3xl p-6 sm:p-8 border border-forest/10 shadow-card space-y-6">
        <div>
          <label className="text-sm font-bold block mb-2">Strict Diet Type</label>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {[
              { id: 'veg', label: 'Vegetarian' },
              { id: 'jain', label: 'Jain Only' },
              { id: 'eggetarian', label: 'Eggetarian' },
              { id: 'nonveg', label: 'Non-Veg' },
            ].map((d) => (
              <button
                key={d.id}
                onClick={() => setDiet(d.id as any)}
                className={`py-2.5 rounded-2xl text-xs font-bold border transition-all ${
                  diet === d.id ? 'bg-dark-green text-white border-dark-green shadow-sm' : 'bg-cream dark:bg-[#0F1713] border-forest/15'
                }`}
              >
                {d.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="text-sm font-bold block mb-2">Blocked Allergens (Server-side Enforcement)</label>
          <div className="flex flex-wrap gap-2">
            {ALLERGENS.map((a) => (
              <button
                key={a}
                onClick={() => toggle(allergens, setAllergens, a)}
                className={`px-4 py-1.5 rounded-full text-xs font-bold border capitalize transition-colors ${
                  allergens.includes(a) ? 'bg-red-600 text-white border-red-600' : 'bg-cream dark:bg-[#0F1713] border-forest/15'
                }`}
              >
                {a.replace('_', ' ')}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="text-sm font-bold block mb-2">Preferred Cuisines</label>
          <div className="flex flex-wrap gap-2">
            {CUISINES.map((c) => (
              <button
                key={c}
                onClick={() => toggle(cuisines, setCuisines, c)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition-colors ${
                  cuisines.includes(c) ? 'bg-fresh-green text-white border-fresh-green' : 'bg-cream dark:bg-[#0F1713] border-forest/15'
                }`}
              >
                {c}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="text-sm font-bold block mb-1">Max Spice Level: {maxSpice}/5</label>
            <input type="range" min={0} max={5} value={maxSpice} onChange={(e) => setMaxSpice(Number(e.target.value))} className="w-full accent-brand-orange" />
          </div>
          <div>
            <label className="text-sm font-bold block mb-1">Max Delivery ETA (minutes)</label>
            <input type="number" min={10} max={120} value={maxEta} onChange={(e) => setMaxEta(e.target.value)} placeholder="e.g. 30" className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3 py-2 text-sm" />
          </div>
        </div>

        <button
          onClick={handleSave}
          disabled={saving}
          className="px-7 py-3 rounded-full bg-dark-green hover:bg-forest text-white text-sm font-bold transition-colors disabled:opacity-50"
        >
          {saving ? 'Saving...' : 'Save Guardrails'}
        </button>
      </div>
    </div>
  );
};
