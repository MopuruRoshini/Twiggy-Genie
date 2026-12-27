import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { MapPin, Plus, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Pune', 'Chennai'];

export const ProfilePage: React.FC = () => {
  const { user, refreshUser, setUser } = useAuth();
  const { toast } = useToast();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [phone, setPhone] = useState(user?.profile.phone || '');
  const [city, setCity] = useState(user?.profile.city || 'Bengaluru');
  const [budget, setBudget] = useState(String(user?.profile.default_budget || ''));

  const [addrLabel, setAddrLabel] = useState('Home');
  const [addrLine1, setAddrLine1] = useState('');
  const [addrCity, setAddrCity] = useState(user?.profile.city || 'Bengaluru');
  const [addrPin, setAddrPin] = useState('');

  if (!user) {
    return (
      <div className="max-w-md mx-auto py-20 text-center space-y-4">
        <h1 className="font-display font-extrabold text-2xl">Sign in to manage profile</h1>
        <Link to="/login" className="inline-block px-6 py-2.5 rounded-full bg-dark-green text-white font-bold text-sm">Sign In</Link>
      </div>
    );
  }

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const updated = await api.updateProfile({
        full_name: fullName,
        phone: phone || null,
        city,
        default_budget: budget ? Number(budget) : null,
      });
      setUser(updated);
      toast('Profile updated!', 'success');
    } catch (err: any) {
      toast(err?.message || 'Failed to update profile.', 'error');
    }
  };

  const addAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.addAddress({ label: addrLabel, line1: addrLine1, city: addrCity, pincode: addrPin || undefined, is_default: true });
      setAddrLine1('');
      setAddrPin('');
      await refreshUser();
      toast('Delivery address added!', 'success');
    } catch (err: any) {
      toast(err?.message || 'Failed to add address.', 'error');
    }
  };

  const removeAddr = async (id: string) => {
    await api.deleteAddress(id);
    await refreshUser();
    toast('Address deleted.', 'info');
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      <h1 className="font-display font-extrabold text-3xl">Profile &amp; Delivery Addresses</h1>

      <form onSubmit={saveProfile} className="bg-white dark:bg-[#16201B] rounded-3xl p-6 border border-forest/10 shadow-card grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="text-xs font-bold block mb-1">Full Name</label>
          <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3.5 py-2 text-sm" />
        </div>
        <div>
          <label className="text-xs font-bold block mb-1">Phone</label>
          <input value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3.5 py-2 text-sm" placeholder="+91 98765 43210" />
        </div>
        <div>
          <label className="text-xs font-bold block mb-1">Default City</label>
          <select value={city} onChange={(e) => setCity(e.target.value)} className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3.5 py-2 text-sm">
            {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label className="text-xs font-bold block mb-1">Default Budget (₹)</label>
          <input type="number" value={budget} onChange={(e) => setBudget(e.target.value)} className="w-full rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3.5 py-2 text-sm" />
        </div>
        <div className="sm:col-span-2 flex justify-between items-center pt-2">
          <Link to="/preferences" className="text-xs font-bold text-forest dark:text-emerald-300 underline">
            Edit Diet &amp; Allergen Guardrails →
          </Link>
          <button type="submit" className="px-6 py-2.5 rounded-full bg-dark-green text-white text-sm font-bold">
            Save Profile
          </button>
        </div>
      </form>

      <div className="bg-white dark:bg-[#16201B] rounded-3xl p-6 border border-forest/10 shadow-card space-y-4">
        <h2 className="font-display font-extrabold text-xl flex items-center gap-2">
          <MapPin className="w-5 h-5 text-brand-orange" /> Saved Addresses
        </h2>

        <div className="space-y-2.5">
          {user.addresses.map((a) => (
            <div key={a.id} className="flex items-center justify-between p-3.5 rounded-2xl bg-cream dark:bg-[#0F1713] border border-forest/10 text-sm">
              <div>
                <p className="font-bold">
                  {a.label} {a.is_default && <span className="ml-1.5 text-[10px] px-2 py-0.5 rounded-full bg-fresh-green text-white">Default</span>}
                </p>
                <p className="text-xs opacity-70">{a.line1}, {a.city} {a.pincode || ''}</p>
              </div>
              <button onClick={() => removeAddr(a.id)} className="text-red-500 hover:text-red-700 p-2">
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>

        <form onSubmit={addAddress} className="pt-3 border-t border-black/5 dark:border-white/10 grid grid-cols-1 sm:grid-cols-4 gap-3">
          <input required value={addrLabel} onChange={(e) => setAddrLabel(e.target.value)} placeholder="Label (Home/Work)" className="rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3 py-2 text-xs" />
          <input required value={addrLine1} onChange={(e) => setAddrLine1(e.target.value)} placeholder="Street address" className="sm:col-span-2 rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-3 py-2 text-xs" />
          <div className="flex gap-2">
            <select value={addrCity} onChange={(e) => setAddrCity(e.target.value)} className="flex-1 rounded-xl bg-cream dark:bg-[#0F1713] border border-forest/15 px-2 py-2 text-xs">
              {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <button type="submit" className="px-4 py-2 rounded-xl bg-dark-green text-white text-xs font-bold inline-flex items-center gap-1">
              <Plus className="w-3.5 h-3.5" /> Add
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
