import { createContext, useCallback, useContext, useState, type ReactNode } from 'react';
import { AlertTriangleIcon, CheckIcon, CloseIcon, SparkleIcon } from '../components/ui/Icons';
import { cn } from '../utils/format';

export type ToastTone = 'success' | 'error' | 'warning' | 'info';

interface ToastItem {
  id: number;
  tone: ToastTone;
  title: string;
  description?: string;
}

interface ToastContextValue {
  push: (toast: Omit<ToastItem, 'id'>) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);
let nextToastId = 1;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const remove = useCallback((id: number) => {
    setItems((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const push = useCallback(
    (toast: Omit<ToastItem, 'id'>) => {
      const id = nextToastId++;
      setItems((prev) => [...prev.slice(-3), { ...toast, id }]);
      window.setTimeout(() => remove(id), toast.tone === 'error' ? 5500 : 3800);
    },
    [remove]
  );

  return (
    <ToastContext.Provider value={{ push }}>
      {children}
      <div
        aria-live="polite"
        aria-atomic="true"
        className="pointer-events-none fixed right-4 bottom-24 z-50 flex w-[calc(100%-2rem)] max-w-sm flex-col gap-2 md:bottom-20"
      >
        {items.map((item) => (
          <div
            key={item.id}
            role="status"
            className={cn(
              'animate-fade-up pointer-events-auto flex items-start gap-3 rounded-2xl border p-3.5 shadow-[var(--shadow-md)] backdrop-blur-md',
              'bg-[var(--surface-elevated)] border-[var(--border-strong)]'
            )}
          >
            <span
              className={cn(
                'mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full',
                item.tone === 'success' && 'bg-[var(--accent-soft)] text-[var(--accent)]',
                item.tone === 'error' && 'bg-[var(--danger-soft)] text-[var(--danger)]',
                item.tone === 'warning' && 'bg-[var(--warn-soft)] text-[var(--warn)]',
                item.tone === 'info' && 'bg-[var(--brand-soft)] text-[var(--brand)]'
              )}
            >
              {item.tone === 'success' && <CheckIcon className="h-3.5 w-3.5" />}
              {item.tone === 'error' && <AlertTriangleIcon className="h-3.5 w-3.5" />}
              {item.tone === 'warning' && <AlertTriangleIcon className="h-3.5 w-3.5" />}
              {item.tone === 'info' && <SparkleIcon className="h-3.5 w-3.5" />}
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-[var(--ink)]">{item.title}</p>
              {item.description && (
                <p className="mt-0.5 text-xs leading-relaxed text-[var(--ink-secondary)]">
                  {item.description}
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={() => remove(item.id)}
              aria-label="Dismiss notification"
              className="rounded-lg p-1 text-[var(--ink-muted)] transition hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]"
            >
              <CloseIcon className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside ToastProvider');
  return ctx;
}
