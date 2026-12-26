import { useEffect, useState } from 'react';
import { Link } from '../../app/router';
import { useToast } from '../../app/toast';
import {
  CheckIcon,
  ClockIcon,
  ReceiptIcon,
  RefreshIcon,
} from '../../components/ui/Icons';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Skeleton,
} from '../../components/ui/Primitives';
import { api, ApiError } from '../../services/api';
import type { OrderSummaryResponse, OrderTrackingResponse } from '../../types/api';
import {
  ORDER_LIFECYCLE,
  cn,
  formatINR,
  formatRelativeDate,
  orderStatusLabel,
} from '../../utils/format';

export function OrdersPage() {
  const { push } = useToast();
  const [orders, setOrders] = useState<OrderSummaryResponse[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [tracking, setTracking] = useState<OrderTrackingResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingTrack, setLoadingTrack] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadOrders = () => {
    setLoading(true);
    setError(null);
    api
      .listOrders()
      .then((res) => {
        setOrders(res);
        if (res.length > 0 && !selectedId) {
          setSelectedId(res[0].order_number);
        }
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Could not load orders.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadOrders();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadTracking = (orderId: string) => {
    setLoadingTrack(true);
    api
      .trackOrder(orderId)
      .then(setTracking)
      .catch((err) =>
        push({
          tone: 'error',
          title: 'Could not load tracking',
          description: err instanceof ApiError ? err.message : 'Please try again.',
        })
      )
      .finally(() => setLoadingTrack(false));
  };

  useEffect(() => {
    if (selectedId) loadTracking(selectedId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  const handleAdvance = async (orderId: string) => {
    setBusy(true);
    try {
      const updated = await api.advanceOrder(orderId);
      const freshTracking = await api.trackOrder(orderId);
      setTracking(freshTracking);
      loadOrders();
      push({
        tone: 'success',
        title: `Simulator advanced → ${orderStatusLabel(updated.status)}`,
      });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Cannot advance order',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async (orderId: string) => {
    setBusy(true);
    try {
      await api.cancelOrder(orderId, 'Cancelled by user from My Orders');
      loadTracking(orderId);
      loadOrders();
      push({ tone: 'info', title: `Order ${orderId} cancelled` });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Cancellation failed',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setBusy(false);
    }
  };

  const activeIdx = tracking ? ORDER_LIFECYCLE.indexOf(tracking.status) : -1;

  return (
    <div className="mx-auto max-w-[1280px] px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border)] pb-6">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-widest text-[var(--brand)]">
            Order History
          </p>
          <h1 className="font-display mt-1 text-3xl font-medium text-[var(--ink)] sm:text-4xl">
            My Orders
          </h1>
        </div>
        <Button variant="secondary" size="sm" onClick={loadOrders}>
          <RefreshIcon className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </div>

      <div className="mt-6">
        {loading ? (
          <div className="grid gap-4 md:grid-cols-2">
            {[0, 1].map((k) => (
              <Skeleton key={k} className="h-44 rounded-2xl" />
            ))}
          </div>
        ) : error ? (
          <ErrorState message={error} onRetry={loadOrders} />
        ) : orders.length === 0 ? (
          <EmptyState
            icon={<ReceiptIcon className="h-5 w-5" />}
            title="No orders yet"
            description="Once you preview and confirm an order, its full lifecycle timeline will appear here."
            action={
              <Link to="/explore">
                <Button>Discover food</Button>
              </Link>
            }
          />
        ) : (
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Order list */}
            <div className="space-y-3 lg:col-span-5">
              {orders.map((ord) => {
                const selected = selectedId === ord.order_number;
                const badgeTone =
                  ord.status === 'DELIVERED'
                    ? 'green'
                    : ord.status === 'CANCELLED'
                      ? 'red'
                      : 'brand';
                return (
                  <button
                    key={ord.order_number}
                    type="button"
                    onClick={() => setSelectedId(ord.order_number)}
                    className={cn(
                      'w-full cursor-pointer rounded-2xl border p-4 text-left transition',
                      selected
                        ? 'border-[var(--brand)] bg-[var(--surface)] shadow-[var(--shadow-sm)]'
                        : 'border-[var(--border)] bg-[var(--surface)] hover:border-[var(--border-strong)]'
                    )}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-mono text-[11px] font-medium text-[var(--ink-muted)]">
                          {ord.order_number}
                        </p>
                        <p className="mt-0.5 font-display text-lg font-medium text-[var(--ink)]">
                          {ord.restaurant_name}
                        </p>
                      </div>
                      <Badge tone={badgeTone}>{orderStatusLabel(ord.status)}</Badge>
                    </div>
                    <div className="mt-3 flex items-center justify-between text-xs text-[var(--ink-secondary)]">
                      <span>
                        {ord.item_count} item{ord.item_count === 1 ? '' : 's'} ·{' '}
                        {formatRelativeDate(ord.created_at)}
                      </span>
                      <span className="tabular-nums font-bold text-[var(--ink)]">
                        {formatINR(ord.total_inr)}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Tracking detail */}
            <div className="lg:col-span-7">
              <Card className="p-5 sm:p-6">
                {loadingTrack || !tracking ? (
                  <Skeleton className="h-64 rounded-2xl" />
                ) : (
                  <div className="space-y-6">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <p className="font-mono text-xs text-[var(--ink-muted)]">
                          {tracking.order_number}
                        </p>
                        <h2 className="font-display mt-1 text-2xl font-medium text-[var(--ink)]">
                          {tracking.restaurant_name}
                        </h2>
                        <p className="mt-1 flex items-center gap-1.5 text-xs text-[var(--ink-secondary)]">
                          <ClockIcon className="h-3.5 w-3.5" />
                          {tracking.eta_minutes ? `~${tracking.eta_minutes} min ETA (est.)` : 'ETA unavailable'} ·{' '}
                          Placed {formatRelativeDate(tracking.created_at)}
                        </p>
                      </div>
                      <Badge
                        tone={
                          tracking.status === 'DELIVERED'
                            ? 'green'
                            : tracking.status === 'CANCELLED'
                              ? 'red'
                              : 'brand'
                        }
                      >
                        {orderStatusLabel(tracking.status)}
                      </Badge>
                    </div>

                    {/* Visual Progress Tracker */}
                    {tracking.status !== 'CANCELLED' && (
                      <div className="overflow-x-auto pb-2">
                        <div className="flex min-w-[440px] items-center justify-between gap-1">
                          {ORDER_LIFECYCLE.map((step, idx) => {
                            const done = idx <= activeIdx;
                            return (
                              <div key={step} className="flex flex-1 flex-col items-center text-center">
                                <div className="flex w-full items-center">
                                  <div
                                    className={cn(
                                      'h-0.5 flex-1',
                                      idx === 0
                                        ? 'bg-transparent'
                                        : idx <= activeIdx
                                          ? 'bg-[var(--accent)]'
                                          : 'bg-[var(--border-strong)]'
                                    )}
                                  />
                                  <span
                                    className={cn(
                                      'flex h-7 w-7 shrink-0 items-center justify-center rounded-full border text-[11px] font-bold',
                                      done
                                        ? 'border-[var(--accent)] bg-[var(--accent)] text-white'
                                        : 'border-[var(--border-strong)] bg-[var(--surface-muted)] text-[var(--ink-muted)]'
                                    )}
                                  >
                                    {done ? <CheckIcon className="h-3.5 w-3.5" /> : idx + 1}
                                  </span>
                                  <div
                                    className={cn(
                                      'h-0.5 flex-1',
                                      idx === ORDER_LIFECYCLE.length - 1
                                        ? 'bg-transparent'
                                        : idx < activeIdx
                                          ? 'bg-[var(--accent)]'
                                          : 'bg-[var(--border-strong)]'
                                    )}
                                  />
                                </div>
                                <span
                                  className={cn(
                                    'mt-1.5 text-[10px] font-semibold',
                                    done ? 'text-[var(--ink)]' : 'text-[var(--ink-muted)]'
                                  )}
                                >
                                  {orderStatusLabel(step)}
                                </span>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {/* Simulator notice */}
                    <p className="rounded-xl bg-[var(--surface-muted)] px-3.5 py-2 text-[11px] text-[var(--ink-secondary)]">
                      {tracking.tracking_note}
                    </p>

                    {/* Actions */}
                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={busy}
                        onClick={() => loadTracking(tracking.order_number)}
                      >
                        <RefreshIcon className="h-3.5 w-3.5" />
                        Refresh status
                      </Button>
                      {tracking.status !== 'DELIVERED' && tracking.status !== 'CANCELLED' && (
                        <Button
                          variant="dark"
                          size="sm"
                          disabled={busy}
                          onClick={() => void handleAdvance(tracking.order_number)}
                        >
                          Advance (Dev Simulator)
                        </Button>
                      )}
                      {tracking.is_cancellable && (
                        <Button
                          variant="danger"
                          size="sm"
                          disabled={busy}
                          onClick={() => void handleCancel(tracking.order_number)}
                        >
                          Cancel order
                        </Button>
                      )}
                    </div>

                    {/* Items */}
                    <div>
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                        Order items
                      </h3>
                      <ul className="mt-2 divide-y divide-[var(--border)]">
                        {tracking.items.map((item, idx) => (
                          <li key={idx} className="flex justify-between py-2 text-sm">
                            <span className="text-[var(--ink)]">
                              {item.quantity} × {item.dish_name}
                            </span>
                            <span className="tabular-nums font-medium text-[var(--ink)]">
                              {formatINR(item.line_total_inr)}
                            </span>
                          </li>
                        ))}
                      </ul>
                      <div className="mt-2 flex justify-between border-t border-[var(--border)] pt-2 text-sm font-bold text-[var(--ink)]">
                        <span>Total</span>
                        <span className="tabular-nums">{formatINR(tracking.total_inr)}</span>
                      </div>
                    </div>

                    {/* Event audit history */}
                    <div>
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                        Status history
                      </h3>
                      <ol className="mt-2 space-y-2">
                        {tracking.events.map((ev, i) => (
                          <li
                            key={i}
                            className="flex items-start justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs"
                          >
                            <div>
                              <span className="font-semibold text-[var(--ink)]">
                                {orderStatusLabel(ev.new_status)}
                              </span>
                              <p className="text-[var(--ink-secondary)]">{ev.event_description}</p>
                            </div>
                            <span className="shrink-0 text-[10px] text-[var(--ink-muted)]">
                              {formatRelativeDate(ev.created_at)}
                            </span>
                          </li>
                        ))}
                      </ol>
                    </div>
                  </div>
                )}
              </Card>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
