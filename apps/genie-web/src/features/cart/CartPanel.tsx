import { Link, useRouter } from '../../app/router';
import {
  AlertTriangleIcon,
  BagIcon,
  MinusIcon,
  PlusIcon,
} from '../../components/ui/Icons';
import { Badge, Button, DietBadge } from '../../components/ui/Primitives';
import { formatINR } from '../../utils/format';
import { useAuth } from '../auth/AuthContext';
import { useCart } from './CartContext';

export function CartPanel({
  compact = false,
  onNavigateAway,
}: {
  compact?: boolean;
  onNavigateAway?: () => void;
}) {
  const { isAuthenticated } = useAuth();
  const { cart, itemCount, mutating, updateQuantity, clearCart } = useCart();
  const { navigate } = useRouter();

  if (!isAuthenticated) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-8 text-center">
        <BagIcon className="mb-3 h-10 w-10 text-[#FF5200]" />
        <p className="text-lg font-extrabold text-[var(--ink)]">Good food is always cooking</p>
        <p className="mt-1 text-xs text-[var(--ink-muted)]">
          Sign in to sync your cart, saved addresses, and allergen checks.
        </p>
        <Button
          size="md"
          className="mt-5"
          onClick={() => {
            onNavigateAway?.();
            navigate('/login');
          }}
        >
          Sign In
        </Button>
      </div>
    );
  }

  if (!cart || cart.items.length === 0) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-8 text-center">
        <BagIcon className="mb-3 h-10 w-10 text-[var(--border-strong)]" />
        <p className="text-lg font-extrabold text-[var(--ink)]">Your cart is empty</p>
        <p className="mt-1 max-w-[240px] text-xs text-[var(--ink-muted)]">
          You can go to home page to view more restaurants or ask Genie.
        </p>
        <Button
          size="md"
          className="mt-5"
          onClick={() => {
            onNavigateAway?.();
            navigate('/explore');
          }}
        >
          See restaurants near you
        </Button>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col bg-[var(--surface)]">
      {/* Restaurant header */}
      <div className="flex items-center justify-between gap-2 border-b border-[var(--border)] px-5 py-4">
        <div className="min-w-0">
          <Link
            to={cart.restaurant_id ? `/restaurants/${cart.restaurant_id}` : '/explore'}
            onClick={onNavigateAway}
            className="block truncate text-[16px] font-extrabold text-[var(--ink)] hover:text-[#FF5200]"
          >
            {cart.restaurant_name || 'Restaurant'}
          </Link>
          <p className="text-xs text-[var(--ink-muted)]">
            {itemCount} item{itemCount === 1 ? '' : 's'} · Backend verified
          </p>
        </div>
        <button
          type="button"
          onClick={() => void clearCart()}
          disabled={mutating}
          className="cursor-pointer text-xs font-bold uppercase tracking-wide text-[#FF5200] hover:underline disabled:opacity-40"
        >
          Clear
        </button>
      </div>

      {/* Item rows (Swiggy classic compact +/- stepper) */}
      <div className="thin-scroll flex-1 divide-y divide-[var(--border)] overflow-y-auto px-5">
        {cart.items.map((item) => (
          <div key={item.id} className="flex items-center justify-between gap-3 py-4">
            <div className="flex min-w-0 flex-1 items-start gap-2.5">
              <div className="mt-1 shrink-0">
                <DietBadge vegType={item.veg_type} />
              </div>
              <div className="min-w-0">
                <p className="text-[14px] font-semibold leading-snug text-[var(--ink)]">
                  {item.dish_name}
                </p>
                {item.price_changed && (
                  <Badge tone="amber" className="mt-1">Price updated</Badge>
                )}
                {item.allergens.length > 0 && (
                  <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                    Allergens: {item.allergens.join(', ')}
                  </p>
                )}
              </div>
            </div>

            {/* Swiggy green square-bordered stepper */}
            <div className="inline-flex h-8 shrink-0 items-center rounded border border-[var(--border-strong)] bg-[var(--surface)]">
              <button
                type="button"
                disabled={mutating}
                aria-label={`Decrease quantity of ${item.dish_name}`}
                onClick={() => void updateQuantity(item.id, item.quantity - 1)}
                className="flex h-full w-7 cursor-pointer items-center justify-center text-[var(--ink-muted)] hover:bg-[var(--surface-muted)] disabled:opacity-40"
              >
                <MinusIcon className="h-3.5 w-3.5" />
              </button>
              <span className="tabular-nums min-w-[20px] text-center text-xs font-extrabold text-[#1BA672]">
                {item.quantity}
              </span>
              <button
                type="button"
                disabled={mutating || item.quantity >= 50}
                aria-label={`Increase quantity of ${item.dish_name}`}
                onClick={() => void updateQuantity(item.id, item.quantity + 1)}
                className="flex h-full w-7 cursor-pointer items-center justify-center text-[#1BA672] hover:bg-[var(--surface-muted)] disabled:opacity-40"
              >
                <PlusIcon className="h-3.5 w-3.5" />
              </button>
            </div>

            <p className="tabular-nums w-14 shrink-0 text-right text-[13px] font-semibold text-[var(--ink-secondary)]">
              {formatINR(item.line_total_inr)}
            </p>
          </div>
        ))}
      </div>

      {/* Bill details */}
      <div className="border-t-2 border-[var(--bg-subtle)] bg-[var(--surface)] p-5">
        {cart.budget.budget_warning && (
          <div className="mb-3 flex items-start gap-2 rounded-lg bg-[var(--warn-soft)] px-3 py-2 text-[11px] font-medium text-[var(--warn)]">
            <AlertTriangleIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>{cart.budget.budget_warning}</span>
          </div>
        )}
        {cart.budget.requires_high_value_confirmation && (
          <div className="mb-3 flex items-start gap-2 rounded-lg bg-[var(--brand-soft)] px-3 py-2 text-[11px] font-semibold text-[#FF5200]">
            <AlertTriangleIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>
              Total exceeds {formatINR(cart.budget.high_value_threshold_inr)} — extra approval required at checkout.
            </span>
          </div>
        )}

        <p className="mb-2.5 text-[13px] font-bold text-[var(--ink)]">Bill Details</p>
        <dl className="space-y-2 text-[13px]">
          <div className="flex justify-between text-[var(--ink-muted)]">
            <dt>Item Total</dt>
            <dd className="tabular-nums font-medium text-[var(--ink)]">
              {formatINR(cart.subtotal_inr)}
            </dd>
          </div>
          <div className="flex justify-between text-[var(--ink-muted)]">
            <dt>Delivery Fee {cart.delivery_fee_is_estimate && '(est.)'}</dt>
            <dd className="tabular-nums font-medium text-[var(--ink)]">
              {cart.delivery_fee_inr === 0 ? (
                <span className="font-bold text-[#1BA672]">FREE</span>
              ) : (
                formatINR(cart.delivery_fee_inr)
              )}
            </dd>
          </div>
          <div className="flex justify-between border-t-2 border-[var(--ink)] pt-3 text-[15px] font-extrabold text-[var(--ink)]">
            <dt>TO PAY</dt>
            <dd className="tabular-nums">{formatINR(cart.total_inr)}</dd>
          </div>
        </dl>

        <Button
          variant="green"
          size={compact ? 'md' : 'lg'}
          className="mt-4 w-full rounded-none uppercase tracking-wider"
          disabled={mutating}
          onClick={() => {
            onNavigateAway?.();
            navigate('/checkout');
          }}
        >
          Proceed to Checkout
        </Button>
        <p className="mt-2 text-center text-[10px] text-[var(--ink-muted)]">
          Development simulator — no online payment charged.
        </p>
      </div>
    </div>
  );
}
