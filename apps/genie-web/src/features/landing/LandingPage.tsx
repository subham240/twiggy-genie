import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useRouter } from '../../app/router';
import {
  ArrowLeftIcon,
  ArrowRightIcon,
  MapPinIcon,
  SearchIcon,
} from '../../components/ui/Icons';
import { ErrorState, Skeleton, SwiggyStarRating } from '../../components/ui/Primitives';
import { api, ApiError } from '../../services/api';
import type { RestaurantSummary } from '../../types/api';
import {
  CITIES,
  CUISINES,
  cuisineImage,
  restaurantImage,
} from '../../utils/format';
import { useAuth } from '../auth/AuthContext';

export function LandingPage() {
  const { selectedCity, setSelectedCity } = useAuth();
  const { navigate } = useRouter();
  const [heroQuery, setHeroQuery] = useState('');
  const [restaurants, setRestaurants] = useState<RestaurantSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const mindRef = useRef<HTMLDivElement | null>(null);
  const chainsRef = useRef<HTMLDivElement | null>(null);

  const loadRestaurants = () => {
    setLoading(true);
    setError(null);
    api
      .listRestaurants({ city: selectedCity, page: 1, page_size: 16 })
      .then((res) => setRestaurants(res.items))
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Could not reach backend API.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadRestaurants();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCity]);

  const onSearch = (e: FormEvent) => {
    e.preventDefault();
    const qs = new URLSearchParams();
    qs.set('city', selectedCity);
    if (heroQuery.trim()) qs.set('q', heroQuery.trim());
    navigate(`/explore?${qs.toString()}`);
  };

  const scrollRow = (ref: React.RefObject<HTMLDivElement | null>, dir: -1 | 1) => {
    ref.current?.scrollBy({ left: dir * 560, behavior: 'smooth' });
  };

  const topChains = [...restaurants]
    .sort((a, b) => Number(b.rating) - Number(a.rating))
    .slice(0, 8);

  const promoCards = [
    {
      title: 'FOOD DELIVERY',
      subtitle: 'FROM RESTAURANTS',
      tag: '6 CITIES LIVE',
      image: '/images/cuisine-biryani.jpg',
      to: `/explore?city=${encodeURIComponent(selectedCity)}`,
    },
    {
      title: 'GENIE AI',
      subtitle: 'ORDER BY CHAT',
      tag: 'MCP POWERED',
      image: '/images/hero-feast.jpg',
      to: '/genie',
    },
    {
      title: 'DIET & SAFETY',
      subtitle: 'VEG · JAIN · ALLERGENS',
      tag: 'VERIFIED FILTERS',
      image: '/images/cuisine-healthy.jpg',
      to: `/explore?tab=dishes&city=${encodeURIComponent(selectedCity)}`,
    },
  ];

  return (
    <div className="bg-[var(--bg)]">
      {/* ─── ICONIC SWIGGY #FF5200 FULL-BLEED HERO ──────────────────────────── */}
      <section className="swiggy-hero relative overflow-hidden pt-10 pb-14 text-white lg:pt-14 lg:pb-16">
        {/* Decorative edge food photos on wide desktop (Swiggy signature!) */}
        <img
          src="/images/cuisine-south-indian.jpg"
          alt=""
          aria-hidden="true"
          className="pointer-events-none absolute top-6 -left-16 hidden h-64 w-64 rounded-full object-cover opacity-90 shadow-2xl xl:block"
        />
        <img
          src="/images/cuisine-street-food.jpg"
          alt=""
          aria-hidden="true"
          className="pointer-events-none absolute top-10 -right-16 hidden h-64 w-64 rounded-full object-cover opacity-90 shadow-2xl xl:block"
        />

        <div className="relative z-10 mx-auto max-w-[1160px] px-4 sm:px-6 lg:px-8">
          <h1 className="mx-auto max-w-3xl text-center text-[32px] font-extrabold leading-[1.18] tracking-tight text-white sm:text-[44px] lg:text-[48px]">
            Order food online. Discover best restaurants. Twiggy Genie it!
          </h1>

          {/* Iconic dual-field white rounded-2xl search row */}
          <form
            onSubmit={onSearch}
            className="mx-auto mt-8 flex max-w-[780px] flex-col gap-3 sm:flex-row"
          >
            <label className="flex h-[56px] shrink-0 items-center gap-2 rounded-2xl bg-white px-4 text-[#02060C] shadow-sm sm:w-[250px]">
              <MapPinIcon className="h-5 w-5 shrink-0 text-[#FF5200]" />
              <span className="sr-only">Delivery city</span>
              <select
                value={selectedCity}
                onChange={(e) => setSelectedCity(e.target.value)}
                className="w-full cursor-pointer bg-transparent text-[15px] font-semibold text-[#02060C] focus:outline-none"
              >
                {CITIES.map((city) => (
                  <option key={city} value={city}>
                    {city}, India
                  </option>
                ))}
              </select>
            </label>

            <div className="flex h-[56px] flex-1 items-center gap-3 rounded-2xl bg-white px-4 text-[#02060C] shadow-sm">
              <input
                type="text"
                value={heroQuery}
                onChange={(e) => setHeroQuery(e.target.value)}
                placeholder="Search for restaurant, item or more"
                className="w-full bg-transparent text-[15px] font-medium text-[#02060C] placeholder:text-[#686B78] focus:outline-none"
              />
              <button
                type="submit"
                aria-label="Search"
                className="cursor-pointer p-1 text-[#686B78] transition hover:text-[#FF5200]"
              >
                <SearchIcon className="h-5 w-5" />
              </button>
            </div>
          </form>

          {/* 3 Signature White Rounded-3xl Swiggy Category Promo Cards */}
          <div className="mx-auto mt-10 grid max-w-[1040px] gap-4 sm:grid-cols-3 lg:gap-5">
            {promoCards.map((card) => (
              <Link
                key={card.title}
                to={card.to}
                className="group relative flex h-[230px] flex-col justify-between overflow-hidden rounded-[28px] bg-white p-5 text-[#02060C] shadow-[0_12px_28px_-10px_rgba(0,0,0,0.2)] transition-transform duration-200 hover:-translate-y-1 sm:h-[250px] sm:p-6"
              >
                <div className="relative z-10">
                  <h2 className="text-[22px] font-black leading-tight tracking-tight text-[#3D4152] sm:text-[24px]">
                    {card.title}
                  </h2>
                  <p className="mt-0.5 text-[13px] font-semibold uppercase tracking-wide text-[#686B78]">
                    {card.subtitle}
                  </p>
                  <span className="mt-3 inline-block rounded-full bg-gradient-to-r from-[#FF5200]/15 to-transparent px-2.5 py-1 text-[11px] font-extrabold tracking-wide text-[#FF5200]">
                    {card.tag}
                  </span>
                </div>

                <span className="relative z-10 inline-flex h-10 w-10 items-center justify-center rounded-full bg-[#FF5200] text-white transition-transform group-hover:translate-x-1">
                  <ArrowRightIcon className="h-5 w-5" />
                </span>

                <img
                  src={card.image}
                  alt={card.title}
                  className="pointer-events-none absolute -right-6 -bottom-6 h-36 w-36 rounded-full object-cover shadow-md transition-transform duration-300 group-hover:scale-105 sm:h-40 sm:w-40"
                />
              </Link>
            ))}
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <Link
              to="/mcp-setup"
              className="inline-flex items-center gap-2 rounded-full bg-[#02060C]/90 px-5 py-2.5 text-xs font-extrabold tracking-wide text-white shadow-sm transition hover:bg-black"
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.3"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M12 22v-5" />
                <path d="M9 8V2" />
                <path d="M15 8V2" />
                <path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z" />
              </svg>
              Connect via MCP (Claude · Cursor · Inspector) →
            </Link>
          </div>
        </div>
      </section>

      {/* ─── "WHAT'S ON YOUR MIND?" — CIRCULAR FOOD CAROUSEL ────────────────── */}
      <section className="mx-auto max-w-[1160px] px-4 pt-12 pb-8 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-[22px] font-extrabold tracking-tight text-[var(--ink)] sm:text-[24px]">
            What&apos;s on your mind?
          </h2>
          <div className="flex items-center gap-2">
            <button
              type="button"
              aria-label="Scroll cuisines left"
              onClick={() => scrollRow(mindRef, -1)}
              className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-full bg-[var(--bg-subtle)] text-[var(--ink)] transition hover:bg-[var(--border-strong)]"
            >
              <ArrowLeftIcon className="h-4 w-4" />
            </button>
            <button
              type="button"
              aria-label="Scroll cuisines right"
              onClick={() => scrollRow(mindRef, 1)}
              className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-full bg-[var(--bg-subtle)] text-[var(--ink)] transition hover:bg-[var(--border-strong)]"
            >
              <ArrowRightIcon className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div
          ref={mindRef}
          className="no-scrollbar mt-6 flex gap-6 overflow-x-auto pb-2 sm:gap-8"
        >
          {CUISINES.map((cuisine) => (
            <Link
              key={cuisine}
              to={`/explore?city=${encodeURIComponent(selectedCity)}&cuisine=${encodeURIComponent(cuisine)}`}
              className="group flex shrink-0 flex-col items-center gap-2.5 text-center"
            >
              <div className="h-[112px] w-[112px] overflow-hidden rounded-full bg-[var(--bg-subtle)] shadow-xs transition-transform duration-200 group-hover:scale-105 sm:h-[132px] sm:w-[132px]">
                <img
                  src={cuisineImage(cuisine)}
                  alt={cuisine}
                  loading="lazy"
                  className="h-full w-full object-cover"
                />
              </div>
              <span className="text-[15px] font-semibold text-[var(--ink-secondary)] group-hover:text-[#FF5200]">
                {cuisine}
              </span>
            </Link>
          ))}
        </div>

        <hr className="mt-10 border-[var(--border)]" />
      </section>

      {/* ─── "TOP RESTAURANT CHAINS IN {CITY}" — HORIZONTAL FLAT CARDS ──────── */}
      <section className="mx-auto max-w-[1160px] px-4 py-6 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-[22px] font-extrabold tracking-tight text-[var(--ink)] sm:text-[24px]">
            Top restaurant chains in {selectedCity}
          </h2>
          <div className="flex items-center gap-2">
            <button
              type="button"
              aria-label="Scroll restaurants left"
              onClick={() => scrollRow(chainsRef, -1)}
              className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-full bg-[var(--bg-subtle)] text-[var(--ink)] transition hover:bg-[var(--border-strong)]"
            >
              <ArrowLeftIcon className="h-4 w-4" />
            </button>
            <button
              type="button"
              aria-label="Scroll restaurants right"
              onClick={() => scrollRow(chainsRef, 1)}
              className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-full bg-[var(--bg-subtle)] text-[var(--ink)] transition hover:bg-[var(--border-strong)]"
            >
              <ArrowRightIcon className="h-4 w-4" />
            </button>
          </div>
        </div>

        {loading ? (
          <div className="mt-6 flex gap-6 overflow-hidden">
            {[0, 1, 2, 3].map((k) => (
              <Skeleton key={k} className="h-[240px] w-[270px] shrink-0 rounded-2xl" />
            ))}
          </div>
        ) : error ? (
          <div className="mt-6">
            <ErrorState message={error} onRetry={loadRestaurants} />
          </div>
        ) : (
          <div
            ref={chainsRef}
            className="no-scrollbar mt-6 flex gap-6 overflow-x-auto pb-2"
          >
            {topChains.map((rest) => (
              <SwiggyRestaurantCard key={rest.id} rest={rest} horizontal />
            ))}
          </div>
        )}

        <hr className="mt-10 border-[var(--border)]" />
      </section>

      {/* ─── "RESTAURANTS WITH ONLINE FOOD DELIVERY" — FULL 4-COL GRID ──────── */}
      <section className="mx-auto max-w-[1160px] px-4 py-6 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h2 className="text-[22px] font-extrabold tracking-tight text-[var(--ink)] sm:text-[24px]">
            Restaurants with online food delivery in {selectedCity}
          </h2>
          <Link
            to={`/explore?city=${encodeURIComponent(selectedCity)}`}
            className="text-sm font-bold text-[#FF5200] hover:underline"
          >
            See all →
          </Link>
        </div>

        {/* Iconic Swiggy Quick Filter Pills */}
        <div className="no-scrollbar mt-5 flex gap-2.5 overflow-x-auto pb-1">
          {[
            { label: 'Filter', to: `/explore?city=${encodeURIComponent(selectedCity)}` },
            { label: 'Ratings 4.0+', to: `/explore?city=${encodeURIComponent(selectedCity)}&min_rating=4.0` },
            { label: 'Pure Veg', to: `/explore?tab=dishes&city=${encodeURIComponent(selectedCity)}&diet=veg` },
            { label: 'Jain Friendly', to: `/explore?tab=dishes&city=${encodeURIComponent(selectedCity)}&diet=jain` },
            { label: 'Under ₹300', to: `/explore?tab=dishes&city=${encodeURIComponent(selectedCity)}&max_price=300` },
            { label: 'Ask Genie AI ✨', to: '/genie' },
          ].map((pill) => (
            <Link
              key={pill.label}
              to={pill.to}
              className="shrink-0 rounded-full border border-[var(--border-strong)] bg-[var(--surface)] px-3.5 py-2 text-[13px] font-semibold text-[var(--ink-secondary)] shadow-[0_2px_8px_rgba(2,6,12,0.04)] transition hover:border-[#FF5200] hover:text-[#FF5200]"
            >
              {pill.label}
            </Link>
          ))}
        </div>

        {!loading && !error && (
          <div className="mt-7 grid grid-cols-1 gap-x-7 gap-y-9 sm:grid-cols-2 lg:grid-cols-4">
            {restaurants.map((rest) => (
              <SwiggyRestaurantCard key={rest.id} rest={rest} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export function SwiggyRestaurantCard({
  rest,
  horizontal = false,
}: {
  rest: RestaurantSummary;
  horizontal?: boolean;
}) {
  return (
    <Link
      to={`/restaurants/${rest.id}`}
      className={`group block transition-transform duration-150 hover:scale-[0.97] ${
        horizontal ? 'w-[265px] shrink-0 sm:w-[273px]' : 'w-full'
      }`}
    >
      {/* Flat borderless rounded-2xl photo + iconic dark bottom scrim label */}
      <div className="relative aspect-[16/11] w-full overflow-hidden rounded-2xl bg-[var(--bg-subtle)]">
        <img
          src={restaurantImage(rest.id, rest.cuisine)}
          alt={rest.name}
          loading="lazy"
          className={`h-full w-full object-cover ${!rest.is_open ? 'grayscale opacity-75' : ''}`}
          onError={(e) => {
            const img = e.currentTarget;
            const fallback = cuisineImage(rest.cuisine);
            if (!img.src.endsWith(fallback)) img.src = fallback;
          }}
        />
        <div className="swiggy-card-scrim absolute inset-x-0 bottom-0 flex h-[81px] items-end px-3 pb-2.5">
          <p className="truncate text-[18px] font-black uppercase tracking-tight text-white">
            {rest.is_open ? rest.cuisine : 'CURRENTLY CLOSED'}
          </p>
        </div>
      </div>

      {/* Crisp Swiggy typography directly on white canvas */}
      <div className="pt-2.5 pl-1">
        <h3 className="truncate text-[17px] font-extrabold leading-snug text-[var(--ink)]">
          {rest.name}
        </h3>
        <div className="mt-0.5 flex items-center gap-1.5 text-[15px] font-semibold text-[var(--ink)]">
          <SwiggyStarRating rating={rest.rating} size="sm" />
          <span className="text-[var(--ink-muted)]">·</span>
          <span className="truncate text-[14px] font-bold">
            {rest.open_hours || 'Hours N/A'}
          </span>
        </div>
        <p className="mt-0.5 truncate text-[14px] font-normal text-[var(--ink-muted)]">
          {rest.cuisine}
        </p>
        <p className="truncate text-[14px] font-normal text-[var(--ink-muted)]">
          {rest.city}
        </p>
      </div>
    </Link>
  );
}
