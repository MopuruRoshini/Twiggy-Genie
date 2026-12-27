import React from 'react';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { AuthProvider } from './context/AuthContext';
import { CartProvider } from './context/CartContext';
import { GenieChatProvider } from './context/GenieChatContext';
import { Navbar } from './components/Navbar';
import { Footer } from './components/Footer';
import { GenieChatWidget } from './components/GenieChatWidget';
import { HomePage } from './pages/HomePage';
import { RestaurantsPage } from './pages/RestaurantsPage';
import { RestaurantDetailPage } from './pages/RestaurantDetailPage';
import { CategoriesPage } from './pages/CategoriesPage';
import { DishDetailPage } from './pages/DishDetailPage';
import { GeniePage } from './pages/GeniePage';
import { CartPage } from './pages/CartPage';
import { CheckoutPage } from './pages/CheckoutPage';
import { TrackOrderPage } from './pages/TrackOrderPage';
import { OrdersPage } from './pages/OrdersPage';
import { LoginPage, SignupPage } from './pages/AuthPages';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { ProfilePage } from './pages/ProfilePage';
import { PreferencesPage } from './pages/PreferencesPage';
import { AboutPage } from './pages/AboutPage';

const AppShell: React.FC = () => {
  const { pathname } = useLocation();
  const isGenie = pathname.startsWith('/genie');

  return (
    <div className="min-h-screen flex flex-col bg-cream dark:bg-[#0E1512]">
      <Navbar />
      <div className="flex-1">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/restaurants" element={<RestaurantsPage />} />
          <Route path="/restaurants/:id" element={<RestaurantDetailPage />} />
          <Route path="/categories" element={<CategoriesPage />} />
          <Route path="/dishes/:id" element={<DishDetailPage />} />
          <Route path="/genie" element={<GeniePage />} />
          <Route path="/cart" element={<CartPage />} />
          <Route path="/checkout" element={<CheckoutPage />} />
          <Route path="/track" element={<TrackOrderPage />} />
          <Route path="/orders" element={<OrdersPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ForgotPasswordPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/preferences" element={<PreferencesPage />} />
          <Route path="/about" element={<AboutPage />} />
        </Routes>
      </div>
      {!isGenie && <Footer />}
      {!isGenie && <GenieChatWidget />}
    </div>
  );
};

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <CartProvider>
            <GenieChatProvider>
              <BrowserRouter>
                <AppShell />
              </BrowserRouter>
            </GenieChatProvider>
          </CartProvider>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
