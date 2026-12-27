import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  ChevronDown,
  Home,
  Info,
  LogOut,
  Menu,
  Moon,
  Package,
  ShoppingBag,
  SlidersHorizontal,
  Sparkles,
  Sun,
  User as UserIcon,
  UtensilsCrossed,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useTheme } from '../context/ThemeContext';
import { BrandLogo } from './BrandLogo';

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/restaurants', label: 'Restaurants', icon: UtensilsCrossed },
  { to: '/track', label: 'Track Order', icon: Package },
  { to: '/about', label: 'About', icon: Info },
];

export const Navbar: React.FC = () => {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { cart } = useCart();
  const { dark, toggle } = useTheme();
  const [menuOpen, setMenuOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const isActive = (to: string) => (to === '/' ? pathname === '/' : pathname.startsWith(to));

  return (
    <header className="sticky top-0 z-50 bg-cream/90 dark:bg-[#0E1512]/90 backdrop-blur-md border-b border-forest/10 dark:border-white/10">
      <div className="max-w-[1380px] mx-auto px-4 sm:px-6 lg:px-8 h-[72px] flex items-center justify-between gap-4">
        <Link to="/" className="shrink-0">
          <BrandLogo />
        </Link>

        {/* Center Desktop Navigation */}
        <nav className="hidden md:flex items-center gap-1.5 lg:gap-2">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => {
            const active = isActive(to);
            return (
              <Link
                key={to}
                to={to}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-full text-sm font-semibold transition-all ${
                  active
                    ? 'bg-dark-green text-white shadow-sm'
                    : 'text-charcoal/80 dark:text-white/80 hover:bg-forest/5 dark:hover:bg-white/10 hover:text-forest dark:hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4" />
                {label}
              </Link>
            );
          })}
          <Link
            to="/genie"
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-sm font-semibold transition-all ${
              isActive('/genie')
                ? 'bg-brand-orange text-white shadow-sm'
                : 'text-forest dark:text-emerald-300 hover:bg-brand-orange/15'
            }`}
          >
            <Sparkles className="w-4 h-4" />
            Genie AI
          </Link>
        </nav>

        {/* Right Controls */}
        <div className="flex items-center gap-2.5">
          <button
            onClick={toggle}
            aria-label="Toggle theme"
            className="w-10 h-10 rounded-full border border-forest/15 dark:border-white/15 bg-white dark:bg-[#17211C] flex items-center justify-center text-charcoal dark:text-cream hover:border-forest/40 transition-colors"
          >
            {dark ? <Sun className="w-4 h-4 text-brand-orange" /> : <Moon className="w-4 h-4 text-charcoal" />}
          </button>

          {user && (
            <Link
              to="/cart"
              aria-label="Shopping cart"
              className="relative w-10 h-10 rounded-full border border-forest/15 dark:border-white/15 bg-white dark:bg-[#17211C] flex items-center justify-center text-forest dark:text-emerald-300 hover:border-forest/40 transition-colors"
            >
              <ShoppingBag className="w-4 h-4" />
              {cart && cart.item_count > 0 && (
                <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-brand-orange text-white text-[10px] font-bold flex items-center justify-center shadow">
                  {cart.item_count}
                </span>
              )}
            </Link>
          )}

          {user ? (
            <div className="relative">
              <button
                onClick={() => setProfileOpen((v) => !v)}
                className="hidden sm:inline-flex items-center gap-2 pl-2 pr-3 py-1.5 rounded-full bg-dark-green text-white text-sm font-semibold hover:bg-forest transition-colors"
              >
                <span className="w-7 h-7 rounded-full bg-fresh-green text-white text-xs font-bold flex items-center justify-center">
                  {user.full_name.slice(0, 1).toUpperCase()}
                </span>
                <span className="max-w-[110px] truncate">{user.full_name.split(' ')[0]}</span>
                <ChevronDown className="w-3.5 h-3.5 opacity-80" />
              </button>
              {profileOpen && (
                <div
                  onMouseLeave={() => setProfileOpen(false)}
                  className="absolute right-0 mt-2 w-56 rounded-2xl bg-white dark:bg-[#16201B] border border-forest/10 dark:border-white/10 shadow-floating py-2 z-50"
                >
                  <div className="px-4 py-2 border-b border-black/5 dark:border-white/10">
                    <p className="text-sm font-bold truncate">{user.full_name}</p>
                    <p className="text-xs text-charcoal/60 dark:text-white/60 truncate">
                      {user.profile.diet.toUpperCase()} • {user.profile.city}
                    </p>
                  </div>
                  <Link
                    to="/profile"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2.5 px-4 py-2 text-sm hover:bg-cream dark:hover:bg-white/5"
                  >
                    <UserIcon className="w-4 h-4 text-forest dark:text-emerald-300" /> Profile & Addresses
                  </Link>
                  <Link
                    to="/preferences"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2.5 px-4 py-2 text-sm hover:bg-cream dark:hover:bg-white/5"
                  >
                    <SlidersHorizontal className="w-4 h-4 text-forest dark:text-emerald-300" /> Dietary Preferences
                  </Link>
                  <Link
                    to="/orders"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2.5 px-4 py-2 text-sm hover:bg-cream dark:hover:bg-white/5"
                  >
                    <Package className="w-4 h-4 text-forest dark:text-emerald-300" /> My Orders
                  </Link>
                  <button
                    onClick={() => {
                      logout();
                      setProfileOpen(false);
                      navigate('/');
                    }}
                    className="w-full flex items-center gap-2.5 px-4 py-2 text-sm text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20"
                  >
                    <LogOut className="w-4 h-4" /> Sign Out
                  </button>
                </div>
              )}
            </div>
          ) : (
            <Link
              to="/login"
              className="hidden sm:inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-dark-green hover:bg-forest text-white text-sm font-semibold shadow-sm transition-colors"
            >
              <UserIcon className="w-4 h-4" />
              Sign In
            </Link>
          )}

          <button
            onClick={() => setMenuOpen((o) => !o)}
            className="md:hidden w-10 h-10 rounded-full border border-forest/15 flex items-center justify-center"
            aria-label="Toggle menu"
          >
            {menuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Menu */}
      {menuOpen && (
        <div className="md:hidden bg-white dark:bg-[#131C18] border-t border-forest/10 px-4 py-4 space-y-2 shadow-soft">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              onClick={() => setMenuOpen(false)}
              className={`flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-semibold ${
                isActive(to) ? 'bg-dark-green text-white' : 'hover:bg-cream dark:hover:bg-white/5'
              }`}
            >
              <Icon className="w-4 h-4" /> {label}
            </Link>
          ))}
          <Link
            to="/genie"
            onClick={() => setMenuOpen(false)}
            className="flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-semibold bg-brand-orange/15 text-forest dark:text-brand-orange"
          >
            <Sparkles className="w-4 h-4" /> Genie AI Assistant
          </Link>
          <Link
            to="/categories"
            onClick={() => setMenuOpen(false)}
            className="flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-semibold hover:bg-cream dark:hover:bg-white/5"
          >
            <UtensilsCrossed className="w-4 h-4" /> Browse Dishes
          </Link>
          {user ? (
            <>
              <Link to="/orders" onClick={() => setMenuOpen(false)} className="block px-4 py-2 text-sm font-medium">
                My Orders
              </Link>
              <Link to="/profile" onClick={() => setMenuOpen(false)} className="block px-4 py-2 text-sm font-medium">
                Profile & Addresses
              </Link>
              <Link to="/preferences" onClick={() => setMenuOpen(false)} className="block px-4 py-2 text-sm font-medium">
                Dietary Preferences
              </Link>
              <button
                onClick={() => {
                  logout();
                  setMenuOpen(false);
                }}
                className="w-full text-left px-4 py-2 text-sm font-semibold text-red-600"
              >
                Sign Out
              </button>
            </>
          ) : (
            <Link
              to="/login"
              onClick={() => setMenuOpen(false)}
              className="block text-center px-4 py-2.5 rounded-full bg-dark-green text-white text-sm font-semibold"
            >
              Sign In
            </Link>
          )}
        </div>
      )}
    </header>
  );
};
