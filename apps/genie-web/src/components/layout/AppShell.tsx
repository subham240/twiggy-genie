import { type ReactNode } from 'react';
import { Link, useRouter } from '../../app/router';
import { useTheme } from '../../app/theme';
import { useAuth } from '../../features/auth/AuthContext';
import { useCart } from '../../features/cart/CartContext';
import { CartPanel } from '../../features/cart/CartPanel';
import { CITIES, cn, formatINR } from '../../utils/format';
import {
  BagIcon,
  CompassIcon,
  HomeIcon,
  MoonIcon,
  ReceiptIcon,
  SearchIcon,
  SparkleIcon,
  SunIcon,
  UserIcon,
} from '../ui/Icons';
import { BrandLogo, Drawer } from '../ui/Primitives';

export function AppShell({
  children,
  fullBleed = false,
  hideFooter = false,
  orangeHeader = false,
}: {
  children: ReactNode;
  fullBleed?: boolean;
  hideFooter?: boolean;
  orangeHeader?: boolean;
}) {
  const { pathname } = useRouter();
  const { theme, toggleTheme } = useTheme();
  const { isAuthenticated, user, selectedCity, setSelectedCity, defaultAddress } = useAuth();
  const { cart, itemCount, isOpen, openCart, closeCart } = useCart();

  const isActive = (to: string) =>
    to === '/' ? pathname === '/' : pathname === to || pathname.startsWith(`${to}/`);

  const showFloatingCartBar =
    itemCount > 0 &&
    pathname !== '/checkout' &&
    pathname !== '/genie' &&
    !isOpen;

  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg)] text-[var(--ink)]">
      {/* Iconic Swiggy Header */}
      <header
        className={cn(
          'sticky top-0 z-40 transition-colors',
          orangeHeader
            ? 'bg-[#FF5200] text-white'
            : 'swiggy-nav-shadow bg-[var(--bg)] text-[var(--ink)] border-b border-[var(--border)]'
        )}
      >
        <div className="mx-auto flex h-20 max-w-[1260px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          {/* Left: Logo + Underlined Location Picker */}
          <div className="flex min-w-0 items-center gap-6 lg:gap-8">
            <Link to="/" className="shrink-0 focus-visible:rounded-xl">
              <BrandLogo light={orangeHeader} />
            </Link>

            {!orangeHeader && (
              <label className="hidden min-w-0 shrink cursor-pointer items-center gap-2 lg:inline-flex">
                <span className="shrink-0 border-b-2 border-[var(--ink)] pb-0.5 text-[14px] font-bold text-[var(--ink)] transition hover:border-[#FF5200] hover:text-[#FF5200]">
                  Other
                </span>
                <select
                  aria-label="Delivery city"
                  value={selectedCity}
                  onChange={(e) => setSelectedCity(e.target.value)}
                  className="max-w-[200px] cursor-pointer appearance-none truncate bg-transparent pr-2 text-[14px] font-normal text-[var(--ink-muted)] focus:outline-none"
                >
                  {CITIES.map((city) => (
                    <option key={city} value={city} className="bg-[var(--surface)] text-[var(--ink)]">
                      {city}
                      {defaultAddress?.city === city ? ` — ${defaultAddress.label}` : ', India'}
                    </option>
                  ))}
                </select>
                <svg
                  width="14"
                  height="14"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="#FF5200"
                  strokeWidth="2.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="shrink-0"
                  aria-hidden="true"
                >
                  <path d="M6 9l6 6 6-6" />
                </svg>
              </label>
            )}
          </div>

          {/* Right: Swiggy flat icon+text horizontal nav */}
          <nav aria-label="Primary" className="hidden shrink-0 items-center gap-5 whitespace-nowrap md:flex lg:gap-8">
            <Link
              to="/genie"
              className={cn(
                'relative inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-[14px] font-semibold transition-colors lg:text-[15px]',
                orangeHeader
                  ? 'text-white/95 hover:text-white'
                  : isActive('/genie')
                    ? 'text-[#FF5200]'
                    : 'text-[var(--ink-secondary)] hover:text-[#FF5200]'
              )}
            >
              <SparkleIcon className="h-[18px] w-[18px]" />
              <span>Genie AI</span>
              <span
                className={cn(
                  'absolute -top-2.5 -right-5 text-[9px] font-black tracking-wide',
                  orangeHeader ? 'text-[#FFE082]' : 'text-[#FF5200]'
                )}
              >
                NEW
              </span>
            </Link>

            <Link
              to="/mcp-setup"
              className={cn(
                'inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1.5 text-[13px] font-bold transition-colors lg:text-[14px]',
                orangeHeader
                  ? 'bg-white/15 text-white hover:bg-white/25'
                  : isActive('/mcp-setup')
                    ? 'bg-[#FF5200] text-white'
                    : 'border border-[#FF5200]/35 bg-[var(--brand-soft)] text-[#FF5200] hover:bg-[#FF5200] hover:text-white'
              )}
            >
              <svg
                width="15"
                height="15"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M12 22v-5" />
                <path d="M9 8V2" />
                <path d="M15 8V2" />
                <path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z" />
              </svg>
              <span>MCP</span>
            </Link>

            <Link
              to="/explore"
              className={cn(
                'inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-[14px] font-semibold transition-colors lg:text-[15px]',
                orangeHeader
                  ? 'text-white/95 hover:text-white'
                  : isActive('/explore')
                    ? 'text-[#FF5200]'
                    : 'text-[var(--ink-secondary)] hover:text-[#FF5200]'
              )}
            >
              <SearchIcon className="h-[18px] w-[18px]" />
              <span>Search</span>
            </Link>

            {isAuthenticated && (
              <Link
                to="/orders"
                className={cn(
                  'inline-flex items-center gap-2 text-[15px] font-semibold transition-colors',
                  orangeHeader
                    ? 'text-white/95 hover:text-white'
                    : isActive('/orders')
                      ? 'text-[#FF5200]'
                      : 'text-[var(--ink-secondary)] hover:text-[#FF5200]'
                )}
              >
                <ReceiptIcon className="h-[18px] w-[18px]" />
                <span>Orders</span>
              </Link>
            )}

            {isAuthenticated && user ? (
              <Link
                to="/profile"
                className={cn(
                  'inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-[14px] font-semibold transition-colors lg:text-[15px]',
                  orangeHeader
                    ? 'text-white/95 hover:text-white'
                    : isActive('/profile')
                      ? 'text-[#FF5200]'
                      : 'text-[var(--ink-secondary)] hover:text-[#FF5200]'
                )}
              >
                <UserIcon className="h-[18px] w-[18px]" />
                <span className="max-w-[96px] truncate">{user.full_name.split(' ')[0]}</span>
              </Link>
            ) : (
              <Link
                to="/login"
                className={cn(
                  'inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-[14px] font-semibold transition-colors lg:text-[15px]',
                  orangeHeader
                    ? 'rounded-xl bg-[#02060C] px-5 py-2.5 text-sm font-bold text-white hover:bg-black/85'
                    : 'text-[var(--ink-secondary)] hover:text-[#FF5200]'
                )}
              >
                {!orangeHeader && <UserIcon className="h-[18px] w-[18px]" />}
                <span>Sign In</span>
              </Link>
            )}

            <button
              type="button"
              onClick={openCart}
              aria-label={`Open cart (${itemCount} items)`}
              className={cn(
                'inline-flex cursor-pointer items-center gap-2 text-[15px] font-semibold transition-colors',
                orangeHeader
                  ? 'text-white hover:text-white/85'
                  : itemCount > 0
                    ? 'text-[#60B246] hover:text-[#4ea136]'
                    : 'text-[var(--ink-secondary)] hover:text-[#FF5200]'
              )}
            >
              <span
                className={cn(
                  'tabular-nums inline-flex h-[20px] min-w-[20px] items-center justify-center rounded-[3px] px-1 text-[12px] font-extrabold',
                  orangeHeader
                    ? 'border border-white/80 bg-white/15 text-white'
                    : itemCount > 0
                      ? 'bg-[#60B246] text-white'
                      : 'border-[1.8px] border-current'
                )}
              >
                {itemCount}
              </span>
              <span>Cart</span>
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
              className={cn(
                'flex h-8 w-8 cursor-pointer items-center justify-center rounded-full transition',
                orangeHeader
                  ? 'text-white/85 hover:bg-white/15'
                  : 'text-[var(--ink-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]'
              )}
            >
              {theme === 'dark' ? <SunIcon className="h-4 w-4" /> : <MoonIcon className="h-4 w-4" />}
            </button>
          </nav>

          {/* Compact mobile right controls */}
          <div className="flex items-center gap-2 md:hidden">
            <Link
              to="/mcp-setup"
              className={cn(
                'inline-flex h-9 items-center rounded-xl px-2.5 text-xs font-extrabold transition',
                orangeHeader
                  ? 'bg-white/15 text-white'
                  : isActive('/mcp-setup')
                    ? 'bg-[#FF5200] text-white'
                    : 'border border-[#FF5200]/35 bg-[var(--brand-soft)] text-[#FF5200]'
              )}
            >
              MCP
            </Link>
            <button
              type="button"
              onClick={openCart}
              aria-label={`Open cart (${itemCount} items)`}
              className={cn(
                'inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl px-2.5 text-xs font-bold',
                orangeHeader
                  ? 'bg-white/15 text-white'
                  : itemCount > 0
                    ? 'bg-[#60B246] text-white'
                    : 'bg-[var(--surface-muted)] text-[var(--ink)]'
              )}
            >
              <BagIcon className="h-4 w-4" />
              <span className="tabular-nums">{itemCount}</span>
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className={cn(
                'flex h-9 w-9 items-center justify-center rounded-full',
                orangeHeader ? 'text-white' : 'text-[var(--ink-secondary)]'
              )}
            >
              {theme === 'dark' ? <SunIcon className="h-4 w-4" /> : <MoonIcon className="h-4 w-4" />}
            </button>
          </div>
        </div>
      </header>

      {/* Main */}
      <main className={cn('flex-1', !fullBleed && (showFloatingCartBar ? 'pb-32 md:pb-20' : 'pb-20 md:pb-0'))}>
        {children}
      </main>

      {/* Swiggy-style floating green cart bar */}
      {showFloatingCartBar && cart && (
        <div className="fixed inset-x-0 bottom-16 z-30 flex justify-center px-4 md:bottom-5">
          <button
            type="button"
            onClick={openCart}
            className="animate-fade-up flex w-full max-w-[800px] cursor-pointer items-center justify-between rounded-xl bg-[#60B246] px-5 py-3.5 text-white shadow-[0_10px_30px_-8px_rgba(96,178,70,0.55)] transition hover:bg-[#529d3a]"
          >
            <span className="text-[14px] font-extrabold tracking-tight">
              <span className="tabular-nums">{itemCount}</span> item{itemCount === 1 ? '' : 's'} added
              <span className="mx-2 opacity-60">|</span>
              <span className="tabular-nums">{formatINR(cart.total_inr)}</span>
            </span>
            <span className="inline-flex items-center gap-2 text-[14px] font-extrabold uppercase tracking-wide">
              View Cart
              <BagIcon className="h-4 w-4" />
            </span>
          </button>
        </div>
      )}

      {/* Swiggy #F0F0F5 Footer */}
      {!hideFooter && (
        <footer className="mt-16 bg-[var(--bg-subtle)] text-[var(--ink-secondary)]">
          <div className="mx-auto grid max-w-[1160px] gap-10 px-4 py-14 sm:grid-cols-2 sm:px-6 lg:grid-cols-4 lg:px-8">
            <div>
              <BrandLogo />
              <p className="mt-3 text-xs font-medium text-[var(--ink-muted)]">
                © {new Date().getFullYear()} Twiggy Genie
              </p>
              <p className="mt-2 text-xs leading-relaxed text-[var(--ink-muted)]">
                Your Food. Your Genie. Your Way. Local dev simulator — no real charges.
              </p>
            </div>
            <div>
              <h3 className="text-[16px] font-extrabold text-[var(--ink)]">Explore</h3>
              <ul className="mt-4 space-y-2.5 text-[14px] font-medium text-[var(--ink-muted)]">
                <li><Link to="/explore" className="hover:text-[var(--ink)]">Restaurants</Link></li>
                <li><Link to="/explore?tab=dishes" className="hover:text-[var(--ink)]">Dishes</Link></li>
                <li><Link to="/genie" className="hover:text-[var(--ink)]">Genie AI</Link></li>
                <li><Link to="/mcp-setup" className="hover:text-[var(--ink)]">Connect MCP</Link></li>
                <li><Link to="/orders" className="hover:text-[var(--ink)]">Track Orders</Link></li>
              </ul>
            </div>
            <div>
              <h3 className="text-[16px] font-extrabold text-[var(--ink)]">Available in</h3>
              <ul className="mt-4 space-y-2 text-[14px] font-medium text-[var(--ink-muted)]">
                {CITIES.map((city) => (
                  <li key={city}>
                    <Link
                      to={`/explore?city=${encodeURIComponent(city)}`}
                      className="hover:text-[var(--ink)]"
                    >
                      {city}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="text-[16px] font-extrabold text-[var(--ink)]">Safety</h3>
              <ul className="mt-4 space-y-2.5 text-[13px] text-[var(--ink-muted)]">
                <li>Backend allergen &amp; diet validation</li>
                <li>Single-use confirmation IDs</li>
                <li>Extra approval above ₹2,000</li>
                <li><Link to="/mcp-setup" className="font-semibold text-[#FF5200] hover:underline">8 MCP Streamable HTTP tools →</Link></li>
              </ul>
            </div>
          </div>
        </footer>
      )}

      {/* Mobile bottom tab bar */}
      <nav
        aria-label="Mobile"
        className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-[var(--border)] bg-[var(--bg)] py-1.5 md:hidden"
      >
        <Link
          to="/"
          className={cn(
            'flex flex-col items-center gap-0.5 py-1 text-[10px] font-bold',
            isActive('/') ? 'text-[#FF5200]' : 'text-[var(--ink-muted)]'
          )}
        >
          <HomeIcon className="h-5 w-5" />
          Home
        </Link>
        <Link
          to="/explore"
          className={cn(
            'flex flex-col items-center gap-0.5 py-1 text-[10px] font-bold',
            isActive('/explore') ? 'text-[#FF5200]' : 'text-[var(--ink-muted)]'
          )}
        >
          <CompassIcon className="h-5 w-5" />
          Food
        </Link>
        <Link
          to="/genie"
          className={cn(
            'flex flex-col items-center gap-0.5 py-1 text-[10px] font-bold',
            isActive('/genie') ? 'text-[#FF5200]' : 'text-[var(--ink)]'
          )}
        >
          <SparkleIcon className="h-5 w-5 text-[#FF5200]" />
          Genie
        </Link>
        <Link
          to="/orders"
          className={cn(
            'flex flex-col items-center gap-0.5 py-1 text-[10px] font-bold',
            isActive('/orders') ? 'text-[#FF5200]' : 'text-[var(--ink-muted)]'
          )}
        >
          <ReceiptIcon className="h-5 w-5" />
          Orders
        </Link>
        <Link
          to={isAuthenticated ? '/profile' : '/login'}
          className={cn(
            'flex flex-col items-center gap-0.5 py-1 text-[10px] font-bold',
            isActive('/profile') || isActive('/login')
              ? 'text-[#FF5200]'
              : 'text-[var(--ink-muted)]'
          )}
        >
          <UserIcon className="h-5 w-5" />
          {isAuthenticated ? 'Account' : 'Sign In'}
        </Link>
      </nav>

      {/* Slide-over Cart Drawer */}
      <Drawer open={isOpen} onClose={closeCart} title={`Cart${itemCount ? ` (${itemCount})` : ''}`}>
        <CartPanel onNavigateAway={closeCart} />
      </Drawer>
    </div>
  );
}
