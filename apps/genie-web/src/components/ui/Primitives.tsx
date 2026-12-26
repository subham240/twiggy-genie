import { useEffect, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode } from 'react';
import { cn } from '../../utils/format';
import { AlertTriangleIcon, CloseIcon } from './Icons';

export function BrandLogo({
  compact = false,
  light = false,
}: {
  compact?: boolean;
  light?: boolean;
}) {
  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <svg
        width="40"
        height="40"
        viewBox="0 0 48 48"
        fill="none"
        className="shrink-0 transition-transform duration-200 hover:scale-105"
        aria-hidden="true"
      >
        <rect
          width="48"
          height="48"
          rx="14"
          fill={light ? '#FFFFFF' : '#FF5200'}
        />
        <path
          d="M14 29c0-5.8 4.48-10.5 10-10.5S34 23.2 34 29H14Z"
          fill={light ? '#FF5200' : '#FFFFFF'}
        />
        <rect
          x="12"
          y="31"
          width="24"
          height="3.5"
          rx="1.75"
          fill={light ? '#FF5200' : '#FFFFFF'}
        />
        <path
          d="M24 9.5c.45 2.4 1.8 3.75 4.2 4.2-2.4.45-3.75 1.8-4.2 4.2-.45-2.4-1.8-3.75-4.2-4.2 2.4-.45 3.75-1.8 4.2-4.2Z"
          fill={light ? '#FF5200' : '#FFE082'}
        />
      </svg>
      {!compact && (
        <span
          className={cn(
            'text-[22px] font-black tracking-tight',
            light ? 'text-white' : 'text-[#FF5200]'
          )}
        >
          Twiggy
        </span>
      )}
    </span>
  );
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'dark' | 'green';
type ButtonSize = 'sm' | 'md' | 'lg';

export function Button({
  variant = 'primary',
  size = 'md',
  className,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
}) {
  return (
    <button
      {...props}
      className={cn(
        'inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl font-bold transition-all duration-150 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50',
        size === 'sm' && 'h-8 px-3.5 text-xs',
        size === 'md' && 'h-10 px-5 text-sm',
        size === 'lg' && 'h-12 px-6 text-[15px]',
        variant === 'primary' &&
          'bg-[#FF5200] text-white hover:bg-[#e64900]',
        variant === 'green' &&
          'bg-[#1BA672] text-white hover:bg-[#168d60]',
        variant === 'dark' &&
          'bg-[#02060C] text-white dark:bg-white dark:text-[#02060C] hover:opacity-90',
        variant === 'secondary' &&
          'border border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)] hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]',
        variant === 'ghost' &&
          'text-[var(--ink-secondary)] hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]',
        variant === 'danger' &&
          'border border-[var(--danger)]/30 bg-[var(--danger-soft)] text-[var(--danger)] hover:opacity-90',
        className
      )}
    />
  );
}

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      className={cn(
        'h-12 w-full rounded-xl border border-[var(--border-strong)] bg-[var(--surface)] px-4 text-sm font-medium text-[var(--ink)] placeholder:text-[var(--ink-muted)] transition',
        'hover:border-[var(--ink-muted)] focus:border-[#FF5200] focus:outline-none focus:ring-2 focus:ring-[#FF5200]/15',
        className
      )}
    />
  );
}

export function Card({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        'rounded-2xl border border-[var(--border)] bg-[var(--surface)] shadow-[var(--shadow-xs)]',
        className
      )}
    >
      {children}
    </div>
  );
}

type BadgeTone = 'neutral' | 'brand' | 'green' | 'amber' | 'red';

export function Badge({
  tone = 'neutral',
  className,
  children,
}: {
  tone?: BadgeTone;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-bold tracking-tight whitespace-nowrap',
        tone === 'neutral' && 'bg-[var(--surface-muted)] text-[var(--ink-secondary)]',
        tone === 'brand' && 'bg-[var(--brand-soft)] text-[var(--brand)]',
        tone === 'green' && 'bg-[var(--accent-soft)] text-[var(--accent)]',
        tone === 'amber' && 'bg-[var(--warn-soft)] text-[var(--warn)]',
        tone === 'red' && 'bg-[var(--danger-soft)] text-[var(--danger)]',
        className
      )}
    >
      {children}
    </span>
  );
}

