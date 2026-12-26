import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { useToast } from '../../app/toast';
import { api, ApiError } from '../../services/api';
import type { CartResponse } from '../../types/api';
import { useAuth } from '../auth/AuthContext';

interface CartContextValue {
  cart: CartResponse | null;
  itemCount: number;
  loading: boolean;
  mutating: boolean;
  isOpen: boolean;
  openCart: () => void;
  closeCart: () => void;
  refreshCart: () => Promise<void>;
  addItem: (dishId: string, quantity?: number) => Promise<boolean>;
  updateQuantity: (itemId: string, quantity: number) => Promise<void>;
  removeItem: (itemId: string) => Promise<void>;
  clearCart: () => Promise<void>;
}

const CartContext = createContext<CartContextValue | null>(null);

export function CartProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated } = useAuth();
  const { push } = useToast();
  const [cart, setCart] = useState<CartResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [mutating, setMutating] = useState(false);
  const [isOpen, setIsOpen] = useState(false);

  const refreshCart = useCallback(async () => {
    if (!isAuthenticated) {
      setCart(null);
      return;
    }
    setLoading(true);
    try {
      const next = await api.getCart();
      setCart(next);
    } catch {
      // keep existing state cleanly on transient failure
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (isAuthenticated) void refreshCart();
    else setCart(null);
  }, [isAuthenticated, refreshCart]);

  const addItem = useCallback(
    async (dishId: string, quantity = 1) => {
      if (!isAuthenticated) {
        push({
          tone: 'info',
          title: 'Sign in required',
          description: 'Please sign in to add dishes to your cart.',
        });
        return false;
      }
      setMutating(true);
      try {
        const next = await api.addToCart(dishId, quantity);
        setCart(next);
        push({
          tone: 'success',
          title: 'Added to cart',
          description: `${next.items.length} item line${next.items.length === 1 ? '' : 's'} · ${next.restaurant_name || ''}`.trim(),
        });
        return true;
      } catch (err) {
        const msg = err instanceof ApiError ? err.message : 'Could not add item to cart.';
        push({ tone: 'error', title: 'Item blocked or unavailable', description: msg });
        return false;
      } finally {
        setMutating(false);
      }
    },
    [isAuthenticated, push]
  );

  const updateQuantity = useCallback(
    async (itemId: string, quantity: number) => {
      setMutating(true);
      try {
        if (quantity < 1) {
          const next = await api.removeCartItem(itemId);
          setCart(next);
        } else {
          const next = await api.updateCartItem(itemId, quantity);
          setCart(next);
        }
      } catch (err) {
        push({
          tone: 'error',
          title: 'Could not update cart',
          description: err instanceof ApiError ? err.message : 'Please try again.',
        });
      } finally {
        setMutating(false);
      }
    },
    [push]
  );

  const removeItem = useCallback(
    async (itemId: string) => {
      setMutating(true);
      try {
        const next = await api.removeCartItem(itemId);
        setCart(next);
      } catch (err) {
        push({
          tone: 'error',
          title: 'Could not remove item',
          description: err instanceof ApiError ? err.message : 'Please try again.',
        });
      } finally {
        setMutating(false);
      }
    },
    [push]
  );

  const clearCart = useCallback(async () => {
    setMutating(true);
    try {
      const next = await api.clearCart();
      setCart(next);
      push({ tone: 'info', title: 'Cart cleared' });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not clear cart',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setMutating(false);
    }
  }, [push]);

  const itemCount = useMemo(
    () => (cart?.items || []).reduce((sum, item) => sum + item.quantity, 0),
    [cart]
  );

  const value = useMemo<CartContextValue>(
    () => ({
      cart,
      itemCount,
      loading,
      mutating,
      isOpen,
      openCart: () => setIsOpen(true),
      closeCart: () => setIsOpen(false),
      refreshCart,
      addItem,
      updateQuantity,
      removeItem,
      clearCart,
    }),
    [cart, itemCount, loading, mutating, isOpen, refreshCart, addItem, updateQuantity, removeItem, clearCart]
  );

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart(): CartContextValue {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error('useCart must be used inside CartProvider');
  return ctx;
}
