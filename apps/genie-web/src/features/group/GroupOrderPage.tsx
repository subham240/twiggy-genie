import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useRouter } from '../../app/router';
import { useToast } from '../../app/toast';
import {
  AlertTriangleIcon,
  CheckIcon,
  PlusIcon,
  SearchIcon,
  TrashIcon,
} from '../../components/ui/Icons';
import {
  Button,
  DietBadge,
  EmptyState,
  ErrorState,
  Skeleton,
} from '../../components/ui/Primitives';
import { api, ApiError } from '../../services/api';
import type { DishItem, GroupOrderDetailDTO, RestaurantSummary } from '../../types/api';
import { cn, dishImage, formatINR, spiceLabel } from '../../utils/format';
import { useAuth } from '../auth/AuthContext';
import { useCart } from '../cart/CartContext';

const PARTICIPANT_KEY = 'twiggy_group_participant_name';

export function GroupOrderPage({ shareCode }: { shareCode: string }) {
  const { navigate } = useRouter();
  const { push } = useToast();
  const { user, selectedCity } = useAuth();
  const { refreshCart } = useCart();

  const [group, setGroup] = useState<GroupOrderDetailDTO | null>(null);
  const [menu, setMenu] = useState<DishItem[]>([]);
  const [restaurants, setRestaurants] = useState<RestaurantSummary[]>([]);
  const [pickedRestId, setPickedRestId] = useState<string>('');
  const [participantName, setParticipantName] = useState<string>(() => {
    if (typeof window === 'undefined') return '';
    return window.localStorage.getItem(PARTICIPANT_KEY) || '';
  });
  const [menuQuery, setMenuQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mergeSkipped, setMergeSkipped] = useState<
    Array<{ participant_name: string; dish_id: string; dish_name: string; reason: string }>
  >([]);

  useEffect(() => {
    if (!participantName && user?.full_name) {
      setParticipantName(user.full_name.split(' ')[0]);
    }
  }, [user, participantName]);

  const loadGroup = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      try {
        const data = await api.getGroupOrder(shareCode);
        setGroup(data);
        setError(null);
        if (data.restaurant_id) {
          setPickedRestId(data.restaurant_id);
        }
      } catch (err) {
        if (!silent) {
          setError(err instanceof ApiError ? err.message : 'Could not load group order.');
        }
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [shareCode]
  );

  useEffect(() => {
    void loadGroup(false);
    const id = window.setInterval(() => {
      void loadGroup(true);
    }, 8000);
    return () => window.clearInterval(id);
  }, [loadGroup]);

  useEffect(() => {
    const restId = group?.restaurant_id || pickedRestId;
    if (!restId) {
      setMenu([]);
      api
        .listRestaurants({ city: selectedCity, is_open: true, page: 1, page_size: 20 })
        .then((r) => setRestaurants(r.items))
        .catch(() => setRestaurants([]));
      return;
    }
    api
      .getMenu(restId, { page: 1, page_size: 100 })
      .then((res) => setMenu(res.items))
      .catch(() => setMenu([]));
  }, [group?.restaurant_id, pickedRestId, selectedCity]);

  const filteredMenu = useMemo(() => {
    const q = menuQuery.trim().toLowerCase();
    return q ? menu.filter((d) => d.name.toLowerCase().includes(q)) : menu;
  }, [menu, menuQuery]);

  const byParticipant = useMemo(() => {
    const map = new Map<string, GroupOrderDetailDTO['items']>();
    for (const item of group?.items || []) {
      const list = map.get(item.participant_name) || [];
      list.push(item);
      map.set(item.participant_name, list);
    }
    return Array.from(map.entries());
  }, [group?.items]);

  const shareUrl =
    typeof window !== 'undefined' ? `${window.location.origin}/group/${shareCode}` : `/group/${shareCode}`;

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      push({ tone: 'success', title: 'Group link copied!' });
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      push({ tone: 'info', title: 'Copy this link', description: shareUrl });
    }
  };

  const handleAddDish = async (dish: DishItem) => {
    const cleanName = participantName.trim();
    if (!cleanName) {
      push({
        tone: 'warning',
        title: 'Enter your name first',
        description: 'Tell your friends who added each dish.',
      });
      return;
    }
    window.localStorage.setItem(PARTICIPANT_KEY, cleanName);
    setBusy(true);
    try {
      const updated = await api.addGroupOrderItem(shareCode, {
        participant_name: cleanName,
        dish_id: dish.id,
        quantity: 1,
      });
      setGroup(updated);
      push({ tone: 'success', title: `${dish.name} added for ${cleanName}` });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not add item',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleRemoveItem = async (itemId: string) => {
    setBusy(true);
    try {
      const updated = await api.removeGroupOrderItem(shareCode, itemId);
      setGroup(updated);
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not remove item',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleMergeToCart = async () => {
    setBusy(true);
    setMergeSkipped([]);
    try {
      const res = await api.mergeGroupOrderToCart(shareCode);
      setMergeSkipped(res.skipped || []);
      await refreshCart();
      await loadGroup(true);
      push({
        tone: res.skipped.length > 0 ? 'warning' : 'success',
        title: `Merged ${res.merged_count} item(s) to your cart`,
        description:
          res.skipped.length > 0
            ? `${res.skipped.length} item(s) skipped due to safety/diet rules.`
            : 'Review your cart and proceed to checkout.',
      });
      if (res.skipped.length === 0 && res.merged_count > 0) {
        navigate('/checkout');
      }
    } catch (err) {
      push({
        tone: 'error',
        title: 'Merge failed',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleCloseGroup = async () => {
    setBusy(true);
    try {
      const updated = await api.closeGroupOrder(shareCode);
      setGroup(updated);
      push({ tone: 'info', title: 'Group order closed' });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not close group order',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-[1040px] space-y-4 px-4 py-8">
        <Skeleton className="h-32 rounded-2xl" />
        <Skeleton className="h-64 rounded-2xl" />
      </div>
    );
  }

  if (error || !group) {
    return (
      <div className="mx-auto max-w-[700px] px-4 py-12">
        <ErrorState message={error || 'Group order not found.'} onRetry={() => void loadGroup(false)} />
      </div>
    );
  }

  const canAdd = group.status === 'OPEN' && !group.is_expired;

  return (
    <div className="mx-auto max-w-[1120px] px-4 py-8 sm:px-6">
      {/* Header banner */}
      <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-[var(--shadow-sm)] sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-[var(--brand-soft)] px-2.5 py-0.5 text-[11px] font-extrabold uppercase tracking-wide text-[#FF5200]">
                Group Order
              </span>
              <span
                className={cn(
                  'rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase',
                  canAdd
                    ? 'bg-[var(--accent-soft)] text-[#1BA672]'
                    : 'bg-[var(--surface-muted)] text-[var(--ink-muted)]'
                )}
              >
                {group.is_expired ? 'EXPIRED' : group.status}
              </span>
            </div>
            <h1 className="mt-2 text-2xl font-extrabold text-[var(--ink)]">{group.title}</h1>
            <p className="mt-1 text-sm text-[var(--ink-secondary)]">
              Hosted by <strong>{group.host_name}</strong>
              {group.restaurant_name ? (
                <>
                  {' '}· Ordering from <strong>{group.restaurant_name}</strong> ({group.restaurant_city})
                </>
              ) : (
                ' · Pick a restaurant with the first item'
              )}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => void copyLink()}>
              {copied ? <CheckIcon className="h-4 w-4 text-[#1BA672]" /> : null}
              {copied ? 'Copied!' : 'Copy Share Link'}
            </Button>
            {group.is_host && group.status === 'OPEN' && (
              <Button variant="ghost" size="sm" onClick={() => void handleCloseGroup()} disabled={busy}>
                Close Link
              </Button>
            )}
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl bg-[var(--bg-subtle)] px-3.5 py-2.5 text-xs text-[var(--ink-secondary)]">
          <span className="font-mono font-semibold text-[var(--ink)]">{shareUrl}</span>
          <span className="ml-auto font-bold text-[var(--ink)]">
            {group.item_count} item(s) · {formatINR(group.subtotal_inr)}
          </span>
        </div>
      </div>

      {mergeSkipped.length > 0 && (
        <div className="mt-4 rounded-xl border border-[var(--warn)]/35 bg-[var(--warn-soft)] p-4 text-xs text-[var(--warn)]">
          <div className="flex items-center gap-2 font-bold">
            <AlertTriangleIcon className="h-4 w-4" />
            Some friend items were skipped by your safety guardrails:
          </div>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {mergeSkipped.map((s, idx) => (
              <li key={idx}>
                <strong>{s.participant_name}</strong> — {s.dish_name}: {s.reason}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_340px]">
        {/* Left: Friend name + Menu picker */}
        <section className="space-y-4">
          {canAdd ? (
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
              <label className="block text-xs font-bold uppercase tracking-wide text-[var(--ink-muted)]">
                Your Name (shown to everyone in this group)
              </label>
              <input
                type="text"
                value={participantName}
                onChange={(e) => setParticipantName(e.target.value)}
                placeholder="e.g., Priya, Rahul, Ananya"
                className="mt-2 h-10 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg)] px-3 text-sm font-semibold text-[var(--ink)] focus:border-[#FF5200] focus:outline-none sm:max-w-xs"
              />
            </div>
          ) : (
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 text-sm text-[var(--ink-secondary)]">
              This group order is {group.is_expired ? 'expired' : group.status.toLowerCase()} and no longer accepts new items.
            </div>
          )}

          {canAdd && !group.restaurant_id && !pickedRestId && (
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
              <h2 className="text-base font-extrabold text-[var(--ink)]">Choose a restaurant to start</h2>
              <p className="mt-1 text-xs text-[var(--ink-muted)]">
                The first item added locks this group order to that restaurant.
              </p>
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {restaurants.map((r) => (
                  <button
                    key={r.id}
                    type="button"
                    onClick={() => setPickedRestId(r.id)}
                    className="cursor-pointer rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3.5 text-left transition hover:border-[#FF5200]"
                  >
                    <p className="font-bold text-[var(--ink)]">{r.name}</p>
                    <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
                      {r.cuisine} · {r.city} · ★ {r.rating}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          )}

          {canAdd && (group.restaurant_id || pickedRestId) && (
            <div className="space-y-4">
              <div className="relative">
                <SearchIcon className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[var(--ink-muted)]" />
                <input
                  type="search"
                  value={menuQuery}
                  onChange={(e) => setMenuQuery(e.target.value)}
                  placeholder="Search menu dishes..."
                  className="h-11 w-full rounded-xl border border-[var(--border-strong)] bg-[var(--surface)] pl-10 pr-4 text-sm text-[var(--ink)] focus:border-[#FF5200] focus:outline-none"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                {filteredMenu.map((dish) => (
                  <div
                    key={dish.id}
                    className="flex gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-3"
                  >
                    <img
                      src={dishImage(dish.name, dish.cuisine)}
                      alt={dish.name}
                      loading="lazy"
                      className="h-20 w-20 shrink-0 rounded-xl object-cover"
                    />
                    <div className="flex min-w-0 flex-1 flex-col justify-between">
                      <div>
                        <div className="flex items-center gap-1.5">
                          <DietBadge vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
                          <span className="truncate text-sm font-bold text-[var(--ink)]">
                            {dish.name}
                          </span>
                        </div>
                        <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
                          {formatINR(dish.price_inr)} · {spiceLabel(dish.spice_level)}
                        </p>
                      </div>
                      <button
                        type="button"
                        disabled={busy || !dish.is_available}
                        onClick={() => void handleAddDish(dish)}
                        className="mt-2 inline-flex w-fit cursor-pointer items-center gap-1 rounded-lg border border-[#1BA672]/40 bg-[var(--surface)] px-3 py-1 text-xs font-extrabold text-[#1BA672] transition hover:bg-[#1BA672] hover:text-white disabled:opacity-50"
                      >
                        <PlusIcon className="h-3.5 w-3.5" />
                        Add
                      </button>
                    </div>
                  </div>
                ))}
              </div>
              {filteredMenu.length === 0 && (
                <EmptyState title="No dishes match your search" description="Try another keyword." />
              )}
            </div>
          )}
        </section>

        {/* Right: Shared group basket */}
        <aside className="h-fit rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-[var(--shadow-sm)] lg:sticky lg:top-24">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-extrabold text-[var(--ink)]">
              Group Basket ({group.item_count})
            </h2>
            <button
              type="button"
              onClick={() => void loadGroup(true)}
              className="cursor-pointer text-xs font-bold text-[#FF5200] hover:underline"
            >
              Refresh
            </button>
          </div>
          <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
            {group.participants.length} friend(s) joined · auto-refreshes every 8s
          </p>

          {byParticipant.length === 0 ? (
            <p className="mt-6 rounded-xl bg-[var(--bg-subtle)] p-4 text-center text-xs text-[var(--ink-muted)]">
              No items yet. Share the link above and ask friends to add their dishes!
            </p>
          ) : (
            <div className="mt-4 space-y-4">
              {byParticipant.map(([person, items]) => (
                <div key={person} className="space-y-1.5 border-b border-[var(--border)] pb-3 last:border-b-0">
                  <p className="text-xs font-extrabold uppercase tracking-wide text-[#FF5200]">
                    {person}
                  </p>
                  {items.map((it) => (
                    <div key={it.id} className="flex items-center justify-between gap-2 text-xs">
                      <span className="min-w-0 flex-1 truncate text-[var(--ink)]">
                        {it.quantity}× {it.dish_name}
                      </span>
                      <span className="font-semibold text-[var(--ink-secondary)]">
                        {formatINR(it.line_total_inr)}
                      </span>
                      {group.is_host && group.status === 'OPEN' && (
                        <button
                          type="button"
                          aria-label={`Remove ${it.dish_name}`}
                          onClick={() => void handleRemoveItem(it.id)}
                          className="cursor-pointer text-[var(--ink-muted)] hover:text-[var(--danger)]"
                        >
                          <TrashIcon className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              ))}

              <div className="flex items-center justify-between border-t border-[var(--border)] pt-3 text-sm font-extrabold text-[var(--ink)]">
                <span>Subtotal</span>
                <span>{formatINR(group.subtotal_inr)}</span>
              </div>

              {group.is_host ? (
                <Button
                  className="w-full"
                  disabled={busy || group.items.length === 0}
                  onClick={() => void handleMergeToCart()}
                >
                  Add All to My Cart &amp; Checkout
                </Button>
              ) : (
                <p className="text-center text-[11px] text-[var(--ink-muted)]">
                  Only host <strong>{group.host_name}</strong> can merge and place the final order.
                </p>
              )}
            </div>
          )}

          <div className="mt-4 border-t border-[var(--border)] pt-3 text-center">
            <Link to="/explore" className="text-xs font-semibold text-[var(--ink-secondary)] hover:text-[#FF5200]">
              Back to Restaurants
            </Link>
          </div>
        </aside>
      </div>
    </div>
  );
}