export function DietBadge({
  vegType,
  jainFriendly,
  showLabel = false,
}: {
  vegType: string;
  jainFriendly?: boolean | null;
  showLabel?: boolean;
}) {
  const norm = (vegType || 'unknown').toLowerCase();
  const isVeg = norm === 'veg';
  const isEgg = norm === 'egg';
  const isNonveg = norm === 'nonveg';
  const colorClass = isVeg
    ? 'border-[#0F8A65] text-[#0F8A65] dark:border-[#22c58b]'
    : isEgg
      ? 'border-[#D97706] text-[#D97706] dark:border-[#f5b642]'
      : isNonveg
        ? 'border-[#E43B4F] text-[#E43B4F] dark:border-[#f87171]'
        : 'border-[var(--ink-muted)] text-[var(--ink-muted)]';

  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        title={norm}
        aria-label={`Dietary classification: ${norm}`}
        className={cn(
          'inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-[3px] border-[1.5px]',
          colorClass
        )}
      >
        {isNonveg ? (
          <span
            className="h-0 w-0 border-x-[4px] border-b-[7px] border-x-transparent border-b-[#E43B4F]"
          />
        ) : (
          <span
            className={cn(
              'h-2 w-2 rounded-full',
              isVeg && 'bg-[#0F8A65] dark:bg-[#22c58b]',
              isEgg && 'bg-[#D97706] dark:bg-[#f5b642]',
              !isVeg && !isEgg && 'bg-[var(--ink-muted)]'
            )}
          />
        )}
      </span>
      {showLabel && (
        <span className="text-[11px] font-semibold capitalize text-[var(--ink-muted)]">
          {norm === 'unknown' ? 'Diet unknown' : norm}
        </span>
      )}
      {jainFriendly === true && (
        <span className="rounded bg-[#E9F7F1] px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-[#0F8A65] dark:bg-[#1BA672]/20 dark:text-[#22c58b]">
          Jain
        </span>
      )}
    </span>
  );
}

export function SwiggyStarRating({
  rating,
  size = 'sm',
}: {
  rating: string | number;
  size?: 'sm' | 'md';
}) {
  const num = typeof rating === 'string' ? parseFloat(rating) : rating;
  const display = Number.isFinite(num) ? num.toFixed(1) : '—';
  const good = Number.isFinite(num) && num >= 3.5;
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 font-bold text-[var(--ink)]',
        size === 'sm' ? 'text-[15px]' : 'text-base'
      )}
    >
      <span
        className={cn(
          'inline-flex items-center justify-center rounded-full text-white',
          size === 'sm' ? 'h-[18px] w-[18px]' : 'h-5 w-5',
          good ? 'bg-[#1BA672]' : 'bg-[#D97706]'
        )}
      >
        <svg width="11" height="11" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path d="M12 2.5l2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 16.8l-5.6 2.9 1.1-6.2L3 9.1l6.2-.9L12 2.5Z" />
        </svg>
      </span>
      <span className="tabular-nums">{display}</span>
    </span>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('skeleton rounded-2xl', className)} aria-hidden="true" />;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl bg-[var(--bg-subtle)] px-6 py-14 text-center">
      {icon && (
        <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-[var(--surface)] text-[#FF5200] shadow-[var(--shadow-xs)]">
          {icon}
        </div>
      )}
      <h3 className="text-xl font-extrabold text-[var(--ink)]">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-[var(--ink-muted)]">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center rounded-2xl border border-[var(--danger)]/20 bg-[var(--danger-soft)] px-6 py-10 text-center"
    >
      <AlertTriangleIcon className="mb-3 h-7 w-7 text-[var(--danger)]" />
      <p className="text-sm font-bold text-[var(--ink)]">Unable to load data</p>
      <p className="mt-1 max-w-md text-xs text-[var(--ink-secondary)]">{message}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry} className="mt-4">
          Try again
        </Button>
      )}
    </div>
  );
}

export function Drawer({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={title}>
      <button
        type="button"
        aria-label="Close panel"
        onClick={onClose}
        className="fixed inset-0 bg-[#282C3F]/55 transition-opacity"
      />
      <aside className="relative z-10 flex h-full w-full max-w-[440px] flex-col bg-[var(--surface-elevated)] shadow-[var(--shadow-lg)]">
        <div className="flex items-center justify-between border-b border-[var(--border)] px-6 py-4">
          <h2 className="text-lg font-extrabold text-[var(--ink)]">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="cursor-pointer rounded-full p-2 text-[var(--ink-secondary)] transition hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]"
          >
            <CloseIcon className="h-5 w-5" />
          </button>
        </div>
        <div className="thin-scroll flex-1 overflow-y-auto">{children}</div>
      </aside>
    </div>
  );
}
