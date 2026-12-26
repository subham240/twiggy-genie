import { useEffect, useMemo, useState } from 'react';
import { Link, useRouter } from '../../app/router';
import { useToast } from '../../app/toast';
import { AlertTriangleIcon, SearchIcon } from '../../components/ui/Icons';
import {
  DietBadge,
  EmptyState,
  ErrorState,
  Skeleton,
  SwiggyStarRating,
} from '../../components/ui/Primitives';
import { api, ApiError } from '../../services/api';
import type { DishItem, RestaurantDetail } from '../../types/api';
import {
  cn,
  cuisineImage,
  dishImage,
  formatINR,
  formatPriceBand,
  spiceLabel,
} from '../../utils/format';
import { useAuth } from '../auth/AuthContext';
import { useCart } from '../cart/CartContext';

export function RestaurantDetailPage({ restaurantId }: { restaurantId: string }) {
  const { navigate } = useRouter();
  const { push } = useToast();
  const { isAuthenticated, defaultAddress, user } = useAuth();
  const { addItem, mutating, cart, updateQuantity } = useCart();
  const [creatingGroup, setCreatingGroup] = useState(false);

  const handleStartGroupOrder = async (restName: string) => {
    if (!isAuthenticated) {
      navigate('/login');
      return;
    }
    setCreatingGroup(true);
    try {
      const hostFirst = user?.full_name?.split(' ')[0] || 'Friends';
      const created = await api.createGroupOrder({
        title: `${hostFirst}'s ${restName} Group Order`,
        restaurant_id: restaurantId,
      });
      push({
        tone: 'success',
        title: 'Group link created!',
        description: 'Share the link so friends can add items.',
      });
      navigate(`/group/${created.share_code}`);
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not start group order',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setCreatingGroup(false);
    }
  };

  const [restaurant, setRestaurant] = useState<RestaurantDetail | null>(null);
  const [items, setItems] = useState<DishItem[]>([]);
  const [disclaimer, setDisclaimer] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [menuQuery, setMenuQuery] = useState('');
  const [dietFilter, setDietFilter] = useState<'all' | 'veg' | 'jain' | 'nonveg' | 'egg'>('all');

  const load = () => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    const lat = defaultAddress?.latitude ?? undefined;
    const lng = defaultAddress?.longitude ?? undefined;

    Promise.all([
      api.getRestaurant(restaurantId, controller.signal),
      api.getMenu(restaurantId, { page: 1, page_size: 100, lat, lng }, controller.signal),
    ])
      .then(([restRes, menuRes]) => {
        setRestaurant(restRes);
        setItems(menuRes.items);
        setDisclaimer(menuRes.allergen_disclaimer);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setError(err instanceof ApiError ? err.message : 'Failed to load restaurant menu.');
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  };

  useEffect(() => {
    const cancel = load();
    return cancel;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [restaurantId]);

  const filteredItems = useMemo(() => {
    const q = menuQuery.trim().toLowerCase();
    return items.filter((d) => {
      if (dietFilter === 'veg' && d.veg_type !== 'veg') return false;
      if (dietFilter === 'jain' && d.jain_friendly !== true) return false;
      if (dietFilter === 'nonveg' && d.veg_type !== 'nonveg') return false;
      if (dietFilter === 'egg' && d.veg_type !== 'egg') return false;
      if (q && !d.name.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [items, dietFilter, menuQuery]);

  if (loading) {
    return (
      <div className="mx-auto max-w-[820px] space-y-5 px-4 py-8">
        <Skeleton className="h-44 rounded-3xl" />
        <Skeleton className="h-12 rounded-xl" />
        <Skeleton className="h-36 rounded-2xl" />
        <Skeleton className="h-36 rounded-2xl" />
      </div>
    );
  }

  if (error || !restaurant) {
    return (
      <div className="mx-auto max-w-[800px] px-4 py-12">
        <ErrorState message={error || 'Restaurant not found.'} onRetry={load} />
      </div>
    );
  }

  const cartItemByDish = new Map((cart?.items || []).map((ci) => [ci.dish_id, ci]));

  return (
    <div className="mx-auto max-w-[800px] px-4 py-6 sm:px-6">
      {/* Swiggy breadcrumb */}
      <nav aria-label="Breadcrumb" className="text-[11px] font-medium text-[var(--ink-muted)]">
        <Link to="/" className="hover:text-[var(--ink)]">Home</Link>
        <span className="mx-1.5">/</span>
        <Link to={`/explore?city=${encodeURIComponent(restaurant.city)}`} className="hover:text-[var(--ink)]">
          {restaurant.city}
        </Link>
        <span className="mx-1.5">/</span>
        <span className="font-semibold text-[var(--ink-secondary)]">{restaurant.name}</span>
      </nav>

      {/* Bold restaurant title */}
      <h1 className="mt-5 text-[24px] font-extrabold tracking-tight text-[var(--ink)] sm:text-[26px]">
        {restaurant.name}
      </h1>

      {/* Iconic Swiggy rounded info summary card with vertical dot timeline */}
      <div className="mt-4 rounded-[20px] bg-gradient-to-b from-transparent to-[var(--bg-subtle)] p-4 pt-0">
        <div className="rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-[0_8px_24px_-12px_rgba(2,6,12,0.16)]">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[15px] font-extrabold text-[var(--ink)]">
            <div className="flex flex-wrap items-center gap-2">
              <SwiggyStarRating rating={restaurant.rating} size="md" />
              <span className="text-[var(--ink-muted)]">·</span>
              <span>{formatPriceBand(restaurant.price_band)} price band</span>
            </div>
            {restaurant.is_open && (
              <button
                type="button"
                disabled={creatingGroup}
                onClick={() => void handleStartGroupOrder(restaurant.name)}
                className="cursor-pointer rounded-full border border-[#FF5200]/40 bg-[var(--brand-soft)] px-3.5 py-1.5 text-xs font-extrabold text-[#FF5200] transition hover:bg-[#FF5200] hover:text-white disabled:opacity-50"
              >
                {creatingGroup ? 'Creating...' : 'Start Group Order'}
              </button>
            )}
          </div>

          <Link
            to={`/explore?cuisine=${encodeURIComponent(restaurant.cuisine)}`}
            className="mt-1 inline-block text-[14px] font-bold text-[#FF5200] underline decoration-[#FF5200]/50 underline-offset-2"
          >
            {restaurant.cuisine}
          </Link>

          {/* Outlet + hours dot line */}
          <div className="mt-4 flex gap-3 text-[13px]">
            <div className="flex flex-col items-center pt-1">
              <span className="h-2 w-2 rounded-full bg-[#C4C4C4]" />
              <span className="my-0.5 h-6 w-[1.5px] bg-[#C4C4C4]" />
              <span className="h-2 w-2 rounded-full bg-[#C4C4C4]" />
            </div>
            <div className="space-y-2.5">
              <p>
                <strong className="font-bold text-[var(--ink)]">Outlet</strong>{' '}
                <span className="ml-2 text-[var(--ink-muted)]">{restaurant.city}</span>
              </p>
              <p className="font-bold text-[var(--ink)]">
                {restaurant.open_hours || 'Hours unavailable'}
                <span
                  className={cn(
                    'ml-2.5 rounded px-1.5 py-0.5 text-[11px] font-extrabold uppercase',
                    restaurant.is_open
                      ? 'bg-[var(--accent-soft)] text-[#1BA672]'
                      : 'bg-[var(--danger-soft)] text-[var(--danger)]'
                  )}
                >
                  {restaurant.is_open ? 'Open now' : 'Closed'}
                </span>
              </p>
            </div>
          </div>

          {/* Quarantined plain-text catalog description */}
          <p
            title={restaurant.data_trust_notice}
            className="mt-4 border-t border-[var(--border)] pt-3 text-xs leading-relaxed text-[var(--ink-muted)]"
          >
            {restaurant.description}
          </p>
        </div>
      </div>

      {!restaurant.is_open && (
        <div className="mt-4 flex items-center gap-2 rounded-xl bg-[var(--danger-soft)] px-4 py-3 text-xs font-bold text-[var(--danger)]">
          <AlertTriangleIcon className="h-4 w-4 shrink-0" />
          This restaurant is currently closed and not accepting orders.
        </div>
      )}

      {/* Iconic centered — MENU — header */}
      <div className="mt-8 flex items-center justify-center gap-3 text-[13px] font-bold tracking-[0.25em] text-[var(--ink-muted)]">
        <span className="h-px w-10 bg-[var(--border-strong)]" />
        MENU
        <span className="h-px w-10 bg-[var(--border-strong)]" />
      </div>

      {/* Rounded gray #F0F0F5 dish search bar */}
      <div className="relative mt-5">
        <input
          type="search"
          value={menuQuery}
          onChange={(e) => setMenuQuery(e.target.value)}
          placeholder="Search for dishes"
          className="h-12 w-full rounded-xl bg-[var(--bg-subtle)] px-5 pr-12 text-left text-[15px] font-semibold text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:outline-none focus:ring-2 focus:ring-[#FF5200]/20"
        />
        <SearchIcon className="pointer-events-none absolute top-1/2 right-4 h-4 w-4 -translate-y-1/2 text-[var(--ink-muted)]" />
      </div>

      {/* Swiggy Veg/Jain/Non-Veg toggle pills */}
      <div className="mt-5 flex flex-wrap gap-2.5 border-b border-[var(--border)] pb-5">
        {([
          ['all', `All (${items.length})`],
          ['veg', 'Pure Veg'],
          ['jain', 'Jain'],
          ['egg', 'Egg'],
          ['nonveg', 'Non-Veg'],
        ] as const).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setDietFilter(key)}
            className={cn(
              'cursor-pointer rounded-full border px-4 py-1.5 text-[13px] font-bold transition',
              dietFilter === key
                ? key === 'veg' || key === 'jain'
                  ? 'border-[#1BA672] bg-[var(--accent-soft)] text-[#1BA672]'
                  : key === 'nonveg'
                    ? 'border-[#E43B4F] bg-[var(--danger-soft)] text-[#E43B4F]'
                    : 'border-[var(--ink)] bg-[var(--ink)] text-[var(--bg)]'
                : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)] hover:border-[var(--ink-muted)]'
            )}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Recommended / Menu count heading */}
      <div className="mt-6 flex items-baseline justify-between">
        <h2 className="text-[19px] font-extrabold text-[var(--ink)]">
          Recommended ({filteredItems.length})
        </h2>
        <span className="font-mono text-[11px] text-[var(--ink-muted)]">{restaurant.id}</span>
      </div>

      {disclaimer && (
        <p className="mt-1.5 text-[11px] text-[var(--ink-muted)]">{disclaimer}</p>
      )}

      {/* Iconic Swiggy horizontal dish list rows */}
      <div className="mt-3 divide-y divide-[var(--border)]">
        {filteredItems.length === 0 ? (
          <div className="py-10">
            <EmptyState
              title="No matching dishes"
              description="Try another filter or clear your search."
              action={
                <button
                  type="button"
                  onClick={() => {
                    setMenuQuery('');
                    setDietFilter('all');
                  }}
                  className="cursor-pointer text-sm font-bold text-[#FF5200] hover:underline"
                >
                  Show full menu
                </button>
              }
            />
          </div>
        ) : (
          filteredItems.map((dish) => {
            const inCart = cartItemByDish.get(dish.id);
            return (
              <div key={dish.id} className="flex items-start justify-between gap-6 py-7">
                {/* Left details */}
                <div className="min-w-0 flex-1">
                  <DietBadge vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
                  <h3 className="mt-1.5 text-[18px] font-bold leading-snug text-[var(--ink-secondary)]">
                    {dish.name}
                  </h3>
                  <p className="tabular-nums mt-1 text-[16px] font-bold text-[var(--ink)]">
                    {formatINR(dish.price_inr)}
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-[13px] font-semibold">
                    <SwiggyStarRating rating={dish.rating} size="sm" />
                    <span className="text-[var(--ink-muted)]">
                      · {spiceLabel(dish.spice_level)}
                    </span>
                    <span className="text-[var(--ink-muted)]">
                      · {dish.eta?.eta_minutes ? `~${dish.eta.eta_minutes} min` : `${dish.prep_minutes}m prep`}
                    </span>
                  </div>
                  <p className="mt-2.5 text-[13px] leading-relaxed text-[var(--ink-muted)]">
                    {!dish.allergens_known ? (
                      <span className="font-semibold text-[var(--warn)]">
                        Allergen information unknown — please verify directly with the restaurant.
                      </span>
                    ) : dish.allergens.length > 0 ? (
                      `Contains allergens: ${dish.allergens.join(', ')}.`
                    ) : (
                      'No declared allergens in catalog data.'
                    )}
                  </p>
                </div>

                {/* Right thumbnail + iconic overlapping bottom-center white ADD / green stepper */}
                <div className="relative shrink-0 pb-4">
                  <img
                    src={dishImage(dish.name, dish.cuisine)}
                    alt={dish.name}
                    loading="lazy"
                    className="h-[132px] w-[148px] rounded-2xl object-cover shadow-xs sm:h-[144px] sm:w-[156px]"
                    onError={(e) => {
                      const img = e.currentTarget;
                      const fallback = cuisineImage(dish.cuisine);
                      if (!img.src.endsWith(fallback)) img.src = fallback;
                    }}
                  />

                  {inCart ? (
                    <div className="absolute bottom-0 left-1/2 flex h-[38px] w-[112px] -translate-x-1/2 items-center justify-between rounded-lg border border-[#D4D5D9] bg-white px-2 text-[#1BA672] shadow-md">
                      <button
                        type="button"
                        disabled={mutating}
                        aria-label={`Decrease quantity of ${dish.name}`}
                        onClick={() => void updateQuantity(inCart.id, inCart.quantity - 1)}
                        className="cursor-pointer px-1.5 text-lg font-black hover:opacity-75"
                      >
                        −
                      </button>
                      <span className="tabular-nums text-[15px] font-black">{inCart.quantity}</span>
                      <button
                        type="button"
                        disabled={mutating || inCart.quantity >= 50}
                        aria-label={`Increase quantity of ${dish.name}`}
                        onClick={() => void updateQuantity(inCart.id, inCart.quantity + 1)}
                        className="cursor-pointer px-1.5 text-lg font-black hover:opacity-75"
                      >
                        +
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      disabled={mutating || !restaurant.is_open || !dish.is_available}
                      onClick={() => {
                        if (!isAuthenticated) {
                          navigate('/login');
                          return;
                        }
                        void addItem(dish.id, 1);
                      }}
                      className="absolute bottom-0 left-1/2 h-[38px] w-[112px] -translate-x-1/2 cursor-pointer rounded-lg border border-[#D4D5D9] bg-white text-[15px] font-black uppercase tracking-wide text-[#1BA672] shadow-md transition hover:bg-[#F0F0F5] disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {!restaurant.is_open ? 'CLOSED' : 'ADD'}
                    </button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
