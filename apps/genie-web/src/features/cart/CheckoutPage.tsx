import { useEffect, useState } from 'react';
import { Link, useRouter } from '../../app/router';
import { useToast } from '../../app/toast';
import {
  AlertTriangleIcon,
  ArrowLeftIcon,
  CheckIcon,
  ClockIcon,
  MapPinIcon,
  ShieldCheckIcon,
} from '../../components/ui/Icons';
import { Badge, Button, Card, EmptyState } from '../../components/ui/Primitives';
import { api, ApiError } from '../../services/api';
import type { OrderPreviewResponse } from '../../types/api';
import { formatINR, formatRelativeDate } from '../../utils/format';
import { useAuth } from '../auth/AuthContext';
import { useCart } from '../cart/CartContext';

export function CheckoutPage() {
  const { navigate } = useRouter();
  const { push } = useToast();
  const { addresses, defaultAddress } = useAuth();
  const { cart, refreshCart } = useCart();

  const [selectedAddressId, setSelectedAddressId] = useState<string>(defaultAddress?.id || '');
  const [preview, setPreview] = useState<OrderPreviewResponse | null>(null);
  const [explicitConfirm, setExplicitConfirm] = useState(false);
  const [highValueConfirm, setHighValueConfirm] = useState(false);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [placing, setPlacing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedAddressId && defaultAddress?.id) {
      setSelectedAddressId(defaultAddress.id);
    }
  }, [defaultAddress, selectedAddressId]);

  const handleGeneratePreview = async () => {
    if (!selectedAddressId) {
      setError('Please select or add a delivery address first.');
      return;
    }
    setError(null);
    setLoadingPreview(true);
    setExplicitConfirm(false);
    setHighValueConfirm(false);
    try {
      const res = await api.previewOrder(selectedAddressId);
      setPreview(res);
      push({ tone: 'info', title: 'Order preview ready', description: 'Review carefully and confirm to place.' });
    } catch (err) {
      setPreview(null);
      setError(err instanceof ApiError ? err.message : 'Unable to generate order preview.');
    } finally {
      setLoadingPreview(false);
    }
  };

  const handlePlaceOrder = async () => {
    if (!preview) return;
    if (!explicitConfirm) {
      setError('Please tick the confirmation checkbox before placing your order.');
      return;
    }
    if (preview.requires_high_value_confirmation && !highValueConfirm) {
      setError('Additional explicit approval is required for orders exceeding ₹2,000.');
      return;
    }
    setError(null);
    setPlacing(true);
    try {
      const order = await api.placeOrder(preview.confirmation_id, highValueConfirm);
      await refreshCart();
      push({
        tone: 'success',
        title: `Order ${order.order_number} placed!`,
        description: `Total ${formatINR(order.total_inr)} · Tracking started.`,
      });
      navigate('/orders');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not place order.');
    } finally {
      setPlacing(false);
    }
  };

  if (!cart || cart.items.length === 0) {
    return (
      <div className="mx-auto max-w-[820px] px-4 py-12">
        <EmptyState
          title="Your cart is empty"
          description="Add dishes from a restaurant menu or Genie before proceeding to checkout."
          action={
            <Link to="/explore">
              <Button>Explore restaurants</Button>
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[1120px] px-4 py-8 sm:px-6 lg:px-8">
      <Link
        to="/explore"
        className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--ink-secondary)] hover:text-[var(--ink)]"
      >
        <ArrowLeftIcon className="h-3.5 w-3.5" />
        Continue browsing
      </Link>

      <h1 className="font-display text-3xl font-medium text-[var(--ink)] sm:text-4xl">
        Checkout &amp; Confirmation
      </h1>
      <p className="mt-1 text-sm text-[var(--ink-secondary)]">
        Server-validated order preview with single-use confirmation protection.
      </p>

      {/* Honest simulated-payment label */}
      <div className="mt-5 flex items-start gap-2.5 rounded-2xl border border-[var(--border-strong)] bg-[var(--surface-muted)] px-4 py-3 text-xs text-[var(--ink-secondary)]">
        <ShieldCheckIcon className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
        <span>
          <strong className="font-semibold text-[var(--ink)]">Development simulator mode:</strong>{' '}
          No online payment gateway is integrated yet. Placing an order creates a real database
          record without charging any card or UPI account.
        </span>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-4 flex items-center gap-2 rounded-2xl border border-[var(--danger)]/25 bg-[var(--danger-soft)] px-4 py-3 text-xs font-medium text-[var(--danger)]"
        >
          <AlertTriangleIcon className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        {/* Left: Delivery address & items */}
        <div className="space-y-6 lg:col-span-7">
          <Card className="p-5 sm:p-6">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-xl font-medium text-[var(--ink)]">
                1. Delivery Address
              </h2>
              <Link to="/profile" className="text-xs font-semibold text-[var(--brand)] hover:underline">
                Manage addresses
              </Link>
            </div>

            {addresses.length === 0 ? (
              <div className="mt-4 rounded-xl border border-dashed border-[var(--border-strong)] p-5 text-center text-xs text-[var(--ink-secondary)]">
                <p>No saved delivery addresses yet.</p>
                <Link to="/profile" className="mt-3 inline-block">
                  <Button size="sm" variant="secondary">
                    Add address in Profile
                  </Button>
                </Link>
              </div>
            ) : (
              <div className="mt-4 space-y-2.5">
                {addresses.map((addr) => {
                  const selected = selectedAddressId === addr.id;
                  return (
                    <label
                      key={addr.id}
                      className={`flex cursor-pointer items-start gap-3 rounded-2xl border p-4 transition ${
                        selected
                          ? 'border-[var(--brand)] bg-[var(--brand-soft)]/50'
                          : 'border-[var(--border)] bg-[var(--surface)] hover:border-[var(--border-strong)]'
                      }`}
                    >
                      <input
                        type="radio"
                        name="delivery_address"
                        checked={selected}
                        onChange={() => {
                          setSelectedAddressId(addr.id);
                          setPreview(null); // invalidate preview when address changes
                        }}
                        className="mt-1 accent-[var(--brand)]"
                      />
                      <div className="min-w-0 flex-1 text-xs">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-[var(--ink)]">{addr.label}</span>
                          {addr.is_default && <Badge tone="green">Default</Badge>}
                        </div>
                        <p className="mt-1 text-[var(--ink-secondary)]">
                          {addr.recipient_name} · {addr.phone_number}
                        </p>
                        <p className="mt-0.5 text-[var(--ink-muted)]">
                          {addr.address_line}, {addr.city}, {addr.state} — {addr.postal_code}
                        </p>
                      </div>
                    </label>
                  );
                })}
              </div>
            )}

            <Button
              variant="dark"
              className="mt-5 w-full"
              disabled={!selectedAddressId || loadingPreview}
              onClick={() => void handleGeneratePreview()}
            >
              {loadingPreview
                ? 'Validating cart & prices...'
                : preview
                  ? 'Refresh Order Preview'
                  : 'Generate Order Preview'}
            </Button>
          </Card>

          <Card className="p-5 sm:p-6">
            <h2 className="font-display text-xl font-medium text-[var(--ink)]">
              2. Items from {cart.restaurant_name}
            </h2>
            <ul className="mt-4 divide-y divide-[var(--border)]">
              {cart.items.map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-3 py-3 text-sm">
                  <div className="min-w-0">
                    <p className="font-medium text-[var(--ink)]">
                      {item.quantity} × {item.dish_name}
                    </p>
                    <p className="text-xs text-[var(--ink-muted)]">
                      {formatINR(item.unit_price_inr)} each
                    </p>
                  </div>
                  <p className="tabular-nums font-semibold text-[var(--ink)]">
                    {formatINR(item.line_total_inr)}
                  </p>
                </li>
              ))}
            </ul>
            <p className="mt-3 text-[11px] text-[var(--ink-muted)]">{cart.allergen_disclaimer}</p>
          </Card>
        </div>

        {/* Right: Order preview & explicit confirmation */}
        <div className="lg:col-span-5">
          <Card className="sticky top-24 p-5 sm:p-6">
            <h2 className="font-display text-xl font-medium text-[var(--ink)]">
              3. Server Preview &amp; Confirm
            </h2>

            {!preview ? (
              <div className="mt-4 rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--surface-muted)]/50 p-6 text-center text-xs leading-relaxed text-[var(--ink-secondary)]">
                Select your delivery address and click <strong>Generate Order Preview</strong> to
                revalidate prices, availability, allergens, and ETA before placing your order.
              </div>
            ) : (
              <div className="mt-4 space-y-4">
                <div className="flex items-center justify-between rounded-xl bg-[var(--accent-soft)] px-3.5 py-2 text-xs font-medium text-[var(--accent)]">
                  <span className="inline-flex items-center gap-1.5">
                    <CheckIcon className="h-4 w-4" />
                    Preview validated
                  </span>
                  <span className="tabular-nums text-[10px]">
                    Expires {formatRelativeDate(preview.expires_at)}
                  </span>
                </div>

                <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3.5 text-xs text-[var(--ink-secondary)]">
                  <p className="flex items-center gap-1.5 font-medium text-[var(--ink)]">
                    <MapPinIcon className="h-3.5 w-3.5 text-[var(--brand)]" />
                    {preview.delivery_address.label} · {preview.delivery_address.city}
                  </p>
                  <p>{preview.delivery_address.address_line}</p>
                  <p className="flex items-center gap-1.5 pt-1">
                    <ClockIcon className="h-3.5 w-3.5" />
                    ETA:{' '}
                    {preview.eta.eta_minutes
                      ? `~${preview.eta.eta_minutes} min (est.)`
                      : `${preview.eta.prep_minutes} min prep (no coordinates)`}
                  </p>
                </div>

                {preview.budget.budget_warning && (
                  <div className="rounded-xl border border-[var(--warn)]/30 bg-[var(--warn-soft)] p-3 text-xs text-[var(--warn)]">
                    {preview.budget.budget_warning}
                  </div>
                )}

                <dl className="space-y-2 text-sm">
                  <div className="flex justify-between text-[var(--ink-secondary)]">
                    <dt>Subtotal</dt>
                    <dd className="tabular-nums font-medium text-[var(--ink)]">
                      {formatINR(preview.subtotal_inr)}
                    </dd>
                  </div>
                  <div className="flex justify-between text-[var(--ink-secondary)]">
                    <dt>Delivery fee (est.)</dt>
                    <dd className="tabular-nums font-medium text-[var(--ink)]">
                      {preview.delivery_fee_inr === 0
                        ? 'Free'
                        : formatINR(preview.delivery_fee_inr)}
                    </dd>
                  </div>
                  <div className="flex justify-between border-t border-[var(--border)] pt-2.5 text-base font-bold text-[var(--ink)]">
                    <dt>Final total</dt>
                    <dd className="tabular-nums">{formatINR(preview.total_inr)}</dd>
                  </div>
                </dl>

                {/* Explicit confirmation checkboxes */}
                <label className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-[var(--border-strong)] p-3 text-xs text-[var(--ink)]">
                  <input
                    type="checkbox"
                    checked={explicitConfirm}
                    onChange={(e) => setExplicitConfirm(e.target.checked)}
                    className="mt-0.5 h-4 w-4 accent-[var(--brand)]"
                  />
                  <span>
                    I explicitly confirm this order of{' '}
                    <strong className="tabular-nums">{formatINR(preview.total_inr)}</strong> from{' '}
                    <strong>{preview.restaurant_name}</strong>.
                  </span>
                </label>

                {preview.requires_high_value_confirmation && (
                  <label className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-[var(--brand)]/40 bg-[var(--brand-soft)] p-3 text-xs text-[var(--brand)]">
                    <input
                      type="checkbox"
                      checked={highValueConfirm}
                      onChange={(e) => setHighValueConfirm(e.target.checked)}
                      className="mt-0.5 h-4 w-4 accent-[var(--brand)]"
                    />
                    <span>
                      <strong>High-value confirmation (&gt; ₹2,000):</strong> I give additional
                      explicit approval to place this{' '}
                      <strong className="tabular-nums">{formatINR(preview.total_inr)}</strong> order.
                    </span>
                  </label>
                )}

                <Button
                  variant="green"
                  size="lg"
                  className="w-full rounded-lg uppercase tracking-wide"
                  disabled={
                    placing ||
                    !explicitConfirm ||
                    (preview.requires_high_value_confirmation && !highValueConfirm)
                  }
                  onClick={() => void handlePlaceOrder()}
                >
                  {placing ? 'Placing order...' : `Place Order (Dev Simulator) · ${formatINR(preview.total_inr)}`}
                </Button>
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
