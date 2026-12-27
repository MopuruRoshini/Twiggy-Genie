import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, ApiError } from '../services/api';
import { Cart } from '../types';
import { useAuth } from './AuthContext';
import { useToast } from './ToastContext';

interface CartContextValue {
  cart: Cart | null;
  loading: boolean;
  refreshCart: () => Promise<void>;
  addToCart: (dishId: string, quantity?: number) => Promise<boolean>;
  updateQuantity: (dishId: string, quantity: number) => Promise<void>;
  removeItem: (dishId: string) => Promise<void>;
  clearCart: () => Promise<void>;
  setCart: (c: Cart | null) => void;
}

const CartContext = createContext<CartContextValue>({} as CartContextValue);

export const CartProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  const { toast } = useToast();
  const [cart, setCart] = useState<Cart | null>(null);
  const [loading, setLoading] = useState(false);

  const refreshCart = useCallback(async () => {
    if (!user) {
      setCart(null);
      return;
    }
    setLoading(true);
    try {
      const c = await api.getCart();
      setCart(c);
    } catch {
      setCart(null);
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    refreshCart();
  }, [refreshCart]);

  const addToCart = async (dishId: string, quantity = 1): Promise<boolean> => {
    if (!user) {
      toast('Please sign in to add items to your cart.', 'info');
      return false;
    }
    try {
      const c = await api.addToCart(dishId, quantity);
      setCart(c);
      toast('Added to cart!', 'success');
      return true;
    } catch (err: any) {
      if (err instanceof ApiError && err.code === 'DIFFERENT_RESTAURANT') {
        const replace = window.confirm(
          `${err.message}\n\nReplace your current cart with items from the new restaurant?`
        );
        if (replace) {
          const c = await api.addToCart(dishId, quantity, true);
          setCart(c);
          toast('Cart replaced with new restaurant item!', 'success');
          return true;
        }
        return false;
      }
      toast(err?.message || 'Could not add dish to cart.', 'error');
      return false;
    }
  };

  const updateQuantity = async (dishId: string, quantity: number) => {
    try {
      const c = await api.updateCartItem(dishId, quantity);
      setCart(c);
    } catch (err: any) {
      toast(err?.message || 'Could not update quantity.', 'error');
    }
  };

  const removeItem = async (dishId: string) => {
    try {
      const c = await api.removeCartItem(dishId);
      setCart(c);
      toast('Removed item from cart.', 'info');
    } catch (err: any) {
      toast(err?.message || 'Could not remove item.', 'error');
    }
  };

  const clearCart = async () => {
    try {
      const c = await api.clearCart();
      setCart(c);
      toast('Cart cleared.', 'info');
    } catch (err: any) {
      toast(err?.message || 'Could not clear cart.', 'error');
    }
  };

  return (
    <CartContext.Provider
      value={{ cart, loading, refreshCart, addToCart, updateQuantity, removeItem, clearCart, setCart }}
    >
      {children}
    </CartContext.Provider>
  );
};

export const useCart = () => useContext(CartContext);
