import { useEffect, useMemo, useState } from 'react';
import { Link, useRouter } from '../../app/router';
import {
  ArrowLeftIcon,
  ArrowRightIcon,
  SearchIcon,
  SlidersIcon,
} from '../../components/ui/Icons';
import {
  Button,
  DietBadge,
  EmptyState,
  ErrorState,
  Skeleton,
  SwiggyStarRating,
} from '../../components/ui/Primitives';
import { api, ApiError } from '../../services/api';
import type { DishItem, PaginationMeta, RestaurantSummary, SuggestionsResponse } from '../../types/api';
import {
  CANONICAL_ALLERGENS,
  CITIES,
  CUISINES,
  cn,
  cuisineImage,
  dishImage,
  formatINR,
  spiceLabel,
} from '../../utils/format';
import { useAuth } from '../auth/AuthContext';
import { useCart } from '../cart/CartContext';
import { SwiggyRestaurantCard } from '../landing/LandingPage';

type ExploreTab = 'restaurants' | 'dishes';

export function ExplorePage() {
  const { params, navigate } = useRouter();
  const { selectedCity, setSelectedCity, allergens: savedAllergens, isAuthenticated } = useAuth();
  const { addItem, mutating } = useCart();

  const initialTab: ExploreTab = params.get('tab') === 'dishes' || params.get('q') ? 'dishes' : 'restaurants';
  const [tab, setTab] = useState<ExploreTab>(initialTab);
  const [city, setCity] = useState<string>(params.get('city') || selectedCity);
  const [cuisine, setCuisine] = useState<string>(params.get('cuisine') || '');
  const [query, setQuery] = useState<string>(params.get('q') || '');
  const [minRating, setMinRating] = useState<string>(params.get('min_rating') || '');
  const [onlyOpen, setOnlyOpen] = useState<boolean>(true);
  const [diet, setDiet] = useState<string>(params.get('diet') || '');
  const [maxPrice, setMaxPrice] = useState<string>(params.get('max_price') || '');
  const [maxSpice, setMaxSpice] = useState<string>('');
  const [excludeAllergens, setExcludeAllergens] = useState<string[]>(savedAllergens || []);
  const [sortBy, setSortBy] = useState<'rating' | 'price_asc' | 'price_desc'>('rating');
  const [page, setPage] = useState<number>(1);
  const [showFilters, setShowFilters] = useState(false);

  const [restaurants, setRestaurants] = useState<RestaurantSummary[]>([]);
  const [restMeta, setRestMeta] = useState<PaginationMeta | null>(null);
  const [dishes, setDishes] = useState<DishItem[]>([]);
  const [dishMeta, setDishMeta] = useState<PaginationMeta | null>(null);
  const [allergenDisclaimer, setAllergenDisclaimer] = useState('');
  const [fallbackRestaurants, setFallbackRestaurants] = useState<RestaurantSummary[]>([]);
  const [fallbackDishes, setFallbackDishes] = useState<DishItem[]>([]);
  const [suggestions, setSuggestions] = useState<SuggestionsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const targetCity = city || selectedCity || 'Bengaluru';
    const controller = new AbortController();
    api
      .getSuggestions(targetCity, diet || undefined, controller.signal)
      .then(setSuggestions)
      .catch(() => setSuggestions(null));
    return () => controller.abort();
  }, [city, selectedCity, diet]);

  useEffect(() => {
    setPage(1);
  }, [tab, city, cuisine, minRating, onlyOpen, diet, maxPrice, maxSpice, excludeAllergens]);

  const fetchData = () => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    if (tab === 'restaurants') {
      api
        .listRestaurants(
          {
            city: city || undefined,
            cuisine: cuisine || undefined,
            min_rating: minRating ? Number(minRating) : undefined,
            is_open: onlyOpen ? true : undefined,
            page,
            page_size: 16,
          },
          controller.signal
        )
        .then(async (res) => {
          setRestaurants(res.items);
          setRestMeta(res.pagination);
          // Avoid dead-end empty boxes when a city lacks the chosen cuisine: show real matches from other cities.
          if (res.items.length === 0 && city && cuisine) {
            try {
              const fb = await api.listRestaurants(
                {
                  cuisine,
                  min_rating: minRating ? Number(minRating) : undefined,
                  is_open: onlyOpen ? true : undefined,
                  page: 1,
                  page_size: 16,
                },
                controller.signal
              );
              setFallbackRestaurants(fb.items);
            } catch {
              setFallbackRestaurants([]);
            }
          } else {
            setFallbackRestaurants([]);
          }
        })
        .catch((err) => {
          if (err instanceof DOMException && err.name === 'AbortError') return;
          setError(err instanceof ApiError ? err.message : 'Could not load restaurants.');
        })
        .finally(() => setLoading(false));
    } else {
      api
        .listDishes(
          {
            city: city || undefined,
            cuisine: cuisine || undefined,
            dietary: diet === 'veg' || diet === 'nonveg' ? diet : undefined,
            is_vegetarian: diet === 'veg' ? true : undefined,
            jain_friendly: diet === 'jain' ? true : undefined,
            max_price: maxPrice ? Number(maxPrice) : undefined,
            max_spice: maxSpice !== '' ? Number(maxSpice) : undefined,
            exclude_allergens: excludeAllergens.length > 0 ? excludeAllergens : undefined,
            only_open_restaurants: onlyOpen ? true : undefined,
            page,
            page_size: 24,
          },
          controller.signal
        )
        .then(async (res) => {
          setDishes(res.items);
          setDishMeta(res.pagination);
          setAllergenDisclaimer(res.allergen_disclaimer);
          if (res.items.length === 0 && city && cuisine) {
            try {
              const fb = await api.listDishes(
                {
                  cuisine,
                  dietary: diet === 'veg' || diet === 'nonveg' ? diet : undefined,
                  is_vegetarian: diet === 'veg' ? true : undefined,
                  jain_friendly: diet === 'jain' ? true : undefined,
                  max_price: maxPrice ? Number(maxPrice) : undefined,
                  max_spice: maxSpice !== '' ? Number(maxSpice) : undefined,
                  exclude_allergens: excludeAllergens.length > 0 ? excludeAllergens : undefined,
                  only_open_restaurants: onlyOpen ? true : undefined,
                  page: 1,
                  page_size: 24,
                },
                controller.signal
              );
              setFallbackDishes(fb.items);
            } catch {
              setFallbackDishes([]);
            }
          } else {
            setFallbackDishes([]);
          }
        })
        .catch((err) => {
          if (err instanceof DOMException && err.name === 'AbortError') return;
          setError(err instanceof ApiError ? err.message : 'Could not load dishes.');
        })
        .finally(() => setLoading(false));
    }

    return () => controller.abort();
  };

  useEffect(() => {
    const cancel = fetchData();
    return cancel;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, city, cuisine, minRating, onlyOpen, diet, maxPrice, maxSpice, excludeAllergens.join(','), page]);

  const visibleRestaurants = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = q
      ? restaurants.filter(
          (r) =>
            r.name.toLowerCase().includes(q) ||
            r.cuisine.toLowerCase().includes(q)
        )
      : restaurants;
    return [...list].sort((a, b) => Number(b.rating) - Number(a.rating));
  }, [restaurants, query]);

  const visibleDishes = useMemo(() => {
    const q = query.trim().toLowerCase();
    let list = dishes;
    if (diet === 'eggetarian') {
      list = list.filter((d) => d.veg_type === 'veg' || d.veg_type === 'egg');
    }
    if (q) {
      list = list.filter(
        (d) =>
          d.name.toLowerCase().includes(q) ||
          d.restaurant_name.toLowerCase().includes(q) ||
          d.cuisine.toLowerCase().includes(q)
      );
    }
    if (sortBy === 'price_asc') return [...list].sort((a, b) => a.price_inr - b.price_inr);
    if (sortBy === 'price_desc') return [...list].sort((a, b) => b.price_inr - a.price_inr);
    return [...list].sort((a, b) => Number(b.rating) - Number(a.rating));
  }, [dishes, diet, query, sortBy]);

  const toggleAllergen = (code: string) => {
    setExcludeAllergens((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]
    );
  };

  const resetFilters = () => {
    setCuisine('');
    setQuery('');
    setMinRating('');
    setDiet('');
    setMaxPrice('');
    setMaxSpice('');
    setExcludeAllergens([]);
    setOnlyOpen(true);
    setPage(1);
  };

  const activeMeta = tab === 'restaurants' ? restMeta : dishMeta;

  return (
    <div className="mx-auto max-w-[1160px] px-4 py-8 sm:px-6 lg:px-8">
      {/* Classic Swiggy bold search bar */}
      <div className="relative">
        <SearchIcon className="pointer-events-none absolute top-1/2 left-4 h-5 w-5 -translate-y-1/2 text-[var(--ink-muted)]" />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search for restaurants and food"
          className="h-[52px] w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] pl-12 pr-4 text-[15px] font-semibold text-[var(--ink)] placeholder:font-medium placeholder:text-[var(--ink-muted)] focus:border-[#FF5200] focus:outline-none"
        />
      </div>

      {/* Bonus: Live Time-of-Day & Weather Suggestions */}
      {suggestions && suggestions.items.length > 0 && !query.trim() && (
        <section className="mt-6 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-[var(--brand-soft)] px-2.5 py-0.5 text-[11px] font-extrabold uppercase tracking-wide text-[#FF5200]">
                  {suggestions.time_slot} · {suggestions.local_time_ist}
                </span>
                <span className="rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 text-[11px] font-bold text-[var(--ink-secondary)]">
                  {suggestions.weather.temperature_c !== null
                    ? `${suggestions.weather.temperature_c}°C · ${suggestions.weather.condition}`
                    : suggestions.weather.condition}
                </span>
              </div>
              <h2 className="mt-1.5 text-lg font-extrabold text-[var(--ink)]">
                {suggestions.headline}
              </h2>
              <p className="text-xs text-[var(--ink-muted)]">{suggestions.reason}</p>
            </div>
            <Link
              to="/genie"
              className="shrink-0 rounded-full border border-[#FF5200]/40 px-3.5 py-1.5 text-xs font-extrabold text-[#FF5200] transition hover:bg-[#FF5200] hover:text-white"
            >
              Ask Genie
            </Link>
          </div>
          <div className="no-scrollbar mt-4 flex gap-3 overflow-x-auto pb-1">
            {suggestions.items.map((item) => (
              <div
                key={item.id}
                className="flex w-[210px] shrink-0 flex-col overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg)]"
              >
                <img
                  src={dishImage(item.name, item.cuisine)}
                  alt={item.name}
                  loading="lazy"
                  className="h-24 w-full object-cover"
                />
                <div className="flex flex-1 flex-col justify-between p-2.5">
                  <div>
                    <div className="flex items-center gap-1">
                      <DietBadge vegType={item.veg_type} jainFriendly={item.jain_friendly} />
                      <span className="truncate text-xs font-extrabold text-[var(--ink)]">
                        {item.name}
                      </span>
                    </div>
                    <p className="mt-0.5 truncate text-[11px] text-[var(--ink-muted)]">
                      {item.restaurant_name} · ★ {item.rating}
                    </p>
                  </div>
                  <div className="mt-2 flex items-center justify-between">
                    <span className="text-xs font-extrabold text-[var(--ink)]">
                      {formatINR(item.price_inr)}
                    </span>
                    <button
                      type="button"
                      disabled={mutating}
                      onClick={() => {
                        if (!isAuthenticated) {
                          navigate('/login');
                          return;
                        }
                        void addItem(item.id, 1);
                      }}
                      className="cursor-pointer rounded-md border border-[#1BA672]/40 px-2.5 py-0.5 text-[11px] font-extrabold text-[#1BA672] transition hover:bg-[#1BA672] hover:text-white disabled:opacity-50"
                    >
                      ADD
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Swiggy underlined tabs */}
      <div className="mt-6 flex items-center justify-between border-b border-[var(--border)]">
        <div className="flex gap-7">
          {(['restaurants', 'dishes'] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={cn(
                'cursor-pointer border-b-2 pb-3 text-[15px] font-extrabold capitalize transition',
                tab === t
                  ? 'border-[#FF5200] text-[var(--ink)]'
                  : 'border-transparent text-[var(--ink-muted)] hover:text-[var(--ink)]'
              )}
            >
              {t}
            </button>
          ))}
        </div>

        <select
          aria-label="City"
          value={city}
          onChange={(e) => {
            setCity(e.target.value);
            if (e.target.value) setSelectedCity(e.target.value);
          }}
          className="mb-2 cursor-pointer rounded-full border border-[var(--border-strong)] bg-[var(--surface)] px-3.5 py-1.5 text-xs font-bold text-[var(--ink)]"
        >
          <option value="">All 6 cities</option>
          {CITIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      {/* Swiggy pill filter bar */}
      <div className="no-scrollbar mt-5 flex items-center gap-2.5 overflow-x-auto pb-1">
        <button
          type="button"
          onClick={() => setShowFilters((v) => !v)}
          className={cn(
            'inline-flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full border px-3.5 py-2 text-[13px] font-semibold transition',
            showFilters
              ? 'border-[var(--ink)] bg-[var(--bg-subtle)] text-[var(--ink)]'
              : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)]'
          )}
        >
          <SlidersIcon className="h-3.5 w-3.5" />
          Filter
        </button>

        <button
          type="button"
          onClick={() => setOnlyOpen((v) => !v)}
          className={cn(
            'shrink-0 cursor-pointer rounded-full border px-3.5 py-2 text-[13px] font-semibold transition',
            onlyOpen
              ? 'border-[#FF5200] bg-[var(--brand-soft)] text-[#FF5200]'
              : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)]'
          )}
        >
          Open Now
        </button>

        {tab === 'restaurants' ? (
          <button
            type="button"
            onClick={() => setMinRating(minRating === '4.0' ? '' : '4.0')}
            className={cn(
              'shrink-0 cursor-pointer rounded-full border px-3.5 py-2 text-[13px] font-semibold transition',
              minRating === '4.0'
                ? 'border-[#1BA672] bg-[var(--accent-soft)] text-[#1BA672]'
                : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)]'
            )}
          >
            Ratings 4.0+
          </button>
        ) : (
          <>
            {(['veg', 'jain', 'eggetarian'] as const).map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => setDiet(diet === d ? '' : d)}
                className={cn(
                  'shrink-0 cursor-pointer rounded-full border px-3.5 py-2 text-[13px] font-semibold capitalize transition',
                  diet === d
                    ? 'border-[#1BA672] bg-[var(--accent-soft)] text-[#1BA672]'
                    : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)]'
                )}
              >
                {d === 'veg' ? 'Pure Veg' : d}
              </button>
            ))}
            <button
              type="button"
              onClick={() => setMaxPrice(maxPrice === '300' ? '' : '300')}
              className={cn(
                'shrink-0 cursor-pointer rounded-full border px-3.5 py-2 text-[13px] font-semibold transition',
                maxPrice === '300'
                  ? 'border-[#FF5200] bg-[var(--brand-soft)] text-[#FF5200]'
                  : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)]'
              )}
            >
              Less than ₹300
            </button>
          </>
        )}

        {CUISINES.map((c) => (
          <button
            key={c}
            type="button"
            onClick={() => setCuisine(cuisine === c ? '' : c)}
            className={cn(
              'shrink-0 cursor-pointer rounded-full border px-3.5 py-2 text-[13px] font-semibold transition',
              cuisine === c
                ? 'border-[var(--ink)] bg-[var(--ink)] text-[var(--bg)]'
                : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)] hover:border-[var(--ink-muted)]'
            )}
          >
            {c}
          </button>
        ))}
      </div>

      {/* Expandable extra filter sheet */}
      {showFilters && (
        <div className="animate-fade-up mt-4 grid gap-4 rounded-2xl border border-[var(--border)] bg-[var(--bg-subtle)] p-5 md:grid-cols-2 lg:grid-cols-4">
          {tab === 'restaurants' && (
            <>
              <div>
                <label className="mb-1 block text-xs font-bold text-[var(--ink)]">Minimum rating</label>
                <select
                  value={minRating}
                  onChange={(e) => setMinRating(e.target.value)}
                  className="h-9 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] px-3 text-xs"
                >
                  <option value="">Any rating</option>
                  <option value="3.5">3.5+</option>
                  <option value="4.0">4.0+</option>
                  <option value="4.5">4.5+</option>
                </select>
              </div>
              <div className="flex items-end pb-1.5">
                <label className="flex cursor-pointer items-center gap-2 text-xs font-bold text-[var(--ink)]">
                  <input
                    type="checkbox"
                    checked={onlyOpen}
                    onChange={(e) => setOnlyOpen(e.target.checked)}
                    className="h-4 w-4 accent-[#FF5200]"
                  />
                  Open restaurants only
                </label>
              </div>
            </>
          )}
          {tab === 'dishes' && (
            <>
              <div>
                <label className="mb-1 block text-xs font-bold text-[var(--ink)]">Max price (₹)</label>
                <input
                  type="number"
                  min={50}
                  max={5000}
                  step={50}
                  value={maxPrice}
                  onChange={(e) => setMaxPrice(e.target.value)}
                  placeholder="e.g. 400"
                  className="h-9 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] px-3 text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[var(--ink)]">Max spice (0–5)</label>
                <select
                  value={maxSpice}
                  onChange={(e) => setMaxSpice(e.target.value)}
                  className="h-9 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] px-3 text-xs"
                >
                  <option value="">Any spice</option>
                  <option value="0">0 — No spice</option>
                  <option value="1">≤ 1 — Mild</option>
                  <option value="2">≤ 2 — Medium-mild</option>
                  <option value="3">≤ 3 — Medium</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[var(--ink)]">Sort by</label>
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as 'rating' | 'price_asc' | 'price_desc')}
                  className="h-9 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] px-3 text-xs"
                >
                  <option value="rating">Top rated</option>
                  <option value="price_asc">Price: Low to high</option>
                  <option value="price_desc">Price: High to low</option>
                </select>
              </div>
              <div className="md:col-span-2 lg:col-span-4">
                <p className="mb-2 text-xs font-bold text-[var(--ink)]">
                  Exclude allergens (conservative server-side filter)
                </p>
                <div className="flex flex-wrap gap-2">
                  {CANONICAL_ALLERGENS.map((alg) => {
                    const active = excludeAllergens.includes(alg.code);
                    return (
                      <button
                        key={alg.code}
                        type="button"
                        onClick={() => toggleAllergen(alg.code)}
                        className={cn(
                          'cursor-pointer rounded-full border px-3 py-1 text-xs font-semibold transition',
                          active
                            ? 'border-[var(--danger)] bg-[var(--danger-soft)] text-[var(--danger)]'
                            : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)]'
                        )}
                      >
                        {active ? `No ${alg.label}` : alg.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            </>
          )}
          <div className="flex items-end">
            <Button variant="ghost" size="sm" onClick={resetFilters}>
              Reset all filters
            </Button>
          </div>
        </div>
      )}

      {/* Results meta */}
      {!loading && !error && activeMeta && (
        <div className="mt-5 flex flex-wrap items-center justify-between gap-2 text-xs font-medium text-[var(--ink-muted)]">
          <span>
            {activeMeta.total} {tab} matching {city || 'all cities'}
          </span>
          {tab === 'dishes' && allergenDisclaimer && (
            <span className="max-w-xl text-right text-[11px]">{allergenDisclaimer}</span>
          )}
        </div>
      )}

      {/* Results */}
      <div className="mt-6">
        {loading ? (
          <div className="grid gap-7 sm:grid-cols-2 lg:grid-cols-4">
            {[0, 1, 2, 3, 4, 5, 6, 7].map((k) => (
              <Skeleton key={k} className="h-[240px] rounded-2xl" />
            ))}
          </div>
        ) : error ? (
          <ErrorState message={error} onRetry={fetchData} />
        ) : tab === 'restaurants' ? (
          visibleRestaurants.length === 0 ? (
            fallbackRestaurants.length > 0 ? (
              <div className="space-y-6">
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#FF5200]/25 bg-[var(--brand-soft)] px-5 py-4">
                  <div>
                    <p className="text-sm font-extrabold text-[var(--ink)]">
                      No {cuisine} restaurants in {city} right now
                    </p>
                    <p className="mt-0.5 text-xs text-[var(--ink-secondary)]">
                      Showing {fallbackRestaurants.length} real {cuisine} restaurant{fallbackRestaurants.length === 1 ? '' : 's'} from other cities ({Array.from(new Set(fallbackRestaurants.map((r) => r.city))).join(', ')}).
                    </p>
                  </div>
                  <Button variant="secondary" size="sm" onClick={() => setCity('')}>
                    Browse all cities
                  </Button>
                </div>
                <div className="grid grid-cols-1 gap-x-7 gap-y-9 sm:grid-cols-2 lg:grid-cols-4">
                  {fallbackRestaurants.map((rest) => (
                    <SwiggyRestaurantCard key={rest.id} rest={rest} />
                  ))}
                </div>
              </div>
            ) : (
              <EmptyState
                icon={<SearchIcon className="h-6 w-6" />}
                title="No restaurants found"
                description="Try another city, cuisine, or clear your filters."
                action={<Button variant="secondary" size="sm" onClick={resetFilters}>Clear filters</Button>}
              />
            )
          ) : (
            <div className="grid grid-cols-1 gap-x-7 gap-y-9 sm:grid-cols-2 lg:grid-cols-4">
              {visibleRestaurants.map((rest) => (
                <SwiggyRestaurantCard key={rest.id} rest={rest} />
              ))}
            </div>
          )
        ) : visibleDishes.length === 0 ? (
          fallbackDishes.length > 0 ? (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#FF5200]/25 bg-[var(--brand-soft)] px-5 py-4">
                <div>
                  <p className="text-sm font-extrabold text-[var(--ink)]">
                    No {cuisine} dishes matching your filters in {city}
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--ink-secondary)]">
                    Showing real {cuisine} dishes from other cities ({Array.from(new Set(fallbackDishes.map((d) => d.restaurant_city))).join(', ')}).
                  </p>
                </div>
                <Button variant="secondary" size="sm" onClick={() => setCity('')}>
                  Browse all cities
                </Button>
              </div>
              <div className="grid gap-5 md:grid-cols-2">
                {fallbackDishes.map((dish) => (
                  <div
                    key={dish.id}
                    className="flex items-start justify-between gap-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-[var(--shadow-xs)]"
                  >
                    <div className="min-w-0 flex-1">
                      <Link
                        to={`/restaurants/${dish.restaurant_id}`}
                        className="mb-2 inline-block text-xs font-bold text-[var(--ink-muted)] hover:text-[#FF5200]"
                      >
                        By {dish.restaurant_name} · {dish.restaurant_city} →
                      </Link>
                      <div className="flex items-center gap-2">
                        <DietBadge vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
                      </div>
                      <h3 className="mt-1.5 text-[17px] font-bold text-[var(--ink)]">{dish.name}</h3>
                      <p className="tabular-nums mt-1 text-[15px] font-bold text-[var(--ink)]">
                        {formatINR(dish.price_inr)}
                      </p>
                      <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-[var(--ink-muted)]">
                        <SwiggyStarRating rating={dish.rating} size="sm" />
                        <span>· {spiceLabel(dish.spice_level)}</span>
                        <span>· {dish.prep_minutes}m</span>
                      </div>
                    </div>
                    <div className="relative shrink-0 pb-4">
                      <img
                        src={dishImage(dish.name, dish.cuisine)}
                        alt={dish.name}
                        loading="lazy"
                        className="h-[118px] w-[132px] rounded-xl object-cover"
                        onError={(e) => {
                          const img = e.currentTarget;
                          const fallback = cuisineImage(dish.cuisine);
                          if (!img.src.endsWith(fallback)) img.src = fallback;
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <EmptyState
              icon={<SearchIcon className="h-6 w-6" />}
              title="No dishes found"
              description="No dishes matched your dietary, allergen, spice, or price filters."
              action={<Button variant="secondary" size="sm" onClick={resetFilters}>Clear filters</Button>}
            />
          )
        ) : (
          <div className="grid gap-5 md:grid-cols-2">
            {visibleDishes.map((dish) => (
              <div
                key={dish.id}
                className="flex items-start justify-between gap-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-[var(--shadow-xs)]"
              >
                <div className="min-w-0 flex-1">
                  <Link
                    to={`/restaurants/${dish.restaurant_id}`}
                    className="mb-2 inline-block text-xs font-bold text-[var(--ink-muted)] hover:text-[#FF5200]"
                  >
                    By {dish.restaurant_name} →
                  </Link>
                  <div className="flex items-center gap-2">
                    <DietBadge vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
                  </div>
                  <h3 className="mt-1.5 text-[17px] font-bold text-[var(--ink)]">{dish.name}</h3>
                  <p className="tabular-nums mt-1 text-[15px] font-bold text-[var(--ink)]">
                    {formatINR(dish.price_inr)}
                  </p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-[var(--ink-muted)]">
                    <SwiggyStarRating rating={dish.rating} size="sm" />
                    <span>· {spiceLabel(dish.spice_level)}</span>
                    <span>· {dish.prep_minutes}m</span>
                  </div>
                  <p className="mt-1.5 text-[11px] text-[var(--ink-muted)]">
                    {!dish.allergens_known ? (
                      <span className="font-semibold text-[var(--warn)]">Allergens unknown</span>
                    ) : dish.allergens.length > 0 ? (
                      `Contains: ${dish.allergens.join(', ')}`
                    ) : (
                      'No declared allergens'
                    )}
                  </p>
                </div>

                {/* Classic Swiggy floating ADD button over thumbnail */}
                <div className="relative shrink-0 pb-4">
                  <img
                    src={dishImage(dish.name, dish.cuisine)}
                    alt={dish.name}
                    loading="lazy"
                    className="h-[118px] w-[132px] rounded-xl object-cover"
                    onError={(e) => {
                      const img = e.currentTarget;
                      const fallback = cuisineImage(dish.cuisine);
                      if (!img.src.endsWith(fallback)) img.src = fallback;
                    }}
                  />
                  <button
                    type="button"
                    disabled={mutating || !dish.restaurant_is_open || !dish.is_available}
                    onClick={() => {
                      if (!isAuthenticated) {
                        navigate('/login');
                        return;
                      }
                      void addItem(dish.id, 1);
                    }}
                    className="absolute bottom-0 left-1/2 h-9 w-[96px] -translate-x-1/2 cursor-pointer rounded-lg border border-[#D4D5D9] bg-white text-[14px] font-black uppercase tracking-wide text-[#1BA672] shadow-md transition hover:bg-[#F0F0F5] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {!dish.restaurant_is_open ? 'CLOSED' : 'ADD'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Pagination */}
      {activeMeta && activeMeta.total_pages > 1 && (
        <div className="mt-10 flex items-center justify-center gap-3">
          <Button
            variant="secondary"
            size="sm"
            disabled={!activeMeta.has_prev || loading}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            <ArrowLeftIcon className="h-3.5 w-3.5" />
            Previous
          </Button>
          <span className="tabular-nums text-xs font-bold text-[var(--ink-secondary)]">
            Page {activeMeta.page} of {activeMeta.total_pages}
          </span>
          <Button
            variant="secondary"
            size="sm"
            disabled={!activeMeta.has_next || loading}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
            <ArrowRightIcon className="h-3.5 w-3.5" />
          </Button>
        </div>
      )}
    </div>
  );
}
