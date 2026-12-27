import { useEffect } from 'react';
import { RouterProvider, useRouter } from './app/router';
import { ThemeProvider } from './app/theme';
import { ToastProvider } from './app/toast';
import { AppShell } from './components/layout/AppShell';
import { AuthProvider, useAuth } from './features/auth/AuthContext';
import { LoginPage, RegisterPage } from './features/auth/AuthPages';
import { CartProvider } from './features/cart/CartContext';
import { CheckoutPage } from './features/cart/CheckoutPage';
import { GeniePage } from './features/genie/GeniePage';
import { LandingPage } from './features/landing/LandingPage';
import { RestaurantDetailPage } from './features/menu/RestaurantDetailPage';
import { OrdersPage } from './features/orders/OrdersPage';
import { ProfilePage } from './features/profile/ProfilePage';
import { ExplorePage } from './features/restaurants/ExplorePage';
import { GroupOrderPage } from './features/group/GroupOrderPage';
import { ConnectMcpPage } from './features/mcp/ConnectMcpPage';

function Protected({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, initializing } = useAuth();
  const { navigate } = useRouter();

  useEffect(() => {
    if (!initializing && !isAuthenticated) {
      navigate('/login', { replace: true });
    }
  }, [initializing, isAuthenticated, navigate]);

  if (initializing) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-[var(--ink-muted)]">
        Checking session...
      </div>
    );
  }
  if (!isAuthenticated) return null;
  return <>{children}</>;
}

function AppRoutes() {
  const { pathname } = useRouter();

  if (pathname === '/login') {
    return <LoginPage />;
  }
  if (pathname === '/register') {
    return <RegisterPage />;
  }

  const restMatch = pathname.match(/^\/restaurants\/([^/]+)$/);
  if (restMatch) {
    return (
      <AppShell>
        <RestaurantDetailPage restaurantId={decodeURIComponent(restMatch[1])} />
      </AppShell>
    );
  }

  const groupMatch = pathname.match(/^\/group\/([^/]+)$/);
  if (groupMatch) {
    return (
      <AppShell>
        <GroupOrderPage shareCode={decodeURIComponent(groupMatch[1])} />
      </AppShell>
    );
  }

  if (pathname === '/mcp-setup' || pathname === '/connect-mcp') {
    return (
      <AppShell>
        <ConnectMcpPage />
      </AppShell>
    );
  }

  if (pathname === '/genie') {
    return (
      <AppShell fullBleed hideFooter>
        <Protected>
          <GeniePage />
        </Protected>
      </AppShell>
    );
  }

  if (pathname === '/explore' || pathname === '/restaurants') {
    return (
      <AppShell>
        <ExplorePage />
      </AppShell>
    );
  }

  if (pathname === '/checkout') {
    return (
      <AppShell>
        <Protected>
          <CheckoutPage />
        </Protected>
      </AppShell>
    );
  }

  if (pathname === '/orders') {
    return (
      <AppShell>
        <Protected>
          <OrdersPage />
        </Protected>
      </AppShell>
    );
  }

  if (pathname === '/profile') {
    return (
      <AppShell>
        <Protected>
          <ProfilePage />
        </Protected>
      </AppShell>
    );
  }

  return (
    <AppShell orangeHeader>
      <LandingPage />
    </AppShell>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <RouterProvider>
        <ToastProvider>
          <AuthProvider>
            <CartProvider>
              <AppRoutes />
            </CartProvider>
          </AuthProvider>
        </ToastProvider>
      </RouterProvider>
    </ThemeProvider>
  );
}
