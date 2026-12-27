import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { BrandLogo } from '../components/BrandLogo';

const ALLERGENS = ['peanut', 'dairy', 'gluten', 'soy', 'tree_nut', 'egg', 'shellfish'];
const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai'];

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await login(email, password);
      toast('Welcome back to Twiggy Genie!', 'success');
      navigate('/genie');
    } catch (err: any) {
      toast(err?.message || 'Invalid credentials.', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-72px)] flex items-center justify-center p-4">
      <form onSubmit={handleSubmit} className="w-full max-w-md bg-white dark:bg-[#16201B] rounded-3xl p-8 shadow-floating border border-forest/10 space-y-5">
        <div className="text-center space-y-2">
          <div className="inline-block"><BrandLogo /></div>
          <h1 className="font-display font-extrabold text-2xl">Sign In</h1>
          <p className="text-xs opacity-70">Access your guarded cart, preferences &amp; Genie AI chats.</p>
        </div>

        <div className="space-y-3">
          <div>
            <label className="text-xs font-bold block mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-4 py-2.5 text-sm outline-none"
              placeholder="you@example.com"
            />
          </div>
          <div>
            <label className="text-xs font-bold block mb-1">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-4 py-2.5 text-sm outline-none"
              placeholder="••••••••"
            />
            <div className="mt-1.5 flex justify-end">
              <Link
                to="/forgot-password"
                className="text-xs font-semibold text-forest dark:text-emerald-300 hover:underline"
              >
                Forgot Password?
              </Link>
            </div>
          </div>
        </div>

        <button
          type="submit"
          disabled={busy}
          className="w-full py-3 rounded-full bg-dark-green hover:bg-forest text-white font-bold text-sm transition-colors disabled:opacity-50"
        >
          {busy ? 'Signing in...' : 'Sign In'}
        </button>

        <p className="text-center text-xs opacity-75">
          New to Twiggy Genie?{' '}
          <Link to="/signup" className="font-bold text-forest dark:text-emerald-300 hover:underline">
            Create an account
          </Link>
        </p>
      </form>
    </div>
  );
};

export const SignupPage: React.FC = () => {
  const { signup } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [city, setCity] = useState('Bengaluru');
  const [diet, setDiet] = useState('veg');
  const [budget, setBudget] = useState('500');
  const [allergens, setAllergens] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await signup({
        full_name: fullName,
        email,
        password,
        city,
        diet,
        allergens,
        default_budget: budget ? Number(budget) : null,
      });
      toast('Account created with active dietary guardrails!', 'success');
      navigate('/genie');
    } catch (err: any) {
      toast(err?.message || 'Could not create account.', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-72px)] flex items-center justify-center p-4 py-10">
      <form onSubmit={handleSubmit} className="w-full max-w-lg bg-white dark:bg-[#16201B] rounded-3xl p-8 shadow-floating border border-forest/10 space-y-5">
        <div className="text-center space-y-1.5">
          <div className="inline-block"><BrandLogo compact /></div>
          <h1 className="font-display font-extrabold text-2xl">Create Account</h1>
          <p className="text-xs opacity-70">Your diet &amp; allergen rules are enforced server-side on every order.</p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="text-xs font-bold block mb-1">Full Name</label>
            <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3.5 py-2 text-sm outline-none" />
          </div>
          <div>
            <label className="text-xs font-bold block mb-1">City</label>
            <select value={city} onChange={(e) => setCity(e.target.value)} className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3.5 py-2 text-sm outline-none">
              {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="text-xs font-bold block mb-1">Email</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3.5 py-2 text-sm outline-none" />
          </div>
          <div>
            <label className="text-xs font-bold block mb-1">Password (min 8 chars)</label>
            <input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3.5 py-2 text-sm outline-none" />
          </div>
          <div>
            <label className="text-xs font-bold block mb-1">Default Budget (₹)</label>
            <input type="number" min={50} value={budget} onChange={(e) => setBudget(e.target.value)} className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3.5 py-2 text-sm outline-none" />
          </div>
        </div>

        <div>
          <label className="text-xs font-bold block mb-1.5">Dietary Profile</label>
          <div className="grid grid-cols-4 gap-2">
            {['veg', 'jain', 'eggetarian', 'nonveg'].map((d) => (
              <button
                type="button"
                key={d}
                onClick={() => setDiet(d)}
                className={`py-2 rounded-xl text-xs font-bold capitalize border transition-colors ${
                  diet === d ? 'bg-dark-green text-white border-dark-green' : 'bg-cream dark:bg-[#0F1713] border-forest/15'
                }`}
              >
                {d === 'nonveg' ? 'Non-Veg' : d}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="text-xs font-bold block mb-1.5">Allergens to Block</label>
          <div className="flex flex-wrap gap-1.5">
            {ALLERGENS.map((a) => (
              <button
                type="button"
                key={a}
                onClick={() => toggleAllergen(a)}
                className={`px-3 py-1 rounded-full text-xs font-bold border transition-colors ${
                  allergens.includes(a) ? 'bg-red-600 text-white border-red-600' : 'bg-cream dark:bg-[#0F1713] border-forest/15'
                }`}
              >
                {a.replace('_', ' ')}
              </button>
            ))}
          </div>
        </div>

        <button
          type="submit"
          disabled={busy}
          className="w-full py-3 rounded-full bg-dark-green hover:bg-forest text-white font-bold text-sm transition-colors disabled:opacity-50"
        >
          {busy ? 'Creating Account...' : 'Create Account'}
        </button>

        <p className="text-center text-xs opacity-75">
          Already have an account?{' '}
          <Link to="/login" className="font-bold text-forest dark:text-emerald-300 hover:underline">Sign In</Link>
        </p>
      </form>
    </div>
  );
};
